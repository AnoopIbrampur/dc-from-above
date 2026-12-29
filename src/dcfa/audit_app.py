"""The blind audit page (Amendment 4), served on this computer only.

    python -m dcfa.audit_app            # then open http://localhost:8140

Every answer is saved at once to data/labels/audit_answers.json, so the audit can stop and resume. The page
never receives a site ID, a first label or a note until every blind answer is in and closed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rasterio.errors import RasterioError

from dcfa import audit, audit_views, geo

ANSWERS = geo.ROOT / "data" / "labels" / "audit_answers.json"
PAGE = Path(__file__).with_name("audit_page.html")
EXAMPLES = geo.ROOT / "data" / "cache" / "tell_chips"
EXAMPLE_IDS = ("R0089", "R0019", "R0070", "R0003")  # Loudoun training sites, never test sites
PORT = 8140
LABELS = ("dc", "warehouse", "other", "not_sure")
TELLS = ("cooling", "generators", "substation", "no_docks")
MIN_TELLS = 2
RECORDS = re.compile(r"DEQ|permit|\b[TS]\d{4}\b|Phase \d", re.IGNORECASE)  # public records and site IDs


class BadAnswer(ValueError):
    pass


def shown_note(note: str) -> str:
    """The first note without the parts that cite public records, which §3.3 keeps apart from the label."""
    note = re.sub(r"\s*\(([^)]*)\)", lambda m: "" if RECORDS.search(m[1]) else m[0], note)
    return "; ".join(p.strip() for p in note.split(";") if p.strip() and not RECORDS.search(p))


def needs_second_look(first: str, blind: str) -> bool:
    """Only differences that can change the main result: data center or not, or a site left out of scoring."""
    return blind != "not_sure" and blind != first and (first == "cant_tell" or "dc" in (first, blind))


class Audit:
    """The audit's state. Sites are known to the page only by their place in the shuffled order."""

    def __init__(self, sites: list[dict], store: Path):
        self.sites, self.store, self.lock = sites, store, threading.Lock()
        self.data = {"started": None, "blind_closed": None, "blind": {}, "final": {}}
        if store.exists():
            self.data = json.loads(store.read_text())
            unknown = set(self.data["blind"]) - {s["site_id"] for s in sites}
            if unknown:
                raise BadAnswer(f"the saved answers name sites that are not in this audit: {sorted(unknown)[:3]}")

    # --- what is left ---------------------------------------------------------

    def differs(self) -> list[int]:
        """Places of the sites that come back for a second look."""
        blind = self.data["blind"]
        return [n for n, s in enumerate(self.sites) if s["site_id"] in blind
                and needs_second_look(s["label"], blind[s["site_id"]]["label"])]

    def stage(self) -> str:
        if not self.data["started"]:
            return "intro"
        if not self.data["blind_closed"]:
            return "blind" if len(self.data["blind"]) < len(self.sites) else "closing"
        left = [n for n in self.differs() if self.sites[n]["site_id"] not in self.data["final"]]
        return "second" if left else "done"

    def state(self) -> dict:
        stage = self.stage()
        out = {"stage": stage, "total": len(self.sites), "done": len(self.data["blind"])}
        if stage == "blind":
            left = [n for n, s in enumerate(self.sites) if s["site_id"] not in self.data["blind"]]
            out |= {"item": self._item(left[0]), "next": self._item(left[1]) if len(left) > 1 else None}
        elif stage == "closing":
            out["unsure"] = sum(a["label"] == "not_sure" for a in self.data["blind"].values())
            out["again"] = len(self.differs())
        elif stage in ("second", "done"):
            every = self.differs()
            left = [n for n in every if self.sites[n]["site_id"] not in self.data["final"]]
            out |= {"total": len(every), "done": len(every) - len(left)}
            if left:
                s = self.sites[left[0]]
                mine = self.data["blind"][s["site_id"]]
                out |= {"item": self._item(left[0]), "next": self._item(left[1]) if len(left) > 1 else None,
                        "first": {"label": s["label"], "note": shown_note(s["note"])}, "mine": mine}
        return out

    def _item(self, n: int) -> dict:
        s = self.sites[n]
        x0, y0, x1, y1 = s["geom"].bounds
        fits = s["kind"] == "outline" and max(x1 - x0, y1 - y0) <= audit.MAX_SPAN_M - 80
        return {"n": n, "kind": s["kind"], "view": "close" if fits else "whole"}

    # --- changes --------------------------------------------------------------

    def start(self) -> None:
        with self.lock:
            self.data["started"] = self.data["started"] or _now()
            self._save()

    def answer(self, n, label, tells) -> None:
        with self.lock:
            stage = self.stage()
            if stage not in ("blind", "second") or self.state()["item"]["n"] != n:
                raise BadAnswer("that is not the site being asked about")
            if label not in LABELS or not isinstance(tells, list) or not set(tells) <= set(TELLS):
                raise BadAnswer("unknown answer")
            tells = [t for t in TELLS if t in tells]
            if label == "dc" and len(tells) < MIN_TELLS:
                raise BadAnswer("a data center needs at least two signs")
            where = self.data["blind" if stage == "blind" else "final"]
            where[self.sites[n]["site_id"]] = {"label": label, "tells": tells if label == "dc" else [], "at": _now()}
            self._save()

    def undo(self) -> None:
        """Take back the last answer. Blind answers are fixed once the first labels have been shown."""
        with self.lock:
            stage = self.stage()
            where = self.data["blind"] if stage in ("blind", "closing") else self.data["final"]
            if where:
                where.popitem()
                self._save()

    def close_blind(self) -> None:
        with self.lock:
            if self.stage() != "closing":
                raise BadAnswer("some sites have no answer yet")
            self.data["blind_closed"] = _now()
            self._save()

    def _save(self) -> None:
        tmp = self.store.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1) + "\n")
        os.replace(tmp, self.store)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def handler(audit_state: Audit, port: int):
    hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code: int, body: bytes, kind: str, cache: str = "no-store") -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data: dict, code: int = 200) -> None:
            self._send(code, json.dumps(data).encode(), "application/json")

        def _local(self) -> bool:
            origin = self.headers.get("Origin")
            ok = self.headers.get("Host") in hosts and (origin is None or urlparse(origin).netloc in hosts)
            if not ok:
                self._json({"error": "this page is only for this computer"}, 403)
            return ok

        def do_GET(self):
            if not self._local():
                return
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/":
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/state":
                self._json(audit_state.state())
            elif url.path == "/example" and q.get("i", "").isdigit() and int(q["i"]) < len(EXAMPLE_IDS):
                self._image(EXAMPLES / f"{EXAMPLE_IDS[int(q['i'])]}.png", "image/png")
            elif (url.path == "/photo" and q.get("view") in audit_views.VIEWS and q.get("n", "").isdigit()
                  and int(q["n"]) < len(audit_state.sites)):
                try:
                    self._image(audit_views.render(audit_state.sites[int(q["n"])], q["view"]), "image/jpeg")
                except (OSError, RuntimeError, ValueError, RasterioError) as err:
                    # the photo service being down must not end the audit
                    print("photo failed:", type(err).__name__, err)
                    self._json({"error": "no photo"}, 502)
            else:
                self._json({"error": "not found"}, 404)

        def _image(self, file: Path | None, kind: str) -> None:
            if file is None or not file.exists():
                return self._json({"error": "no photo"}, 404)
            self._send(200, file.read_bytes(), kind, "private, max-age=3600")

        def do_POST(self):
            if not self._local():
                return
            try:
                if self.headers.get("Content-Type") != "application/json":
                    raise BadAnswer("expected JSON")
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000)) or b"{}")
                if self.path == "/answer":
                    audit_state.answer(body.get("n"), body.get("label"), body.get("tells", []))
                elif self.path in ("/start", "/undo", "/close"):
                    {"/start": audit_state.start, "/undo": audit_state.undo, "/close": audit_state.close_blind}[self.path]()
                else:
                    return self._json({"error": "not found"}, 404)
            except (BadAnswer, json.JSONDecodeError, AttributeError, TypeError) as err:
                return self._json({"error": str(err)}, 400)
            self._json(audit_state.state())

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--answers", type=Path, default=ANSWERS)
    args = ap.parse_args()
    state = Audit(audit_views.sites(), args.answers)
    print(f"audit page: http://localhost:{args.port}   answers: {args.answers}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), handler(state, args.port)).serve_forever()


if __name__ == "__main__":
    main()
