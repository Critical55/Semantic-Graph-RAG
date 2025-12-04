from ingest import DocumentIngester
from vector_store import VectorStore
from graph_store import GraphStore
from hybrid_retriever import HybridRetriever
from inconsistency_detector import InconsistencyDetector


def main():
    ingester = DocumentIngester()
    ingester.ingest_directory()
    ingester.graph_store.close()
    print("Documents ingested successfully!")
    
    vector_store = VectorStore()
    graph_store = GraphStore()
    hybrid_retriever = HybridRetriever(vector_store, graph_store)
    inconsistency_detector = InconsistencyDetector(graph_store, vector_store)
    print("Components initialized!")
    
    example_queries = [
        "What is the PTO policy for full-time employees?",
        "What are the travel meal reimbursement limits?",
        "What is the remote work stipend amount?"
    ]
    
    for query in example_queries:
        print(f"\n📝 Query: {query}")
        results = hybrid_retriever.retrieve(query, top_k=2)
        
        if results:
            print(f"   Found {len(results)} results:")
            for i, result in enumerate(results, 1):
                print(f"   {i}. [{result.get('filename', 'N/A')}]")
                print(f"      {result.get('text', '')[:100]}...")
        else:
            print("   No results found")
    
    inconsistencies = inconsistency_detector.detect_all_inconsistencies()
    
    print(f"Found {len(inconsistencies)} inconsistencies:")
    
    if inconsistencies:
        by_type = {}
        for inc in inconsistencies:
            inc_type = inc.get("type", "UNKNOWN")
            if inc_type not in by_type:
                by_type[inc_type] = []
            by_type[inc_type].append(inc)
        
        for inc_type, incs in by_type.items():
            print(f"\n   {inc_type}: {len(incs)} found")
            for i, inc in enumerate(incs[:3], 1):
                print(f"      {i}. {inc.get('description', 'N/A')[:80]}...")
                print(f"         Severity: {inc.get('severity', 'N/A')}")
    else:
        print("No inconsistencies detected!")
    
    print("Summary:")
    print(f"  Documents processed: {len(vector_store.metadata) if vector_store.metadata else 0} chunks")
    
    with graph_store.driver.session() as session:
        doc_count = session.run("MATCH (d:Document) RETURN count(d) as count").single()["count"]
        entity_count = session.run("MATCH (e:Entity) RETURN count(e) as count").single()["count"]
        fact_count = session.run("MATCH (f:Fact) RETURN count(f) as count").single()["count"]

    print(f"  Documents in graph: {doc_count}")
    print(f"  Entities extracted: {entity_count}")
    print(f"  Facts captured: {fact_count}")
    print(f"  Inconsistencies found: {len(inconsistencies)}")
    
    print("Next steps:")
    print("  Start the API server: python src/api.py")
    print("  Check the README.md for more details")
    
    graph_store.close()


if __name__ == "__main__":
    main()

