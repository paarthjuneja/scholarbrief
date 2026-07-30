"""
ScholarBrief — Flashcard Agent

Creates interactive Q&A flashcards based on extractions and insights.
"""

import json
from google.genai import types
from agents.base import BaseAgent
from config import settings

PROMPT = """\
You are an expert educator and researcher. Based on the provided research extractions and insights, generate a deck of 5-8 high-yield flashcards.

The flashcards should cover the most important concepts, methodologies, datasets, SOTA comparisons, and limitations from the papers.

Return ONLY a valid JSON array of objects with the following structure:
[
  {
    "front": "What is the core methodology proposed in [Paper Title]?",
    "back": "The paper proposes X, which improves upon Y by doing Z."
  },
  {
    "front": "What are the primary datasets evaluated on?",
    "back": "CoNLL-2003 for NER and SQuAD for QA."
  }
]
"""

class FlashcardAgent(BaseAgent):
    name = "flashcard"
    description = "Generates high-yield Q&A flashcards from the research."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Synthesizing research into flashcards...")
        
        extractions = self.store.get_extractions(self.session_id)
        if not extractions:
            await self.emit_done("No extractions to process.", data={"flashcards": []})
            return {}

        await self.emit_thought("Formulating Q&A pairs from claims and insights...")
        
        payload = json.dumps(extractions, indent=2)
        
        response = self._client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_text(text=PROMPT),
                types.Part.from_text(text="Here is the structured data of the papers:\n" + payload)
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.5
            )
        )
        
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            
        try:
            flashcards = json.loads(raw)
            if not isinstance(flashcards, list):
                # Sometimes LLMs wrap it in an object {"flashcards": [...]}
                if "flashcards" in flashcards:
                    flashcards = flashcards["flashcards"]
                else:
                    flashcards = []

            self.store.update_state(self.session_id, {"flashcards": flashcards})
            
            await self.emit_done(
                f"Generated {len(flashcards)} flashcards.",
                data={"flashcards": flashcards}
            )
            return {"flashcards": flashcards}
        except Exception as e:
            await self.emit_error(f"Failed to generate flashcards: {e}")
            return {}
