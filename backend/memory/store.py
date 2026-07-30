"""
ScholarBrief — Shared Session Memory Store

All agents read/write through this interface.
Designed to be swapped for Redis with minimal changes.
"""

import asyncio
from typing import Any
from fastapi import WebSocket


class SessionStore:
    """In-process session memory. Thread-safe via asyncio event loop."""

    def __init__(self):
        self._sessions: dict[str, dict] = {}
        self._websockets: dict[str, WebSocket] = {}

    # ─── Session lifecycle ────────────────────────────────────────────────

    def create_session(self, session_id: str) -> None:
        self._sessions[session_id] = {
            "session_id": session_id,
            "status": "idle",
            "papers": [],
            "extractions": {},      # paper_id → structured extraction
            "knowledge_graph": {"nodes": [], "edges": []},
            "literature_results": [],
            "insights": {
                "trends": [],
                "gaps": [],
                "contradictions": [],
                "future_directions": [],
            },
            "reviews": [],
            "report": {},
            "agent_log": [],        # list of {agent, type, message, timestamp}
        }

    def session_exists(self, session_id: str) -> bool:
        return session_id in self._sessions

    def get_state(self, session_id: str) -> dict:
        return self._sessions.get(session_id, {})

    def update_state(self, session_id: str, updates: dict) -> None:
        """Update multiple fields in the session state at once."""
        if session_id in self._sessions:
            self._sessions[session_id].update(updates)

    # ─── Papers ──────────────────────────────────────────────────────────

    def add_paper(self, session_id: str, paper: dict) -> None:
        self._sessions[session_id]["papers"].append(paper)

    def get_papers(self, session_id: str) -> list[dict]:
        return self._sessions[session_id].get("papers", [])

    def update_paper_status(self, session_id: str, paper_id: str, status: str) -> None:
        for p in self._sessions[session_id]["papers"]:
            if p["id"] == paper_id:
                p["status"] = status
                break

    # ─── Extractions ─────────────────────────────────────────────────────

    def set_extraction(self, session_id: str, paper_id: str, data: dict) -> None:
        self._sessions[session_id]["extractions"][paper_id] = data

    def get_extractions(self, session_id: str) -> dict:
        return self._sessions[session_id].get("extractions", {})

    # ─── Knowledge Graph ─────────────────────────────────────────────────

    def set_graph(self, session_id: str, graph: dict) -> None:
        self._sessions[session_id]["knowledge_graph"] = graph

    def get_graph(self, session_id: str) -> dict:
        return self._sessions[session_id].get("knowledge_graph", {})

    # ─── Literature results ───────────────────────────────────────────────

    def add_literature_results(self, session_id: str, results: list) -> None:
        self._sessions[session_id]["literature_results"].extend(results)

    def get_literature_results(self, session_id: str) -> list:
        return self._sessions[session_id].get("literature_results", [])

    # ─── Insights ────────────────────────────────────────────────────────

    def set_insights(self, session_id: str, insights: dict) -> None:
        self._sessions[session_id]["insights"] = insights

    def get_insights(self, session_id: str) -> dict:
        return self._sessions[session_id].get("insights", {})

    # ─── Reviews ─────────────────────────────────────────────────────────

    def add_review(self, session_id: str, review: dict) -> None:
        self._sessions[session_id]["reviews"].append(review)

    def get_reviews(self, session_id: str) -> list:
        return self._sessions[session_id].get("reviews", [])

    # ─── Report ──────────────────────────────────────────────────────────

    def set_report(self, session_id: str, report: dict) -> None:
        self._sessions[session_id]["report"] = report

    def get_report(self, session_id: str) -> dict:
        return self._sessions[session_id].get("report", {})

    # ─── Agent log ───────────────────────────────────────────────────────

    def log(self, session_id: str, agent: str, msg_type: str, message: str, data: Any = None) -> None:
        import datetime
        entry = {
            "agent": agent,
            "type": msg_type,
            "message": message,
            "data": data,
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }
        self._sessions[session_id]["agent_log"].append(entry)

    # ─── WebSocket broadcasting ───────────────────────────────────────────

    def register_websocket(self, session_id: str, ws: WebSocket) -> None:
        self._websockets[session_id] = ws

    def unregister_websocket(self, session_id: str) -> None:
        self._websockets.pop(session_id, None)

    async def broadcast(self, session_id: str, event: dict) -> None:
        """Push a JSON event to the connected WebSocket client."""
        ws = self._websockets.get(session_id)
        if ws:
            try:
                await ws.send_json(event)
            except Exception:
                self.unregister_websocket(session_id)

        # Also log to session
        self.log(
            session_id,
            event.get("agent", "system"),
            event.get("type", "info"),
            event.get("data", {}).get("message", ""),
            event.get("data"),
        )
