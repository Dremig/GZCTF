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
RESULT_TYPE = os.environ.get("GZCTF_KOH_RESULT_TYPE", "rank").lower()
SETTLEMENT = os.environ.get("GZCTF_KOH_SETTLEMENT", "RoundSum")
POINTS_PER_SUBMIT = int(os.environ.get("DEMO_POINTS_PER_SUBMIT", "10"))
AUTO_REPORT_INTERVAL = int(os.environ.get("DEMO_AUTO_REPORT_SECONDS", "60"))
DATA_DIR = Path(os.environ.get("GZCTF_KOH_DATA_DIR", "/koh/data"))
STATE_FILE = DATA_DIR / "state.json"
MARKER_FILE = Path("/koh/king")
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
        "reportedScores": {},
        "teams": {},
        "events": [],
        "round": 0,
        "autoReports": 0,
        "lastAutoAt": None,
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


def submit_results(round_id: str, revision: int, results: list[dict[str, Any]]) -> dict[str, Any]:
    return platform_request(
        "PUT",
        f"/results/{round_id}",
        {"revision": revision, "results": results},
    )


def rank_results(state: dict[str, Any]) -> list[dict[str, Any]]:
    scores = state["scores"]
    ordered = sorted(scores.items(), key=lambda item: (-item[1], int(item[0])))
    results = []
    previous_score: int | None = None
    current_rank = 0
    for index, (participation_id, score) in enumerate(ordered, start=1):
        if score != previous_score:
            current_rank = index
            previous_score = score
        results.append({"participationId": int(participation_id), "rank": current_rank})
    return results


def score_results(state: dict[str, Any], round_id: str) -> list[dict[str, Any]]:
    scores = state["scores"]
    if SETTLEMENT.lower() == "snapshot":
        return [
            {"participationId": int(participation_id), "score": score}
            for participation_id, score in sorted(scores.items(), key=lambda item: int(item[0]))
        ]

    reported = state["reportedScores"]
    results = []
    for participation_id, score in sorted(scores.items(), key=lambda item: int(item[0])):
        delta = int(score) - int(reported.get(participation_id, 0))
        if delta:
            results.append({"participationId": int(participation_id), "score": delta})
    return results


def next_round_id(state: dict[str, Any]) -> str:
    if SETTLEMENT.lower() == "snapshot":
        return "main"
    state["round"] = int(state["round"]) + 1
    return f"round-{state['round']}"


def flush_pending_locked(state: dict[str, Any]) -> dict[str, Any] | None:
    pending = state.get("pending")
    if not pending:
        return None

    result = submit_results(pending["roundId"], pending["revision"], pending["results"])
    if RESULT_TYPE == "score" and SETTLEMENT.lower() == "roundsum":
        state["reportedScores"] = pending["scoreSnapshot"]
    state["pending"] = None
    state["lastResult"] = {
        "roundId": pending["roundId"],
        "revision": pending["revision"],
        "status": result.get("status", "accepted"),
        "acceptedAt": int(time.time() * 1000),
    }
    save_state(state)
    return result


def create_report_locked(state: dict[str, Any], automatic: bool) -> dict[str, Any] | None:
    if not state["teams"]:
        return None

    revision = int(state["revision"]) + 1
    round_id = next_round_id(state)
    results = rank_results(state) if RESULT_TYPE == "rank" else score_results(state, round_id)
    state["revision"] = revision
    state["pending"] = {
        "roundId": round_id,
        "revision": revision,
        "results": results,
        "scoreSnapshot": dict(state["scores"]),
    }
    if automatic:
        state["autoReports"] = int(state["autoReports"]) + 1
        state["lastAutoAt"] = int(time.time() * 1000)
    save_state(state)
    return flush_pending_locked(state)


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

        state["scores"][str(participation_id)] = new_score
        team = state["teams"].get(str(participation_id), {})
        state["teams"][str(participation_id)] = {
            "participationId": participation_id,
            "teamId": int(identity["teamId"]),
            "teamName": identity["teamName"],
            "divisionId": identity.get("divisionId"),
            "captures": int(team.get("captures", 0)) + 1,
            "lastScoredAt": int(time.time() * 1000),
        }
        try:
            create_report_locked(state, automatic=False)
        except ApiFailure as error:
            state["lastResult"] = {
                "revision": state["pending"]["revision"] if state.get("pending") else None,
                "status": "pending",
                "code": error.code,
                "message": error.message,
                "at": int(time.time() * 1000),
            }
            save_state(state)
            raise

        state["events"].insert(
            0,
            {
                "kind": "manual",
                "teamName": identity["teamName"],
                "delta": POINTS_PER_SUBMIT,
                "roundId": state["lastResult"]["roundId"],
                "revision": state["lastResult"]["revision"],
                "at": int(time.time() * 1000),
            },
        )
        state["events"] = state["events"][:16]
        save_state(state)

        return {
            "ok": True,
            "participationId": participation_id,
            "teamName": identity["teamName"],
            "score": new_score,
            "revision": state["lastResult"]["revision"],
            "roundId": state["lastResult"]["roundId"],
            "status": state["lastResult"]["status"],
        }


def public_state() -> dict[str, Any]:
    with STATE_LOCK:
        state = load_state()
        teams = state["teams"]
        marker_present = MARKER_FILE.exists() and bool(MARKER_FILE.read_text(encoding="utf-8").strip())
        marker_updated_at = int(MARKER_FILE.stat().st_mtime * 1000) if marker_present else None
        rows = []
        for participation_id, score in state["scores"].items():
            team = teams.get(participation_id, {})
            rows.append(
                {
                    "participationId": int(participation_id),
                    "teamName": team.get("teamName", "Unknown"),
                    "score": score,
                    "captures": int(team.get("captures", 0)),
                    "lastScoredAt": team.get("lastScoredAt"),
                }
            )

        return {
            "mode": "game" if REPORTER_TOKEN else "classic",
            "configured": bool(API_BASE and REPORTER_TOKEN),
            "resultType": RESULT_TYPE,
            "settlement": SETTLEMENT,
            "pointsPerSubmit": POINTS_PER_SUBMIT,
            "autoReportSeconds": AUTO_REPORT_INTERVAL,
            "autoReports": state["autoReports"],
            "lastAutoAt": state["lastAutoAt"],
            "revision": state["revision"],
            "round": state["round"],
            "pending": state["pending"] is not None,
            "lastResult": state["lastResult"],
            "events": state["events"][:12],
            "markerPresent": marker_present,
            "markerUpdatedAt": marker_updated_at,
            "scores": sorted(rows, key=lambda row: (-row["score"], row["participationId"])),
        }


def auto_report_loop() -> None:
    while True:
        time.sleep(max(1, AUTO_REPORT_INTERVAL))
        try:
            with STATE_LOCK:
                state = load_state()
                if state.get("pending"):
                    flush_pending_locked(state)
                if not state["teams"]:
                    continue

                now = int(time.time() * 1000)
                for index, participation_id in enumerate(sorted(state["scores"], key=int)):
                    increment = POINTS_PER_SUBMIT * (index % 3 + 1)
                    state["scores"][participation_id] = int(state["scores"][participation_id]) + increment
                    team = state["teams"].get(participation_id, {})
                    state["teams"][participation_id] = {
                        **team,
                        "captures": int(team.get("captures", 0)) + 1,
                        "lastScoredAt": now,
                    }

                create_report_locked(state, automatic=True)
                round_result = state.get("lastResult") or {}
                for index, participation_id in enumerate(sorted(state["scores"], key=int)):
                    team = state["teams"].get(participation_id, {})
                    state["events"].append(
                        {
                            "kind": "automatic",
                            "teamName": team.get("teamName", "Unknown"),
                            "delta": POINTS_PER_SUBMIT * (index % 3 + 1),
                            "roundId": round_result.get("roundId"),
                            "revision": round_result.get("revision"),
                            "at": now,
                        }
                    )
                state["events"] = state["events"][-16:][::-1]
                save_state(state)
        except Exception as error:  # Keep retrying after transient platform failures.
            print(f"automatic report failed: {error}", flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "KoHGameDemo/2.0"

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
        if self.path not in ("/api/submit", "/api/king"):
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

            if self.path == "/api/king":
                MARKER_FILE.parent.mkdir(parents=True, exist_ok=True)
                MARKER_FILE.write_text(team_token.strip(), encoding="utf-8")
                self.send_json(HTTPStatus.OK, {"ok": True, "mode": "classic", "status": "marker-written"})
            elif not REPORTER_TOKEN:
                raise ApiFailure(400, "classic_mode", "This container is running in Classic marker mode")
            else:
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
    is_game = status["mode"] == "game"
    title = "山丘之王 · 行动控制台" if is_game else "山丘之王 · 经典控制台"
    body_class = "game" if is_game else "classic"
    mode_label = "TRUSTED GAME" if is_game else "CLASSIC HILL"

    return """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23d9562e' d='m3 6 5 4 4-7 4 7 5-4-2 11H5L3 6Zm3 13h12v2H6v-2Z'/%3E%3C/svg%3E">
  <title>@TITLE@</title>
  <style>
    :root {
      --bg: #e9ede8;
      --panel: #fbfcf9;
      --ink: #17201d;
      --ink-soft: #34413b;
      --muted: #69756f;
      --line: #cbd3cd;
      --line-strong: #9daaa2;
      --accent: #d9562e;
      --accent-soft: #fff0e9;
      --green: #157457;
      --green-soft: #e8f5ef;
      --blue: #1d6c88;
      --blue-soft: #e7f3f8;
      --amber: #a8670d;
      --amber-soft: #fff6df;
      --danger: #b42318;
      --mono: "SFMono-Regular", "Cascadia Code", "Roboto Mono", Consolas, monospace;
      --sans: Inter, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    }

    * { box-sizing: border-box; }
    html { min-height: 100%; background: var(--bg); }
    body {
      min-height: 100vh;
      margin: 0;
      color: var(--ink);
      background: var(--bg);
      font-family: var(--sans);
      line-height: 1.55;
    }
    body::before {
      position: fixed;
      inset: 0;
      z-index: -1;
      content: "";
      pointer-events: none;
      background-image:
        linear-gradient(rgba(23, 32, 29, 0.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(23, 32, 29, 0.035) 1px, transparent 1px);
      background-size: 28px 28px;
      mask-image: linear-gradient(to bottom, black, transparent 72%);
    }
    button, input { font: inherit; }
    button { cursor: pointer; }
    [hidden] { display: none !important; }
    .mono { font-family: var(--mono); }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 20;
      color: #f5f8f5;
      background: #16201c;
      border-bottom: 3px solid var(--accent);
    }
    .topbar-inner {
      width: min(1240px, calc(100% - 40px));
      min-height: 72px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 24px;
    }
    .brand { display: flex; align-items: center; gap: 12px; min-width: 0; }
    .insignia {
      width: 42px;
      height: 42px;
      display: grid;
      place-items: center;
      color: #ffb28f;
      background: #26342e;
      border: 1px solid #53645b;
      border-radius: 6px;
      flex: none;
    }
    .insignia svg { width: 24px; height: 24px; }
    .brand-copy { min-width: 0; }
    .brand-copy span {
      display: block;
      color: #aebbb4;
      font: 11px/1.2 var(--mono);
      text-transform: uppercase;
    }
    .brand-copy strong {
      display: block;
      margin-top: 3px;
      overflow: hidden;
      color: #fff;
      font-size: 16px;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .top-status { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      min-height: 30px;
      padding: 4px 10px;
      color: #dbe4df;
      background: #26342e;
      border: 1px solid #526159;
      border-radius: 999px;
      font: 700 11px/1 var(--mono);
      text-transform: uppercase;
    }
    .status-pill i {
      width: 7px;
      height: 7px;
      background: currentColor;
      border-radius: 50%;
      box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.08);
    }
    .status-pill.online { color: #76dfb4; }
    .status-pill.warn { color: #ffd37a; }
    .status-pill.offline { color: #ff9d8d; }
    .status-pill.live i { animation: pulse 1.8s ease-out infinite; }
    @keyframes pulse {
      0% { box-shadow: 0 0 0 0 rgba(118, 223, 180, 0.45); }
      70% { box-shadow: 0 0 0 7px rgba(118, 223, 180, 0); }
      100% { box-shadow: 0 0 0 0 rgba(118, 223, 180, 0); }
    }
    main {
      width: min(1240px, calc(100% - 40px));
      margin: 0 auto;
      padding-bottom: 42px;
    }
    .briefing {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: end;
      gap: 32px;
      padding: 38px 0 26px;
    }
    .kicker {
      display: flex;
      align-items: center;
      gap: 10px;
      margin: 0 0 10px;
      color: var(--accent);
      font: 800 12px/1.2 var(--mono);
      text-transform: uppercase;
    }
    .kicker span + span {
      padding-left: 10px;
      color: var(--muted);
      border-left: 1px solid var(--line-strong);
    }
    h1 {
      max-width: 760px;
      margin: 0;
      font-size: 48px;
      line-height: 1.08;
      letter-spacing: 0;
    }
    .brief-copy {
      max-width: 760px;
      margin: 14px 0 0;
      color: var(--ink-soft);
      font-size: 16px;
    }
    .rule-strip {
      display: grid;
      grid-template-columns: repeat(3, minmax(112px, 1fr));
      min-width: 390px;
      border: 1px solid var(--line);
      background: rgba(251, 252, 249, 0.88);
      border-radius: 6px;
    }
    .rule-strip > div { min-width: 0; padding: 13px 15px; }
    .rule-strip > div + div { border-left: 1px solid var(--line); }
    .rule-strip span { display: block; color: var(--muted); font: 700 10px/1.2 var(--mono); text-transform: uppercase; }
    .rule-strip strong { display: block; margin-top: 5px; overflow: hidden; font-size: 14px; text-overflow: ellipsis; white-space: nowrap; }
    .workspace {
      display: grid;
      grid-template-columns: minmax(0, 1.55fr) minmax(300px, 0.75fr);
      gap: 18px;
      align-items: stretch;
    }
    .panel {
      min-width: 0;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 6px;
      box-shadow: 0 12px 32px rgba(23, 32, 29, 0.06);
    }
    .panel-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 18px;
      padding: 18px 20px;
      border-bottom: 1px solid var(--line);
    }
    .panel-title { display: flex; align-items: flex-start; gap: 12px; min-width: 0; }
    .panel-index {
      min-width: 30px;
      padding-top: 2px;
      color: var(--accent);
      font: 800 12px/1.4 var(--mono);
    }
    .panel h2 { margin: 0; font-size: 18px; line-height: 1.3; }
    .panel h2 + p { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
    .panel-body { padding: 20px; }
    .target-strip {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 18px;
      padding: 12px 14px;
      background: #f1f4ef;
      border: 1px solid var(--line);
      border-radius: 5px;
    }
    .target-strip span { color: var(--muted); font-size: 12px; }
    .target-strip strong { font: 800 13px/1.3 var(--mono); }
    .target-state { display: inline-flex; align-items: center; gap: 7px; color: var(--green); font-weight: 700; }
    .target-state::before { width: 7px; height: 7px; content: ""; background: currentColor; border-radius: 50%; }
    .field-label { display: block; margin-bottom: 8px; color: var(--ink-soft); font-size: 13px; font-weight: 800; }
    .input-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 10px; }
    .token-input {
      width: 100%;
      min-height: 50px;
      padding: 10px 13px;
      color: var(--ink);
      background: #fff;
      border: 1px solid var(--line-strong);
      border-radius: 5px;
      outline: none;
      font-family: var(--mono);
      font-size: 13px;
    }
    .token-input:focus { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(29, 108, 136, 0.12); }
    .primary-button {
      min-height: 50px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 9px;
      padding: 10px 18px;
      color: #fff;
      background: var(--accent);
      border: 1px solid #bc421f;
      border-radius: 5px;
      font-weight: 800;
      white-space: nowrap;
    }
    .primary-button:hover { background: #bd4522; }
    .primary-button:disabled { cursor: wait; opacity: 0.68; }
    .primary-button svg { width: 17px; height: 17px; }
    .form-note { margin: 9px 0 0; color: var(--muted); font-size: 12px; }
    .result-console {
      min-height: 118px;
      margin-top: 18px;
      padding: 15px 16px;
      color: #dce7e1;
      background: #17201d;
      border: 1px solid #2d3a34;
      border-radius: 5px;
      font: 12px/1.55 var(--mono);
    }
    .result-line { display: flex; gap: 10px; }
    .result-key { width: 90px; flex: none; color: #829088; }
    .result-value { min-width: 0; overflow-wrap: anywhere; }
    .result-ok { color: #7ce1b7; }
    .result-error { color: #ff9d8d; }
    .telemetry-body { display: grid; gap: 16px; }
    .countdown-box {
      padding: 17px;
      color: #eff6f2;
      background: #1c2923;
      border: 1px solid #34453d;
      border-radius: 5px;
    }
    .countdown-box span { display: block; color: #9eada5; font: 700 10px/1.2 var(--mono); text-transform: uppercase; }
    .countdown-box strong { display: block; margin: 7px 0 11px; color: #fff; font: 800 34px/1 var(--mono); }
    .cycle-track { height: 5px; overflow: hidden; background: #34453d; border-radius: 999px; }
    .cycle-track i { display: block; width: 0; height: 100%; background: var(--accent); transition: width 0.4s linear; }
    .telemetry-list { display: grid; margin: 0; }
    .telemetry-list div { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; padding: 11px 0; border-bottom: 1px solid var(--line); }
    .telemetry-list div:last-child { border-bottom: 0; }
    .telemetry-list dt { color: var(--muted); font-size: 12px; }
    .telemetry-list dd { max-width: 68%; margin: 0; overflow: hidden; font: 800 13px/1.35 var(--mono); text-align: right; text-overflow: ellipsis; white-space: nowrap; }
    .telemetry-list dd.good { color: var(--green); }
    .telemetry-list dd.warn { color: var(--amber); }
    .scoreboard { margin-top: 18px; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 13px 16px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
    th { color: var(--muted); background: #f1f4ef; font: 800 10px/1.2 var(--mono); text-transform: uppercase; }
    tbody tr:last-child td { border-bottom: 0; }
    tbody tr:hover { background: #f7f9f5; }
    .rank-cell { width: 72px; color: var(--muted); font: 800 13px/1 var(--mono); }
    .rank-cell.top { color: var(--accent); font-size: 17px; }
    .team-cell { min-width: 210px; font-weight: 800; }
    .team-sub { display: block; margin-top: 3px; color: var(--muted); font: 11px/1.2 var(--mono); }
    .score-cell { color: var(--green); font: 800 15px/1.2 var(--mono); text-align: right; }
    .numeric { text-align: right; }
    .mini-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 7px;
      color: var(--blue);
      background: var(--blue-soft);
      border-radius: 4px;
      font: 800 10px/1.3 var(--mono);
    }
    .mini-badge::before { width: 5px; height: 5px; content: ""; background: currentColor; border-radius: 50%; }
    .empty-state { padding: 34px 18px; color: var(--muted); text-align: center; }
    .lower-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(280px, 0.75fr); gap: 18px; margin-top: 18px; }
    .event-list { display: grid; }
    .event-row { display: grid; grid-template-columns: 110px minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 13px 20px; border-bottom: 1px solid var(--line); }
    .event-row:last-child { border-bottom: 0; }
    .event-time { color: var(--muted); font: 11px/1.4 var(--mono); }
    .event-main { min-width: 0; }
    .event-main strong { display: block; overflow: hidden; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
    .event-main span { display: block; margin-top: 2px; color: var(--muted); font: 10px/1.3 var(--mono); }
    .event-delta { color: var(--green); font: 800 13px/1 var(--mono); }
    .event-kind { display: inline-block; margin-right: 7px; padding: 2px 5px; color: var(--blue); background: var(--blue-soft); border-radius: 3px; font: 800 9px/1.2 var(--mono); text-transform: uppercase; }
    .event-kind.auto { color: var(--amber); background: var(--amber-soft); }
    .protocol { display: grid; gap: 12px; }
    .protocol-row { padding: 12px 0; border-bottom: 1px solid var(--line); }
    .protocol-row:first-child { padding-top: 0; }
    .protocol-row:last-child { padding-bottom: 0; border-bottom: 0; }
    .protocol-row span { display: block; color: var(--muted); font: 800 10px/1.2 var(--mono); text-transform: uppercase; }
    .protocol-row strong { display: block; margin-top: 5px; font-size: 14px; }
    .protocol-row p { margin: 4px 0 0; color: var(--ink-soft); font-size: 12px; }
    .classic-state { display: grid; gap: 12px; }
    .marker-state { padding: 18px; color: var(--green); background: var(--green-soft); border: 1px solid #b8dcca; border-radius: 5px; }
    .marker-state.pending { color: var(--amber); background: var(--amber-soft); border-color: #ead39a; }
    .marker-state strong { display: block; font-size: 18px; }
    .marker-state span { display: block; margin-top: 4px; color: var(--muted); font-size: 12px; }
    footer {
      width: min(1240px, calc(100% - 40px));
      margin: 0 auto;
      padding: 20px 0 30px;
      display: flex;
      justify-content: space-between;
      gap: 20px;
      color: var(--muted);
      font: 10px/1.4 var(--mono);
      text-transform: uppercase;
    }
    @media (max-width: 940px) {
      .briefing { grid-template-columns: 1fr; }
      .rule-strip { min-width: 0; }
      .workspace, .lower-grid { grid-template-columns: 1fr; }
      h1 { font-size: 38px; }
    }
    @media (max-width: 640px) {
      .topbar-inner, main, footer { width: min(100% - 24px, 1240px); }
      .topbar-inner { min-height: 64px; align-items: flex-start; padding: 11px 0; }
      .brand-copy span { display: none; }
      .brand-copy strong { max-width: 190px; margin-top: 0; font-size: 14px; }
      .insignia { width: 36px; height: 36px; }
      .top-status { gap: 6px; }
      .status-pill { min-height: 27px; padding: 4px 8px; font-size: 9px; }
      .top-status .status-pill + .status-pill { display: none; }
      .briefing { padding: 27px 0 20px; gap: 20px; }
      h1 { font-size: 30px; }
      .brief-copy { font-size: 14px; }
      .rule-strip { grid-template-columns: 1fr; }
      .rule-strip > div + div { border-top: 1px solid var(--line); border-left: 0; }
      .panel-head, .panel-body { padding: 16px; }
      .panel-head { flex-wrap: wrap; }
      .panel-head > .mini-badge, .panel-head > .status-pill { margin-left: 42px; }
      .target-strip { align-items: flex-start; flex-wrap: wrap; }
      .target-strip > div { min-width: 0; }
      .target-strip strong { overflow-wrap: anywhere; }
      .input-row { grid-template-columns: 1fr; }
      .primary-button { width: 100%; }
      .event-row { grid-template-columns: 1fr auto; }
      .event-time { grid-column: 1 / -1; }
      th, td { padding: 11px 12px; }
      .team-cell { min-width: 165px; }
      footer { flex-direction: column; }
    }
  </style>
</head>
<body class="@BODY_CLASS@">
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="insignia" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <path d="M4 7.5 8.2 11 12 4l3.8 7L20 7.5l-1.4 9H5.4L4 7.5Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>
            <path d="M6 20h12" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
          </svg>
        </div>
        <div class="brand-copy">
          <span>GZ::CTF / ARENA CONTROL</span>
          <strong id="page-title">@TITLE@</strong>
        </div>
      </div>
      <div class="top-status">
        <span id="health-pill" class="status-pill warn"><i></i><span>链路检测中</span></span>
        <span id="match-pill" class="status-pill live"><i></i><span>LIVE</span></span>
      </div>
    </div>
  </header>

  <main>
    <section class="briefing">
      <div>
        <p class="kicker"><span>KING OF THE HILL</span><span>@MODE_LABEL@</span></p>
        <h1 id="brief-title">争夺制高点，持续输出控制。</h1>
        <p id="brief-copy" class="brief-copy">验证队伍身份，提交一次有效的阵地控制结果。平台将按当前比赛规则生成结算并更新实时排名。</p>
      </div>
      <div class="rule-strip" aria-label="当前比赛规则">
        <div><span>SCORING</span><strong id="rule-value">--</strong></div>
        <div><span>SETTLEMENT</span><strong id="settlement-value">--</strong></div>
        <div><span>SYNC CYCLE</span><strong id="cycle-value">--</strong></div>
      </div>
    </section>

    <div class="workspace">
      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-index">01</span>
            <div>
              <h2 id="terminal-title">行动终端</h2>
              <p id="terminal-subtitle">提交有效的队伍控制记录</p>
            </div>
          </div>
          <span id="terminal-mode" class="mini-badge">AUTH REQUIRED</span>
        </div>
        <div class="panel-body">
          <div class="target-strip">
            <div>
              <span>目标链路</span>
              <strong id="target-name">GZCTF TRUSTED REPORTER</strong>
            </div>
            <span id="target-state" class="target-state">READY</span>
          </div>

          <form id="submit-form">
            <label class="field-label" for="token" id="token-label">队伍参赛凭据</label>
            <div class="input-row">
              <input id="token" class="token-input" name="token" type="password" autocomplete="off" spellcheck="false" required>
              <button id="submit-button" class="primary-button" type="submit">
                <span id="submit-label">验证并提交战果</span>
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path d="M5 12h14m-5-5 5 5-5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </button>
            </div>
            <p id="form-note" class="form-note">凭据只会发送给平台验证服务；通过后，本次行动会进入当前结算单元。</p>
          </form>

          <div id="result-console" class="result-console" aria-live="polite">
            <div class="result-line"><span class="result-key">status</span><span class="result-value">等待队伍凭据...</span></div>
          </div>
        </div>
      </section>

      <aside class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-index">02</span>
            <div>
              <h2>结算链路</h2>
              <p>平台同步与周期状态</p>
            </div>
          </div>
        </div>
        <div class="panel-body telemetry-body">
          <div class="countdown-box">
            <span id="countdown-label">NEXT AUTO SETTLEMENT</span>
            <strong id="countdown">--:--</strong>
            <div class="cycle-track" aria-hidden="true"><i id="cycle-progress"></i></div>
          </div>
          <dl class="telemetry-list">
            <div><dt>平台连接</dt><dd id="platform-value">检测中</dd></div>
            <div><dt>当前版本</dt><dd id="revision-value">v0</dd></div>
            <div><dt>结算单元</dt><dd id="unit-value">-</dd></div>
            <div><dt>自动结算</dt><dd id="auto-value">0 次</dd></div>
            <div><dt>最后同步</dt><dd id="last-sync-value">-</dd></div>
          </dl>
          <div id="classic-summary" class="classic-state" hidden>
            <div id="marker-state" class="marker-state pending">
              <strong id="marker-title">等待控制标记</strong>
              <span id="marker-time">尚未收到有效的控制令牌</span>
            </div>
          </div>
        </div>
      </aside>
    </div>

    <section id="scoreboard-panel" class="panel scoreboard">
      <div class="panel-head">
        <div class="panel-title">
          <span class="panel-index">03</span>
          <div>
            <h2>实时积分榜</h2>
            <p>按当前比赛控制分实时排序</p>
          </div>
        </div>
        <span class="status-pill online"><i></i><span>LIVE BOARD</span></span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>排名</th>
              <th>队伍</th>
              <th>状态</th>
              <th class="numeric">控制次数</th>
              <th>最后行动</th>
              <th class="numeric">控制分</th>
            </tr>
          </thead>
          <tbody id="scores"></tbody>
        </table>
      </div>
    </section>

    <div class="lower-grid">
      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-index">04</span>
            <div>
              <h2>行动事件流</h2>
              <p>最近的控制、验证和自动结算记录</p>
            </div>
          </div>
        </div>
        <div id="event-list" class="event-list"></div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">
            <span class="panel-index">05</span>
            <div>
              <h2>计分协议</h2>
              <p>本场生效的结算规则</p>
            </div>
          </div>
        </div>
        <div class="panel-body protocol">
          <div class="protocol-row"><span>RESULT MODEL</span><strong id="protocol-result">--</strong><p id="protocol-result-copy">读取比赛规则中...</p></div>
          <div class="protocol-row"><span>SETTLEMENT WINDOW</span><strong id="protocol-settlement">--</strong><p id="protocol-settlement-copy">读取结算窗口...</p></div>
          <div class="protocol-row"><span>CONTROL CREDIT</span><strong id="protocol-credit">--</strong><p>每次通过身份验证的有效控制行动会立即计入内部战果，并按当前模式生成平台结算。</p></div>
        </div>
      </section>
    </div>
  </main>

  <footer>
    <span>GZ::CTF / KING OF THE HILL / OPERATIONS CHANNEL</span>
    <span id="footer-clock">--</span>
  </footer>

  <script>
    const form = document.querySelector('#submit-form');
    const token = document.querySelector('#token');
    const submitButton = document.querySelector('#submit-button');
    const submitLabel = document.querySelector('#submit-label');
    const resultConsole = document.querySelector('#result-console');
    const scores = document.querySelector('#scores');
    const eventList = document.querySelector('#event-list');
    let current = null;

    const byId = (id) => document.getElementById(id);
    const pad = (value) => String(value).padStart(2, '0');
    const formatTime = (value) => {
      if (!value) return '-';
      const date = new Date(Number(value));
      return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
    };
    const formatDateTime = (value) => {
      if (!value) return '-';
      const date = new Date(Number(value));
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
    };
    const setPill = (node, text, tone) => {
      node.className = `status-pill ${tone}`;
      node.lastElementChild.textContent = text;
    };
    const makeCell = (text, className = '') => {
      const cell = document.createElement('td');
      cell.textContent = text;
      if (className) cell.className = className;
      return cell;
    };

    function renderScores(data) {
      scores.replaceChildren();
      if (!data.scores.length) {
        const tr = document.createElement('tr');
        const td = makeCell(data.mode === 'game' ? '尚无队伍提交控制记录' : '经典模式不维护独立控制分', 'empty-state');
        td.colSpan = 6;
        tr.appendChild(td);
        scores.appendChild(tr);
        return;
      }

      let rank = 0;
      let previous = null;
      data.scores.forEach((row, index) => {
        if (row.score !== previous) rank = index + 1;
        previous = row.score;

        const tr = document.createElement('tr');
        tr.appendChild(makeCell(`#${rank}`, `rank-cell ${rank <= 3 ? 'top' : ''}`));

        const team = document.createElement('td');
        team.className = 'team-cell';
        team.textContent = row.teamName;
        const sub = document.createElement('span');
        sub.className = 'team-sub';
        sub.textContent = `PARTICIPATION ${row.participationId}`;
        team.appendChild(sub);
        tr.appendChild(team);

        const status = document.createElement('td');
        const badge = document.createElement('span');
        badge.className = 'mini-badge';
        badge.textContent = row.score > 0 ? 'ACTIVE' : 'STANDBY';
        status.appendChild(badge);
        tr.appendChild(status);
        tr.appendChild(makeCell(String(row.captures ?? 0), 'numeric mono'));
        tr.appendChild(makeCell(formatDateTime(row.lastScoredAt), 'mono'));
        tr.appendChild(makeCell(Number(row.score).toLocaleString('en-US'), 'score-cell'));
        scores.appendChild(tr);
      });
    }

    function renderEvents(data) {
      eventList.replaceChildren();
      const events = data.events?.length
        ? data.events
        : data.lastResult
          ? [{
              kind: 'automatic',
              teamName: '平台结算',
              delta: 0,
              roundId: data.lastResult.roundId,
              revision: data.lastResult.revision,
              at: data.lastResult.acceptedAt || Date.now()
            }]
          : [];

      if (!events.length) {
        const empty = document.createElement('div');
        empty.className = 'empty-state';
        empty.textContent = data.mode === 'game' ? '尚无行动事件，等待首支队伍进入战场。' : '尚无控制标记写入记录。';
        eventList.appendChild(empty);
        return;
      }

      events.slice(0, 8).forEach((event) => {
        const row = document.createElement('div');
        row.className = 'event-row';

        const time = document.createElement('span');
        time.className = 'event-time';
        time.textContent = formatTime(event.at);
        row.appendChild(time);

        const main = document.createElement('div');
        main.className = 'event-main';
        const title = document.createElement('strong');
        const kind = document.createElement('span');
        kind.className = `event-kind ${event.kind === 'automatic' ? 'auto' : ''}`;
        kind.textContent = event.kind === 'automatic' ? 'AUTO' : 'MANUAL';
        title.append(kind, document.createTextNode(event.teamName || '未知队伍'));
        const detail = document.createElement('span');
        detail.textContent = `${event.roundId || '-'} / revision ${event.revision || '-'}`;
        main.append(title, detail);
        row.appendChild(main);

        const delta = document.createElement('strong');
        delta.className = 'event-delta';
        delta.textContent = Number(event.delta || 0) > 0 ? `+${Number(event.delta).toLocaleString('en-US')}` : 'SYNC';
        row.appendChild(delta);
        eventList.appendChild(row);
      });
    }

    function updateCountdown() {
      if (!current) return;
      const now = Date.now();
      byId('footer-clock').textContent = new Intl.DateTimeFormat('zh-CN', {
        dateStyle: 'medium',
        timeStyle: 'medium'
      }).format(new Date(now));

      if (current.mode !== 'game' || !current.scores.length) {
        byId('countdown').textContent = current.mode === 'game' ? 'WAITING' : 'CLASSIC';
        byId('cycle-progress').style.width = '0%';
        return;
      }

      const interval = Math.max(1, Number(current.autoReportSeconds || 60)) * 1000;
      const anchor = Number(current.lastAutoAt || now);
      const elapsed = Math.max(0, now - anchor);
      const remaining = Math.max(0, interval - (elapsed % interval));
      byId('countdown').textContent = `${pad(Math.floor(remaining / 60000))}:${pad(Math.floor((remaining % 60000) / 1000))}`;
      byId('cycle-progress').style.width = `${Math.min(100, (elapsed / interval) * 100)}%`;
    }

    function render(data) {
      current = data;
      const game = data.mode === 'game';
      document.body.classList.toggle('game', game);
      document.body.classList.toggle('classic', !game);
      byId('page-title').textContent = game ? '山丘之王 · 行动控制台' : '山丘之王 · 经典控制台';
      byId('brief-title').textContent = game ? '争夺制高点，持续输出控制。' : '突破共享山丘，写入你的控制证明。';
      byId('brief-copy').textContent = game
        ? '验证队伍身份，提交一次有效的阵地控制结果。平台将按当前比赛规则生成结算并更新实时排名。'
        : '验证控制令牌并将其写入共享山丘。平台会在每个 Tick 检查标记与服务状态，并据此更新占领结果。';
      byId('terminal-title').textContent = game ? '行动终端' : '标记写入终端';
      byId('terminal-subtitle').textContent = game ? '提交有效的队伍控制记录' : '将队伍令牌写入共享山丘';
      byId('token-label').textContent = game ? '队伍参赛凭据' : '队伍控制令牌';
      byId('submit-label').textContent = game ? '验证并提交战果' : '写入控制标记';
      byId('form-note').textContent = game
        ? '凭据只会发送给平台验证服务；通过后，本次行动会进入当前结算单元。'
        : '写入成功后，平台将在下一次检查时确认山丘归属和服务状态。';
      byId('target-name').textContent = game ? 'GZCTF TRUSTED REPORTER' : '/KOH/KING CONTROL MARKER';
      byId('target-state').textContent = data.configured || !game ? 'READY' : 'NOT CONFIGURED';
      byId('scoreboard-panel').hidden = !game;
      byId('classic-summary').hidden = game;

      setPill(byId('health-pill'), data.configured || !game ? '结算链路在线' : '结算链路未就绪', data.configured || !game ? 'online live' : 'warn');
      setPill(byId('match-pill'), game ? 'MATCH LIVE' : 'HILL LIVE', 'online live');

      byId('rule-value').textContent = game ? String(data.resultType || '-').toUpperCase() : 'CLASSIC';
      byId('settlement-value').textContent = game ? data.settlement || '-' : 'MARKER HOLD';
      byId('cycle-value').textContent = game ? `${data.autoReportSeconds} SEC` : 'EVERY TICK';
      byId('platform-value').textContent = data.configured || !game ? 'ONLINE' : 'OFFLINE';
      byId('platform-value').className = data.configured || !game ? 'good' : 'warn';
      byId('revision-value').textContent = `v${data.revision ?? 0}`;
      byId('unit-value').textContent = data.lastResult?.roundId || (game ? 'PENDING' : '/KOH/KING');
      byId('auto-value').textContent = game ? `${data.autoReports ?? 0} 次` : 'PLATFORM';
      byId('last-sync-value').textContent = formatDateTime(data.lastResult?.acceptedAt || data.lastAutoAt);
      byId('protocol-result').textContent = game ? String(data.resultType || '-').toUpperCase() : 'CONTROL MARKER';
      byId('protocol-result-copy').textContent = game
        ? data.resultType === 'rank'
          ? '按照每轮排名映射控制分，排名越高获得越多控制积分。'
          : '直接采用可信后端提交的控制分，适合接入自定义对抗逻辑。'
        : '平台读取 /koh/king 并与本队令牌匹配，确认当前山丘控制者。';
      byId('protocol-settlement').textContent = game ? String(data.settlement || '-').toUpperCase() : 'PER TICK';
      byId('protocol-settlement-copy').textContent = game
        ? data.settlement === 'snapshot'
          ? '每次提交覆盖主结算单元，平台保留最新有效版本。'
          : '按 round-N 逐轮追加，平台汇总全部有效轮次。'
        : '持有且服务正常时持续得分，故障持有会按规则扣分。';
      byId('protocol-credit').textContent = game ? `+${data.pointsPerSubmit} / ACTION` : 'TOKEN MATCH';
      byId('countdown-label').textContent = game ? 'NEXT AUTO SETTLEMENT' : 'MARKER CHECK';

      byId('marker-title').textContent = data.markerPresent ? '控制标记已写入' : '等待控制标记';
      byId('marker-time').textContent = data.markerPresent
        ? `最后写入：${formatDateTime(data.markerUpdatedAt)}`
        : '尚未收到有效的控制令牌';
      byId('marker-state').classList.toggle('pending', !data.markerPresent);

      renderScores(data);
      renderEvents(data);
      updateCountdown();
    }

    async function refresh() {
      try {
        const response = await fetch('/api/status', { cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        render(await response.json());
      } catch (error) {
        setPill(byId('health-pill'), '状态刷新失败', 'offline');
      }
    }

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      submitButton.disabled = true;
      submitLabel.textContent = '平台验证中...';
      resultConsole.replaceChildren();
      const pending = document.createElement('div');
      pending.className = 'result-line';
      pending.innerHTML = '<span class="result-key">status</span><span class="result-value">正在验证队伍身份并提交结算...</span>';
      resultConsole.appendChild(pending);

      const endpoint = (await (await fetch('/api/status', { cache: 'no-store' })).json()).mode === 'game'
        ? '/api/submit'
        : '/api/king';

      try {
        const response = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ teamToken: token.value })
        });
        const data = await response.json();
        resultConsole.replaceChildren();
        const addLine = (key, value, className = '') => {
          const line = document.createElement('div');
          line.className = 'result-line';
          const keyNode = document.createElement('span');
          keyNode.className = 'result-key';
          keyNode.textContent = key;
          const valueNode = document.createElement('span');
          valueNode.className = `result-value ${className}`;
          valueNode.textContent = value;
          line.append(keyNode, valueNode);
          resultConsole.appendChild(line);
        };

        if (response.ok) {
          if (data.mode === 'classic') {
            addLine('status', 'ACCEPTED', 'result-ok');
            addLine('marker', '/koh/king updated');
            addLine('next', '平台将在下一次 Tick 检查控制归属');
          } else {
            addLine('status', String(data.status || 'accepted').toUpperCase(), 'result-ok');
            addLine('team', data.teamName || '-');
            addLine('score', `${data.score} CONTROL POINTS`, 'result-ok');
            addLine('settlement', `${data.roundId} / revision ${data.revision}`);
          }
          token.value = '';
        } else {
          addLine('status', String(data.code || 'ERROR').toUpperCase(), 'result-error');
          addLine('message', data.error || '提交失败');
        }
      } catch (error) {
        resultConsole.replaceChildren();
        const failed = document.createElement('div');
        failed.className = 'result-line result-error';
        failed.textContent = `REQUEST FAILED: ${error}`;
        resultConsole.appendChild(failed);
      } finally {
        submitButton.disabled = false;
        submitLabel.textContent = current?.mode === 'classic' ? '写入控制标记' : '验证并提交战果';
        await refresh();
      }
    });

    refresh();
    setInterval(refresh, 4000);
    setInterval(updateCountdown, 1000);
  </script>
</body>
</html>""".replace("@TITLE@", html.escape(title)).replace("@BODY_CLASS@", body_class).replace(
        "@MODE_LABEL@", mode_label
    )


if __name__ == "__main__":
    if REPORTER_TOKEN and API_BASE and AUTO_REPORT_INTERVAL > 0:
        threading.Thread(target=auto_report_loop, daemon=True).start()
    print(f"listening on :{HTTP_PORT}; API base configured={bool(API_BASE)}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler).serve_forever()
