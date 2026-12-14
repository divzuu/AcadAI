# AcadAI

AI-powered student schedule tracker and academic task organizer.

| Layer | Choice |
|---|---|
| Frontend | React (Vite) + Tailwind CSS + Recharts, hosted on **Vercel** |
| Backend | Python **FastAPI**, hosted on **Hugging Face Spaces** (Docker) |
| Database and auth | **Supabase** PostgreSQL + Supabase Auth, with Row Level Security |
| AI | **Ollama — custom AcadAI 4B V8** (server-side only) |

## How the AI and rules are split

- FastAPI uses deterministic rules in `backend/app/rules/` to score priorities, identify schedule conflicts,
  find free study time, and compute the dashboard study plan and analytics.
- Ollama powers chat, project breakdowns, and optional study advice. The dashboard displays the schedule immediately
  and uses Ollama to suggest a concrete first step when the student requests advice.

## Defaults chosen where the proposal was silent

- Default timezone `Asia/Manila`, weeks start on Monday, class `day_of_week` 0 = Monday.
- Quizzes and exams are timed events starting at the task's due time (60 / 120 min); assignments and projects are deadlines.
- Remaining work is spread evenly from today to the due date. Daily capacity = free time inside the study window
  (minus classes and exams), capped at the student's daily study hours.
- Heavy week: planned hours above 85% of capacity, or 4+ deadlines in the week.
- Ollama defaults to `acadai_4b_v8:latest`; set `OLLAMA_MODEL` to the exact name shown by `ollama list`.

## Run locally

0. **Ollama**: Start Ollama on the backend host, run `ollama list`, and verify the custom model with `ollama run acadai_4b_v8`. If the model is on another machine, transfer/import the trained artifact first; this repository does not contain model weights.
1. **Supabase**: create a project, open SQL Editor, run `supabase/schema.sql`.
2. **Backend**
   ```bash
   cd backend && python -m venv .venv && source .venv/bin/activate
   pip install -r requirements-dev.txt
   cp .env.example .env        # fill in values
   pytest -q
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend**
   ```bash
   cd frontend && cp .env.example .env   # fill in values
   npm install && npm run dev            # http://localhost:5173
   ```
   Commit the generated `package-lock.json` (CI uses `npm ci`).

## Deploy

### 1. Supabase
- Run `supabase/schema.sql`.
- Authentication > URL Configuration: set Site URL to your Vercel URL and add redirect URLs for the password reset link:
  `https://your-app.vercel.app/**` and `http://localhost:5173/**`. Without these, the "Forgot password?" email link will
  not return to the app.
- Password reset and sign-up confirmation emails use Supabase's built-in sender, which has a very low hourly limit.
  Set up custom SMTP (Authentication > Emails > SMTP Settings) before real users rely on it.
- Authentication > Providers > Email: keep "Confirm email" on or off as you prefer.
- Copy from Project Settings > API: **Project URL** and **anon/publishable key**. If your project still uses the
  legacy JWT secret (HS256), also copy it; projects with asymmetric signing keys need no secret.

### 2. Hugging Face Spaces (backend)

**Deployment prerequisite:** A remote Space cannot access Ollama running on your PC via `localhost`. Either host FastAPI and Ollama together on a server with sufficient RAM/VRAM, or configure a secured, reachable inference gateway to the Ollama host. The existing Dockerfile runs FastAPI only; it does not install Ollama or contain weights. Do not expose unauthenticated port 11434 to the internet. For local demos run both services on the same PC. The optional `OLLAMA_TOKEN` is for a proxy that actually validates the bearer token; native local Ollama does not enforce this token.

1. Create a Space: SDK **Docker**, blank template.
2. Push the **contents of `backend/`** to the Space repo root (Dockerfile + README.md with the YAML header), either manually
   or by letting `.github/workflows/deploy-backend-hf.yml` do it (set repo secret `HF_TOKEN`, repo variable `HF_SPACE_REPO=user/space`).
3. Space Settings > Variables and secrets:

   | Name | Type | Value |
   |---|---|---|
   | `SUPABASE_URL` | secret | Supabase project URL |
   | `SUPABASE_ANON_KEY` | secret | anon/publishable key |
   | `SUPABASE_JWT_SECRET` | secret | only for legacy HS256 projects |
   | `OLLAMA_BASE_URL` | variable | private reachable inference gateway URL (HTTPS) |
   | `OLLAMA_MODEL` | variable | `acadai_4b_v8:latest` |
   | `OLLAMA_TOKEN` | secret | bearer token for authenticated inference gateway, if required |
   | `FRONTEND_ORIGINS` | variable | `https://your-app.vercel.app` (comma-separated, no trailing slash) |
   | `FRONTEND_ORIGIN_REGEX` | variable | optional, e.g. `https://your-app-.*\.vercel\.app` for previews |

4. Your API is at `https://<user>-<space>.hf.space` (`/health`, `/docs`). Free Spaces sleep when idle, so the first request can be slow.

### 3. Vercel (frontend)
1. Import the GitHub repo, set **Root Directory** to `frontend` (framework: Vite; `vercel.json` handles SPA routing).
2. Environment variables:

   | Name | Value |
   |---|---|
   | `VITE_SUPABASE_URL` | Supabase project URL |
   | `VITE_SUPABASE_ANON_KEY` | anon/publishable key |
   | `VITE_API_URL` | your Space URL, no trailing slash |

3. Deploy, then add the final Vercel domain to `FRONTEND_ORIGINS` on the Space and to Supabase redirect URLs.

## Security notes
- The browser holds only the anon key. The optional inference gateway token and JWT secret live only on the backend.
- The API verifies every Supabase JWT (signature, expiry, audience, issuer) and forwards it to Supabase, so RLS
  enforces per-student access even if API code had a bug. No service-role key is used anywhere.
- AI endpoints are rate limited per user (in-memory, per Space instance).
