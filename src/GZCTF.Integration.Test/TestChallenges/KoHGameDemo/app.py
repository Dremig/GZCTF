#!/usr/bin/env python3
"""Minimal trusted KoH Game backend for local integration testing."""

from __future__ import annotations

import html
import json
import os
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_BASE = os.environ.get("GZCTF_KOH_API_BASE", "").rstrip("/")
REPORTER_TOKEN = os.environ.get("GZCTF_KOH_REPORTER_TOKEN", "")
RESULT_TYPE = os.environ.get("GZCTF_KOH_RESULT_TYPE", "score").lower()
SETTLEMENT = os.environ.get("GZCTF_KOH_SETTLEMENT", "Snapshot")
POINTS_PER_SUBMIT = int(os.environ.get("DEMO_POINTS_PER_SUBMIT", "10"))
DATA_DIR = Path(os.environ.get("GZCTF_KOH_DATA_DIR", "/koh/data"))
STATE_FILE = DATA_DIR / "state.json"
HTTP_PORT = int(os.environ.get("PORT", "8080"))
MAX_BODY = 64 * 1024

STATE_LOCK = threading.Lock()


class ApiFailure(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def default_state() -> dict[str, Any]:
    return {
        "revision": 0,
        "scores": {},
        "teams": {},
        "pending": None,
        "lastResult": None,
    }


def load_state() -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not STATE_FILE.exists():
        return default_state()

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    for key, value in default_state().items():
        state.setdefault(key, value)
    return state


def save_state(state: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = STATE_FILE.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(state, stream, ensure_ascii=True, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, STATE_FILE)


def platform_request(method: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    if not API_BASE or not REPORTER_TOKEN:
        raise ApiFailure(500, "demo_not_configured", "KoH API environment is not configured")

    request = Request(
        f"{API_BASE}{path}",
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        method=method,
        headers={
            "Authorization": f"Bearer {REPORTER_TOKEN}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {}

        data = parsed.get("data") or {}
        code = data.get("code") or f"http_{error.code}"
        message = parsed.get("title") or error.reason or "Platform request failed"
        raise ApiFailure(error.code, code, message) from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ApiFailure(502, "platform_unreachable", str(error)) from error


def verify_team(team_token: str) -> dict[str, Any]:
    return platform_request("POST", "/verify-team", {"teamToken": team_token})


def submit_snapshot(revision: int, results: list[dict[str, Any]]) -> dict[str, Any]:
    return platform_request(
        "PUT",
        "/results/main",
        {"revision": revision, "results": results},
    )


def snapshot_results(state: dict[str, Any]) -> list[dict[str, Any]]:
    scores = state["scores"]
    return [
        {"participationId": int(participation_id), "score": score}
        for participation_id, score in sorted(scores.items(), key=lambda item: int(item[0]))
    ]


def flush_pending_locked(state: dict[str, Any]) -> dict[str, Any] | None:
    pending = state.get("pending")
    if not pending:
        return None

    result = submit_snapshot(pending["revision"], pending["results"])
    state["pending"] = None
    state["lastResult"] = {
        "revision": pending["revision"],
        "status": result.get("status", "accepted"),
        "acceptedAt": int(time.time() * 1000),
    }
    save_state(state)
    return result


def process_submission(team_token: str) -> dict[str, Any]:
    with STATE_LOCK:
        state = load_state()

        # Confirm an older pending request before creating another revision.
        if state.get("pending"):
            flush_pending_locked(state)

        identity = verify_team(team_token)
        participation_id = int(identity["participationId"])
        current_score = int(state["scores"].get(str(participation_id), 0))
        new_score = current_score + POINTS_PER_SUBMIT
        revision = int(state["revision"]) + 1

        state["scores"][str(participation_id)] = new_score
        state["teams"][str(participation_id)] = {
            "participationId": participation_id,
            "teamId": int(identity["teamId"]),
            "teamName": identity["teamName"],
            "divisionId": identity.get("divisionId"),
        }
        state["revision"] = revision
        state["pending"] = {
            "revision": revision,
            "results": snapshot_results(state),
        }
        save_state(state)

        try:
            report = submit_snapshot(revision, state["pending"]["results"])
        except ApiFailure as error:
            state["lastResult"] = {
                "revision": revision,
                "status": "pending",
                "code": error.code,
                "message": error.message,
                "at": int(time.time() * 1000),
            }
            save_state(state)
            raise

        state["pending"] = None
        state["lastResult"] = {
            "revision": revision,
            "status": report.get("status", "accepted"),
            "acceptedAt": int(time.time() * 1000),
        }
        save_state(state)

        return {
            "ok": True,
            "participationId": participation_id,
            "teamName": identity["teamName"],
            "score": new_score,
            "revision": revision,
            "status": state["lastResult"]["status"],
        }


def public_state() -> dict[str, Any]:
    with STATE_LOCK:
        state = load_state()
        teams = state["teams"]
        rows = []
        for participation_id, score in state["scores"].items():
            team = teams.get(participation_id, {})
            rows.append(
                {
                    "participationId": int(participation_id),
                    "teamName": team.get("teamName", "Unknown"),
                    "score": score,
                }
            )

        return {
            "configured": bool(API_BASE and REPORTER_TOKEN),
            "resultType": RESULT_TYPE,
            "settlement": SETTLEMENT,
            "pointsPerSubmit": POINTS_PER_SUBMIT,
            "revision": state["revision"],
            "pending": state["pending"] is not None,
            "lastResult": state["lastResult"],
            "scores": sorted(rows, key=lambda row: (-row["score"], row["participationId"])),
        }


def retry_loop() -> None:
    while True:
        time.sleep(10)
        try:
            with STATE_LOCK:
                state = load_state()
                if state.get("pending"):
                    flush_pending_locked(state)
        except Exception as error:  # Keep retrying after transient platform failures.
            print(f"pending report retry failed: {error}", flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "KoHGameDemo/1.0"

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format_string % args}", flush=True)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self.send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if self.path == "/api/status":
            self.send_json(HTTPStatus.OK, public_state())
            return
        if self.path in ("/", "/index.html"):
            self.send_html(index_html())
            return
        self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/api/submit":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ApiFailure(400, "invalid_request", "A JSON body is required")

            payload = json.loads(self.rfile.read(length))
            team_token = payload.get("teamToken", "")
            if not isinstance(team_token, str) or not team_token.strip():
                raise ApiFailure(400, "invalid_request", "teamToken is required")

            self.send_json(HTTPStatus.OK, process_submission(team_token.strip()))
        except json.JSONDecodeError:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid JSON"})
        except ApiFailure as error:
            self.send_json(
                error.status,
                {
                    "error": error.message,
                    "code": error.code,
                    "status": error.status,
                },
            )
        except Exception as error:
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})

    def send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, document: str) -> None:
        body = document.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def index_html() -> str:
    status = public_state()
    config = html.escape(
        f"{status['resultType']} / {status['settlement']} / +{status['pointsPerSubmit']} per submit"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>KoH Game Reporter Test</title>
  <style>
    body {{ font: 15px/1.45 system-ui, sans-serif; max-width: 760px; margin: 40px auto; padding: 0 20px; color: #17202a; }}
    form, section {{ border: 1px solid #d8dee4; padding: 18px; margin: 16px 0; }}
    input, button {{ font: inherit; padding: 9px 11px; }}
    input {{ width: min(100%, 520px); box-sizing: border-box; }}
    button {{ cursor: pointer; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #e7ebef; }}
    code, .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .muted {{ color: #667085; }}
    .error {{ color: #b42318; }}
    .ok {{ color: #067647; }}
  </style>
</head>
<body>
  <h1>KoH Game Reporter Test</h1>
  <p class="mono">{config}</p>
  <form id="submit-form">
    <label for="token">Team participation token</label><br><br>
    <input id="token" name="token" type="password" autocomplete="off" required>
    <button type="submit">Verify and add points</button>
  </form>
  <p id="result" class="muted"></p>
  <section>
    <h2>Current snapshot</h2>
    <p id="summary" class="muted"></p>
    <table>
      <thead><tr><th>Participation</th><th>Team</th><th>Score</th></tr></thead>
      <tbody id="scores"></tbody>
    </table>
  </section>
  <script>
    const form = document.querySelector('#submit-form');
    const token = document.querySelector('#token');
    const result = document.querySelector('#result');
    const summary = document.querySelector('#summary');
    const scores = document.querySelector('#scores');

    async function refresh() {{
      const response = await fetch('/api/status', {{ cache: 'no-store' }});
      const data = await response.json();
      summary.textContent = `revision=${{data.revision}}, pending=${{data.pending}}, configured=${{data.configured}}`;
      scores.replaceChildren();
      for (const row of data.scores) {{
        const tr = document.createElement('tr');
        for (const value of [row.participationId, row.teamName, row.score]) {{
          const td = document.createElement('td');
          td.textContent = value;
          tr.appendChild(td);
        }}
        scores.appendChild(tr);
      }}
    }}

    form.addEventListener('submit', async (event) => {{
      event.preventDefault();
      result.className = 'muted';
      result.textContent = 'Verifying and reporting...';
      const response = await fetch('/api/submit', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ teamToken: token.value }})
      }});
      const data = await response.json();
      if (response.ok) {{
        result.className = 'ok';
        result.textContent = `${{data.teamName}}: ${{data.score}} points, revision ${{data.revision}}, ${{data.status}}`;
        token.value = '';
      }} else {{
        result.className = 'error';
        result.textContent = `${{data.code || 'error'}}: ${{data.error}}`;
      }}
      await refresh();
    }});

    refresh();
    setInterval(refresh, 3000);
  </script>
</body>
</html>"""


if __name__ == "__main__":
    threading.Thread(target=retry_loop, daemon=True).start()
    print(f"listening on :{HTTP_PORT}; API base configured={bool(API_BASE)}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler).serve_forever()
