from typing import Optional, Dict, Any, List, Tuple
import time
import json
import struct
import math
import logging

import redis
from redis import Redis  # Import the class explicitly if preferred
class CacheUnavailable(Exception):
    pass

def _get_client() -> "redis.Redis":
    if redis is None:
        raise CacheUnavailable("Redis python client not installed. Please `pip install redis`.")
    from app.core.config import os as _os  # reuse loaded dotenv
    url = _os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    client = redis.Redis.from_url(url, decode_responses=False)
    try:
        client.ping()
    except Exception:
        raise CacheUnavailable("Redis server not reachable at REDIS_URL.")
    return client

# Keys used
KEY_SET = "cache:keys"
KEY_LRU = "cache:lru"  # sorted set score=last access timestamp
KEY_MAX_ITEMS = "cache:max_items"
KEY_MAX_BYTES = "cache:max_bytes"  # size limit in bytes
KEY_STATS_HITS = "cache:stats:hits"
KEY_STATS_GENERATED = "cache:stats:generated"
KEY_STATS_SAVED_COST = "cache:stats:saved_cost_usd"
KEY_STATS_TOTAL_COST = "cache:stats:total_cost_usd"
KEY_STATS_MISSES = "cache:stats:misses"
KEY_STATS_EVICTIONS = "cache:stats:evictions"
INDEX_NAME = "cache_idx"
INDEX_PREFIX = "cache:item:"
VECTOR_FIELD = "embedding"
TEXT_FIELD = "text"

logger = logging.getLogger("cache_service")
if not logger.handlers:
    handler = logging.StreamHandler()
    logger.addHandler(handler)
logger.setLevel(logging.INFO)

def _now() -> float:
    return time.time()

def get_max_items() -> int:
    try:
        r = _get_client()
        val = r.get(KEY_MAX_ITEMS)
        return int(val) if val else 500
    except CacheUnavailable:
        return 0

def set_max_items(n: int):
    r = _get_client()
    r.set(KEY_MAX_ITEMS, int(n))
    _enforce_limit(r)

def get_max_bytes() -> int:
    try:
        r = _get_client()
        val = r.get(KEY_MAX_BYTES)
        return int(val) if val else 0
    except CacheUnavailable:
        return 0

def set_max_storage(size: float, unit: str = "MB"):
    """
    Set cache size limit in MB or GB.
    """
    unit = unit.upper()
    if unit not in ("MB", "GB"):
        unit = "MB"
    bytes_val = int(size * (1024 * 1024) if unit == "MB" else size * (1024 * 1024 * 1024))
    r = _get_client()
    r.set(KEY_MAX_BYTES, bytes_val)
    _enforce_limit(r)

def _data_key(key: str) -> str:
    return f"cache:data:{key}"

def _meta_key(key: str) -> str:
    return f"cache:meta:{key}"

def _item_key(key: str) -> str:
    return f"{INDEX_PREFIX}{key}"

def _enforce_limit(r: "redis.Redis"):
    max_items = get_max_items()
    max_bytes = get_max_bytes()
    if max_items <= 0:
        pass
    current = r.zcard(KEY_LRU)
    # Size-based enforcement
    def total_size() -> int:
        total = 0
        for k in r.smembers(KEY_SET):
            raw = r.get(_data_key(k.decode()))
            total += len(raw) if raw else 0
        return total
    # Item count enforcement
    if max_items > 0 and current > max_items:
        to_remove = current - max_items
        victims = r.zrange(KEY_LRU, 0, to_remove - 1)
        for k in victims:
            kd = k.decode()
            pipe = r.pipeline(transaction=True)
            pipe.delete(_data_key(kd))
            pipe.delete(_meta_key(kd))
            pipe.delete(_item_key(kd))
            pipe.srem(KEY_SET, kd)
            pipe.zrem(KEY_LRU, kd)
            pipe.incr(KEY_STATS_EVICTIONS)
            pipe.execute()
            logger.info(f"cache eviction: key={kd}")
    # Byte limit enforcement
    if max_bytes > 0:
        # Trim oldest until under limit
        while total_size() > max_bytes:
            victims = r.zrange(KEY_LRU, 0, 0)
            if not victims:
                break
            kd = victims[0].decode()
            pipe = r.pipeline(transaction=True)
            pipe.delete(_data_key(kd))
            pipe.delete(_meta_key(kd))
            pipe.delete(_item_key(kd))
            pipe.srem(KEY_SET, kd)
            pipe.zrem(KEY_LRU, kd)
            pipe.incr(KEY_STATS_EVICTIONS)
            pipe.execute()
            logger.info(f"cache eviction (bytes): key={kd}")

def list_entries(limit: int = 200) -> List[Dict[str, Any]]:
    r = _get_client()
    keys = r.zrevrange(KEY_LRU, 0, limit - 1)  # latest first
    entries = []
    for k in keys:
        kd = k.decode()
        meta = {kk.decode(): vv.decode() for kk, vv in (r.hgetall(_meta_key(kd)) or {}).items()}
        try:
            raw = r.get(_data_key(kd))
            size = len(raw) if raw else 0
        except Exception:
            raw = None
            size = 0
        entries.append({
            "key": kd,
            "hits": int(meta.get("hits", "0")),
            "last_access": float(meta.get("last_access", "0.0")),
            "size": size
        })
    return entries

def clear_all():
    r = _get_client()
    keys = r.smembers(KEY_SET)
    for k in keys:
        kd = k.decode()
        pipe = r.pipeline(transaction=True)
        pipe.delete(_data_key(kd))
        pipe.delete(_meta_key(kd))
        pipe.delete(_item_key(kd))
        pipe.execute()
    r.delete(KEY_SET)
    r.delete(KEY_LRU)
    logger.info("cache cleared via invalidation process")

def get(key: str) -> Optional[Dict[str, Any]]:
    r = _get_client()
    raw = r.get(_data_key(key))
    if not raw:
        r.incr(KEY_STATS_MISSES)
        logger.info(f"cache miss: key={key}")
        return None
    ts = _now()
    pipe = r.pipeline(transaction=True)
    pipe.hincrby(_meta_key(key), "hits", 1)
    pipe.hset(_meta_key(key), "last_access", ts)
    pipe.zadd(KEY_LRU, {key: ts})
    pipe.incr(KEY_STATS_HITS)
    pipe.execute()
    logger.info(f"cache hit: key={key}")
    try:
        return json.loads(raw.decode())
    except Exception:
        return {"value": raw.decode() if isinstance(raw, (bytes, bytearray)) else raw}

def set(key: str, value: Dict[str, Any]):
    r = _get_client()
    payload = json.dumps(value)
    ts = _now()
    pipe = r.pipeline(transaction=True)
    pipe.set(_data_key(key), payload)
    pipe.hset(_meta_key(key), mapping={"hits": 0, "last_access": ts})
    pipe.sadd(KEY_SET, key)
    pipe.zadd(KEY_LRU, {key: ts})
    pipe.execute()
    logger.info(f"cache set: key={key}")
    _enforce_limit(r)

def delete(key: str) -> bool:
    r = _get_client()
    pipe = r.pipeline(transaction=True)
    pipe.delete(_data_key(key))
    pipe.delete(_meta_key(key))
    pipe.delete(_item_key(key))
    pipe.srem(KEY_SET, key)
    pipe.zrem(KEY_LRU, key)
    res = pipe.execute()
    deleted = res[0] if res else 0
    logger.info(f"cache delete: key={key} deleted={deleted>0}")
    return deleted > 0

# --- Semantic Cache ---
def _float32_bytes(vec: List[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)

def _bytes_to_float32(b: bytes) -> List[float]:
    if not b:
        return []
    count = len(b) // 4
    try:
        return list(struct.unpack(f"{count}f", b))
    except Exception:
        return []

def ensure_index():
    r = _get_client()
    try:
        r.execute_command("FT.INFO", INDEX_NAME)
        return
    except Exception:
        pass
    # Create HNSW index over HASH keys with prefix
    r.execute_command(
        "FT.CREATE", INDEX_NAME,
        "ON", "HASH",
        "PREFIX", "1", INDEX_PREFIX,
        "SCHEMA",
        TEXT_FIELD, "TEXT",
        "last_access", "NUMERIC",
        "hits", "NUMERIC",
        VECTOR_FIELD, "VECTOR", "HNSW", "6", "TYPE", "FLOAT32", "DIM", "384", "DISTANCE_METRIC", "COSINE"
    )

def set_semantic(key: str, value: Dict[str, Any], embedding: List[float], text: str):
    r = _get_client()
    ensure_index()
    payload = json.dumps(value)
    emb = _float32_bytes(embedding)
    ts = _now()
    pipe = r.pipeline(transaction=True)
    pipe.hset(_item_key(key), mapping={
        TEXT_FIELD: text,
        "payload": payload,
        "last_access": ts,
        "hits": 0,
        VECTOR_FIELD: emb
    })
    pipe.set(_data_key(key), payload)
    pipe.hset(_meta_key(key), mapping={"hits": 0, "last_access": ts})
    pipe.sadd(KEY_SET, key)
    pipe.zadd(KEY_LRU, {key: ts})
    pipe.execute()
    logger.info(f"cache set (semantic): key={key}")
    _enforce_limit(r)

def semantic_lookup(embedding: List[float], top_k: int = 3) -> List[Tuple[str, float, Dict[str, Any]]]:
    """
    Returns list of (key, similarity, payload) sorted by similarity desc.
    """
    r = _get_client()
    ensure_index()
    emb = _float32_bytes(embedding)
    try:
        # KNN search (DIALECT 2); sort by __score (distance), and return payload, text, __score
        resp = r.execute_command(
            "FT.SEARCH", INDEX_NAME,
            "*=>[KNN", str(top_k), f"@{VECTOR_FIELD}", "$BLOB]",
            "PARAMS", "2", "BLOB", emb,
            "SORTBY", "__score",
            "RETURN", "3", "payload", "text", "__score",
            "DIALECT", "2"
        )
        results = []
        # Response format: [num, key1, [fields...], key2, ...]
        if isinstance(resp, list) and len(resp) >= 1:
            total = resp[0]
            # Iterate pairs: key, fields
            i = 1
            while i < len(resp):
                k = resp[i].decode() if isinstance(resp[i], (bytes, bytearray)) else resp[i]
                fields = resp[i+1]
                field_map = {}
                for j in range(0, len(fields), 2):
                    name = fields[j].decode() if isinstance(fields[j], (bytes, bytearray)) else fields[j]
                    val = fields[j+1]
                    field_map[name] = val
                payload_raw = field_map.get("payload", b"{}")
                try:
                    payload = json.loads(payload_raw.decode() if isinstance(payload_raw, (bytes, bytearray)) else str(payload_raw))
                except Exception:
                    payload = {}
                dist_raw = field_map.get("__score", b"0")
                try:
                    dist = float(dist_raw.decode() if isinstance(dist_raw, (bytes, bytearray)) else dist_raw)
                except Exception:
                    dist = 0.0
                sim = max(0.0, 1.0 - dist)
                results.append((k.replace(INDEX_PREFIX, ""), sim, payload))
                i += 2
            # Sort descending by similarity
            results.sort(key=lambda x: x[1], reverse=True)
            return results
        return []
    except Exception:
        return []

def _cosine(u: List[float], v: List[float]) -> float:
    if not u or not v or len(u) != len(v):
        return 0.0
    dot = sum(a*b for a, b in zip(u, v))
    nu = math.sqrt(sum(a*a for a in u))
    nv = math.sqrt(sum(b*b for b in v))
    if nu == 0 or nv == 0:
        return 0.0
    return dot / (nu * nv)

def semantic_lookup_cosine(embedding: List[float], scan_limit: int = 500, top_k: int = 3) -> List[Tuple[str, float, Dict[str, Any]]]:
    """
    Exact cosine similarity over cached question embeddings as fallback.
    Scans up to 'scan_limit' most recent keys for performance.
    """
    r = _get_client()
    keys = r.zrevrange(KEY_LRU, 0, max(0, scan_limit - 1))
    results: List[Tuple[str, float, Dict[str, Any]]] = []
    for k in keys:
        kd = k.decode()
        emb_b = r.hget(_item_key(kd), VECTOR_FIELD)
        if not emb_b:
            continue
        vec = _bytes_to_float32(emb_b)
        sim = _cosine(embedding, vec)
        payload_raw = r.hget(_item_key(kd), "payload")
        try:
            payload = json.loads(payload_raw.decode() if isinstance(payload_raw, (bytes, bytearray)) else payload_raw or "{}")
        except Exception:
            payload = {}
        results.append((kd, sim, payload))
    results.sort(key=lambda x: x[1], reverse=True)
    return results[:top_k]

def memory_metrics() -> Dict[str, Any]:
    r = _get_client()
    info = r.info("memory")
    # Values are integers (bytes)
    used = info.get("used_memory", 0)
    rss = info.get("used_memory_rss", 0)
    return {"used_memory_bytes": used, "used_memory_rss_bytes": rss}

def stats() -> Dict[str, Any]:
    r = _get_client()
    hits = int(r.get(KEY_STATS_HITS) or 0)
    misses = int(r.get(KEY_STATS_MISSES) or 0)
    evicts = int(r.get(KEY_STATS_EVICTIONS) or 0)
    gen = int(r.get(KEY_STATS_GENERATED) or 0)
    saved = float((r.get(KEY_STATS_SAVED_COST) or b"0").decode() if r.get(KEY_STATS_SAVED_COST) else 0.0)
    total = float((r.get(KEY_STATS_TOTAL_COST) or b"0").decode() if r.get(KEY_STATS_TOTAL_COST) else 0.0)
    pct = (saved / total * 100.0) if total > 0 else 0.0
    hit_rate = (hits / max(1, hits + misses)) if (hits + misses) > 0 else 0.0
    mem = memory_metrics()
    return {
        "hits": hits,
        "misses": misses,
        "hit_rate": hit_rate,
        "evictions": evicts,
        "generated": gen,
        "saved_cost_usd": saved,
        "total_cost_usd": total,
        "savings_pct": pct,
        "memory": mem
    }

def incr_hit():
    r = _get_client()
    r.incr(KEY_STATS_HITS)

def incr_generated(cost: float):
    r = _get_client()
    r.incr(KEY_STATS_GENERATED)
    # Track total cost as the cost incurred on generation
    r.set(KEY_STATS_TOTAL_COST, str(float((r.get(KEY_STATS_TOTAL_COST) or b"0").decode() if r.get(KEY_STATS_TOTAL_COST) else 0.0) + cost))

def add_saved_cost(cost: float):
    r = _get_client()
    r.set(KEY_STATS_SAVED_COST, str(float((r.get(KEY_STATS_SAVED_COST) or b"0").decode() if r.get(KEY_STATS_SAVED_COST) else 0.0) + cost))

def mark_hit(key: str):
    r = _get_client()
    ts = _now()
    pipe = r.pipeline(transaction=True)
    pipe.hincrby(_meta_key(key), "hits", 1)
    pipe.hset(_meta_key(key), "last_access", ts)
    pipe.hincrby(_item_key(key), "hits", 1)
    pipe.hset(_item_key(key), "last_access", ts)
    pipe.zadd(KEY_LRU, {key: ts})
    pipe.incr(KEY_STATS_HITS)
    pipe.execute()
    logger.info(f"cache hit (semantic): key={key}")

def alerts() -> List[str]:
    r = _get_client()
    s = stats()
    alerts: List[str] = []
    if s["hit_rate"] < 0.3 and (s["hits"] + s["misses"]) >= 50:
        alerts.append("Low cache hit rate")
    max_bytes = get_max_bytes()
    used = s["memory"]["used_memory_bytes"]
    if max_bytes and max_bytes > 0:
        if used / max_bytes > 0.9:
            alerts.append("Cache memory usage high")
    if s["evictions"] > 100:
        alerts.append("High eviction count")
    return alerts
