"""
ScholarBrief — Document Intelligence Agent (Stub)

Full implementation in Chunk 2.
Extracts structured knowledge from research PDFs using Gemini.
"""

from agents.base import BaseAgent


class DocumentIntelligenceAgent(BaseAgent):
    name = "document"
    description = "Extracts structured knowledge from research PDFs"

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Reading uploaded papers...")
        papers = self.store.get_papers(self.session_id)

        await self.emit_thought(f"Found {len(papers)} paper(s) to process.")

        for paper in papers:
            await self.emit_thought(f"Processing: {paper['filename']}")
            self.store.update_paper_status(self.session_id, paper["id"], "processing")
            # TODO: Full extraction in Chunk 2
            self.store.set_extraction(self.session_id, paper["id"], {
                "id": paper["id"],
                "title": paper["filename"].replace(".pdf", ""),
                "status": "pending_full_extraction",
            })
            self.store.update_paper_status(self.session_id, paper["id"], "extracted")

        await self.emit_done("Document extraction complete.")
        return {}
