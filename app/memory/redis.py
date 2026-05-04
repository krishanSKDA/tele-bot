import os
import json
import redis
from dotenv import load_dotenv

load_dotenv()

# Connect to Redis
r = redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379"),
    decode_responses=True
)

# ── Session History Cache ─────────────────────────────────────

def cache_history(chat_id: int, history: list, ttl: int = 3600):
    """Save last N messages to Redis. TTL = 1 hour by default."""
    key = f"nova:history:{chat_id}"
    data = []
    for msg in history:
        data.append({
            "role": msg.__class__.__name__,  # HumanMessage or AIMessage
            "content": msg.content
        })
    r.setex(key, ttl, json.dumps(data))


def get_cached_history(chat_id: int) -> list:
    """Load history from Redis cache."""
    from langchain_core.messages import HumanMessage, AIMessage

    key = f"nova:history:{chat_id}"
    raw = r.get(key)

    if not raw:
        return []

    data = json.loads(raw)
    messages = []
    for item in data:
        if item["role"] == "HumanMessage":
            messages.append(HumanMessage(content=item["content"]))
        elif item["role"] == "AIMessage":
            messages.append(AIMessage(content=item["content"]))
    return messages


def clear_cached_history(chat_id: int):
    """Remove history cache for a user."""
    r.delete(f"nova:history:{chat_id}")


# ── Typing State ──────────────────────────────────────────────

def set_typing(chat_id: int):
    """Mark user as currently being processed."""
    r.setex(f"nova:typing:{chat_id}", 30, "1")


def is_typing(chat_id: int) -> bool:
    """Check if we're already processing a request for this user."""
    return r.exists(f"nova:typing:{chat_id}") == 1


def clear_typing(chat_id: int):
    """Clear typing state after response is sent."""
    r.delete(f"nova:typing:{chat_id}")


# ── Rate Limiting ─────────────────────────────────────────────

def is_rate_limited(chat_id: int, max_requests: int = 10, window: int = 60) -> bool:
    """Allow max 10 requests per 60 seconds per user."""
    key = f"nova:ratelimit:{chat_id}"
    count = r.get(key)

    if count is None:
        r.setex(key, window, 1)
        return False

    if int(count) >= max_requests:
        return True

    r.incr(key)
    return False


def get_rate_limit_ttl(chat_id: int) -> int:
    """Get seconds remaining until rate limit resets."""
    key = f"nova:ratelimit:{chat_id}"
    ttl = r.ttl(key)
    return max(ttl, 0)


# ── User State ────────────────────────────────────────────────

def set_user_state(chat_id: int, state: str):
    """Set current mode for a user e.g. 'search', 'weather'."""
    r.setex(f"nova:state:{chat_id}", 600, state)  # 10 min TTL


def get_user_state(chat_id: int) -> str:
    """Get current user state/mode."""
    return r.get(f"nova:state:{chat_id}") or "default"


def clear_user_state(chat_id: int):
    """Clear user state."""
    r.delete(f"nova:state:{chat_id}")


# ── Health Check ──────────────────────────────────────────────

def ping_redis() -> bool:
    """Check if Redis is connected."""
    try:
        return r.ping()
    except Exception:
        return False