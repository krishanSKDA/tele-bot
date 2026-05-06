import os
import json
import redis
from dotenv import load_dotenv

load_dotenv()

r = redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379"),
    decode_responses=True
)

# ── History Cache ─────────────────────────────────────────────

def cache_history(chat_id: int, history: list, ttl: int = 3600):
    key  = f"nova:history:{chat_id}"
    data = [{"role": m.__class__.__name__, "content": m.content} for m in history]
    r.setex(key, ttl, json.dumps(data))


def get_cached_history(chat_id: int) -> list:
    from langchain_core.messages import HumanMessage, AIMessage
    raw = r.get(f"nova:history:{chat_id}")
    if not raw:
        return []
    messages = []
    for item in json.loads(raw):
        if item["role"] == "HumanMessage":
            messages.append(HumanMessage(content=item["content"]))
        elif item["role"] == "AIMessage":
            messages.append(AIMessage(content=item["content"]))
    return messages


def clear_cached_history(chat_id: int):
    r.delete(f"nova:history:{chat_id}")


# ── Typing State ──────────────────────────────────────────────

def set_typing(chat_id: int):
    r.setex(f"nova:typing:{chat_id}", 30, "1")

def is_typing(chat_id: int) -> bool:
    return r.exists(f"nova:typing:{chat_id}") == 1

def clear_typing(chat_id: int):
    r.delete(f"nova:typing:{chat_id}")


# ── Rate Limiting ─────────────────────────────────────────────

def is_rate_limited(chat_id: int, max_requests: int = 10, window: int = 60) -> bool:
    key   = f"nova:ratelimit:{chat_id}"
    count = r.get(key)
    if count is None:
        r.setex(key, window, 1)
        return False
    if int(count) >= max_requests:
        return True
    r.incr(key)
    return False


def get_rate_limit_ttl(chat_id: int) -> int:
    return max(r.ttl(f"nova:ratelimit:{chat_id}"), 0)


# ── User State ────────────────────────────────────────────────

def set_user_state(chat_id: int, state: str):
    r.setex(f"nova:state:{chat_id}", 600, state)

def get_user_state(chat_id: int) -> str:
    return r.get(f"nova:state:{chat_id}") or "default"

def clear_user_state(chat_id: int):
    r.delete(f"nova:state:{chat_id}")


# ── Profile Cache ─────────────────────────────────────────────  ✅ L3

def cache_profile(chat_id: int, profile: dict, ttl: int = 86400):
    """Cache user profile for 24 hours."""
    r.setex(f"nova:profile:{chat_id}", ttl, json.dumps(profile))


def get_cached_profile(chat_id: int) -> dict:
    """Get profile from cache."""
    raw = r.get(f"nova:profile:{chat_id}")
    return json.loads(raw) if raw else {}


def clear_cached_profile(chat_id: int):
    r.delete(f"nova:profile:{chat_id}")


# ── Health Check ──────────────────────────────────────────────

def ping_redis() -> bool:
    try:
        return r.ping()
    except Exception:
        return False