---
title: AcadAI API
emoji: 📚
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: FastAPI backend and AI endpoints for AcadAI
---

# AcadAI API

FastAPI backend for AcadAI: deterministic priority scoring and conflict
detection, Supabase JWT verification, and Ollama-powered chat and
recommendations. This README doubles as the Hugging Face Space configuration
(the YAML block above), so keep it at the root of the Space repository.

Configure these as **Secrets** in the Space settings (never commit them):
`SUPABASE_URL`, `SUPABASE_ANON_KEY`, and optionally `SUPABASE_JWT_SECRET` and `OLLAMA_TOKEN` (authenticated gateway only). Set `FRONTEND_ORIGINS`, `OLLAMA_BASE_URL`, and `OLLAMA_MODEL` as variables. The Space must reach the actual inference host; localhost is valid only when Ollama runs in the same host/network namespace. This Dockerfile does not bundle Ollama or weights.

Interactive docs: `/docs`. Health check: `/health`.
