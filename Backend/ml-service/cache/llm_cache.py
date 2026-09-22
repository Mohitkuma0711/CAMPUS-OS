import hashlib
import json
import sqlite3
import time
from pathlib import Path

_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "llm_cache.db"

_DEFAULT_TTL = 604800  # 7 days in seconds

_TASK_TTL = {
    "title_skill_suggestions": 604800,  # 7 days - low-variance, frequently repeated
    "resume_feedback": 0,  # no caching - unique per user/resume
    "ats_check": 0,
    "mock_interview_feedback": 0,
    "improve_resume": 0,
    "test_generator": 0,
}


def _ensure_db():
    _CACHE_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(_CACHE_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS llm_cache (
        cache_key TEXT PRIMARY KEY,
        response TEXT NOT NULL,
        created_at REAL NOT NULL,
        model TEXT,
        task TEXT
        )"""
    )
    conn.commit()
    return conn


def _make_key(prompt, model, prompt_version):
    raw = f"{prompt_version}:{model}:{prompt}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get_cached(prompt, model, prompt_version, ttl_seconds=None, task=None):
    """Return cached response if present and not expired, else None."""
    ttl = ttl_seconds if ttl_seconds is not None else _TASK_TTL.get(task, _DEFAULT_TTL)
    if ttl <= 0:
        return None

    key = _make_key(prompt, model, prompt_version)
    conn = _ensure_db()
    row = conn.execute(
        "SELECT response, created_at FROM llm_cache WHERE cache_key = ?", (key,)
    ).fetchone()
    conn.close()

    if row is None:
        return None

    response_text, created_at = row
    if time.time() - created_at > ttl:
        return None

    return response_text


def set_cached(prompt, model, response, prompt_version, task=None):
    """Store or overwrite a cached LLM response."""
    key = _make_key(prompt, model, prompt_version)
    response_text = response if isinstance(response, str) else json.dumps(response)
    conn = _ensure_db()
    conn.execute(
        "INSERT OR REPLACE INTO llm_cache (cache_key, response, created_at, model, task) VALUES (?, ?, ?, ?, ?)",
        (key, response_text, time.time(), model, task),
    )
    conn.commit()
    conn.close()


def get_task_ttl(task):
    """Return the TTL configured for a given task type."""
    return _TASK_TTL.get(task, _DEFAULT_TTL)


def cache_stats():
    """Return per-task cache statistics."""
    conn = _ensure_db()
    rows = conn.execute(
        "SELECT task, COUNT(*) FROM llm_cache GROUP BY task"
    ).fetchall()
    conn.close()
    return {task: count for task, count in rows}
