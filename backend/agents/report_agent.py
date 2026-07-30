"""
ScholarBrief — Report Agent

Generates a final polished Markdown report combining extractions,
literature context, insights, and reviews.
"""

import json
from google.genai import types
from agents.base import BaseAgent
from config import settings

PROMPT = """\
You are an expert research synthesist. Create a comprehensive, academic-grade Markdown report summarizing all the provided research data.

The report should include:
1. Executive Summary
2. Key Findings & Claims across papers
3. Synthesis & Trends (based on the insights)
4. Weaknesses & Gaps (based on reviews and insights)
5. Future Directions

Make it beautifully formatted with Markdown headers, bullet points, and bold text. 
Use a professional, academic tone.
"""

class ReportAgent(BaseAgent):
    name = "report"
    description = "Generates a comprehensive final Markdown report."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Synthesizing all data into final report...")
        
        state = self.store.get_state(self.session_id)
        
        # We need something to report on
        if not state.get("extractions"):
            await self.emit_error("No extraction data to build a report.")
            return {}

        await self.emit_thought("Drafting Executive Summary and Synthesis...")
        
        # We'll pass the whole state to the LLM
        # But we must strip raw text to fit context limits (though Gemini has 1M context, it's good practice)
        safe_state = {
            "extractions": state.get("extractions"),
            "insights": state.get("insights"),
            "reviews": state.get("reviews"),
            "literature_context": state.get("literature_results")
        }
        
        payload = json.dumps(safe_state)
        
        try:
            response = self._client.models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_text(text=PROMPT),
                    types.Part.from_text(text=f"Session Data:\n{payload}")
                ],
                config=types.GenerateContentConfig(
                    temperature=0.5
                )
            )
            
            report_md = response.text.strip()
            
            report_data = {
                "executive_summary": report_md,
                "content": report_md
            }
            
            self.store.update_state(self.session_id, {"report": report_data})
            await self.emit_done("Final report generated successfully.", data={"report": report_data})
            return {"report": report_data}
            
        except Exception as e:
            await self.emit_error(f"Failed to generate report: {e}")
            return {}
