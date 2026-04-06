"""Simple caching for API responses to reduce rate limit issues"""

import hashlib
import json
import time
from pathlib import Path
from typing import Optional, Dict, Any


class SimpleCache:
    """Simple file-based cache with TTL support."""

    def __init__(self, cache_dir: str = "cache", ttl: int = 3600):
        """
        Initialize cache.

        Args:
            cache_dir: Directory to store cache files
            ttl: Time-to-live in seconds (default: 1 hour)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl

    def _get_key(self, data: bytes) -> str:
        """Generate cache key from data."""
        return hashlib.md5(data).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        """
        Get cached value if exists and not expired.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found/expired
        """
        cache_file = self.cache_dir / f"{key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, 'r') as f:
                data = json.load(f)

            # Check if expired
            if time.time() - data['timestamp'] > self.ttl:
                cache_file.unlink()  # Delete expired cache
                return None

            return data['value']

        except Exception:
            return None

    def set(self, key: str, value: Any):
        """
        Store value in cache.

        Args:
            key: Cache key
            value: Value to cache (must be JSON serializable)
        """
        cache_file = self.cache_dir / f"{key}.json"

        try:
            with open(cache_file, 'w') as f:
                json.dump({
                    'value': value,
                    'timestamp': time.time()
                }, f)
        except Exception:
            pass  # Silently fail if can't cache

    def clear(self):
        """Clear all cache files."""
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()


# Global icon caption cache
_icon_cache = None


def get_icon_cache(ttl: int = 3600) -> SimpleCache:
    """Get or create global icon caption cache."""
    global _icon_cache
    if _icon_cache is None:
        _icon_cache = SimpleCache(cache_dir="cache/icons", ttl=ttl)
    return _icon_cache
