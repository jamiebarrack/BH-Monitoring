"""
Tracks which articles have already been seen so we never send duplicate alerts.
Uses a simple JSON file in the data/ directory.
"""
import json
import hashlib
import logging
import os
from datetime import datetime, timedelta

import config

logger = logging.getLogger(__name__)

# Keep seen article records for this many days before pruning
RETENTION_DAYS = 60


def _url_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def load() -> dict:
    if not os.path.exists(config.SEEN_ARTICLES_FILE):
        return {}
    try:
        with open(config.SEEN_ARTICLES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.warning("Could not load seen articles file: %s. Starting fresh.", e)
        return {}


def save(seen: dict) -> None:
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(config.SEEN_ARTICLES_FILE, "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=2)


def is_new(url: str, seen: dict) -> bool:
    return _url_key(url) not in seen


def mark_seen(url: str, title: str, seen: dict) -> None:
    seen[_url_key(url)] = {
        "title": title[:120],
        "url": url,
        "seen_at": datetime.utcnow().isoformat(),
    }


def prune_old(seen: dict) -> dict:
    cutoff = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
    pruned = {
        k: v
        for k, v in seen.items()
        if datetime.fromisoformat(v["seen_at"]) > cutoff
    }
    removed = len(seen) - len(pruned)
    if removed:
        logger.info("Pruned %d old entries from seen-articles store.", removed)
    return pruned
