from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import uvicorn

from vector_store import VectorStore
from graph_store import GraphStore
from hybrid_retriever import HybridRetriever
from inconsistency_detector import InconsistencyDetector

app = FastAPI(
    title="Hybrid Graph-RAG API",
    description="Advanced RAG system combining vector search and graph knowledge with inconsistency detection",
    version="1.0.0"
)

vector_store = VectorStore()
graph_store = GraphStore()
hybrid_retriever = HybridRetriever(vector_store, graph_store)
inconsistency_detector = InconsistencyDetector(graph_store, vector_store)

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    use_hybrid: bool = True


class QueryResponse(BaseModel):
    results: List[Dict[str, Any]]
    query: str
    method: str


class InconsistencyResponse(BaseModel):
    inconsistencies: List[Dict[str, Any]]
    total_count: int
    by_severity: Dict[str, int]


@app.get("/")
async def root():
    """Root endpoint"""

    return {
        "message": "Hybrid Graph-RAG API",
        "endpoints": {
            "query": "/query",
            "inconsistencies": "/inconsistencies",
            "health": "/health"
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint"""

    try:
        vector_count = vector_store.index.ntotal if vector_store.index else 0
        
        with graph_store.driver.session() as session:
            result = session.run("MATCH (d:Document) RETURN count(d) as count")
            graph_count = result.single()["count"]
        
        return {
            "status": "healthy",
            "vector_store": {
                "status": "ok",
                "document_count": vector_count
            },
            "graph_store": {
                "status": "ok",
                "document_count": graph_count
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """Query the knowledge base using hybrid retrieval"""

    try:
        if request.use_hybrid:
            results = hybrid_retriever.retrieve(request.query, request.top_k)
            method = "hybrid"
        else:
            results = vector_store.search(request.query, request.top_k)
            method = "vector_only"
        
        return QueryResponse(
            query=request.query,
            method=method,
            results=results
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/inconsistencies", response_model=InconsistencyResponse)
async def get_inconsistencies():
    """Get all detected inconsistencies"""

    try:
        inconsistencies = inconsistency_detector.detect_all_inconsistencies()
        
        by_severity = {}
        for inc in inconsistencies:
            severity = inc.get("severity", "UNKNOWN")
            by_severity[severity] = by_severity.get(severity, 0) + 1
        
        return InconsistencyResponse(
            inconsistencies=inconsistencies,
            total_count=len(inconsistencies),
            by_severity=by_severity
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/inconsistencies/check")
async def check_query_inconsistency(query: str):
    """Check for inconsistencies related to a specific query"""

    try:
        inconsistencies = inconsistency_detector.check_query_inconsistency(query)
        return {
            "query": query,
            "inconsistencies": inconsistencies,
            "count": len(inconsistencies)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/entities/{entity_name}")
async def get_entity_info(entity_name: str):
    """Get information about a specific entity"""
    
    try:
        entities = graph_store.search_entities(entity_name)
        facts = graph_store.get_entity_facts(entity_name)
        related_docs = graph_store.get_related_documents(entity_name)
        
        return {
            "entity": entity_name,
            "entities_found": entities,
            "facts": facts,
            "related_documents": related_docs
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

