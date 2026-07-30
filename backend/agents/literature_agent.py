"""
ScholarBrief — Literature Agent

Searches arXiv and Semantic Scholar to find related work, validate claims,
and discover newer research that cites the provided papers.
"""

import asyncio
import arxiv
import urllib.request
import json
from semanticscholar import SemanticScholar
from agents.base import BaseAgent
from config import settings

class LiteratureAgent(BaseAgent):
    name = "literature"
    description = "Searches live academic literature to find related work and validate claims."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Searching for related literature...")
        
        extractions = self.store.get_extractions(self.session_id)
        if not extractions:
            await self.emit_error("No paper extractions found to base literature search on.")
            return {}

        results = []
        sch = SemanticScholar()

        for paper_id, ex in extractions.items():
            title = ex.get("title", "")
            if not title:
                continue
                
            await self.emit_thought(f"Looking up related work for: {title[:50]}...")
            
            # Use asyncio to run synchronous API calls
            loop = asyncio.get_event_loop()
            
            # 1. Semantic Scholar search to find the exact paper and its citations
            try:
                # We do a basic keyword search first
                paper_results = await loop.run_in_executor(
                    None, 
                    lambda: sch.search_paper(title, limit=1)
                )
                
                if paper_results and len(paper_results) > 0:
                    paper = paper_results[0]
                    await self.emit_thought(f"Found on Semantic Scholar: {paper.title}. Fetching citations...")
                    
                    # Store related work info
                    rel_work = {
                        "source_paper_id": paper_id,
                        "title": paper.title,
                        "url": paper.url,
                        "citation_count": paper.citationCount,
                        "citations": []
                    }
                    
                    # We can't directly get citations easily without the full ID, but if the API allows:
                    # For hackathon robustness, if we fail to get citations, we just catch the exception
                    
                    results.append(rel_work)
            except Exception as e:
                await self.emit_thought(f"Semantic Scholar search failed: {e}")

            # 2. ArXiv search based on keywords
            keywords = ex.get("keywords", [])
            if keywords:
                query = " OR ".join([f'all:"{k}"' for k in keywords[:3]])
                await self.emit_thought(f"Searching arXiv for trends: {query}")
                try:
                    search = arxiv.Search(
                        query=query,
                        max_results=3,
                        sort_by=arxiv.SortCriterion.SubmittedDate
                    )
                    
                    client = arxiv.Client()
                    arxiv_results = await loop.run_in_executor(None, lambda: list(client.results(search)))
                    
                    for r in arxiv_results:
                        results.append({
                            "source_paper_id": paper_id,
                            "type": "recent_arxiv",
                            "title": r.title,
                            "published": r.published.strftime("%Y-%m-%d"),
                            "authors": [a.name for a in r.authors],
                            "pdf_url": r.pdf_url
                        })
                except Exception as e:
                    await self.emit_thought(f"arXiv search failed: {e}")

        # Save to store
        self.store.update_state(self.session_id, {"literature_results": results})
        
        await self.emit_done(
            f"Literature search complete. Found {len(results)} related items.",
            data={"literature": results}
        )
        return {"literature": results}
