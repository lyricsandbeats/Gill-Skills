"""Read-only multi-harness transcript miner for YKWIM setup/catch-up."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

CORRECTION_CUES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("no, i meant", re.compile(r"\bno[,!.]?\s+i\s+meant\b", re.IGNORECASE)),
    ("not what i asked", re.compile(r"\bnot\s+what\s+i\s+(?:asked|wanted|meant)\b", re.IGNORECASE)),
    ("when i say", re.compile(r"\bwhen\s+i\s+say\b", re.IGNORECASE)),
    ("what i mean is", re.compile(r"\bwhat\s+i\s+(?:mean|meant)\s+is\b", re.IGNORECASE)),
    ("don't do", re.compile(r"\bdon'?t\s+(?:do|refactor|rewrite|touch|modify|change)\b", re.IGNORECASE)),
    ("stop doing", re.compile(r"\bstop\s+doing\b", re.IGNORECASE)),
    ("instead of", re.compile(r"\binstead\s+of\b", re.IGNORECASE)),
    ("actually i wanted", re.compile(r"\bactually\s+i\s+(?:wanted|meant|need|prefer)\b", re.IGNORECASE)),
    ("i never want", re.compile(r"\bi\s+never\s+want\b", re.IGNORECASE)),
    ("always treat", re.compile(r"\balways\s+treat\b", re.IGNORECASE)),
    ("you misunderstood", re.compile(r"\byou\s+misunderstood\b", re.IGNORECASE)),
)

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-+/=]{8,}"),
    re.compile(r"\b(?:sk|rk|pk)-[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)

SYSTEM_INJECTION_RE = re.compile(
    r"^\s*(?:<SYSTEM_MESSAGE>|<system-reminder>|<environment_context>|<local-command-)",
    re.IGNORECASE,
)

SPEAKER_RE = re.compile(
    r"^(user|human|me|assistant|agent|ai|claude|gemini|codex)\s*:\s*(.*)$",
    re.IGNORECASE,
)

MAX_ASSISTANT_SNIPPET = 600
MAX_USER_SNIPPET = 1000


def redact_secrets(text: str) -> str:
    result = text
    for pat in SECRET_PATTERNS:
        if "bearer" in pat.pattern.lower():
            result = pat.sub("Bearer [REDACTED]", result)
        else:
            result = pat.sub("[REDACTED]", result)
    return result


def _is_system_injection(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return bool(SYSTEM_INJECTION_RE.match(stripped))


def _trim(text: str, limit: int) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) > limit:
        return cleaned[: limit - 3].rstrip() + "..."
    return cleaned


def _extract_text_parts(content: object, *, allow_tool_results: bool = False) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: list[str] = []
        for part in content:
            if isinstance(part, str):
                chunks.append(part)
            elif isinstance(part, dict):
                ptype = str(part.get("type", "")).lower()
                if ptype == "tool_result" and not allow_tool_results:
                    continue
                if ptype in ("tool_use", "function_call", "function_call_output"):
                    continue
                if ptype in ("text", "input_text", "output_text", ""):
                    txt = part.get("text") or part.get("content")
                    if isinstance(txt, str):
                        chunks.append(txt)
        return "\n".join(c for c in chunks if c)
    if isinstance(content, dict):
        txt = content.get("text") or content.get("content")
        return txt if isinstance(txt, str) else ""
    return ""


def _detect_harness(path: Path, harness_hint: str | None) -> str:
    if harness_hint:
        return harness_hint
    parts = [p.lower() for p in path.parts]
    if ".claude" in parts:
        return "claude-code"
    if ".codex" in parts:
        return "codex"
    if ".gemini" in parts:
        if "chats" in parts and path.suffix.lower() == ".json":
            return "gemini-cli"
        return "antigravity"
    return "generic"


def _parse_claude_record(rec: dict) -> dict | None:
    rtype = rec.get("type")
    if rtype not in ("user", "assistant"):
        return None
    if rec.get("isMeta") or rec.get("isSidechain"):
        return None
    msg = rec.get("message")
    if not isinstance(msg, dict):
        return None
    text = _extract_text_parts(msg.get("content"), allow_tool_results=False)
    if not text or (rtype == "user" and _is_system_injection(text)):
        return None
    return {"role": rtype, "text": text, "timestamp": rec.get("timestamp")}


def _parse_codex_record(rec: dict) -> dict | None:
    if rec.get("type") != "response_item":
        return None
    payload = rec.get("payload")
    if not isinstance(payload, dict) or payload.get("type") != "message":
        return None
    role = str(payload.get("role", "")).lower()
    if role not in ("user", "assistant"):
        return None
    text = _extract_text_parts(payload.get("content"), allow_tool_results=False)
    if not text or (role == "user" and _is_system_injection(text)):
        return None
    return {"role": role, "text": text, "timestamp": rec.get("timestamp")}


def _parse_generic_record(rec: dict) -> dict | None:
    role_raw = rec.get("role") or rec.get("type") or rec.get("speaker")
    if not isinstance(role_raw, str):
        return None
    role_l = role_raw.lower()
    if role_l in ("user", "human"):
        role = "user"
    elif role_l in ("assistant", "agent", "ai", "model", "gemini", "claude", "codex"):
        role = "assistant"
    else:
        return None
    if rec.get("isMeta") or rec.get("isSidechain"):
        return None
    content = rec.get("content")
    if content is None:
        content = rec.get("text")
    if content is None and isinstance(rec.get("message"), dict):
        content = rec["message"].get("content")
    text = _extract_text_parts(content, allow_tool_results=False)
    if not text or (role == "user" and _is_system_injection(text)):
        return None
    return {"role": role, "text": text, "timestamp": rec.get("timestamp")}


def _extract_markdown_turns(text: str) -> list[dict]:
    turns: list[dict] = []
    cur_role: str | None = None
    cur_lines: list[str] = []

    def flush() -> None:
        nonlocal cur_role, cur_lines
        if cur_role and cur_lines:
            joined = "\n".join(cur_lines).strip()
            if joined and not (cur_role == "user" and _is_system_injection(joined)):
                turns.append({"role": cur_role, "text": joined, "timestamp": None})
        cur_role = None
        cur_lines = []

    for line in text.splitlines():
        m = SPEAKER_RE.match(line.strip())
        if m:
            flush()
            speaker = m.group(1).lower()
            cur_role = "user" if speaker in ("user", "human", "me") else "assistant"
            cur_lines = [m.group(2)]
        elif cur_role is not None:
            cur_lines.append(line)
    flush()
    return turns


def extract_turns(path: Path, harness_hint: str | None = None) -> list[dict]:
    harness = _detect_harness(path, harness_hint)
    suffix = path.suffix.lower()
    turns: list[dict] = []

    if suffix in (".md", ".txt"):
        try:
            return _extract_markdown_turns(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return []

    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            return []
        messages = data.get("messages") if isinstance(data, dict) else (data if isinstance(data, list) else [])
        if isinstance(messages, list):
            for rec in messages:
                if isinstance(rec, dict):
                    turn = _parse_generic_record(rec)
                    if turn:
                        turns.append(turn)
        return turns

    # JSONL streaming read
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(rec, dict):
                    continue
                if harness == "claude-code":
                    turn = _parse_claude_record(rec)
                elif harness == "codex":
                    turn = _parse_codex_record(rec)
                else:
                    turn = _parse_generic_record(rec)
                if turn:
                    turns.append(turn)
    except OSError:
        return []
    return turns


def _discover_files(home: Path, harness: str | None) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    if harness in (None, "claude-code"):
        base = home / ".claude" / "projects"
        if base.is_dir():
            for p in base.rglob("*.jsonl"):
                if "subagents" in p.parts:
                    continue
                found.append((p, "claude-code"))
    if harness in (None, "codex"):
        base = home / ".codex" / "sessions"
        if base.is_dir():
            for p in base.rglob("*.jsonl"):
                found.append((p, "codex"))
    if harness in (None, "gemini-cli"):
        base = home / ".gemini" / "tmp"
        if base.is_dir():
            for p in base.rglob("chats/*.json"):
                found.append((p, "gemini-cli"))
    if harness in (None, "antigravity"):
        base = home / ".gemini"
        if base.is_dir():
            for p in base.rglob("transcript.jsonl"):
                found.append((p, "antigravity"))
    return found


def _expand_explicit_paths(paths: list[Path], harness: str | None) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    for raw in paths:
        p = raw.expanduser()
        if p.is_file():
            found.append((p, _detect_harness(p, harness)))
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file() and child.suffix.lower() in (".jsonl", ".json", ".md", ".txt"):
                    if "subagents" in child.parts:
                        continue
                    found.append((child, _detect_harness(child, harness)))
    return found


def _match_cue(text: str) -> str | None:
    for label, pat in CORRECTION_CUES:
        if pat.search(text):
            return label
    return None


def mine_transcripts(
    paths: list[Path] | None = None,
    auto: bool = False,
    harness: str | None = None,
    limit: int = 30,
    days: int = 90,
    home: Path | None = None,
) -> list[dict]:
    resolved_home = (home or Path.home()).expanduser()
    targets: list[tuple[Path, str]] = []
    if auto:
        targets.extend(_discover_files(resolved_home, harness))
    if paths:
        targets.extend(_expand_explicit_paths(paths, harness))

    seen: set[Path] = set()
    cutoff = time.time() - (max(1, days) * 86400)
    candidates: list[dict] = []

    for path, detected_harness in targets:
        try:
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            stat = path.stat()
            if stat.st_mtime < cutoff:
                continue
        except OSError:
            continue

        turns = extract_turns(path, harness_hint=detected_harness)
        last_assistant = ""
        for idx, turn in enumerate(turns):
            if turn["role"] == "assistant":
                last_assistant = turn["text"]
                continue
            cue = _match_cue(turn["text"])
            if cue:
                candidates.append(
                    {
                        "source_file": str(path),
                        "harness": detected_harness,
                        "timestamp": turn.get("timestamp") or "",
                        "mtime": stat.st_mtime,
                        "turn_index": idx,
                        "prior_assistant": _trim(redact_secrets(last_assistant), MAX_ASSISTANT_SNIPPET),
                        "user_correction": _trim(redact_secrets(turn["text"]), MAX_USER_SNIPPET),
                        "matched_cue": cue,
                    }
                )

    candidates.sort(key=lambda c: (c["timestamp"], c["mtime"], c["turn_index"]), reverse=True)
    for c in candidates:
        c.pop("mtime", None)
        c.pop("turn_index", None)
    return candidates[: max(1, limit)]
