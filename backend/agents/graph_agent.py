"""
ScholarBrief — Knowledge Graph Agent

Converts structured extractions into a NetworkX graph and exports it
to a JSON format that D3.js can render.
"""

import networkx as nx
from agents.base import BaseAgent

class KnowledgeGraphAgent(BaseAgent):
    name = "graph"
    description = "Builds an entity-relationship graph from extracted claims and entities."

    async def run(self, **kwargs) -> dict:
        await self.emit_start("Constructing Knowledge Graph...")
        
        extractions = self.store.get_extractions(self.session_id)
        if not extractions:
            await self.emit_done("No extractions found to build graph.", data={"graph": None})
            return {}

        G = nx.Graph()
        
        for paper_id, ex in extractions.items():
            title = ex.get("title", f"Paper {paper_id}")
            G.add_node(title, group="paper", label=title)
            
            for author in ex.get("authors", []):
                G.add_node(author, group="author", label=author)
                G.add_edge(title, author, type="authored_by")
                
            for dataset in ex.get("datasets", []):
                G.add_node(dataset, group="dataset", label=dataset)
                G.add_edge(title, dataset, type="uses_dataset")
                
            for model in ex.get("models", []):
                G.add_node(model, group="model", label=model)
                G.add_edge(title, model, type="proposes_or_uses_model")
                
            for task in ex.get("tasks", []):
                G.add_node(task, group="task", label=task)
                G.add_edge(title, task, type="evaluates_on")
                
            for keyword in ex.get("keywords", []):
                G.add_node(keyword, group="keyword", label=keyword)
                G.add_edge(title, keyword, type="tagged_with")

        # Also pull literature results to expand the graph
        literature = self.store.get_literature_results(self.session_id)
        for item in literature:
            source_id = item.get("source_paper_id")
            source_title = extractions.get(source_id, {}).get("title", f"Paper {source_id}") if source_id else None
            
            if not source_title:
                continue

            rel_title = item.get("title")
            if not rel_title:
                continue
                
            G.add_node(rel_title, group="paper", label=rel_title)
            
            if item.get("type") == "recent_arxiv":
                G.add_edge(source_title, rel_title, type="related_recent_work")
            else:
                G.add_edge(source_title, rel_title, type="similar_work")
                
            for author in item.get("authors", []):
                G.add_node(author, group="author", label=author)
                G.add_edge(rel_title, author, type="authored_by")

        # Convert to D3 format
        nodes = [{"id": n, "group": d.get("group", "unknown"), "label": d.get("label", n)} for n, d in G.nodes(data=True)]
        edges = [{"source": u, "target": v, "type": d.get("type", "related")} for u, v, d in G.edges(data=True)]
        
        graph_data = {"nodes": nodes, "links": edges}
        
        self.store.update_state(self.session_id, {"knowledge_graph": graph_data})
        
        await self.emit_done(
            f"Graph constructed with {len(nodes)} nodes and {len(edges)} edges.",
            data={"graph": graph_data}
        )
        return {"graph": graph_data}
