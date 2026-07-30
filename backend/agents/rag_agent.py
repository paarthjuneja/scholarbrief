"""
ScholarBrief — RAG Agent

Handles interactive chat over the extracted documents and knowledge graph.
"""

import json
from google.genai import types
from agents.base import BaseAgent
from config import settings

class RagAgent(BaseAgent):
    name = "rag"
    description = "Provides chat capabilities over research documents and graph topology."

    async def run(self, **kwargs) -> dict:
        """Not used directly by pipeline."""
        return {}

    def chat_stream(self, query: str, history: list[dict], node_id: str = None):
        """Generator that yields SSE chunks."""
        extractions = self.store.get_extractions(self.session_id)
        
        system_instruction = "You are ScholarBrief, an expert AI research assistant. Answer the user's questions based on the provided context."
        
        context_parts = []
        context_parts.append("DOCUMENT EXTRACTIONS:\n" + json.dumps(extractions, indent=2))

        # Graph-Driven Context
        if node_id:
            graph = self.store.get_graph(self.session_id)
            edges = graph.get("edges", [])
            node_edges = [e for e in edges if e["source"] == node_id or e["target"] == node_id]
            
            if node_edges:
                graph_context = f"The user is currently focusing on the concept '{node_id}'. Here are its topological relationships in the knowledge graph:\n"
                for e in node_edges:
                    graph_context += f"- {e['source']} [{e['label']}] {e['target']}\n"
                
                context_parts.append("GRAPH TOPOLOGY:\n" + graph_context)
                system_instruction += f" Pay special attention to the concept '{node_id}' and its relationships."

        # Build contents array with history
        contents = []
        for msg in history:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(types.Part.from_text(text=msg["content"]))
            # Wait, `google.genai.types.Content` is needed for history.
            # But the new Gemini SDK structure is:
            # types.Content(role="user", parts=[types.Part.from_text(text=...)])
        
        # Actually, using types.Content for history:
        formatted_contents = []
        for msg in history:
            role = "user" if msg["role"] == "user" else "model"
            formatted_contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])])
            )

        # Add context + current query as the final user message
        final_text = "\n\n".join(context_parts) + "\n\nUSER QUERY:\n" + query
        formatted_contents.append(
            types.Content(role="user", parts=[types.Part.from_text(text=final_text)])
        )

        try:
            response_stream = self._client.models.generate_content_stream(
                model=settings.gemini_model,
                contents=formatted_contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3
                )
            )

            for chunk in response_stream:
                if chunk.text:
                    # SSE format
                    yield f"data: {json.dumps({'text': chunk.text})}\n\n"
                    
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
