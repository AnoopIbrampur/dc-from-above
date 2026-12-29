"""Polite HTTP: generic User-Agent, per-host throttle, every response cached on disk.

A cached response is returned without touching the network, so re-running a step never
re-downloads. Errors are raised, never retried around: if a server blocks us, we stop. The one
exception is "busy" (429, 503): we wait as long as it asks, a few times, then stop.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import requests

USER_AGENT = "dc-from-above/0.1 (research; https://github.com/AnoopIbrampur/dc-from-above)"
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "http"
MIN_INTERVAL_S = 1.0  # at most one request per second per host

_last_hit: dict[str, float] = {}
_turn = threading.Lock()  # threads take turns, so the interval holds across all of them
BUSY = (429, 503)
BUSY_TRIES = 6
_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


def cache_key(method: str, url: str, params: dict | None = None, body: object = None) -> str:
    """Stable key for a request: same method, URL, params and body -> same key."""
    p = urlencode(sorted((params or {}).items()), doseq=True)
    b = json.dumps(body, sort_keys=True) if body is not None else ""
    return hashlib.sha256(f"{method.upper()} {url}?{p}\n{b}".encode()).hexdigest()


def _throttle(host: str, interval: float) -> None:
    with _turn:
        wait = _last_hit.get(host, 0.0) + interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.monotonic()


def _busy_wait(retry_after: str | None, attempt: int) -> float:
    """Seconds to wait when a host says it is busy: what it asks for, or 5, 10, 20, ... seconds."""
    asked = float(retry_after) if retry_after and retry_after.isdigit() else 0.0
    return min(max(asked, 5.0 * 2**attempt), 120.0)


def fetch(
    url: str,
    params: dict | None = None,
    *,
    method: str = "GET",
    json_body: object = None,
    form: dict | None = None,
    files: dict[str, tuple[str, bytes]] | None = None,
    cache: bool = True,
    cache_dir: Path | None = None,
    timeout: float = 120,
    interval: float = MIN_INTERVAL_S,
) -> bytes:
    """Return the response body, from the disk cache when present."""
    cdir = cache_dir or CACHE_DIR
    body = json_body
    if files:
        body = {k: hashlib.sha256(v[1]).hexdigest() for k, v in files.items()}
    key = cache_key(method, url, {**(params or {}), **(form or {})}, body)
    path = cdir / key[:2] / key
    if cache and path.exists():
        return path.read_bytes()
    for attempt in range(BUSY_TRIES):
        _throttle(urlsplit(url).netloc, interval)
        r = _session.request(
            method, url, params=params, json=json_body, data=form, files=files, timeout=timeout
        )
        if r.status_code not in BUSY or attempt == BUSY_TRIES - 1:
            break
        time.sleep(_busy_wait(r.headers.get("Retry-After"), attempt))
    r.raise_for_status()
    if cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.replace(path)
    return r.content


def probe(url: str, n_bytes: int = 1024, timeout: float = 60) -> int:
    """Ranged GET of the first n_bytes (no cache). Returns the HTTP status (206 = works)."""
    _throttle(urlsplit(url).netloc, MIN_INTERVAL_S)
    r = _session.get(url, headers={"Range": f"bytes=0-{n_bytes - 1}"}, timeout=timeout)
    return r.status_code


def fetch_json(url: str, params: dict | None = None, **kw) -> dict:
    return json.loads(fetch(url, params, **kw))
