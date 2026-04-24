# app/services/embedding_service.py
"""
Embedding pipeline — extracts text, chunks documents, and generates vector embeddings.

Runs as a background task (via run_document_embeddings_task). Flow:
1. Extract text from PDF (via pypdf) or plain text files
2. Chunk using SemanticMarkdownChunker (header-aware, 900-char max)
3. Encode chunks in batches of 50 using all-MiniLM-L6-v2
4. Store embeddings in PostgreSQL pgvector columns
5. Track progress via DocumentProcessingJob records

Each task creates its own database session to avoid thread-safety issues
with FastAPI's BackgroundTasks.
"""
import os
from datetime import datetime
from sqlalchemy.orm import Session
from pypdf import PdfReader

from app.models.document import DocumentVersion
from app.models.chunk import DocumentChunk
from app.models.job import DocumentProcessingJob

from app.core.models import model
from app.core.database import SessionLocal

# Import our new Smart Chunker
from app.services.chunking_service import SemanticMarkdownChunker

def extract_text(file_path: str, mime_type: str) -> str:
    text = ""
    try:
        if "pdf" in mime_type:
            with open(file_path, "rb") as f:
                reader = PdfReader(f)
                for page in reader.pages:
                    text += (page.extract_text() or "") + "\n"
        else:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
    return text

def process_document_embeddings(db: Session, doc_version_id: str):
    job = db.query(DocumentProcessingJob).filter(
        DocumentProcessingJob.document_version_id == doc_version_id
    ).first()
    
    if not job:
        job = DocumentProcessingJob(document_version_id=doc_version_id, status="pending")
        db.add(job)
        db.commit()

    try:
        job.status = "processing"
        job.chunks_processed = 0
        job.error_message = None
        db.commit()

        doc_version = db.query(DocumentVersion).filter(DocumentVersion.id == doc_version_id).first()
        if not doc_version:
            raise ValueError("Document version not found")

        full_text = extract_text(doc_version.file_path, doc_version.mime_type)
        if not full_text.strip():
            raise ValueError("File is empty or could not be read")

        # Use Semantic Chunker (Automatically limits to 900 chars / ~200 tokens)
        chunker = SemanticMarkdownChunker(max_chunk_size=900)
        smart_chunks = chunker.chunk_document(full_text)
        
        # Extract just the text content for the embedding model
        text_chunks = [c["content"] for c in smart_chunks]
        
        job.total_chunks = len(text_chunks)
        db.commit()

        db.query(DocumentChunk).filter(DocumentChunk.document_version_id == doc_version_id).delete()

        batch_size = 50
        for i in range(0, len(text_chunks), batch_size):
            batch_chunks = text_chunks[i : i + batch_size]
            vectors = model.encode(batch_chunks)
            
            db_chunks = []
            for idx, (txt, vec) in enumerate(zip(batch_chunks, vectors)):
                db_chunks.append(DocumentChunk(
                    document_version_id=doc_version.id,
                    content=txt,
                    embedding=vec.tolist(),
                    chunk_index=i + idx
                ))
            
            db.add_all(db_chunks)
            job.chunks_processed += len(batch_chunks)
            db.commit()

        job.status = "completed"
        job.completed_at = datetime.now()
        db.commit()

    except Exception as e:
        db.rollback()
        job.status = "failed"
        job.error_message = str(e)
        db.commit()
        print(f"Embedding failed: {e}")

def process_all_pending(db: Session):
    docs = db.query(DocumentVersion).all()
    for doc in docs:
        process_document_embeddings(db, doc.id)

def run_document_embeddings_task(doc_version_id: str):
    db = SessionLocal()
    try:
        process_document_embeddings(db, doc_version_id)
    finally:
        db.close()

def run_process_all_pending_task():
    db = SessionLocal()
    try:
        process_all_pending(db)
    finally:
        db.close()