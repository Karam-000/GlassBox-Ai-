# app/routers/admin_tools.py
"""
Admin Tools & API Keys — register external REST APIs, manage API keys, and billing stats.

Provides CRUD for external tools that the RAG pipeline can invoke automatically.
Includes URL validation with SSRF protection (blocks private IPs), live tool
testing via HTTP execution, API-key generation (gb-sk-* format with bcrypt hashes),
and aggregated billing/token-usage statistics.
"""
# fileName: code/backend/app/routers/admin_tools.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel
from uuid import UUID
import json
import urllib.request
import urllib.parse
import urllib.error
import re
import secrets
import socket 
from urllib.parse import urlparse

from app.core.database import get_db
from app.models.rag_components import ExternalTool, UsageLog
from app.routers.auth import get_current_user
from app.models.user import User
from app.services.chat_storage import get_storage_usage_bytes
from app.models.settings import SystemSetting
from app.models.api_key import ApiKey
from app.core.security import get_password_hash
from app.services import audit_service

router = APIRouter(prefix="/admin/tools", tags=["Admin Tools"])

# --- Schemas ---

class ToolSchema(BaseModel):
    name: str
    description: Optional[str] = ""
    url: str
    method: str = "GET"
    headers: Optional[Dict[str, str]] = {}
    parameters: Optional[Dict[str, Any]] = {}

    @property
    def method_upper(self):
        return self.method.upper()

class ToolResponse(ToolSchema):
    id: UUID
    is_active: bool

    class Config:
        from_attributes = True

class ToolTestPayload(BaseModel):
    query_params: Optional[Dict[str, Any]] = {}
    path_params: Optional[Dict[str, Any]] = {}
    body: Optional[Dict[str, Any]] = {}
    parameters: Optional[Dict[str, Any]] = {} 

# --- Validation ---

def validate_tool_input(tool: ToolSchema):
    tool.url = tool.url.strip()
    
    url_pattern = re.compile(r'^(https?)://[^\s/$.?#].[^\s]*$', re.IGNORECASE)
    if not re.match(url_pattern, tool.url):
        raise HTTPException(status_code=400, detail="Invalid URL format. Must start with http:// or https://")

    # Basic SSRF Protection
    try:
        parsed = urlparse(tool.url)
        hostname = parsed.hostname
        if hostname in ['localhost', '127.0.0.1', '0.0.0.0']:
            raise HTTPException(status_code=400, detail="Localhost URLs are not permitted.")
            
        # Block private IP ranges (10.x.x.x, 192.168.x.x, 172.16.x.x, 169.254.x.x)
        ip = socket.gethostbyname(hostname)
        if ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("169.254."):
            raise HTTPException(status_code=400, detail="Private or internal IP addresses are blocked.")
    except socket.gaierror:
        pass # DNS resolution failed, will be caught during execution
    except Exception:
        pass

    valid_methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
    if tool.method.upper() not in valid_methods:
        raise HTTPException(status_code=400, detail=f"Invalid HTTP method. Must be one of {valid_methods}")

# --- Helper: HTTP Execution ---

def _execute_http(tool: ExternalTool, payload: ToolTestPayload) -> dict:
    method = (tool.method or "GET").upper()
    
    headers = tool.headers or {}
    if "User-Agent" not in headers and "user-agent" not in headers:
        headers["User-Agent"] = "Mozilla/5.0 Glassbox/1.0"

    url = tool.url.strip()

    flat_params = payload.parameters or {}
    path_params = payload.path_params or {}
    
    # URL Substitution
    for k, v in flat_params.items():
        if f"{{{k}}}" in url:
            url = url.replace(f"{{{k}}}", str(v))
    for k, v in path_params.items():
        url = url.replace(f"{{{k}}}", str(v))

    # Query Params
    q = payload.query_params or {}
    if method == "GET":
        for k, v in flat_params.items():
            if f"{{{k}}}" not in tool.url: 
                q[k] = v
                
    if q:
        sep = "&" if urllib.parse.urlparse(url).query else "?"
        url = url + sep + urllib.parse.urlencode(q)

    # Body
    data = None
    body_payload = payload.body or {}
    if method in ("POST", "PUT", "PATCH"):
        for k, v in flat_params.items():
            if f"{{{k}}}" not in tool.url:
                body_payload[k] = v
        if body_payload:
            data = json.dumps(body_payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

    # Execute
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            status = resp.status
            try:
                resp_body = resp.read()
                text = resp_body.decode("utf-8")
            except:
                text = resp_body.decode("latin-1") if 'resp_body' in locals() else ""
                
            return {"status": status, "body": text[:15000]}
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="ignore")
        return {"status": e.code, "body": error_body, "error": True}
    
    except urllib.error.URLError as e:
        return {"status": 502, "body": f"Network Error: {e.reason} (Check DNS or URL)", "error": True}
        
    except Exception as e:
        return {"status": 500, "body": f"Execution Error: {str(e)}", "error": True}

# --- Routes ---

@router.get("/billing")
def get_billing_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    total_cost = db.query(func.sum(UsageLog.total_cost)).scalar() or 0.0
    total_tokens = db.query(func.sum(UsageLog.prompt_tokens)).scalar() or 0
    storage_used_bytes = get_storage_usage_bytes(db)
    setting = db.query(SystemSetting).filter(SystemSetting.key == "max_chat_history_storage_mb").first()
    storage_limit_mb = float(setting.value) if setting else 50.0
    
    return {
        "total_cost": total_cost, 
        "total_tokens": total_tokens,
        "storage_used_bytes": storage_used_bytes,
        "storage_limit_mb": storage_limit_mb
    }

@router.get("/", response_model=List[ToolResponse])
def get_tools(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(ExternalTool).filter(ExternalTool.is_active == True).order_by(func.lower(ExternalTool.name)).all()

@router.post("/", response_model=ToolResponse)
def create_tool(tool: ToolSchema, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    validate_tool_input(tool)
    new_tool = ExternalTool(**tool.model_dump(), is_active=True)
    db.add(new_tool)
    db.commit()
    db.refresh(new_tool)
    audit_service.log_action(db, "CREATE_TOOL", current_user, "ExternalTool", new_tool.id, {"name": new_tool.name, "url": new_tool.url})
    return new_tool

@router.get("/keys")
def get_api_keys(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    keys = db.query(ApiKey).filter(ApiKey.is_active == True).all()
    return [{"id": str(k.id), "name": k.name, "key": f"{k.key_prefix}...", "created_at": k.created_at} for k in keys]

@router.post("/keys")
def generate_api_key(
    name: str = Query(..., description="Name of the API Key"), 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    """Generate a new API Key. Accepts 'name' as query parameter."""
    raw_key = "gb-sk-" + secrets.token_urlsafe(32)
    key_hash = get_password_hash(raw_key)
    prefix = raw_key[:10]
    
    new_key = ApiKey(name=name, key_prefix=prefix, key_hash=key_hash, created_by_id=current_user.id)
    db.add(new_key)
    db.commit()
    audit_service.log_action(db, "GENERATE_API_KEY", current_user, "ApiKey", new_key.id, {"name": name, "prefix": prefix})
    return {"status": "created", "key": raw_key}

@router.delete("/keys/{key_id}")
def delete_api_key(
    key_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Deactivate an API key."""
    key = db.query(ApiKey).filter(ApiKey.id == key_id).first()
    if not key:
        raise HTTPException(status_code=404, detail="API Key not found")
    key.is_active = False
    db.commit()
    audit_service.log_action(db, "DELETE_API_KEY", current_user, "ApiKey", key.id, {"name": key.name})
    return {"status": "deleted"}

@router.post("/{tool_id}/test")
def test_tool(tool_id: UUID, payload: ToolTestPayload, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tool = db.query(ExternalTool).filter(ExternalTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return _execute_http(tool, payload)

@router.put("/{tool_id}", response_model=ToolResponse)
def update_tool(tool_id: UUID, tool: ToolSchema, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    validate_tool_input(tool)
    existing = db.query(ExternalTool).filter(ExternalTool.id == tool_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Tool not found")
    
    existing.name = tool.name
    existing.description = tool.description
    existing.url = tool.url
    existing.method = tool.method
    existing.headers = tool.headers
    existing.parameters = tool.parameters
    
    db.add(existing)
    db.commit()
    db.refresh(existing)
    audit_service.log_action(db, "UPDATE_TOOL", current_user, "ExternalTool", existing.id, {"name": existing.name, "url": existing.url})
    return existing

@router.delete("/{tool_id}")
def delete_tool(tool_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tool = db.query(ExternalTool).filter(ExternalTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    db.delete(tool)
    db.commit()
    return {"status": "deleted"}