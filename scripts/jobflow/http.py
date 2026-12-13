"""Polite HTTP: one identifiable User-Agent, a pause between calls, and an on-disk cache.

Several job boards ask clients not to poll often (Remotive: at most a few calls a
day; Jobicy: at most once an hour). The cache makes repeated runs free.
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "cv-builder-2026-job-search/1.0 (personal job search; low volume)"


class HttpClient:
    def __init__(self, cache_dir: Path, pause_seconds: float = 2.0, offline: bool = False):
        self.cache_dir = Path(cache_dir)
        self.pause_seconds = pause_seconds
        self.offline = offline
        self._last_call = {}

    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".cache")

    def get_text(self, url: str, params: dict = None, ttl_hours: float = 1.0, headers: dict = None) -> str:
        if params:
            url = f"{url}{'&' if '?' in url else '?'}{urllib.parse.urlencode(params, doseq=True)}"
        cache = self._cache_path(url)
        if cache.exists() and (self.offline or time.time() - cache.stat().st_mtime < ttl_hours * 3600):
            return cache.read_text(encoding="utf-8")
        if self.offline:
            raise RuntimeError(f"offline mode and no cached copy of {url}")

        host = urllib.parse.urlsplit(url).netloc
        wait = self.pause_seconds - (time.time() - self._last_call.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*", **(headers or {})})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read().decode("utf-8", errors="replace")
        finally:
            self._last_call[host] = time.time()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(body, encoding="utf-8")
        return body

    def get_json(self, url: str, params: dict = None, ttl_hours: float = 1.0, headers: dict = None):
        return json.loads(self.get_text(url, params, ttl_hours, headers))


def env(name: str) -> str:
    return os.environ.get(name, "").strip()
