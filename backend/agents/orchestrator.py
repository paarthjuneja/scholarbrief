"""
ScholarBrief — Orchestrator Agent

The brain of the pipeline. Decomposes the user query,
runs agents in order, manages dependencies.
"""

import asyncio
from memory.store import SessionStore
from agents.base import BaseAgent


class Orchestrator:
    """Coordinates the full multi-agent pipeline."""

    # Ordered pipeline stages (each is (agent_key, class_import_path))
    PIPELINE = [
        "document",
        "literature",
        "graph",
        "insight",
        "flashcard",
        "reviewer",
        "report",
    ]

    def __init__(self, session_id: str, store: SessionStore):
        self.session_id = session_id
        self.store = store

    async def run(self, query: str, agents: list[str]) -> None:
        """Execute the requested agents in pipeline order."""
        await self.store.broadcast(self.session_id, {
            "type": "pipeline_start",
            "agent": "orchestrator",
            "data": {
                "message": f"Orchestrator planning pipeline for: {query}",
                "agents": agents,
            },
        })

        # Import agents lazily to avoid circular imports
        from agents.document_agent import DocumentIntelligenceAgent
        from agents.literature_agent import LiteratureAgent
        from agents.graph_agent import KnowledgeGraphAgent
        from agents.insight_agent import InsightAgent
        from agents.flashcard_agent import FlashcardAgent
        from agents.reviewer_agent import ReviewerAgent
        from agents.report_agent import ReportAgent

        agent_map = {
            "document": DocumentIntelligenceAgent,
            "literature": LiteratureAgent,
            "graph": KnowledgeGraphAgent,
            "insight": InsightAgent,
            "flashcard": FlashcardAgent,
            "reviewer": ReviewerAgent,
            "report": ReportAgent,
        }

        for stage in self.PIPELINE:
            if stage not in agents:
                continue

            agent_cls = agent_map.get(stage)
            if not agent_cls:
                continue

            try:
                agent = agent_cls(session_id=self.session_id, store=self.store)
                await agent.run()
            except Exception as e:
                await self.store.broadcast(self.session_id, {
                    "type": "error",
                    "agent": stage,
                    "data": {"message": f"Agent '{stage}' failed: {str(e)}"},
                })
                # Continue pipeline even if one agent fails
                continue

        await self.store.broadcast(self.session_id, {
            "type": "pipeline_done",
            "agent": "orchestrator",
            "data": {"message": "All agents complete. Results ready."},
        })
