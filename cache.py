from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Optional

_memory: Dict[str, Dict[str, Any]] = {}
_redis = None


def cache_key(query: str, profile: Dict) -> str:
    value = json.dumps([query.lower().strip(), profile], sort_keys=True)
    return "nutrigraph:" + hashlib.sha256(value.encode()).hexdigest()


def _client():
    global _redis
    if _redis is None and os.getenv("REDIS_URL"):
        try:
            import redis

            _redis = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
            _redis.ping()
        except Exception:
            _redis = False
    return _redis


def get(key: str) -> Optional[Dict]:
    client = _client()
    if client:
        value = client.get(key)
        return json.loads(value) if value else None
    return _memory.get(key)


def set(key: str, value: Dict) -> None:
    client = _client()
    if client:
        client.setex(key, int(os.getenv("CACHE_TTL_SECONDS", "3600")), json.dumps(value))
    else:
        _memory[key] = value


def backend() -> str:
    return "redis" if _client() else "memory"


def clear() -> None:
    _memory.clear()
