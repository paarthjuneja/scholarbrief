"""
ScholarBrief — Document Intelligence Agent

Uses Gemini's native PDF understanding to extract structured research entities.
No chunking — Gemini reads the whole paper including figures, tables, equations.
"""

import json
import asyncio
from pathlib import Path

from google.genai import types
from agents.base import BaseAgent
from config import settings


EXTRACTION_PROMPT = """\
You are an expert research paper analyst. Extract all key information from this PDF.

Return ONLY a valid JSON object — no markdown fences, no extra text.

{
  "title": "exact paper title as it appears",
  "authors": ["Author One", "Author Two"],
  "year": "2024",
  "venue": "NeurIPS 2024 (or journal name, or null if unknown)",
  "abstract": "full abstract verbatim",
  "problem_statement": "one sentence: what core problem does this paper solve?",
  "approach": "one paragraph: what is the key method or approach proposed?",
  "claims": [
    {
      "claim": "a specific, verifiable claim made in the paper",
      "evidence": "brief evidence or experiment supporting it",
      "section": "section where this appears e.g. Section 4.2"
    }
  ],
  "datasets": ["Dataset Name 1", "Dataset Name 2"],
  "models": ["ModelName1", "BaselineName2"],
  "tasks": ["e.g. Machine Translation", "Text Classification"],
  "metrics": [
    {
      "name": "e.g. BLEU, F1, Accuracy, Perplexity",
      "value": "reported numeric value with units",
      "dataset": "which dataset",
      "improvement_over_baseline": "e.g. +2.3 BLEU over Transformer"
    }
  ],
  "limitations": [
    "specific limitation explicitly acknowledged in the paper"
  ],
  "future_work": [
    "specific future direction mentioned by the authors"
  ],
  "assumptions": [
    "key assumption the method relies on"
  ],
  "citations_key": [
    "title or short reference of important cited works"
  ],
  "keywords": ["key1", "key2", "key3"]
}

Be thorough. Extract ALL claims and metrics you find. If a field has no data, use an empty list [].
"""


class DocumentIntelligenceAgent(BaseAgent):
    name = "document"
    description = "Extracts structured knowledge from research PDFs using Gemini"

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Reading uploaded papers...")
        papers = self.store.get_papers(self.session_id)

        if not papers:
            await self.emit_error("No papers found in session.")
            return {}

        await self.emit_thought(f"Found {len(papers)} paper(s) to process.")

        for paper in papers:
            await self.emit_thought(f"Opening: {paper['filename']}")
            self.store.update_paper_status(self.session_id, paper["id"], "processing")

            try:
                extraction = await self._extract_paper(paper)

                # Inject metadata from store
                extraction["id"] = paper["id"]
                extraction["filename"] = paper["filename"]

                self.store.set_extraction(self.session_id, paper["id"], extraction)
                self.store.update_paper_status(self.session_id, paper["id"], "extracted")

                n_claims = len(extraction.get("claims", []))
                n_datasets = len(extraction.get("datasets", []))
                n_metrics = len(extraction.get("metrics", []))

                await self.emit_thought(
                    f'"{extraction.get("title", paper["filename"])}" — '
                    f'{n_claims} claims, {n_datasets} datasets, {n_metrics} metrics found.',
                    data={"paper_id": paper["id"], "extraction": extraction},
                )

            except Exception as e:
                await self.emit_error(f"Failed on {paper['filename']}: {e}")
                self.store.update_paper_status(self.session_id, paper["id"], "error")

        await self.emit_done(
            f"Document extraction complete for {len(papers)} paper(s).",
            data={"extractions": self.store.get_extractions(self.session_id)},
        )
        return {}

    async def _extract_paper(self, paper: dict) -> dict:
        pdf_path = Path(paper["path"])
        size_kb = pdf_path.stat().st_size // 1024
        await self.emit_thought(f"Uploading {paper['filename']} ({size_kb} KB) to Gemini...")

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, self._call_gemini, str(pdf_path), paper["filename"]
        )
        return result

    def _call_gemini(self, pdf_path: str, filename: str) -> dict:
        """Upload PDF to Gemini Files API and extract structured JSON."""
        # Upload to Gemini Files API (handles large files cleanly)
        with open(pdf_path, "rb") as f:
            uploaded = self._client.files.upload(
                file=f,
                config=types.UploadFileConfig(
                    display_name=filename,
                    mime_type="application/pdf",
                ),
            )

        try:
            response = self._client.models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_uri(
                        file_uri=uploaded.uri,
                        mime_type="application/pdf",
                    ),
                    types.Part.from_text(text=EXTRACTION_PROMPT),
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,  # low temp for factual extraction
                ),
            )

            raw = response.text.strip()

            # Strip markdown fences if model ignores mime_type instruction
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]

            return json.loads(raw)

        finally:
            # Clean up uploaded file from Gemini
            try:
                self._client.files.delete(name=uploaded.name)
            except Exception:
                pass
