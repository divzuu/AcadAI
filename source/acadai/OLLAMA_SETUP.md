# AcadAI V8 Ollama setup (Windows PowerShell)

This source uses the existing `acadai_4b_v8` model via the Ollama HTTP API. The trained weights, actual environment credentials, and Supabase records are not bundled. No retraining is performed.

## 1. Verify the model

Start the Ollama desktop application (or `ollama serve` if it is not already running). In PowerShell:

```powershell
ollama list
ollama run acadai_4b_v8
```

Exit the interactive chat with `/bye`. If the model is named differently, copy its exact tag into `OLLAMA_MODEL` below. If the model is absent, import the actual trained model artifact on this machine using the same Modelfile/template used during evaluation. Do not pull a generic base model as a substitute.

## 2. Backend

From the `acadai` project directory:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Keep the existing real Supabase settings. Delete the old Gemini environment entries. Add:

```dotenv
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=acadai_4b_v8:latest
OLLAMA_TIMEOUT_SECONDS=120
OLLAMA_NUM_CTX=8192
OLLAMA_NUM_PREDICT=1024
OLLAMA_THINK=false
OLLAMA_KEEP_ALIVE=15m
OLLAMA_TOKEN=
FRONTEND_ORIGINS=http://localhost:5173
```

Run the tests and API:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In another PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

`ai_ready: True` means the Ollama server lists the configured model; it does not guarantee a successful inference. `ai_configured: True` alone does not mean it is installed or reachable.

`OLLAMA_TIMEOUT_SECONDS` is the inference deadline, with a default of 120 seconds and a maximum of 150 seconds. Ollama stays loaded for 15 minutes after use by default. Set `OLLAMA_KEEP_ALIVE` to a shorter duration if the idle model is using memory needed by other apps. Restart FastAPI after editing these settings. Run `ollama ps` during an AI request to check whether the model is running on CPU or GPU.

## 3. Frontend

From the project directory in another terminal:

```powershell
cd frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
npm ci
npm run dev
```

Keep your actual `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`, and set `VITE_API_URL=http://localhost:8000`. Open the printed Vite URL and sign in. If Vite changes ports, update `FRONTEND_ORIGINS` and restart the API. Existing Supabase data/schema can be reused. Do not recreate the database or overwrite working credentials.

## 4. Test all features

- Chat: ask about a saved task and then ask a follow-up; verify chat history.
- Ask the Assistant what research says about study tracking. Relevant replies can cite the articles in `backend/knowledge/academic-planning.json`, and those links appear again when you reopen the chat. Update the catalog with brief, sourced notes and restart FastAPI to load any changes.
- Add tasks and class commitments, then check the dashboard for study blocks that fit the schedule. Select **Get AI advice** to request a first step. The advice request has a 45-second limit and the schedule is available when Ollama is offline.
- Breakdown: generate a project plan, inspect the output, and save only if appropriate.
- Check direct Ollama inference and full app responses separately. The app uses database context and additional instructions, unlike the original benchmark, so accuracy may differ.

## 5. Deployment

The original Vercel/Hugging Face deployment is not automatically converted to model hosting. A cloud backend's `127.0.0.1` refers to its own container, not your PC. Host Ollama and FastAPI together or connect the backend to a secured inference gateway hosting your custom model. Do not expose native unauthenticated Ollama directly to the internet. If using a proxy with bearer authentication, configure `OLLAMA_TOKEN` on the backend and enforce it at the proxy; this variable does not enable authentication in native Ollama. Keep credentials out of Vite and Git. Delete obsolete provider secrets in the deployment settings. The existing Dockerfile does not install Ollama. Your model license and hosting resources must permit the deployment.

## Verification and limits

29 backend unit tests passed in the migration environment, including mocked Ollama requests and an exact-deadline fallback regression test. The real trained model, live database, browser build, and deployment have not been tested here. Configuration defaults (8192 context, 1024 chat output tokens, 120 seconds timeout) are adjustable to fit hardware. Structured output requests use at least 2048 output tokens and Pydantic schema validation. No claim is made that these changes raise model accuracy to 80%.
