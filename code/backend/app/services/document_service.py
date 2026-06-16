# app/services/document_service.py
"""
Document persistence — handles file upload, disk storage, and database records.

Files are saved with UUID filenames to avoid collisions. The save flow is
disk-first: the physical file is written before any database records are
created, and if the DB commit fails the file is cleaned up automatically.
Allowed formats: PDF, DOC, DOCX, TXT, MD, CSV.
"""
import os
import uuid
import shutil
from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session
from app.models.document import Document, DocumentVersion
from app.core.config import STORAGE_PATH

DOCUMENT_DIR = os.path.join(STORAGE_PATH, "documents")
os.makedirs(DOCUMENT_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".md", ".csv"}

def save_document(db: Session, file: UploadFile, user_id: uuid.UUID):
    filename = file.filename
    file_ext = os.path.splitext(filename)[1].lower()
    
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Invalid file type '{file_ext}'.")

    # Generate IDs and Paths ahead of time
    doc_id = uuid.uuid4()
    ver_id = uuid.uuid4()
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(DOCUMENT_DIR, unique_filename)

    # 1. Save file physically FIRST
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File save failed: {str(e)}")
    finally:
        file.file.close()

    try:
        # 2. Prepare DB records
        doc = Document(
            id=doc_id,
            title=filename, 
            uploaded_by=user_id
        )
        
        file_size = os.path.getsize(file_path)
        
        doc_ver = DocumentVersion(
            id=ver_id,
            document_id=doc_id,
            version=1,
            filename=unique_filename,
            file_path=file_path,
            file_size=file_size,
            mime_type=file.content_type or "application/octet-stream"
        )

        # 3. Commit to DB atomically
        db.add(doc)
        db.add(doc_ver)
        db.commit()
        db.refresh(doc)
        db.refresh(doc_ver)
        
        return doc, doc_ver

    except Exception as e:
        # If DB fails, cleanup the file we just wrote
        if os.path.exists(file_path):
            os.remove(file_path)
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database commit failed: {str(e)}")

def delete_file_from_disk(stored_name: str):
    file_path = os.path.join(DOCUMENT_DIR, stored_name)
    if os.path.exists(file_path):
        os.remove(file_path)

def delete_document_record(db: Session, doc: Document):
    # This function is now purely a DB helper
    db.delete(doc)
    db.commit()
