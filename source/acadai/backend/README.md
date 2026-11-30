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
detection, Supabase JWT verification, and Gemini-powered chat and
recommendations. This README doubles as the Hugging Face Space configuration
(the YAML block above), so keep it at the root of the Space repository.

Configure these as **Secrets** in the Space settings (never commit them):
`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GEMINI_API_KEY`, and optionally
`SUPABASE_JWT_SECRET`. Set these as **Variables**: `FRONTEND_ORIGINS`,
`GEMINI_MODEL`.

Interactive docs: `/docs`. Health check: `/health`.
