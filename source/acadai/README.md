# AcadAI

AI-powered student schedule tracker and academic task organizer.

| Layer | Choice |
|---|---|
| Frontend | React (Vite) + Tailwind CSS + Recharts, hosted on **Vercel** |
| Backend | Python **FastAPI**, hosted on **Hugging Face Spaces** (Docker) |
| Database and auth | **Supabase** PostgreSQL + Supabase Auth, with Row Level Security |
| AI | **Google Gemini API** (server-side only) |

## How the AI and rules are split

- **Deterministic rules (FastAPI, `backend/app/rules/`)**: task priority score (0-100), class/exam overlaps,
  tight turnarounds, overloaded days, heavy-workload weeks, free study slots, analytics. No ML, fully unit tested.
- **Gemini**: chatbot, project breakdowns, and study recommendations. It only receives the student's real data
  (scores, free slots, conflicts) as quoted JSON. Its proposed study blocks are validated against real free time,
  and the app falls back to a rule-based plan if Gemini is unavailable.

## Defaults chosen where the proposal was silent

- Default timezone `Asia/Manila`, weeks start on Monday, class `day_of_week` 0 = Monday.
- Quizzes and exams are timed events starting at the task's due time (60 / 120 min); assignments and projects are deadlines.
- Remaining work is spread evenly from today to the due date. Daily capacity = free time inside the study window
  (minus classes and exams), capped at the student's daily study hours.
- Heavy week: planned hours above 85% of capacity, or 4+ deadlines in the week.
- Gemini model defaults to `gemini-2.5-flash`; change `GEMINI_MODEL` if Google retires it.

## Run locally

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
1. Create a Space: SDK **Docker**, blank template.
2. Push the **contents of `backend/`** to the Space repo root (Dockerfile + README.md with the YAML header), either manually
   or by letting `.github/workflows/deploy-backend-hf.yml` do it (set repo secret `HF_TOKEN`, repo variable `HF_SPACE_REPO=user/space`).
3. Space Settings > Variables and secrets:

   | Name | Type | Value |
   |---|---|---|
   | `SUPABASE_URL` | secret | Supabase project URL |
   | `SUPABASE_ANON_KEY` | secret | anon/publishable key |
   | `SUPABASE_JWT_SECRET` | secret | only for legacy HS256 projects |
   | `GEMINI_API_KEY` | secret | key from Google AI Studio |
   | `GEMINI_MODEL` | variable | `gemini-2.5-flash` |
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
- The browser holds only the anon key. The Gemini key and (optional) JWT secret live only on the Space.
- The API verifies every Supabase JWT (signature, expiry, audience, issuer) and forwards it to Supabase, so RLS
  enforces per-student access even if API code had a bug. No service-role key is used anywhere.
- AI endpoints are rate limited per user (in-memory, per Space instance).
