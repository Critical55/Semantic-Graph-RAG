import hashlib
from pathlib import Path
from tqdm import tqdm

from config import PDF_DIR
from document_parser import DocumentParser
from entity_extractor import EntityExtractor
from vector_store import VectorStore
from graph_store import GraphStore

class DocumentIngester:

    def __init__(self):
        self.parser = DocumentParser()
        self.extractor = EntityExtractor()
        self.vector_store = VectorStore()
        self.graph_store = GraphStore()

    def ingest_directory(self, pdf_directory: Path = PDF_DIR):
        """Ingest all PDFs in the directory"""

        pdf_files = list(pdf_directory.glob("*.pdf"))

        if not pdf_files:
            print(f"No PDF files found in {pdf_directory}")
            return

        print(f"Found {len(pdf_files)} PDF files. Starting ingestion...")
        
        all_documents = []

        for pdf_file in tqdm(pdf_files, desc="Processing PDFs"):
            try:
                parsed = self.parser.parse_pdf(pdf_file)
                document_id = self._generate_document_id(pdf_file)

                self.graph_store.add_document(
                    document_id=document_id,
                    filename=parsed["filename"],
                    title=parsed["title"]
                )

                full_text = parsed["text"]
                extraction = self.extractor.extract_entities_and_relationships(
                    full_text, document_id
                )

                if extraction["entities"]:
                    self.graph_store.add_entities(extraction["entities"])

                if extraction["relationships"]:
                    self.graph_store.add_relationships(extraction["relationships"])

                if extraction["facts"]:
                    self.graph_store.add_facts(extraction["facts"])

                for chunk in parsed["chunks"]:
                    all_documents.append({
                        "document_id": document_id,
                        "chunk_id": chunk["chunk_id"],
                        "filename": parsed["filename"],
                        "text": chunk["text"],
                        "metadata": {
                            "title": parsed["title"],
                            "page_count": parsed["page_count"]
                        }
                    })
                
                print(f"Processed {pdf_file.name}")

            except Exception as e:
                print(f"Error processing {pdf_file.name}: {e}")

        if all_documents:
            print(f"Adding {len(all_documents)} chunks to vector store...")
            self.vector_store.add_documents(all_documents)
            print("vector store updated successfully")

        print(f"Ingestion completed successfully with {len(pdf_files)} documents")

    def _generate_document_id(self, pdf_file: Path) -> str:
        """Generate a unique document ID based on the file name"""

        return hashlib.md5(pdf_file.name.encode()).hexdigest()[:12]

if __name__ == "__main__":
    ingester = DocumentIngester()
    ingester.ingest_directory()
    ingester.graph_store.close()