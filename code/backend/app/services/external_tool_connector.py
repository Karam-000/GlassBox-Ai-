# app/services/external_tool_connector.py
"""
External Tool Connector — resilient HTTP client for registered REST API tools.

Features:
- Circuit breaker pattern (3 failures → 60s cooldown → half-open test)
- Exponential backoff retry (up to 2 retries with 1s, 2s delays)
- Request deduplication (single-flight for identical concurrent calls)
- GET response caching via Redis
- Dynamic JSON template mapping for POST/PUT payloads
- Structured fallback responses (never returns raw errors to LLM)
- Redis failure queue for background retry of failed requests
"""
import time
import json
import hashlib
import asyncio
import aiohttp
import logging
from urllib.parse import urlparse, urlencode
from app.models.rag_components import ExternalTool
from app.services import cache_service as cache
from app.core.ssrf import assert_url_is_safe, UnsafeURLError

logger = logging.getLogger("tool_connector")

# ---------------------------------------------------------------------------
# Circuit Breaker
# ---------------------------------------------------------------------------

class CircuitBreaker:
    def __init__(self, failure_threshold=3, recovery_timeout=60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failures = {}
        self.opened_at = {}

    def is_open(self, tool_id: str) -> bool:
        if tool_id in self.opened_at:
            if time.time() - self.opened_at[tool_id] > self.recovery_timeout:
                # Half-open state: allow a test request
                del self.opened_at[tool_id]
                self.failures[tool_id] = 0
                return False
            return True
        return False

    def record_failure(self, tool_id: str):
        self.failures[tool_id] = self.failures.get(tool_id, 0) + 1
        if self.failures[tool_id] >= self.failure_threshold:
            self.opened_at[tool_id] = time.time()
            logger.warning(f"CIRCUIT BREAKER OPENED for tool {tool_id}")

    def record_success(self, tool_id: str):
        self.failures[tool_id] = 0
        if tool_id in self.opened_at:
            del self.opened_at[tool_id]

cb = CircuitBreaker()

# Request Deduplication Registry
_pending_requests = {}

# ---------------------------------------------------------------------------
# Main entry-point
# ---------------------------------------------------------------------------

async def execute_tool_robust(tool: ExternalTool, params: dict) -> dict:
    start_time = time.time()
    tool_id = str(tool.id)

    # 1. Circuit Breaker Check
    if cb.is_open(tool_id):
        return _build_fallback(tool.name, "Service Unavailable (Circuit Breaker Open)", params, start_time)

    # 2. Prepare Request
    method = (tool.method or "GET").upper()
    url, final_params = _prepare_request(tool, params)

    # SSRF guard at execution time — a tool may have been registered before
    # its target resolved to an internal address.
    try:
        assert_url_is_safe(url)
    except UnsafeURLError as e:
        return _build_fallback(tool.name, f"Blocked unsafe URL: {e}", params, start_time)
    
    # 3. Cache Check (Only for GET requests)
    req_hash = hashlib.md5(f"{method}:{url}:{json.dumps(final_params, sort_keys=True)}".encode()).hexdigest()
    cache_key = f"tool_cache:{req_hash}"
    
    if method == "GET":
        cached_result = cache.get(cache_key)
        if cached_result:
            logger.info(f"Tool Cache Hit: {tool.name}")
            return _build_response(tool.name, 200, cached_result["data"], final_params, start_time, cached=True)

    # 4. Request Deduplication (Single-Flight)
    if req_hash in _pending_requests:
        logger.info(f"Deduplicating tool call: {tool.name}")
        data, status = await _pending_requests[req_hash]
        return _build_response(tool.name, status, data, final_params, start_time)

    # 5. Execution with Retries & Exponential Backoff
    future = asyncio.Future()
    _pending_requests[req_hash] = future

    max_retries = 2
    base_delay = 1.0
    
    data, status = None, 500
    try:
        for attempt in range(max_retries + 1):
            try:
                async with aiohttp.ClientSession() as session:
                    if method == "GET":
                        async with session.get(url, headers=tool.headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                            status = resp.status
                            data = await resp.text()
                    else:
                        async with session.request(method, url, json=final_params, headers=tool.headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                            status = resp.status
                            data = await resp.text()
                
                if status < 400:
                    cb.record_success(tool_id)
                    if method == "GET":
                        cache.set(cache_key, {"data": data[:3000]})  # Cache successful GETs
                    break  # Success, exit retry loop
                else:
                    raise Exception(f"HTTP {status}: {data[:100]}")
                    
            except Exception as e:
                if attempt == max_retries:
                    cb.record_failure(tool_id)
                    error_msg = str(e)
                    # Log failure to Redis queue for later retry
                    _log_failure_to_queue(tool_id, tool.name, params, error_msg)
                    return _build_fallback(tool.name, error_msg, params, start_time)
                else:
                    await asyncio.sleep(base_delay * (2 ** attempt))  # Exponential backoff
    finally:
        safe_data = data[:3000] if data else "Execution Failed"
        if not future.done():
            future.set_result((safe_data, status))
        _pending_requests.pop(req_hash, None)

    return _build_response(tool.name, status, data[:3000], final_params, start_time)


# ---------------------------------------------------------------------------
# Request preparation with dynamic JSON template mapping
# ---------------------------------------------------------------------------

def _prepare_request(tool: ExternalTool, params: dict):
    url = tool.url.strip()
    method = (tool.method or "GET").upper()
    # Copy so we never mutate the persisted ORM JSON column in place.
    final_params = dict(tool.parameters or {})
    final_params.update(params)
    
    # URL path-parameter substitution (e.g. /api/{city} -> /api/London)
    resolved_params = {}
    for k, v in final_params.items():
        if v is not None and f"{{{k}}}" in url:
            url = url.replace(f"{{{k}}}", str(v))
            resolved_params[k] = v

    if method == "GET":
        q = {k: v for k, v in final_params.items() if k not in resolved_params}
        if q:
            sep = "&" if urlparse(url).query else "?"
            url = url + sep + urlencode(q)
    elif method in ("POST", "PUT") and getattr(tool, "sample_json_template", None):
        # Dynamic JSON Template Mapping:
        # Parse the sample_json_template and map incoming params into
        # matching keys within the nested JSON structure.
        try:
            template = json.loads(tool.sample_json_template)
            final_params = _map_params_to_template(template, final_params)
        except (json.JSONDecodeError, TypeError) as e:
            logger.warning(f"Invalid sample_json_template for tool {tool.name}: {e}")
            # Fall through — use flat final_params as payload
            
    return url, final_params


def _map_params_to_template(template: dict, params: dict) -> dict:
    """
    Recursively walk the JSON template and replace leaf values with
    matching keys from `params`. Unmatched template keys keep their
    default values; extra params are merged at the top level.
    """
    result = {}
    matched_keys = set()

    def _walk(node, path_prefix=""):
        if isinstance(node, dict):
            out = {}
            for k, v in node.items():
                out[k] = _walk(v, f"{path_prefix}.{k}" if path_prefix else k)
            return out
        elif isinstance(node, list):
            return [_walk(item, path_prefix) for item in node]
        else:
            # Leaf value — check if we have a matching param by the leaf key name
            leaf_key = path_prefix.split(".")[-1] if path_prefix else ""
            if leaf_key in params:
                matched_keys.add(leaf_key)
                return params[leaf_key]
            return node  # Keep template default

    result = _walk(template)

    # Merge any extra params that didn't map into the template at top level
    for k, v in params.items():
        if k not in matched_keys and k not in result:
            result[k] = v

    return result


# ---------------------------------------------------------------------------
# Structured fallback response (prevents downstream crashes)
# ---------------------------------------------------------------------------

def _build_fallback(name: str, error_message: str, params: dict, start_time: float) -> dict:
    """Return a safe, structured JSON response instead of raw error strings."""
    return {
        "name": name,
        "status": 502,
        "data": {
            "error": True,
            "message": str(error_message)[:500],
            "tool": name,
            "fallback": True
        },
        "params": params,
        "cached": False,
        "latency_ms": int((time.time() - start_time) * 1000)
    }


def _build_response(name, status, data, params, start_time, cached=False):
    return {
        "name": name,
        "status": status,
        "data": data,
        "params": params,
        "cached": cached,
        "latency_ms": int((time.time() - start_time) * 1000)
    }


# ---------------------------------------------------------------------------
# Redis failure queue for later retry
# ---------------------------------------------------------------------------

def _log_failure_to_queue(tool_id: str, tool_name: str, params: dict, error_message: str):
    """
    Push the failed request context into a Redis list so a background
    worker can pick it up and retry later.
    Key pattern: failed_tool_queue:{tool_id}:{timestamp}
    """
    try:
        ts = int(time.time())
        queue_key = f"failed_tool_queue:{tool_id}:{ts}"
        payload = {
            "tool_id": tool_id,
            "tool_name": tool_name,
            "params": params,
            "error": str(error_message)[:500],
            "failed_at": ts
        }
        cache.set(queue_key, payload)
        logger.info(f"Logged tool failure to queue: {queue_key}")
    except Exception as e:
        # Cache itself might be down — log but don't crash
        logger.error(f"Failed to log tool failure to Redis queue: {e}")