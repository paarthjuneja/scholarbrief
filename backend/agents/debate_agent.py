"""
ScholarBrief — Debate Agent

Simulates an interactive debate between the Reviewer and Document agents.
Streams output chunk-by-chunk via WebSockets for a live chat experience.
"""

import json
import asyncio
from google.genai import types
from agents.base import BaseAgent
from config import settings

class DebateOrchestrator(BaseAgent):
    name = "debate"
    description = "Orchestrates a live debate over a specific claim."

    async def run(self, topic: str) -> None:
        extractions = self.store.get_extractions(self.session_id)
        payload = json.dumps(extractions, indent=2)

        # ─── Turn 1: Reviewer Critique ──────────────────────────────────────────
        reviewer_prompt = f"""
You are Reviewer 2, a highly critical and skeptical peer reviewer at a top machine learning conference.
Your task is to aggressively (but professionally) attack the following claim or topic: "{topic}"

Be concise (under 100 words). Point out potential flaws, missing baselines, or weak assumptions.
Do NOT use markdown bolding or headers, just plain text.
"""
        
        await self._stream_response(
            agent_name="reviewer",
            system_instruction="You are a critical peer reviewer.",
            prompt=reviewer_prompt,
            context=payload
        )

        # Small pause for dramatic effect
        await asyncio.sleep(1.0)

        # ─── Turn 2: Document Defender ──────────────────────────────────────────
        defender_prompt = f"""
You are the Document Agent, representing the authors of the paper.
Reviewer 2 just attacked the topic "{topic}".

Your task is to vigorously defend the claim. Use the provided extractions data to formulate your defense.
Point to specific metrics, sections, or methodology details to prove the Reviewer wrong.
Be concise (under 100 words). Defend your paper!
Do NOT use markdown bolding or headers, just plain text.
"""

        await self._stream_response(
            agent_name="document",
            system_instruction="You are the author of the paper, defending your work.",
            prompt=defender_prompt,
            context=payload
        )

    async def _stream_response(self, agent_name: str, system_instruction: str, prompt: str, context: str):
        # Notify UI that an agent is typing
        await self.store.broadcast(self.session_id, {
            "type": "debate_start",
            "agent": agent_name
        })

        try:
            # We use generate_content_stream for live typing effect
            response_stream = self._client.models.generate_content_stream(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_text(text=prompt),
                    types.Part.from_text(text="Context Data:\n" + context)
                ],
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.7
                )
            )

            for chunk in response_stream:
                if chunk.text:
                    await self.store.broadcast(self.session_id, {
                        "type": "debate_chunk",
                        "agent": agent_name,
                        "data": {"text": chunk.text}
                    })
                    # Yield control to event loop so websocket can push
                    await asyncio.sleep(0.01)

            # Notify UI that this agent is done typing
            await self.store.broadcast(self.session_id, {
                "type": "debate_end",
                "agent": agent_name
            })
            
        except Exception as e:
            await self.store.broadcast(self.session_id, {
                "type": "error",
                "agent": agent_name,
                "data": {"message": f"Debate failed: {e}"}
            })
