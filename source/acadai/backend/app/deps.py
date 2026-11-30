"""Shared FastAPI dependencies."""
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request

from .config import Settings, get_settings
from .security import CurrentUser, get_current_user
from .services.gemini import GeminiService

# Per-process sliding window. Good enough for a single Space replica; use Redis
# or similar if you scale the backend horizontally.
_hits: dict[str, deque[float]] = defaultdict(deque)


def get_gemini(request: Request) -> GeminiService:
    return request.app.state.gemini


async def ai_rate_limit(
    user: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> None:
    now = time.monotonic()
    window = _hits[user.id]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.ai_rate_limit_per_minute:
        raise HTTPException(status_code=429, detail="Too many AI requests. Wait a minute and retry.")
    window.append(now)
