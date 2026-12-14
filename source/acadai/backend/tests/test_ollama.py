import asyncio
import json

import httpx
import pytest

from app.models import AIBreakdown, Profile
from app.routers import ai, schedule
from app.security import CurrentUser
from app.services.ollama import OllamaError, OllamaService, OllamaTimeoutError
from app.services.snapshot import Snapshot
from app.rules.recommend import plan_study_blocks
from tests.conftest import NOW, TZ, local, make_task
from datetime import datetime, date


def service(client):
    return OllamaService(client=client, base_url="http://127.0.0.1:11434", model="acadai_4b_v8:latest")


def test_chat_preserves_roles_and_model():
    async def run():
        def handler(request):
            assert request.url.path == "/api/chat"
            body = json.loads(request.content)
            assert body["model"] == "acadai_4b_v8:latest"
            assert body["keep_alive"] == "15m"
            assert body["stream"] is False and body["think"] is False
            assert body["options"]["temperature"] == 0.3
            assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "user"]
            return httpx.Response(200, json={"done": True, "message": {"content": "Study first."}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            assert await service(client).chat(system="AcadAI", history=[("user", "Hi"), ("assistant", "Hello")], message="Help") == "Study first."
    asyncio.run(run())


def test_structured_breakdown():
    async def run():
        def handler(request):
            body = json.loads(request.content)
            assert body["format"] == AIBreakdown.model_json_schema()
            assert body["options"]["temperature"] == 0
            return httpx.Response(200, json={"done": True, "message": {"content": json.dumps({"subtasks": [{"title": "Outline", "estimated_hours": 1}], "tip": "Start early."})}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await service(client).generate_json(system="Plan", prompt="Essay", schema=AIBreakdown)
            assert result.subtasks[0].title == "Outline"
    asyncio.run(run())


@pytest.mark.parametrize("response", [
    httpx.Response(404, json={"error": "model not found"}),
    httpx.Response(200, json={"done": True, "message": {"content": " "}}),
    httpx.Response(200, json={"done": True, "done_reason": "length", "message": {"content": "partial"}}),
])
def test_bad_chat_response(response):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: response)) as client:
            with pytest.raises(OllamaError):
                await service(client).chat(system="AcadAI", history=[], message="Help")
    asyncio.run(run())


def test_invalid_schema():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"done": True, "message": {"content": "{}"}}))) as client:
            with pytest.raises(OllamaError):
                await service(client).generate_json(system="Plan", prompt="Essay", schema=AIBreakdown)
    asyncio.run(run())


@pytest.mark.parametrize("transport_timeout", [False, True])
def test_chat_distinguishes_timeout_from_other_inference_failures(transport_timeout):
    async def handler(request):
        if transport_timeout:
            raise httpx.ReadTimeout("Timed out", request=request)
        await asyncio.Event().wait()

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            ollama = OllamaService(
                client=client, base_url="http://localhost:11434", model="acadai", timeout_seconds=0.01,
            )
            with pytest.raises(OllamaTimeoutError):
                await ollama.chat(system="AcadAI", history=[], message="Help")

    asyncio.run(run())


def test_ready_checks_exact_model():
    async def run():
        def handler(request):
            assert request.url.path == "/api/tags"
            return httpx.Response(200, json={"models": [{"name": "acadai_4b_v8:latest"}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            assert await service(client).ready()
            other = OllamaService(client=client, base_url="http://localhost:11434", model="other")
            assert not await other.ready()
    asyncio.run(run())


@pytest.mark.parametrize("timed_out", [False, True])
def test_dashboard_study_plan_remains_available_with_or_without_advice(monkeypatch, timed_out):
    user_id = "00000000-0000-4000-8000-000000000001"
    user = CurrentUser(id=user_id, token="test", email=None)
    overdue = make_task(title="Overdue assignment", due=local("2026-11-29", "18:00"), urgency="critical")
    upcoming = make_task(title="History essay", due=local("2026-12-01", "18:00"))
    snapshot = Snapshot(profile=Profile(id=user_id), classes=[], tasks=[overdue, upcoming], now=NOW)

    async def load_snapshot(db, user):
        return snapshot

    monkeypatch.setattr(ai, "load_snapshot", load_snapshot)
    monkeypatch.setattr(schedule, "load_snapshot", load_snapshot)

    def handler(request):
        body = json.loads(request.content)
        assert body["options"]["num_predict"] == 128
        context = json.loads(body["messages"][-1]["content"])
        assert context["title"] == upcoming.title
        if timed_out:
            raise httpx.ReadTimeout("Timed out", request=request)
        return httpx.Response(200, json={"done": True, "message": {"content": "Outline the essay's main argument."}})

    async def run():
        base = (await schedule.get_dashboard(user, None)).study_plan
        assert base.source == "rules"
        assert base.priorities[0].title == overdue.title
        assert base.study_blocks[0].task_title == upcoming.title
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await ai.recommendations(user, None, service(client))
        assert result.priorities == base.priorities
        assert result.study_blocks == base.study_blocks
        if timed_out:
            assert result.source == "rules" and result.advice_status == "timeout"
            assert result.advice is None
        else:
            assert result.source == "ollama" and result.advice_status is None
            assert result.advice == "Outline the essay's main argument."

    asyncio.run(run())


def test_fallback_never_studies_after_deadline():
    day = date(2026, 11, 30)
    task = make_task(due=local("2026-11-30", "10:00"), hours=4)
    slots = {day: [(datetime(2026, 11, 30, 9), datetime(2026, 11, 30, 12))]}
    blocks = plan_study_blocks([task], slots, TZ)
    assert blocks
    assert all(end <= datetime(2026, 11, 30, 10) for _, _, end in blocks)
