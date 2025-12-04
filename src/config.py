import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
PDF_DIR = DATA_DIR / "data_docs"
VECTOR_STORE_DIR = DATA_DIR / "vector_store"

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "testpassword")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

TOP_K_VECTOR = 5
HYBRID_ALPHA = 0.7

W_SEMANTIC = 0.6
W_GRAPH = 0.4
MAX_HOPS = 2

SIMILARITY_THRESHOLD = 0.85
CONFIDENCE_THRESHOLD = 0.7

VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)