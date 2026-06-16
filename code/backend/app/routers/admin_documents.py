# app/routers/admin_documents.py
"""
Admin Documents API — upload, list, reprocess, and delete knowledge-base documents.

Supports batch file upload with background embedding generation. Each uploaded
file is versioned and stored on disk with a UUID filename. Embedding jobs run
asynchronously via FastAPI BackgroundTasks to avoid blocking the request.
"""
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List

from app.core.database import get_db
from app.models.document import Document
from app.models.user import User
from app.models.job import DocumentProcessingJob 
from app.schemas.document import DocumentResponse
from app.services.document_service import (
    save_document,
    delete_file_from_disk,
)
from app.routers.auth import get_current_admin
from app.services.embedding_service import run_document_embeddings_task, run_process_all_pending_task
from app.services import audit_service, cache_service

router = APIRouter(
    prefix="/admin/documents",
    tags=["Admin Documents"]
)

# ---------------------------------------------------------
# 1. BATCH UPLOAD DOCUMENT
# ---------------------------------------------------------
@router.post("/", response_model=dict)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),  
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    uploaded_count = 0
    errors = []

    for file in files:
        try:
            # 1. Save file (returns doc and version)
            doc, doc_ver = save_document(db, file, current_user.id)
            uploaded_count += 1
            
            # 2. Trigger background embedding
            # FIX: Do NOT pass 'db' here. The task creates its own session.
            # Convert UUID to str to match type hint
            background_tasks.add_task(run_document_embeddings_task, str(doc_ver.id))
                
        except Exception as e:
            errors.append(f"{file.filename}: {str(e)}")

    if uploaded_count == 0 and errors:
        raise HTTPException(status_code=400, detail=f"Upload failed: {'; '.join(errors)}")

    return {
        "status": "success", 
        "uploaded": uploaded_count, 
        "errors": errors
    }

# ---------------------------------------------------------
# 2. LIST DOCUMENTS
# ---------------------------------------------------------
@router.get("/", response_model=List[dict])
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    # Sort by newest first
    docs = db.query(Document).filter(Document.is_deleted == False).order_by(Document.created_at.desc()).all()
    
    result = []
    for doc in docs:
        if not doc.versions:
            continue
            
        latest_ver = max(doc.versions, key=lambda v: v.version)
        
        job = db.query(DocumentProcessingJob).filter(
            DocumentProcessingJob.document_version_id == latest_ver.id
        ).first()

        status = "no_embeddings"
        progress = 0
        error_msg = None
        
        if job:
            status = job.status
            error_msg = job.error_message
            
            if job.status == "completed":
                progress = 100
            elif job.total_chunks > 0:
                progress = int((job.chunks_processed / job.total_chunks) * 100)

        result.append({
            "document_id": str(doc.id),
            "title": doc.title,
            "filename": latest_ver.filename,
            "version": latest_ver.version,
            "uploaded_at": latest_ver.created_at,
            "embedding_status": status,
            "embedding_progress": progress,
            "error_message": error_msg
        })
    return result

# ---------------------------------------------------------
# 3. MANUAL TRIGGERS
# ---------------------------------------------------------
@router.post("/process-all")
async def embed_all_files(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    # FIX: Do not pass 'db' here either
    background_tasks.add_task(run_process_all_pending_task)
    return {"status": "triggered", "message": "Processing all pending documents in background"}

@router.post("/{document_id}/process")
async def embed_one_file(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc or not doc.versions:
        raise HTTPException(status_code=404, detail="Document not found")
        
    latest_version = max(doc.versions, key=lambda v: v.version)
    
    # FIX: Do not pass 'db' here either
    background_tasks.add_task(run_document_embeddings_task, str(latest_version.id))
    
    return {"status": "triggered", "filename": latest_version.filename}

# ---------------------------------------------------------
# 4. DELETE DOCUMENT
# ---------------------------------------------------------
@router.delete("/{document_id}")
def delete_document(
    document_id: UUID, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # 1. Collect file paths to delete later
    files_to_delete = []
    if doc.versions:
        for version in doc.versions:
            files_to_delete.append(version.filename)

    # 2. Delete from DB first (Cascade handles versions/chunks)
    try:
        db.delete(doc)
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database delete failed: {str(e)}")

    # 3. If DB delete successful, remove physical files
    for filename in files_to_delete:
        try:
            delete_file_from_disk(filename)
        except Exception as e:
            print(f"Warning: Could not delete file {filename}: {e}")

    # Audit
    audit_service.log_action(
        db,
        action="DELETE_DOCUMENT",
        user=current_user,
        entity_type="Document",
        entity_id=document_id,
        meta={"title": doc.title, "filename_list": files_to_delete}
    )
    
    try:
        cache_service.clear_all()
    except Exception:
        pass

    return {"status": "deleted", "id": str(document_id)}

@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: UUID, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc