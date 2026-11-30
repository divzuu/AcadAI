"""Gemini-backed endpoints. Rules (scores, conflicts, free time) are computed first by the
deterministic engine; Gemini only receives that real data and returns structured suggestions,
which are validated against the same rules before being returned."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response

from ..db import SupabaseREST, get_db
from ..deps import ai_rate_limit, get_gemini
from ..models import (
    AIBreakdown,
    AIRecommendations,
    AISubtask,
    BreakdownIn,
    BreakdownOut,
    ChatIn,
    ChatMessage,
    ChatOut,
    PriorityItem,
    RecommendationsOut,
    StudyBlockOut,
    TaskRow,
)
from ..rules.priority import score_task
from ..rules.recommend import block_fits, plan_study_blocks
from ..security import CurrentUser, get_current_user
from ..services import prompts
from ..services.gemini import GeminiError, GeminiService
from ..services.planner import Plan, build_context, build_plan, task_brief
from ..services.snapshot import fetch_tasks, get_or_create_profile, load_snapshot

log = logging.getLogger("acadai.ai")
router = APIRouter(prefix="/api/ai", tags=["ai"], dependencies=[Depends(ai_rate_limit)])

HISTORY_TURNS = 12


def _require_ai(gemini: GeminiService) -> None:
    if not gemini.enabled:
        raise HTTPException(status_code=503, detail="The AI assistant is not configured on the server.")


# --------------------------------------------------------------------------- chat
@router.post("/chat", response_model=ChatOut)
async def chat(
    body: ChatIn,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini),
):
    _require_ai(gemini)
    snap = await load_snapshot(db, user)
    plan = build_plan(snap, days=14)
    system = prompts.CHAT_SYSTEM.format(context=prompts.dump(build_context(plan)))

    rows = await db.select(
        "chat_messages",
        user.token,
        {"select": "role,content", "order": "created_at.desc", "limit": str(HISTORY_TURNS)},
    )
    history = [(r["role"], r["content"]) for r in reversed(rows)]
    while history and history[0][0] != "user":  # Gemini expects the conversation to start with the user
        history.pop(0)

    try:
        reply = await gemini.chat(system=system, history=history, message=body.message)
    except GeminiError as exc:
        raise HTTPException(status_code=502, detail="The AI assistant is unavailable. Try again shortly.") from exc

    now = datetime.now(timezone.utc)
    await db.insert(
        "chat_messages",
        user.token,
        [
            {"user_id": user.id, "role": "user", "content": body.message, "created_at": now.isoformat()},
            {
                "user_id": user.id,
                "role": "assistant",
                "content": reply,
                "created_at": (now + timedelta(milliseconds=1)).isoformat(),
            },
        ],
    )
    return ChatOut(reply=reply)


@router.get("/chat/history", response_model=list[ChatMessage])
async def chat_history(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    rows = await db.select(
        "chat_messages",
        user.token,
        {"select": "id,role,content,created_at", "order": "created_at.desc", "limit": "50"},
    )
    return [ChatMessage.model_validate(r) for r in reversed(rows)]


@router.delete("/chat/history", status_code=204)
async def clear_chat_history(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    await db.delete("chat_messages", user.token, {"user_id": user.id})
    return Response(status_code=204)


# --------------------------------------------------------------------------- recommendations
def _rules_recommendations(plan: Plan, warnings: list[str], note: str | None = None) -> RecommendationsOut:
    snap = plan.snapshot
    ranked = [t for t, _ in plan.scored[:8]]
    priorities = [
        PriorityItem(
            task_id=str(t.id),
            title=t.title,
            rank=i,
            score=r.score,
            label=r.label,
            reason="; ".join(r.reasons[:2]),
        )
        for i, (t, r) in enumerate(plan.scored[:8], start=1)
    ]
    blocks = [
        StudyBlockOut(
            task_id=str(t.id),
            task_title=t.title,
            date=start.date(),
            start=f"{start:%H:%M}",
            end=f"{end:%H:%M}",
            focus=f"Work on {t.title}",
        )
        for t, start, end in plan_study_blocks(ranked, plan.analysis.slots, snap.tz)
    ]
    if not priorities:
        summary = "You have no open tasks. Add a task to get recommendations."
    else:
        summary = f"Start with {priorities[0].title}: {priorities[0].reason}."
    return RecommendationsOut(
        source="rules",
        summary=summary if not note else f"{summary} ({note})",
        priorities=priorities,
        study_blocks=blocks,
        warnings=warnings,
    )


def _validated_gemini_output(plan: Plan, ai: AIRecommendations) -> tuple[list[PriorityItem], list[StudyBlockOut]]:
    """Drop anything Gemini invented: unknown tasks, blocks outside free time, overlapping blocks."""
    by_id = {str(t.id): (t, r) for t, r in plan.scored}
    seen: set[str] = set()
    priorities: list[PriorityItem] = []
    for item in sorted(ai.priorities, key=lambda p: p.rank):
        if item.task_id not in by_id or item.task_id in seen:
            continue
        seen.add(item.task_id)
        task, result = by_id[item.task_id]
        priorities.append(
            PriorityItem(
                task_id=item.task_id,
                title=task.title,
                rank=len(priorities) + 1,
                score=result.score,
                label=result.label,
                reason=item.reason.strip()[:240],
            )
        )

    accepted: list[StudyBlockOut] = []
    taken: list[tuple[datetime, datetime]] = []
    tz = plan.snapshot.tz
    for blk in ai.study_blocks:
        if blk.task_id not in by_id:
            continue
        try:
            day = date.fromisoformat(blk.date)
            start = datetime.combine(day, datetime.strptime(blk.start, "%H:%M").time())
            end = datetime.combine(day, datetime.strptime(blk.end, "%H:%M").time())
        except ValueError:
            continue
        task = by_id[blk.task_id][0]
        due_local = task.due_at.astimezone(tz).replace(tzinfo=None)
        if not block_fits(day, start, end, plan.analysis.slots) or end > due_local:
            continue
        if any(start < b and a < end for a, b in taken):
            continue
        taken.append((start, end))
        accepted.append(
            StudyBlockOut(
                task_id=blk.task_id,
                task_title=task.title,
                date=day,
                start=blk.start,
                end=blk.end,
                focus=blk.focus.strip()[:120],
            )
        )
    accepted.sort(key=lambda b: (b.date, b.start))
    return priorities, accepted


@router.post("/recommendations", response_model=RecommendationsOut)
async def recommendations(
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini),
):
    snap = await load_snapshot(db, user)
    plan = build_plan(snap, days=14)
    warnings = [c.message for c in plan.analysis.conflicts[:3]]

    if not plan.scored:
        return _rules_recommendations(plan, warnings)
    if not gemini.enabled:
        return _rules_recommendations(plan, warnings, "AI is not configured; showing the rule-based plan")

    context = build_context(plan, max_tasks=15, days=7)
    prompt = "Student context (JSON):\n" + prompts.dump(context)
    try:
        ai = await gemini.generate_json(system=prompts.RECOMMEND_SYSTEM, prompt=prompt, schema=AIRecommendations)
    except GeminiError:
        return _rules_recommendations(plan, warnings, "AI is unavailable; showing the rule-based plan")

    priorities, blocks = _validated_gemini_output(plan, ai)
    if not priorities:
        return _rules_recommendations(plan, warnings, "AI output was unusable; showing the rule-based plan")
    if not blocks:  # keep the AI ranking but make sure the student still gets a concrete plan
        fallback = _rules_recommendations(plan, warnings)
        blocks = fallback.study_blocks
    ai_warnings = [w.strip()[:200] for w in ai.warnings[:3] if w.strip()]
    return RecommendationsOut(
        source="gemini",
        summary=ai.summary.strip()[:400],
        priorities=priorities,
        study_blocks=blocks,
        warnings=ai_warnings or warnings,
    )


# --------------------------------------------------------------------------- breakdown
@router.post("/breakdown", response_model=BreakdownOut)
async def breakdown(
    body: BreakdownIn,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
    gemini: GeminiService = Depends(get_gemini),
):
    """Break a task or project into subtasks; optionally save them as the task's subtasks."""
    _require_ai(gemini)
    profile = await get_or_create_profile(db, user)
    tasks = await fetch_tasks(db, user, {"id": f"eq.{body.task_id}"})
    if not tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    task: TaskRow = tasks[0]
    now = datetime.now(timezone.utc)

    context = task_brief(task, score_task(task, now, profile.daily_study_hours), profile.tz)
    context["description"] = task.description
    prompt = "Task to break down (JSON):\n" + prompts.dump(context)
    try:
        ai = await gemini.generate_json(system=prompts.BREAKDOWN_SYSTEM, prompt=prompt, schema=AIBreakdown)
    except GeminiError as exc:
        raise HTTPException(status_code=502, detail="The AI assistant is unavailable. Try again shortly.") from exc

    cleaned = [
        AISubtask(title=s.title.strip()[:200], estimated_hours=min(max(s.estimated_hours, 0.25), 40.0))
        for s in ai.subtasks
        if s.title.strip()
    ][:12]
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

