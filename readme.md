# Multi-Agent AI Research Agent

A full-stack research application that turns a topic into a multi-source, fact-checked report. React provides the workspace and live agent monitor; FastAPI exposes the research and report APIs.

## Architecture

- **Frontend:** React 19, Vite, React Router, Axios, Recharts, and Tailwind CSS.
- **API:** FastAPI and Server-Sent Events (SSE) for session progress.
- **Workflow:** LangGraph coordinates five agents: Orchestrator, Researcher, Analyst, Fact Checker, and Report Generator.
- **Research:** Tavily retrieves web sources; source text is indexed locally in ChromaDB and embedded with Hugging Face or a local ONNX model.
- **Persistence:** Supabase PostgreSQL stores sessions, tasks, sources, findings, verification results, and reports. The repository includes an in-memory fallback for missing schema tables.
- **Reports:** Reports are generated as structured Markdown plus a styled PDF download.

```text
React/Vite -> FastAPI -> LangGraph workflow
                    |-> Tavily
                    |-> ChromaDB
                    -> Supabase
```

## Setup

### 1. Configure Supabase

Create a Supabase project and run `backend/sql/schema.sql` in the SQL editor.

Create `backend/app/.env`:

```env
OPENROUTER_API_KEY=your_openrouter_key
OPENROUTER_MODEL=openai/gpt-oss-120b

TAVILY_API_KEY=your_tavily_key

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
# SUPABASE_KEY=your_anon_or_service_key

# Optional embedding provider
HUGGINGFACE_API_KEY=
HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

### 2. Start the backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check `http://localhost:8000/health`.

### 3. Start the frontend

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Design Decisions

- The workflow uses bounded iteration and verification routing to prevent unverified claims from triggering endless follow-up searches.
- The fact-checker refuses to label a claim as verified without evidence and a matching source URL.
- Search results are normalized and deduplicated before ranking and vector ingestion.
- Agent progress is streamed to the UI through replayable SSE events.
- API routes are available under both `/api` and `/api/v1`.

## Tests

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest
```