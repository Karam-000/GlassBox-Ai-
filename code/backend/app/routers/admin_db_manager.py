# app/routers/admin_db_manager.py
"""
Admin Database Explorer — generic CRUD for all database tables.

Provides a low-level database management interface for administrators.
Lists all tables via SQLAlchemy metadata reflection, fetches raw table
data with pagination, and supports generic record update/delete by primary
key. Table names are validated against metadata to prevent SQL injection.

⚠️ Security note: This is an admin-only interface. All endpoints require
the admin role via get_current_admin.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text, inspect
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

from app.core.database import get_db, Base
from app.routers.auth import get_current_admin
from app.models.user import User

# Import all models so Base.metadata knows about them
from app.models.settings import SystemSetting
from app.models.rag_components import ChatHistory, ExternalTool, UsageLog
from app.models.api_key import ApiKey

router = APIRouter(
    prefix="/admin/database",
    tags=["Admin Database Manager"]
)

class TableSchema(BaseModel):
    name: str
    columns: List[str]

class TableDataResponse(BaseModel):
    columns: List[str]
    rows: List[Dict[str, Any]]

@router.get("/tables", response_model=List[TableSchema])
def get_tables(
    current_user: User = Depends(get_current_admin)
):
    """
    List all tables and their columns in the database.
    """
    tables = []
    for table_name, table in Base.metadata.tables.items():
        columns = [c.name for c in table.columns]
        tables.append(TableSchema(name=table_name, columns=columns))
    return tables

@router.get("/tables/{table_name}", response_model=TableDataResponse)
def get_table_data(
    table_name: str,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Fetch raw data from a specific table.
    """
    if table_name not in Base.metadata.tables:
        raise HTTPException(status_code=404, detail="Table not found")
    
    # Use raw SQL for flexibility, but sanitize table name via metadata check above
    sql = text(f"SELECT * FROM {table_name} LIMIT :limit OFFSET :offset")
    result = db.execute(sql, {"limit": limit, "offset": offset})
    
    rows = [dict(row._mapping) for row in result]
    columns = list(rows[0].keys()) if rows else []
    
    # If empty rows, fallback to metadata columns
    if not columns:
        columns = [c.name for c in Base.metadata.tables[table_name].columns]

    return TableDataResponse(columns=columns, rows=rows)

class TableRecordUpdate(BaseModel):
    updates: Dict[str, Any]

@router.put("/tables/{table_name}/{record_id}")
def update_table_record(
    table_name: str,
    record_id: str,
    payload: TableRecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Update a record in any table by ID.
    Assumes the primary key is named 'id'.
    """
    if table_name not in Base.metadata.tables:
        raise HTTPException(status_code=404, detail="Table not found")
    
    table = Base.metadata.tables[table_name]
    valid_columns = {c.name for c in table.columns}
    
    # Validate that all update fields are valid columns (excluding 'id')
    invalid_fields = set(payload.updates.keys()) - valid_columns
    if invalid_fields:
        raise HTTPException(status_code=400, detail=f"Invalid columns: {', '.join(invalid_fields)}")
    
    if not payload.updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    # Build SET clause dynamically
    set_clauses = []
    params = {"id": record_id}
    for col, val in payload.updates.items():
        if col == "id":
            continue  # Don't allow updating the primary key
        set_clauses.append(f"{col} = :{col}")
        params[col] = val
    
    if not set_clauses:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    
    # Safe SQL execution
    sql = text(f"UPDATE {table_name} SET {', '.join(set_clauses)} WHERE id = :id")
    try:
        result = db.execute(sql, params)
        db.commit()
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Record not found")
        
        # Return updated record
        select_sql = text(f"SELECT * FROM {table_name} WHERE id = :id")
        updated = db.execute(select_sql, {"id": record_id}).fetchone()
        if updated:
            return {"message": "Record updated", "record": dict(updated._mapping)}
        return {"message": "Record updated"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Update failed: {str(e)}")

@router.delete("/tables/{table_name}/{record_id}")
def delete_table_record(
    table_name: str,
    record_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Generic delete for a record in any table by ID.
    Assumes the primary key is named 'id'.
    """
    if table_name not in Base.metadata.tables:
        raise HTTPException(status_code=404, detail="Table not found")

    # Safe SQL execution
    sql = text(f"DELETE FROM {table_name} WHERE id = :id")
    # Try to cast ID to UUID if possible, but let DB handle type mismatch errors if not
    try:
        result = db.execute(sql, {"id": record_id})
        db.commit()
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Record not found")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Delete failed: {str(e)}")

    return {"message": "Record deleted"}
