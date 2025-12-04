# Hybrid Graph-RAG System - Client Testing Guide

A demonstration system that combines semantic search with knowledge-graph reasoning to retrieve documents and detect inconsistencies automatically.

##Quick Start

### Step 1: Setup (5 minutes)

```bash
# 1. Install dependencies
pip install -r requirement.txt

# 2. Start Neo4j database
docker-compose up -d

# 3. Configure environment (optional)
Create .env file with your OpenAI API key
```

### Step 2: Ingest Documents

```bash
# Process all PDFs and build the knowledge base
python src/ingest.py
```

**What happens:**
- Parses all PDFs
- Extracts entities, relationships, and facts
- Builds vector embeddings (FAISS)
- Stores knowledge graph (Neo4j)
- Takes ~2-3 minutes for 10 documents

### Step 3: Start the API Server

```bash
python src/api.py
```

Server starts on `http://localhost:8000`

## 📝 Testing the System

### Method 1: Quick Start Script (Easiest)

```bash
python src/quick_start.py
```

This script:
- ✅ Tests all components
- ✅ Runs example queries
- ✅ Detects inconsistencies
- ✅ Shows entity information
- ✅ Provides summary statistics

### Method 2: REST API (For Integration Testing)

#### Test Query Endpoint

```bash
# Query the system
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the PTO policy?",
    "top_k": 5,
    "use_hybrid": true
  }'
```

**Expected Response:**
```json
{
  "query": "What is the PTO policy?",
  "method": "hybrid",
  "results": [
    {
      "document_id": "...",
      "filename": "doc_01_finance_policy.pdf",
      "text": "Full-time employees entitled to 20 days PTO...",
      "score_final": 0.862,
      "score_breakdown": {
        "S_sem": 0.89,
        "S_graph": 0.82,
        "w_sem": 0.6,
        "w_graph": 0.4
      },
      "graph_context": {
        "entities": [...],
        "facts": {...},
        "related_documents": [...]
      }
    }
  ]
}
```

#### Test Inconsistency Detection

```bash
# Get all inconsistencies
curl "http://localhost:8000/inconsistencies"
```

**Expected Response:**
```json
{
  "inconsistencies": [
    {
      "type": "SHACL_CONSISTENCY_VIOLATION",
      "severity": "Violation",
      "entity": "PTO Policy",
      "attribute": "annual_days",
      "conflicting_values": [
        {"value": "20", "unit": "days", "document_id": "doc_01"},
        {"value": "25", "unit": "days", "document_id": "doc_02"}
      ],
      "message": "Consistency violation: Multiple conflicting values..."
    }
  ],
  "total_count": 5,
  "by_severity": {"Violation": 5}
}
```

#### Test Query-Specific Inconsistencies

```bash
# Check inconsistencies for a specific query
curl -X POST "http://localhost:8000/inconsistencies/check?query=PTO policy"
```

#### Test Entity Information

```bash
# Get information about a specific entity
curl "http://localhost:8000/entities/PTO"
```

#### Test Health Check

```bash
# Verify system is running
curl "http://localhost:8000/health"
```

**Expected Response:**
```json
{
  "status": "healthy",
  "vector_store": {
    "status": "ok",
    "document_count": 50
  },
  "graph_store": {
    "status": "ok",
    "document_count": 10
  }
}
```

## 📞 Quick Reference

### Common Commands

```bash
# Start everything
docker-compose up -d
python src/ingest.py
python src/api.py

# Test everything
python src/quick_start.py

# Check status
curl http://localhost:8000/health
```

### Key Files

- `src/ingest.py` - Document ingestion
- `src/api.py` - API server
- `src/quick_start.py` - Quick test script

---

**Ready to test?** Run `python src/quick_start.py` to see everything in action!
