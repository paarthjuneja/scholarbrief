"""
ScholarBrief — Knowledge Graph Agent (Stub)
Full implementation in Chunk 4.
"""

from agents.base import BaseAgent


class KnowledgeGraphAgent(BaseAgent):
    name = "graph"
    description = "Builds an entity-relationship knowledge graph across all papers"

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Building knowledge graph...")
        await self.emit_thought("Graph construction — full implementation in Chunk 4.")
        self.store.set_graph(self.session_id, {"nodes": [], "edges": []})
        await self.emit_done("Knowledge graph built.")
        return {}
