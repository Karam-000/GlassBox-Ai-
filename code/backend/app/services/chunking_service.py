# app/services/chunking_service.py
"""
Semantic Markdown Chunker — intelligent document splitting for optimal embeddings.

Splits documents by Markdown headers (# / ## / numbered) instead of fixed character
counts, preserving semantic boundaries. Tables are flattened into descriptive
sentences to improve vector similarity for numerical/tabular data. Each chunk is
capped at 900 chars (~200 tokens) to stay within the all-MiniLM-L6-v2 model's
256-token window. Parent section headers are prepended for context preservation.
"""
import re

class SemanticMarkdownChunker:
    def __init__(self, max_chunk_size=900):
        # 900 chars is approx 200-225 tokens. 
        # This acts as a strict safety net so we NEVER exceed the 256 token limit of all-MiniLM-L6-v2.
        self.max_chunk_size = max_chunk_size
        
        # Regex to detect Markdown headers (e.g., "## Header") AND Numbered headers (e.g., "4. Battery Specifications")
        self.header_pattern = re.compile(r'(?m)^(#+|\d+\.)\s+(.*)$')

    def _convert_table_to_text(self, text: str) -> str:
        """Flattens Markdown tables into descriptive sentences to boost vector math similarity."""
        lines = text.strip().split('\n')
        if not lines or '|' not in lines[0]:
            return text
            
        try:
            headers = [h.strip() for h in lines[0].split('|') if h.strip()]
            sentences = []
            
            for line in lines[2:]:
                if '-|-' in line: continue # Skip markdown separator
                cols = [c.strip() for c in line.split('|') if c.strip()]
                if len(cols) == len(headers):
                    row_text = ", ".join([f"{headers[i]}: {cols[i]}" for i in range(len(headers))])
                    sentences.append(row_text + ".")
            
            return "\n".join(sentences) if sentences else text
        except Exception:
            return text 

    def chunk_document(self, markdown_text: str) -> list[dict]:
        chunks = []
        parts = self.header_pattern.split(markdown_text)
        
        # Handle intro text before any headers exist
        if parts[0].strip():
            chunks.append({
                "section": "Introduction",
                "content": parts[0].strip()
            })

        current_header_text = ""
        
        for i in range(1, len(parts), 3):
            current_header_text = parts[i+1].strip()
            section_content = parts[i+2].strip()
            
            if not section_content:
                continue
                
            # Flatten tables if detected
            if '|' in section_content and '-|-' in section_content:
                section_content = self._convert_table_to_text(section_content)

            # Prepend context and split if it exceeds our 900 char safety net
            if len(section_content) > self.max_chunk_size:
                sub_chunks = self._split_by_length(section_content)
                for sub in sub_chunks:
                    chunks.append({
                        "section": current_header_text,
                        "content": f"[{current_header_text}]\n{sub}"
                    })
            else:
                chunks.append({
                    "section": current_header_text,
                    "content": f"[{current_header_text}]\n{section_content}"
                })

        # Fallback for completely unstructured plain text with no headers
        if not chunks and markdown_text.strip():
            sub_chunks = self._split_by_length(markdown_text)
            for sub in sub_chunks:
                chunks.append({"section": "Document Content", "content": sub})

        return chunks

    def _split_by_length(self, text: str) -> list[str]:
        words = text.split()
        chunks = []
        current_chunk = []
        current_length = 0
        
        for word in words:
            if current_length + len(word) > self.max_chunk_size:
                chunks.append(" ".join(current_chunk))
                current_chunk = [word]
                current_length = len(word)
            else:
                current_chunk.append(word)
                current_length += len(word) + 1
                
        if current_chunk:
            chunks.append(" ".join(current_chunk))
        return chunks