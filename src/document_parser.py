import re
from pathlib import Path
from typing import List, Dict, Any
import PyPDF2
from pdfminer.high_level import extract_text

class DocumentParser:

    def __init__(self):
        self.text_cache = {}

    def parse_pdf(self, pdf_path: Path) -> Dict[str, Any]:
        """Parse PDF and extract text, tables, and metadata"""
        try:
            text = extract_text(pdf_path)
            metadata = self._extract_metadata(pdf_path)
            tables = self._extract_tables(text)
            chunks = self._chunk_text(text)
            return {
                "file_path": str(pdf_path),
                "filename": pdf_path.name,
                "title": metadata.get("title", pdf_path.stem),
                "text": text,
                "chunks": chunks,
                "tables": tables,
                "metadata": metadata,
                "page_count": metadata.get("page_count", 0)
            }
        except Exception as e:
            raise Exception(f"Error parsing PDF: {e}")

    def _extract_metadata(self, pdf_path: Path) -> Dict[str, Any]:
        """Extract PDF metadata"""
        metadata = {}
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                metadata["page_count"] = len(pdf_reader.pages)
                
                if pdf_reader.metadata:
                    metadata["title"] = pdf_reader.metadata.get("/Title", "")
                    metadata["author"] = pdf_reader.metadata.get("/Author", "")
                    metadata["subject"] = pdf_reader.metadata.get("/Subject", "")
        except Exception:
            pass
        
        return metadata

    def _extract_tables(self, text: str) -> List[Dict[str, Any]]:
        """Extract table-like structures from text"""
        tables = []
        
        lines = text.split('\n')
        current_table = []
        
        for line in lines:
            parts = re.split(r'\s{2,}|\t', line.strip())
            if len(parts) >= 2 and all(len(p.strip()) > 0 for p in parts):
                current_table.append([p.strip() for p in parts])
            else:
                if len(current_table) >= 2:
                    tables.append({
                        "headers": current_table[0] if current_table else [],
                        "rows": current_table[1:] if len(current_table) > 1 else []
                    })
                current_table = []
        
        if len(current_table) >= 2:
            tables.append({
                "headers": current_table[0],
                "rows": current_table[1:]
            })
        
        return tables
    
    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 0) -> List[Dict[str, Any]]:
        """Split text into overlapping chunks"""
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

        chunks = []
        current_chunk = []
        current_length = 0

        for para in paragraphs:
            para_length = len(para)

            if current_length + para_length > chunk_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                chunks.append({
                    "text": chunk_text,
                    "length": len(chunk_text),
                    "chunk_id": len(chunks)
                })

                overlap_text = ' '.join(current_chunk[-overlap//50:]) if len(current_chunk) > overlap//50 else current_chunk[-1]
                current_chunk = [overlap_text, para] if overlap_text else [para]
                current_length = len(' '.join(current_chunk))
            else:
                current_chunk.append(para)
                current_length += para_length + 1

        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunks.append({
                "text": chunk_text,
                "length": len(chunk_text),
                "chunk_id": len(chunks)
            })
        return chunks
            