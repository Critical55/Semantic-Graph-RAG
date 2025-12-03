import pickle
import numpy as np
from typing import List, Dict, Any
import faiss
from sentence_transformers import SentenceTransformer
from config import EMBEDDING_MODEL, EMBEDDING_DIMENSION, VECTOR_STORE_DIR

class VectorStore:

    def __init__(self, index_name: str = "documents"):
        self.index_name = index_name
        self.model = SentenceTransformer(EMBEDDING_MODEL)
        self.index = None
        self.metadata = []
        self.index_path = VECTOR_STORE_DIR / f"{index_name}.index"
        self.metadata_path = VECTOR_STORE_DIR / f"{index_name}_metadata.pkl"
        self._initialize_index()
    
    def _initialize_index(self):
        """Initialize or load FAISS index"""
        if self.index_path.exists() and self.metadata_path.exists():
            self.load()
        else:
            self.index = faiss.IndexFlatL2(EMBEDDING_DIMENSION)

    def add_documents(self, documents: List[Dict[str, Any]]):
        """Add documents to the vector store"""

        texts = [doc["text"] for doc in documents]
        embeddings = self.model.encode(texts, show_progress_bar=True)
        
        embeddings = np.array(embeddings).astype('float32')
        
        if self.index is None:
            self.index = faiss.IndexFlatL2(EMBEDDING_DIMENSION)
        
        self.index.add(embeddings)
        
        for doc in documents:
            self.metadata.append({
                "document_id": doc.get("document_id", ""),
                "chunk_id": doc.get("chunk_id", 0),
                "filename": doc.get("filename", ""),
                "text": doc["text"],
                "metadata": doc.get("metadata", {})
            })
        
        self.save()

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar documents"""

        if self.index is None or self.index.ntotal == 0:
            return []
        
        query_embedding = self.model.encode([query])
        query_embedding = np.array(query_embedding).astype('float32')
        
        distances, indices = self.index.search(query_embedding, top_k)
        
        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(self.metadata):
                results.append({
                    "document_id": self.metadata[idx]["document_id"],
                    "chunk_id": self.metadata[idx]["chunk_id"],
                    "filename": self.metadata[idx]["filename"],
                    "text": self.metadata[idx]["text"],
                    "score": float(distances[0][i]),
                    "metadata": self.metadata[idx]["metadata"]
                })
        
        return results
    
    def save(self):
        """Save index and metadata to disk"""

        if self.index is not None:
            faiss.write_index(self.index, str(self.index_path))
        
        with open(self.metadata_path, 'wb') as f:
            pickle.dump(self.metadata, f)
    
    def load(self):
        """Load index and metadata from disk"""
        
        if self.index_path.exists():
            self.index = faiss.read_index(str(self.index_path))
        
        if self.metadata_path.exists():
            with open(self.metadata_path, 'rb') as f:
                self.metadata = pickle.load(f)
