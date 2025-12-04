from typing import List, Dict, Any
import math

from vector_store import VectorStore
from graph_store import GraphStore
from config import TOP_K_VECTOR, W_SEMANTIC, W_GRAPH, MAX_HOPS


class HybridRetriever:
    """Hybrid Graph-RAG Retriever combining semantic retrieval with knowledge-graph reasoning"""
    
    def __init__(self, vector_store: VectorStore, graph_store: GraphStore, 
                 w_sem: float = None, w_graph: float = None, max_hops: int = None):
        """
        Args:
            vector_store: Vector store for semantic search
            graph_store: Graph store for knowledge graph reasoning
            w_sem: Weight for semantic score (defaults to W_SEMANTIC from config)
            w_graph: Weight for graph score (defaults to W_GRAPH from config)
            max_hops: Maximum graph traversal depth (defaults to MAX_HOPS from config)
        """
        self.vector_store = vector_store
        self.graph_store = graph_store
        
        self.w_sem = w_sem if w_sem is not None else W_SEMANTIC
        self.w_graph = w_graph if w_graph is not None else W_GRAPH
        self.max_hops = max_hops if max_hops is not None else MAX_HOPS
        
        total_weight = self.w_sem + self.w_graph
        if total_weight != 1.0:
            self.w_sem = self.w_sem / total_weight
            self.w_graph = self.w_graph / total_weight
    
    def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Full Hybrid Graph-RAG pipeline
        
        Pipeline:
        1. Semantic Retrieve (Top-k)
        2. Graph Expansion / Graph Retrieval
        3. Re-rank using Semantic + Graph score
        4. Select top-N final documents
        
        Returns:
            List of ranked documents with combined semantic + graph scores
        """

        semantic_candidates = self._step1_semantic_retrieve(query, top_k=TOP_K_VECTOR)
        
        if not semantic_candidates:
            return []
        
        enriched_candidates = self._step2_graph_expansion(semantic_candidates)
        
        reranked_results = self._step3_rerank(enriched_candidates)
        
        final_results = self._step4_select_top_n(reranked_results, top_k)
        
        return final_results
    
    def _step1_semantic_retrieve(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """STEP 1: Semantic Retrieve (Top-k)"""

        vector_results = self.vector_store.search(query, top_k=top_k)
        
        if not vector_results:
            return []
        
        max_distance = max(r["score"] for r in vector_results)
        min_distance = min(r["score"] for r in vector_results)
        range_dist = max_distance - min_distance if max_distance != min_distance else 1
        
        candidates = []
        for result in vector_results:
            distance = result["score"]
            S_sem = 1 - ((distance - min_distance) / range_dist) if range_dist > 0 else 0.5
            
            candidates.append({
                "document_id": result.get("document_id", ""),
                "filename": result.get("filename", ""),
                "text": result.get("text", ""),
                "chunk_id": result.get("chunk_id", 0),
                "S_sem": S_sem,
                "metadata": result.get("metadata", {})
            })
        
        return candidates
    
    def _step2_graph_expansion(self, semantic_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """STEP 2: Graph Expansion / Graph Retrieval (KG Reasoning)"""

        enriched_candidates = []
        
        for candidate in semantic_candidates:
            doc_id = candidate.get("document_id", "")
            if not doc_id:
                continue
            
            graph_expansion = self.graph_store.expand_graph_neighbors(
                doc_id, 
                max_hops=self.max_hops
            )
            
            S_graph = self._calculate_graph_confidence_score(
                graph_expansion,
                candidate.get("text", "")
            )
            
            enriched_candidate = {
                **candidate,
                "S_graph": S_graph,
                "graph_entities": graph_expansion["entities"],
                "graph_facts": graph_expansion["facts"],
                "related_documents": graph_expansion["related_documents"],
                "hop_distances": graph_expansion["hop_distances"]
            }
            
            enriched_candidates.append(enriched_candidate)
        
        return enriched_candidates
    
    def _calculate_graph_confidence_score(self, graph_expansion: Dict[str, Any], 
                                         query_text: str = "") -> float:
        """Calculate graph confidence score based on:
        - Shorter paths (hop distances) = higher score
        - More connections = higher score
        - More facts = higher score
        """
        entities = graph_expansion.get("entities", [])
        facts = graph_expansion.get("facts", {})
        hop_distances = graph_expansion.get("hop_distances", {})
        
        if not entities:
            return 0.0
        
        if hop_distances:
            avg_hop = sum(hop_distances.values()) / len(hop_distances)
            hop_score = max(0, 1 - (avg_hop - 1) / self.max_hops)
        else:
            hop_score = 0.0
        
        connection_count = len(entities)
        connection_score = min(connection_count / 10.0, 1.0)
        
        total_facts = sum(len(fact_list) for fact_list in facts.values() if isinstance(fact_list, list))
        fact_score = min(math.log1p(total_facts) / math.log(10), 1.0)
        
        entity_types = set(e.get("type", "") for e in entities if e.get("type"))
        diversity_score = min(len(entity_types) / 5.0, 1.0)
        
        S_graph = (
            0.4 * hop_score +
            0.3 * connection_score +
            0.2 * fact_score +
            0.1 * diversity_score
        )
        
        return min(S_graph, 1.0)
    
    def _step3_rerank(self, enriched_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """STEP 3: Re-rank using Semantic + Graph score"""

        reranked = []
        
        for candidate in enriched_candidates:
            S_sem = candidate.get("S_sem", 0.0)
            S_graph = candidate.get("S_graph", 0.0)
            
            score_final = (self.w_sem * S_sem) + (self.w_graph * S_graph)
            
            candidate["score_final"] = score_final
            candidate["score_breakdown"] = {
                "S_sem": S_sem,
                "S_graph": S_graph,
                "w_sem": self.w_sem,
                "w_graph": self.w_graph
            }
            
            reranked.append(candidate)
        
        reranked.sort(key=lambda x: x.get("score_final", 0), reverse=True)
        
        return reranked
    
    def _step4_select_top_n(self, reranked_results: List[Dict[str, Any]], 
                           top_n: int) -> List[Dict[str, Any]]:
        """STEP 4: Select top-N final documents/knowledge nodes"""

        top_results = reranked_results[:top_n]
        
        final_results = []
        for result in top_results:
            context_package = {
                "document_id": result.get("document_id", ""),
                "filename": result.get("filename", ""),
                "text": result.get("text", ""),
                "score_final": result.get("score_final", 0.0),
                "score_breakdown": result.get("score_breakdown", {}),
                
                "graph_context": {
                    "entities": result.get("graph_entities", []),
                    "facts": result.get("graph_facts", {}),
                    "related_documents": result.get("related_documents", []),
                    "hop_distances": result.get("hop_distances", {})
                },
                
                "metadata": result.get("metadata", {})
            }
            
            final_results.append(context_package)
        
        return final_results
    
    def get_rag_context_bundle(self, query: str, top_k: int = 5) -> Dict[str, Any]:
        """Get complete RAG context bundle for LLM"""

        results = self.retrieve(query, top_k=top_k)
        
        all_entities = []
        all_facts = {}
        all_related_docs = set()
        
        for result in results:
            graph_context = result.get("graph_context", {})
            all_entities.extend(graph_context.get("entities", []))
            all_facts.update(graph_context.get("facts", {}))
            all_related_docs.update(graph_context.get("related_documents", []))
        
        return {
            "query": query,
            "top_documents": results,
            "aggregated_graph_context": {
                "entities": list(set(e["name"] for e in all_entities if "name" in e)),
                "facts": all_facts,
                "related_documents": list(all_related_docs)
            },
            "total_results": len(results),
            "retrieval_config": {
                "w_sem": self.w_sem,
                "w_graph": self.w_graph,
                "max_hops": self.max_hops
            }
        }
