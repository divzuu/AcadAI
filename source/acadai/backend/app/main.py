"""AcadAI API entrypoint."""
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import SupabaseREST
from .routers import ai, classes, profile, schedule, tasks
from .services.ollama import OllamaService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=15.0)) as client:
        app.state.db = SupabaseREST(settings.supabase_url, settings.supabase_anon_key, client)
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_seconds, trust_env=False) as ai_client:
            app.state.ollama = OllamaService(
                client=ai_client, base_url=settings.ollama_base_url,
                model=settings.ollama_model, timeout_seconds=settings.ollama_timeout_seconds,
                num_ctx=settings.ollama_num_ctx, num_predict=settings.ollama_num_predict,
                token=settings.ollama_token, think=settings.ollama_think,
                keep_alive=settings.ollama_keep_alive,
            )
            yield


app = FastAPI(title="AcadAI API", version="1.0.0", lifespan=lifespan)

# Bearer-token auth (no cookies), so credentials mode stays off and only the
# configured frontend origins are allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_origin_regex=settings.frontend_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
)

for module in (profile, classes, tasks, schedule, ai):
    app.include_router(module.router)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "AcadAI API", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["meta"])
async def health():
    service = app.state.ollama
    return {"status": "ok", "ai_configured": service.enabled,
            "ai_provider": "ollama", "ai_model": service.model,
            "ai_ready": await service.ready()}
