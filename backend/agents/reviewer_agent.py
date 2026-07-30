"""
ScholarBrief — Reviewer Agent

Simulates an academic peer review of the extracted papers.
"""

import json
from google.genai import types
from agents.base import BaseAgent
from config import settings

PROMPT = """\
You are a tough but fair reviewer for a top-tier machine learning conference (like NeurIPS or ICML).
Review the following paper extraction.

Return ONLY a valid JSON object:
{
  "strengths": ["strength 1", "strength 2"],
  "weaknesses": ["weakness 1", "weakness 2"],
  "questions": ["question for authors 1", "question 2"],
  "recommendation": "Strong Accept | Accept | Weak Accept | Borderline | Reject | Strong Reject",
  "confidence": 4  // integer 1-5
}
"""

class ReviewerAgent(BaseAgent):
    name = "reviewer"
    description = "Simulates peer review for uploaded papers."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Conducting peer review simulation...")
        
        extractions = self.store.get_extractions(self.session_id)
        if not extractions:
            await self.emit_done("No extractions found to review.", data={"reviews": []})
            return {}

        reviews = []
        for paper_id, ex in extractions.items():
            title = ex.get("title", f"Paper {paper_id}")
            await self.emit_thought(f"Reviewing: {title[:50]}...")
            
            payload = json.dumps(ex)
            try:
                response = self._client.models.generate_content(
                    model=settings.gemini_model,
                    contents=[
                        types.Part.from_text(text=PROMPT),
                        types.Part.from_text(text=f"Paper Data:\n{payload}")
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.3
                    )
                )
                
                raw = response.text.strip()
                if raw.startswith("```"):
                    raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
                    
                review = json.loads(raw)
                review["paper_id"] = paper_id
                review["paper_title"] = title
                reviews.append(review)
                
                await self.emit_thought(
                    f"Verdict for {title[:30]}: {review.get('recommendation')}"
                )
            except Exception as e:
                await self.emit_error(f"Failed to review {title[:30]}: {e}")

        self.store.update_state(self.session_id, {"reviews": reviews})
        await self.emit_done(f"Completed {len(reviews)} reviews.", data={"reviews": reviews})
        return {"reviews": reviews}
