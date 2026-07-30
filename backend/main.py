"""
ScholarBrief — FastAPI Backend Entry Point
"""

import os
import uuid
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from config import settings
from memory.store import SessionStore
from agents.orchestrator import Orchestrator


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown logic."""
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    print(f"[ScholarBrief] Server ready. Upload dir: {settings.upload_dir}")
    yield
    print("[ScholarBrief] Shutting down.")


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="ScholarBrief API",
    description="Multi-agent research intelligence platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store (swap for Redis in prod)
store = SessionStore()


# ─── Models ──────────────────────────────────────────────────────────────────

class SessionCreateResponse(BaseModel):
    session_id: str

class AnalyzeRequest(BaseModel):
    session_id: str
    query: str = "Analyze these papers and extract key insights."
    agents: list[str] = ["document", "literature", "graph", "insight", "reviewer", "report"]


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.post("/api/sessions", response_model=SessionCreateResponse)
async def create_session():
    """Create a new analysis session."""
    session_id = str(uuid.uuid4())
    store.create_session(session_id)
    return {"session_id": session_id}


@app.post("/api/sessions/{session_id}/upload")
async def upload_paper(session_id: str, file: UploadFile = File(...)):
    """Upload a PDF to a session."""
    if not store.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    # Save file
    session_dir = Path(settings.upload_dir) / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    file_path = session_dir / file.filename

    contents = await file.read()
    if len(contents) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File too large (max {settings.max_upload_mb}MB)")

    with open(file_path, "wb") as f:
        f.write(contents)

    # Register in session
    paper_id = str(uuid.uuid4())
    store.add_paper(session_id, {
        "id": paper_id,
        "filename": file.filename,
        "path": str(file_path),
        "status": "uploaded",
    })

    return {
        "paper_id": paper_id,
        "filename": file.filename,
        "size_bytes": len(contents),
    }


@app.post("/api/sessions/{session_id}/analyze")
async def start_analysis(session_id: str, req: AnalyzeRequest):
    """Kick off the agent orchestration pipeline (non-blocking)."""
    if not store.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    papers = store.get_papers(session_id)
    if not papers:
        raise HTTPException(status_code=400, detail="No papers uploaded to this session")

    # Launch orchestration as a background task
    orchestrator = Orchestrator(session_id=session_id, store=store)
    asyncio.create_task(orchestrator.run(query=req.query, agents=req.agents))

    return {"status": "started", "session_id": session_id}


@app.get("/api/sessions/{session_id}/state")
async def get_session_state(session_id: str):
    """Return current session memory (for polling fallback)."""
    if not store.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return store.get_state(session_id)


# ─── WebSocket ───────────────────────────────────────────────────────────────

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    Real-time agent event stream.
    The frontend connects here and receives JSON events as agents work.

    Event shape:
    {
      "type": "agent_start" | "agent_thought" | "agent_done" | "error" | "pipeline_done",
      "agent": "document" | "literature" | ...,
      "data": { ... }
    }
    """
    await websocket.accept()
    store.register_websocket(session_id, websocket)

    try:
        while True:
            # Keep connection alive; messages are pushed by agents
            await asyncio.sleep(30)
            await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        store.unregister_websocket(session_id)
