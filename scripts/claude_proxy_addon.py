"""mitmproxy addon: log each Claude Code /v1/messages call as one JSONL line.

Run via the `claude_proxy` fish function (mitmdump in reverse mode). Lines go to
~/.local/share/claude-proxy/<UTC date>.jsonl and are read by duckdb/claude_proxy.sql. Auth headers
are dropped. Response chunks are copied, never altered, so the SSE stream Claude Code sees is
unchanged. No shebang and not executable (like claude_transcripts.py). Standard library plus
mitmproxy's own types only.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from mitmproxy import http

LOG_DIR = Path.home() / ".local" / "share" / "claude-proxy"
DROP_HEADERS = {"authorization", "x-api-key", "cookie", "proxy-authorization"}


def _tracked(flow: http.HTTPFlow) -> bool:
    return flow.request.method == "POST" and flow.request.path.startswith("/v1/messages")


def _json_or_none(raw: bytes | None):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def _rebuild(raw_sse: str) -> tuple[dict | None, int]:
    """Stitch SSE events into one message. Returns (message, count of unknown events)."""
    msg: dict | None = None
    blocks: dict[int, dict] = {}
    partial: dict[int, list[str]] = {}
    unknown = 0
    for chunk in raw_sse.split("\n\n"):
        data = next((ln[5:].strip() for ln in chunk.split("\n") if ln.startswith("data:")), None)
        if not data:
            continue
        try:
            ev = json.loads(data)
        except ValueError:
            return None, unknown
        kind = ev.get("type")
        if kind == "message_start":
            msg = ev["message"]
            msg["content"] = []
        elif kind == "content_block_start":
            blocks[ev["index"]] = ev["content_block"]
        elif kind == "content_block_delta":
            block, delta = blocks.get(ev["index"]), ev["delta"]
            if block is None:
                return None, unknown
            dkind = delta.get("type")
            if dkind == "text_delta":
                block["text"] = block.get("text", "") + delta["text"]
            elif dkind == "thinking_delta":
                block["thinking"] = block.get("thinking", "") + delta["thinking"]
            elif dkind == "signature_delta":
                block["signature"] = delta["signature"]
            elif dkind == "input_json_delta":
                partial.setdefault(ev["index"], []).append(delta["partial_json"])
            else:
                unknown += 1
        elif kind == "content_block_stop":
            idx = ev["index"]
            if idx in partial:
                joined = "".join(partial.pop(idx))
                try:
                    blocks[idx]["input"] = json.loads(joined) if joined else {}
                except ValueError:
                    blocks[idx]["input_raw"] = joined
        elif kind == "message_delta":
            if msg is None:
                return None, unknown
            msg.update(ev.get("delta", {}))
            msg.setdefault("usage", {}).update(ev.get("usage", {}))
        elif kind in ("message_stop", "ping"):
            pass
        elif kind != "error":
            unknown += 1
        else:
            return None, unknown
    if msg is None:
        return None, unknown
    msg["content"] = [blocks[i] for i in sorted(blocks)]
    return msg, unknown


def _write(line: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"{datetime.now(UTC):%Y-%m-%d}.jsonl"
    data = (json.dumps(line, ensure_ascii=False) + "\n").encode()
    # One os.write on an O_APPEND fd keeps lines intact across concurrent sessions.
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def _log(flow: http.HTTPFlow, error: str | None) -> None:
    req, resp = flow.request, flow.response
    ts_end = (
        resp.timestamp_end if resp and resp.timestamp_end else flow.error and flow.error.timestamp
    )
    ts_end = ts_end or req.timestamp_start
    line: dict = {
        "request_id": flow.metadata.get("request_id") or str(uuid.uuid4()),
        "ts_start": datetime.fromtimestamp(req.timestamp_start, UTC).isoformat(),
        "ts_end": datetime.fromtimestamp(ts_end, UTC).isoformat(),
        "duration_ms": round((ts_end - req.timestamp_start) * 1000),
        "status": resp.status_code if resp else None,
        "path": req.path,
        "session_id": req.headers.get("x-claude-code-session-id"),
        "request_headers": {k: v for k, v in req.headers.items() if k.lower() not in DROP_HEADERS},
        "request": _json_or_none(req.content),
    }
    if resp is not None:
        raw = b"".join(flow.metadata.get("chunks", [])) or (resp.content or b"")
        text = raw.decode("utf-8", "replace")
        if "event:" in text[:200] or text.startswith("data:"):
            rebuilt, unknown = _rebuild(text)
            if rebuilt is None:
                line["raw_sse"] = text
            else:
                if unknown:
                    rebuilt["unparsed_events"] = unknown
                line["response"] = rebuilt
        else:
            line["response"] = _json_or_none(raw)
            if line["response"] is None and text:
                line["raw_sse"] = text
    if error:
        line["error"] = error
    _write(line)


def request(flow: http.HTTPFlow) -> None:
    if _tracked(flow):
        flow.metadata["request_id"] = str(uuid.uuid4())
        flow.request.headers.pop("accept-encoding", None)


def responseheaders(flow: http.HTTPFlow) -> None:
    if not _tracked(flow):
        return
    chunks: list[bytes] = flow.metadata.setdefault("chunks", [])

    def tee(data: bytes) -> bytes:
        chunks.append(data)
        return data

    flow.response.stream = tee


def response(flow: http.HTTPFlow) -> None:
    if _tracked(flow):
        _log(flow, None)


def error(flow: http.HTTPFlow) -> None:
    if _tracked(flow):
        _log(flow, str(flow.error))
