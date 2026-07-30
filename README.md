# ScholarBrief — Agentic Research Intelligence

> A multi-agent AI system that transforms how researchers interact with academic literature.

Upload research PDFs and watch a team of specialized AI agents autonomously extract knowledge, validate claims against live literature, build semantic knowledge graphs, detect research gaps, simulate peer review, and produce polished reports — all with real-time transparency.

## Architecture

```
User → Orchestrator → Document Agent → Literature Agent
                    → Knowledge Graph Agent
                    → Insight & Gap Agent
                    → Reviewer Agent
                    → Report Agent
```

## Setup

### 1. Clone & configure environment

```bash
cp backend/.env.example backend/.env
# Edit backend/.env and add your GEMINI_API_KEY
```

### 2. Install backend dependencies

```bash
cd backend
python -m venv venv
venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 3. Run the backend

```bash
uvicorn main:app --reload --port 8000
```

### 4. Open the frontend

Open `frontend/index.html` in your browser, or serve it:

```bash
cd frontend
python -m http.server 3000
```

Then visit `http://localhost:3000`

## Agents

| Agent | Purpose |
|---|---|
| **Orchestrator** | Decomposes tasks, coordinates agents, manages state |
| **Document Intelligence** | Extracts structured knowledge from PDFs via Gemini |
| **Literature** | Searches arXiv + Semantic Scholar, validates SOTA claims |
| **Knowledge Graph** | Builds entity-relationship graph across all papers |
| **Insight & Gap Analysis** | Finds trends, contradictions, and research gaps |
| **Reviewer** | Simulates academic peer review (NeurIPS/ICML style) |
| **Report Generation** | Produces executive summaries, reviews, comparison tables |

## Environment Variables

See `backend/.env.example` for all required variables.

**Never commit your `.env` file.**
