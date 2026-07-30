"""
ScholarBrief — Insight Agent

Analyzes all extractions to find trends, research gaps, and contradictions.
"""

import json
from google.genai import types
from agents.base import BaseAgent
from config import settings

PROMPT = """\
You are an expert AI meta-researcher. Analyze the provided structured data from several research papers.

Return ONLY a valid JSON object with the following structure:
{
  "trends": ["trend 1 (e.g. shift from RNN to Transformer)", "trend 2"],
  "gaps": ["gap 1 (e.g. lack of low-resource language testing)", "gap 2"],
  "contradictions": ["paper A claims X, but paper B claims Y"],
  "future_directions": ["direction 1", "direction 2"]
}

Base your insights ONLY on the provided extractions.
"""

class InsightAgent(BaseAgent):
    name = "insight"
    description = "Detects trends, gaps, and contradictions across multiple papers."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Running meta-analysis across all papers...")
        
        extractions = self.store.get_extractions(self.session_id)
        if not extractions:
            await self.emit_done("No extractions to analyze.", data={"insights": None})
            return {}

        await self.emit_thought(f"Analyzing {len(extractions)} papers for insights...")
        
        # We can pass the JSON of all extractions to Gemini
        payload = json.dumps(extractions, indent=2)
        
        response = self._client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_text(text=PROMPT),
                types.Part.from_text(text="Here is the structured data of the papers:\n" + payload)
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.4
            )
        )
        
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            
        try:
            insights = json.loads(raw)
            self.store.update_state(self.session_id, {"insights": insights})
            
            n_trends = len(insights.get("trends", []))
            n_gaps = len(insights.get("gaps", []))
            await self.emit_done(
                f"Analysis complete. Found {n_trends} trends and {n_gaps} gaps.",
                data={"insights": insights}
            )
            return {"insights": insights}
        except Exception as e:
            await self.emit_error(f"Failed to parse insights: {e}")
            return {}
