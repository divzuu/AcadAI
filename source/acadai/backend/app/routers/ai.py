"""Ollama-backed chat, study advice and project breakdowns."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response

from ..db import SupabaseREST, get_db
from ..deps import ai_rate_limit, get_ollama
from ..models import (
    AIBreakdown,
    AISubtask,
    BreakdownIn,
    BreakdownOut,
    ChatIn,
    ChatMessage,
    ChatOut,
    RecommendationsOut,
    TaskRow,
)
from ..rules.priority import score_task
from ..security import CurrentUser, get_current_user
from ..services import prompts
from ..services.ollama import OllamaError, OllamaService, OllamaTimeoutError
from ..services.planner import build_chat_context, build_plan, build_study_plan, task_brief
from ..services.references import cite_reply, find_references, load_references, read_saved_reply, reply_for_storage
from ..services.snapshot import fetch_tasks, get_or_create_profile, load_snapshot

router = APIRouter(prefix="/api/ai", tags=["ai"], dependencies=[Depends(ai_rate_limit)])

HISTORY_TURNS = 12


@router.get("/references")
async def references_catalog():
    """Expose the curated academic-planning bibliography for the UI."""
    return [
        {"topic": reference.topic, "title": reference.label, "url": reference.url}
        for reference in load_references()
    ]


def _require_ai(ollama: OllamaService) -> None:
    if not ollama.enabled:
        raise HTTPException(status_code=503, detail="The AI assistant is not configured on the server.")


def _inference_http_error(exc: OllamaError) -> HTTPException:
    if isinstance(exc, OllamaTimeoutError):
        return HTTPException(status_code=504, detail="The AI assistant took too long to respond. Please try again.")
    return HTTPException(status_code=502, detail="The AI assistant is unavailable. Try again shortly.")


# --------------------------------------------------------------------------- chat
@router.post("/chat", response_model=ChatOut)
async def chat(
    body: ChatIn,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    ollama: OllamaService = Depends(get_ollama),
):
    _require_ai(ollama)
    snap, rows = await asyncio.gather(
        load_snapshot(db, user),
        db.select(
            "chat_messages",
            user.token,
            {"select": "role,content", "order": "created_at.desc", "limit": str(HISTORY_TURNS)},
        ),
    )
    previous_question = next((r["content"] for r in rows if r["role"] == "user"), "")
    references = find_references(body.message, previous_question)
    context = build_chat_context(build_plan(snap, days=14))
    if references:
        context["references"] = {
            str(i): f"{ref.label}. {ref.summary or 'Publication details and findings unavailable.'}"
            for i, ref in enumerate(references, start=1)
        }
    system = prompts.CHAT_SYSTEM.format(context=prompts.dump(context))
    history = [
        (r["role"], read_saved_reply(r["content"])[0] if r["role"] == "assistant" else r["content"])
        for r in reversed(rows)
    ]
    while history and history[0][0] != "user":  # Keep a clean conversation history
        history.pop(0)

    try:
        reply = await ollama.chat(system=system, history=history, message=body.message)
    except OllamaError as exc:
        raise _inference_http_error(exc) from exc

    reply, citations = cite_reply(reply, references)
    now = datetime.now(timezone.utc)
    await db.insert(
        "chat_messages",
        user.token,
        [
            {"user_id": user.id, "role": "user", "content": body.message, "created_at": now.isoformat()},
            {
                "user_id": user.id,
                "role": "assistant",
                "content": reply_for_storage(reply, citations),
                "created_at": (now + timedelta(milliseconds=1)).isoformat(),
            },
        ],
    )
    return ChatOut(reply=reply, references=citations)


@router.get("/chat/history", response_model=list[ChatMessage])
async def chat_history(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    rows = await db.select(
        "chat_messages",
        user.token,
        {"select": "id,role,content,created_at", "order": "created_at.desc", "limit": "50"},
    )
    messages = [ChatMessage.model_validate(row) for row in reversed(rows)]
    for message in messages:
        if message.role == "assistant":
            message.content, message.references = read_saved_reply(message.content)
    return messages


@router.delete("/chat/history", status_code=204)
async def clear_chat_history(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    await db.delete("chat_messages", user.token, {"user_id": user.id})
    return Response(status_code=204)


# --------------------------------------------------------------------------- recommendations
@router.post("/recommendations", response_model=RecommendationsOut)
async def recommendations(
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    ollama: OllamaService = Depends(get_ollama),
):
    snap = await load_snapshot(db, user)
    plan = build_plan(snap)
    result = build_study_plan(plan)
    if not result.priorities:
        return result
    if not ollama.enabled:
        result.advice_status = "unavailable"
        return result

    task = plan.scored[0][0]
    if result.study_blocks:
        task_id = result.study_blocks[0].task_id
        task = next(candidate for candidate, _ in plan.scored if str(candidate.id) == task_id)
    context = {"title": task.title, "category": task.category, "task_type": task.task_type,
               "grade_weight": task.grade_weight, "description": (task.description or "")[:400]}
    try:
        result.advice = await ollama.chat(
            system=prompts.STUDY_ADVICE_SYSTEM,
            history=[],
            message=prompts.dump(context),
            timeout_seconds=45,
            num_predict=128,
        )
    except OllamaTimeoutError:
        result.advice_status = "timeout"
    except OllamaError:
        result.advice_status = "unavailable"
    else:
        result.source = "ollama"
    return result


# --------------------------------------------------------------------------- breakdown
@router.post("/breakdown", response_model=BreakdownOut)
async def breakdown(
    body: BreakdownIn,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    ollama: OllamaService = Depends(get_ollama),
):
    """Break a task or project into subtasks; optionally save them as the task's subtasks."""
    _require_ai(ollama)
    profile, tasks = await asyncio.gather(
        get_or_create_profile(db, user),
        fetch_tasks(db, user, {"id": f"eq.{body.task_id}"}),
    )
    if not tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    task: TaskRow = tasks[0]
    now = datetime.now(timezone.utc)

    context = task_brief(task, score_task(task, now, profile.daily_study_hours), profile.tz)
    context["description"] = task.description
    context["task_type"] = task.task_type
    context["grade_weight"] = task.grade_weight
    context["existing_subtasks"] = [s.title for s in task.subtasks]
    prompt = "Task to break down (JSON):\n" + prompts.dump(context)
    try:
        ai = await ollama.generate_json(system=prompts.BREAKDOWN_SYSTEM, prompt=prompt, schema=AIBreakdown)
    except OllamaError as exc:
        raise _inference_http_error(exc) from exc

    import re
    from difflib import SequenceMatcher

    def normalized(value: str) -> str:
        return re.sub(r"\s+", " ", value.casefold()).strip()

    existing = [normalized(s.title) for s in task.subtasks]
    cleaned = []
    seen = set(existing)
    for s in ai.subtasks:
        title = s.title.strip()[:200]
        key = normalized(title)
        if not key or key in seen or any(SequenceMatcher(None, key, prior).ratio() >= 0.88 for prior in seen):
            continue
        seen.add(key)
        cleaned.append(AISubtask(title=title, estimated_hours=min(max(s.estimated_hours, 0.25), 40.0)))
        if len(cleaned) >= 12:
            break
    if not cleaned:
        raise HTTPException(status_code=502, detail="The AI could not produce subtasks for this task.")

    if body.save:
        last = await db.select(
            "subtasks",
            user.token,
            {"select": "position", "task_id": f"eq.{task.id}", "order": "position.desc", "limit": "1"},
        )
        start = last[0]["position"] + 1 if last else 0
        await db.insert(
            "subtasks",
            user.token,
            [
                {
                    "user_id": user.id,
                    "task_id": str(task.id),
                    "title": s.title,
                    "estimated_hours": s.estimated_hours,
                    "position": start + i,
                }
                for i, s in enumerate(cleaned)
            ],
        )
    return BreakdownOut(task_id=task.id, subtasks=cleaned, tip=ai.tip.strip()[:300], saved=body.save)

