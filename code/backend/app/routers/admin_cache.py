# app/routers/admin_cache.py
"""
Admin Cache API — inspect, configure, and manage the Redis semantic cache.

Provides endpoints to list cached entries with hit stats, view/delete individual
keys, flush the entire cache, and adjust cache configuration (max items, max
storage). Gracefully handles Redis unavailability with 503 responses.
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import List, Dict, Any
from pydantic import BaseModel
from app.routers.auth import get_current_admin
from app.models.user import User
from app.services import cache_service as cache

router = APIRouter(prefix="/admin/cache", tags=["Admin Cache"])

class CacheEntry(BaseModel):
    key: str
    hits: int
    last_access: float
    size: int

class CacheConfig(BaseModel):
    max_items: int
    max_storage_mb: int | None = None

@router.get("/", response_model=Dict[str, Any])
def list_cache(current_user: User = Depends(get_current_admin)):
    try:
        entries = cache.list_entries(limit=200)
        mem = cache.memory_metrics()
        stats = cache.stats()
        alerts = cache.alerts()
        return {
            "max_items": cache.get_max_items(),
            "max_storage_bytes": cache.get_max_bytes(),
            "count": len(entries),
            "entries": entries,
            "memory": mem,
            "stats": stats,
            "alerts": alerts
        }
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))

@router.get("/key/{key}", response_model=Dict[str, Any])
def get_key(key: str, current_user: User = Depends(get_current_admin)):
    try:
        val = cache.get(key)
        if val is None:
            raise HTTPException(status_code=404, detail="Not found")
        return {"key": key, "value": val}
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))

@router.delete("/key/{key}")
def delete_key(key: str, current_user: User = Depends(get_current_admin)):
    try:
        ok = cache.delete(key)
        if not ok:
            raise HTTPException(status_code=404, detail="Not found")
        return {"message": "Deleted"}
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))

@router.delete("/")
def clear_cache(current_user: User = Depends(get_current_admin)):
    try:
        cache.clear_all()
        return {"message": "Cache cleared"}
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))

@router.get("/config", response_model=CacheConfig)
def get_config(current_user: User = Depends(get_current_admin)):
    try:
        mb = cache.get_max_bytes()
        return CacheConfig(max_items=cache.get_max_items(), max_storage_mb=int(mb/1024/1024) if mb else None)
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))

@router.put("/config", response_model=CacheConfig)
def set_config(cfg: CacheConfig, current_user: User = Depends(get_current_admin)):
    try:
        cache.set_max_items(cfg.max_items)
        if cfg.max_storage_mb and cfg.max_storage_mb > 0:
            cache.set_max_storage(cfg.max_storage_mb, "MB")
        mb = cache.get_max_bytes()
        return CacheConfig(max_items=cache.get_max_items(), max_storage_mb=int(mb/1024/1024) if mb else None)
    except cache.CacheUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
