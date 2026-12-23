#!/usr/bin/env python3
"""You Know What I Mean (YKWIM) — layered local store, hook, and miner CLI.

Zero external dependencies (Python 3.10+ stdlib only).
Personal meanings live outside the skill repo in ${YKWIM_HOME:-~/.ykwim}/
and optional <project-root>/.ykwim/.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CATEGORIES: tuple[str, str, str] = (
    "Shorthand & Vocabulary",
    "Intent & Scope Defaults",
    "Communication & Output Style",
)

DEFAULT_CONFIG: dict[str, object] = {
    "enabled": True,
    "capture_mode": "hybrid",
    "max_injected_entries": 40,
}

EMPTY_MEANINGS_TEMPLATE = """# YKWIM Meanings

<!-- Managed by YKWIM. Safe to edit by hand. -->

## Shorthand & Vocabulary

## Intent & Scope Defaults

## Communication & Output Style
"""


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_bool_env(val: str | None) -> bool | None:
    if val is None or val.strip() == "":
        return None
    norm = val.strip().lower()
    if norm in ("1", "true", "yes", "on"):
        return True
    if norm in ("0", "false", "no", "off"):
        return False
    return None


def resolve_global_dir() -> Path:
    env_home = os.environ.get("YKWIM_HOME")
    if env_home:
        return Path(env_home).expanduser().resolve()
    return (Path.home() / ".ykwim").resolve()


def find_project_root(cwd: Path) -> Path | None:
    current = cwd.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".ykwim").is_dir() or (candidate / ".git").exists():
            return candidate
    return None


def _git_dir_for(project_root: Path) -> Path | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            cwd=project_root,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return None
        gd = Path(proc.stdout.strip())
        if not gd.is_absolute():
            gd = (project_root / gd).resolve()
        return gd
    except OSError:
        return None


def is_tracked_file(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        proc = subprocess.run(
            ["git", "ls-files", "--error-unmatch", str(path.name)],
            cwd=path.parent,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0
    except OSError:
        return False


def load_effective_config(cwd: Path) -> dict:
    global_dir = resolve_global_dir()
    global_cfg_path = global_dir / "config.json"
    global_meanings_path = global_dir / "meanings.md"
    global_initialized = global_cfg_path.is_file() or global_meanings_path.is_file()

    project_root = find_project_root(cwd)
    project_dir = (project_root / ".ykwim") if project_root and (project_root / ".ykwim").is_dir() else None
    project_cfg_path = (project_dir / "config.json") if project_dir else None

    g_cfg = _read_json(global_cfg_path) if global_cfg_path.is_file() else {}
    p_cfg = _read_json(project_cfg_path) if (project_cfg_path and project_cfg_path.is_file()) else {}

    env_enabled = _parse_bool_env(os.environ.get("YKWIM_ENABLED"))
    if env_enabled is not None:
        enabled = env_enabled
        enabled_source = "env"
    elif not global_initialized:
        enabled = False
        enabled_source = "uninitialized"
    elif isinstance(p_cfg.get("enabled"), bool):
        enabled = p_cfg["enabled"]
        enabled_source = "project"
    elif isinstance(g_cfg.get("enabled"), bool):
        enabled = g_cfg["enabled"]
        enabled_source = "global"
    else:
        enabled = True
        enabled_source = "default"

    capture_mode = p_cfg.get("capture_mode") or g_cfg.get("capture_mode") or DEFAULT_CONFIG["capture_mode"]
    if capture_mode not in ("hybrid", "confirm", "auto"):
        capture_mode = "hybrid"

    raw_max = p_cfg.get("max_injected_entries", g_cfg.get("max_injected_entries", DEFAULT_CONFIG["max_injected_entries"]))
    try:
        max_injected_entries = max(1, int(raw_max))
    except (TypeError, ValueError):
        max_injected_entries = int(DEFAULT_CONFIG["max_injected_entries"])

    project_tracked_shared = bool(project_dir and is_tracked_file(project_dir / "meanings.md"))

    return {
        "enabled": enabled,
        "enabled_source": enabled_source,
        "capture_mode": capture_mode,
        "max_injected_entries": max_injected_entries,
        "global_dir": global_dir,
        "project_dir": project_dir,
        "project_root": project_root,
        "global_initialized": global_initialized,
        "project_tracked_shared": project_tracked_shared,
    }


def _ensure_git_info_exclude(project_root: Path, entry: str = ".ykwim/") -> None:
    git_dir = _git_dir_for(project_root)
    if not git_dir:
        return
    exclude_path = git_dir / "info" / "exclude"
    exclude_path.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    lines = [line.strip() for line in existing.splitlines()]
    if entry in lines or entry.rstrip("/") in lines:
        return
    sep = "" if (not existing or existing.endswith("\n")) else "\n"
    _atomic_write(exclude_path, f"{existing}{sep}{entry}\n")


def _ensure_shared_local_gitignore(project_dir: Path) -> None:
    gi_path = project_dir / ".gitignore"
    required = ["config.json", ".history.jsonl"]
    existing = gi_path.read_text(encoding="utf-8") if gi_path.exists() else ""
    lines = [line.strip() for line in existing.splitlines()]
    to_add = [item for item in required if item not in lines]
    if not to_add:
        return
    sep = "" if (not existing or existing.endswith("\n")) else "\n"
    _atomic_write(gi_path, f"{existing}{sep}" + "\n".join(to_add) + "\n")


def _init_store(scope: str, cwd: Path, shared: bool = False) -> Path:
    if scope == "global":
        target = resolve_global_dir()
        target.mkdir(parents=True, exist_ok=True)
        cfg_path = target / "config.json"
        if not cfg_path.exists():
            _atomic_write(cfg_path, json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
        meanings_path = target / "meanings.md"
        if not meanings_path.exists():
            _atomic_write(meanings_path, EMPTY_MEANINGS_TEMPLATE)
        return target

    project_root = find_project_root(cwd) or cwd.resolve()
    target = project_root / ".ykwim"
    target.mkdir(parents=True, exist_ok=True)
    meanings_path = target / "meanings.md"
    if not meanings_path.exists():
        _atomic_write(meanings_path, EMPTY_MEANINGS_TEMPLATE)
    if shared:
        _ensure_shared_local_gitignore(target)
    else:
        _ensure_git_info_exclude(project_root, ".ykwim/")
    return target


def _set_enabled(enabled: bool, scope: str, cwd: Path) -> Path:
    if scope == "global":
        target = resolve_global_dir()
        target.mkdir(parents=True, exist_ok=True)
    else:
        project_root = find_project_root(cwd) or cwd.resolve()
        target = project_root / ".ykwim"
        target.mkdir(parents=True, exist_ok=True)
    cfg_path = target / "config.json"
    cfg = _read_json(cfg_path) if cfg_path.exists() else {}
    if scope == "global":
        merged = dict(DEFAULT_CONFIG)
        merged.update(cfg)
        cfg = merged
    cfg["enabled"] = enabled
    _atomic_write(cfg_path, json.dumps(cfg, indent=2) + "\n")
    return target


def _sanitize_field(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\r", " ").replace("\n", " ")).strip()


def slugify(text: str) -> str:
    cleaned = _sanitize_field(text).lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return (cleaned[:48].rstrip("-")) or "meaning"


def _strip_outer_quotes(text: str) -> str:
    s = text.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1].replace('\\"', '"')
    return s


def _escape_trigger(text: str) -> str:
    return _sanitize_field(text).replace('"', '\\"')


def _normalize_category(category: str | None) -> str:
    if not category:
        return CATEGORIES[0]
    norm = category.strip().lower()
    for cat in CATEGORIES:
        if cat.lower() == norm or norm in cat.lower():
            return cat
    return CATEGORIES[0]


def parse_meanings(text: str) -> list[dict]:
    entries: list[dict] = []
    current_category = CATEGORIES[0]
    current: dict | None = None

    def flush() -> None:
        nonlocal current
        if current and current.get("id") and (current.get("trigger") or current.get("mean")):
            current.setdefault("not_mean", "")
            current.setdefault("updated", datetime.date.today().isoformat())
            current.setdefault("source", "manual")
            entries.append(current)
        current = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("<!--"):
            continue
        if line.startswith("## "):
            flush()
            heading = line[3:].strip()
            current_category = _normalize_category(heading)
            continue
        m_id = re.match(r"^-\s+\*\*id:\*\*\s+`?([a-zA-Z0-9._-]+)`?\s*$", line)
        if m_id:
            flush()
            current = {
                "id": m_id.group(1),
                "category": current_category,
                "trigger": "",
                "mean": "",
                "not_mean": "",
                "updated": datetime.date.today().isoformat(),
                "source": "manual",
            }
            continue
        if current is None:
            continue
        m_trig = re.match(r"^-\s+\*\*When I say:\*\*\s+(.*)$", line)
        if m_trig:
            current["trigger"] = _strip_outer_quotes(m_trig.group(1))
            continue
        m_mean = re.match(r"^-\s+\*\*I mean:\*\*\s+(.*)$", line)
        if m_mean:
            current["mean"] = _sanitize_field(m_mean.group(1))
            continue
        m_not = re.match(r"^-\s+\*\*Not:\*\*\s+(.*)$", line)
        if m_not:
            current["not_mean"] = _sanitize_field(m_not.group(1))
            continue
        m_meta = re.match(r"^-\s+\*\*Updated:\*\*\s*([^|]+?)(?:\s*\|\s*\*\*Source:\*\*\s*(.+))?$", line)
        if m_meta:
            current["updated"] = m_meta.group(1).strip()
            if m_meta.group(2):
                current["source"] = m_meta.group(2).strip()
            continue

    flush()
    return entries


def serialize_meanings(entries: list[dict]) -> str:
    by_cat: dict[str, list[dict]] = {cat: [] for cat in CATEGORIES}
    for entry in entries:
        cat = _normalize_category(entry.get("category"))
        by_cat[cat].append(entry)

    parts: list[str] = [
        "# YKWIM Meanings",
        "",
        "<!-- Managed by YKWIM. Safe to edit by hand. -->",
        "",
    ]
    for cat in CATEGORIES:
        parts.append(f"## {cat}")
        parts.append("")
        for entry in by_cat[cat]:
            parts.append(f"- **id:** `{entry['id']}`")
            parts.append(f'  - **When I say:** "{_escape_trigger(entry["trigger"])}"')
            parts.append(f"  - **I mean:** {_sanitize_field(entry['mean'])}")
            not_mean = _sanitize_field(entry.get("not_mean", ""))
            if not_mean:
                parts.append(f"  - **Not:** {not_mean}")
            updated = entry.get("updated") or datetime.date.today().isoformat()
            source = _sanitize_field(entry.get("source") or "manual")
            parts.append(f"  - **Updated:** {updated} | **Source:** {source}")
            parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _store_dir_for(scope: str, cwd: Path, create: bool = False) -> Path | None:
    if scope == "global":
        target = resolve_global_dir()
        if create:
            target.mkdir(parents=True, exist_ok=True)
        return target if (create or target.is_dir()) else None
    project_root = find_project_root(cwd)
    if project_root is None:
        if not create:
            return None
        project_root = cwd.resolve()
    target = project_root / ".ykwim"
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target if (create or target.is_dir()) else None


def _read_store_entries(store_dir: Path | None) -> list[dict]:
    if not store_dir:
        return []
    path = store_dir / "meanings.md"
    if not path.is_file():
        return []
    return parse_meanings(path.read_text(encoding="utf-8"))


def _write_store_entries(store_dir: Path, entries: list[dict]) -> None:
    _atomic_write(store_dir / "meanings.md", serialize_meanings(entries))


def _append_history(store_dir: Path, record: dict) -> None:
    hist_path = store_dir / ".history.jsonl"
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    with hist_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _pop_history(store_dir: Path) -> dict | None:
    hist_path = store_dir / ".history.jsonl"
    if not hist_path.is_file():
        return None
    lines = [ln for ln in hist_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    last = json.loads(lines[-1])
    remaining = "\n".join(lines[:-1]) + ("\n" if len(lines) > 1 else "")
    _atomic_write(hist_path, remaining)
    return last if isinstance(last, dict) else None


def load_merged_entries(cwd: Path) -> list[dict]:
    global_dir = resolve_global_dir()
    project_root = find_project_root(cwd)
    project_dir = (project_root / ".ykwim") if (project_root and (project_root / ".ykwim").is_dir()) else None

    g_entries = _read_store_entries(global_dir)
    p_entries = _read_store_entries(project_dir)

    global_ids = {e["id"] for e in g_entries}
    merged: dict[str, dict] = {}
    for e in g_entries:
        item = dict(e)
        item["scope"] = "global"
        item["overrides_global"] = False
        merged[item["id"]] = item
    for e in p_entries:
        item = dict(e)
        item["scope"] = "project"
        item["overrides_global"] = item["id"] in global_ids
        merged[item["id"]] = item
    return list(merged.values())


def render_context(cwd: Path) -> str:
    cfg = load_effective_config(cwd)
    if not cfg["enabled"]:
        return ""
    entries = load_merged_entries(cwd)
    if not entries:
        return ""
    project_entries = [e for e in entries if e["scope"] == "project"]
    global_entries = sorted(
        [e for e in entries if e["scope"] == "global"],
        key=lambda e: e.get("updated", ""),
        reverse=True,
    )
    ordered = project_entries + global_entries
    cap = cfg["max_injected_entries"]
    shown = ordered[:cap]
    omitted = len(ordered) - len(shown)

    lines = ["YKWIM active meanings (apply when interpreting the user):"]
    for e in shown:
        tag = "[project] " if e["scope"] == "project" else ""
        not_part = f" (not: {e['not_mean']})" if e.get("not_mean") else ""
        lines.append(f'- {tag}"{e["trigger"]}" -> {e["mean"]}{not_part}')
    if omitted > 0:
        lines.append(f"...and {omitted} more in {cfg['global_dir'] / 'meanings.md'}")
    return "\n".join(lines) + "\n"


def _upsert_entry(store_dir: Path, new_entry: dict, action: str = "add") -> dict | None:
    entries = _read_store_entries(store_dir)
    before = None
    replaced = False
    for idx, existing in enumerate(entries):
        if existing["id"] == new_entry["id"]:
            before = dict(existing)
            entries[idx] = new_entry
            replaced = True
            break
    if not replaced:
        entries.append(new_entry)
    _append_history(
        store_dir,
        {
            "action": "update" if replaced else action,
            "id": new_entry["id"],
            "before": before,
            "after": new_entry,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        },
    )
    _write_store_entries(store_dir, entries)
    return before


def _remove_entry(store_dir: Path, entry_id: str) -> dict | None:
    entries = _read_store_entries(store_dir)
    before = None
    remaining: list[dict] = []
    for existing in entries:
        if existing["id"] == entry_id:
            before = dict(existing)
        else:
            remaining.append(existing)
    if before is None:
        return None
    _append_history(
        store_dir,
        {
            "action": "remove",
            "id": entry_id,
            "before": before,
            "after": None,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        },
    )
    _write_store_entries(store_dir, remaining)
    return before


def cmd_init(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    target = _init_store(args.scope, cwd, shared=args.shared)
    mode = " (shared team mode)" if (args.scope == "project" and args.shared) else ""
    print(f"YKWIM initialized {args.scope} store at {target}{mode}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    cfg = load_effective_config(cwd)
    g_count = len(_read_store_entries(cfg["global_dir"]))
    p_count = len(_read_store_entries(cfg["project_dir"]))
    payload = {
        "enabled": cfg["enabled"],
        "enabled_source": cfg["enabled_source"],
        "capture_mode": cfg["capture_mode"],
        "max_injected_entries": cfg["max_injected_entries"],
        "global_dir": str(cfg["global_dir"]),
        "global_initialized": cfg["global_initialized"],
        "global_entries": g_count,
        "project_dir": str(cfg["project_dir"]) if cfg["project_dir"] else None,
        "project_entries": p_count,
        "project_tracked_shared": cfg["project_tracked_shared"],
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        state = "ON" if payload["enabled"] else "OFF"
        print(f"YKWIM: {state} (source: {payload['enabled_source']}, mode: {payload['capture_mode']})")
        print(
            f"Global store: {payload['global_dir']} "
            f"({'initialized' if payload['global_initialized'] else 'not initialized'}, {g_count} entries)"
        )
        if payload["project_dir"]:
            tracked = " [git-tracked shared]" if payload["project_tracked_shared"] else ""
            print(f"Project store: {payload['project_dir']} ({p_count} entries){tracked}")
        else:
            print("Project store: none")
    return 0


def cmd_toggle(args: argparse.Namespace, enabled: bool) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    target = _set_enabled(enabled, args.scope, cwd)
    state = "ON" if enabled else "OFF"
    print(f"YKWIM switched {state} ({args.scope}: {target})")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    store_dir = _init_store(args.scope, cwd)
    trigger = _sanitize_field(args.trigger)
    mean = _sanitize_field(args.mean)
    not_mean = _sanitize_field(args.not_mean or "")
    entry_id = slugify(args.id if args.id else trigger)
    category = _normalize_category(args.category)
    entry = {
        "id": entry_id,
        "category": category,
        "trigger": trigger,
        "mean": mean,
        "not_mean": not_mean,
        "updated": datetime.date.today().isoformat(),
        "source": _sanitize_field(args.source or "live-correction"),
    }
    before = _upsert_entry(store_dir, entry)
    verb = "updated" if before else "saved"
    print(f'YKWIM {verb} ({args.scope}): "{entry["trigger"]}" -> {entry["mean"]} [id: {entry_id}]')
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    if args.scope == "all":
        items = load_merged_entries(cwd)
    else:
        store_dir = _store_dir_for(args.scope, cwd, create=False)
        items = [
            {**e, "scope": args.scope, "overrides_global": False}
            for e in _read_store_entries(store_dir)
        ]
    if args.json:
        print(json.dumps(items, indent=2))
        return 0
    if not items:
        print("No YKWIM meanings saved.")
        return 0
    for e in items:
        tag = f"[{e['scope']}]"
        not_part = f" (not: {e['not_mean']})" if e.get("not_mean") else ""
        print(f'{tag} {e["id"]}: "{e["trigger"]}" -> {e["mean"]}{not_part}')
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    store_dir = _store_dir_for(args.scope, cwd, create=False)
    if not store_dir:
        print(f"Entry '{args.id}' not found in {args.scope} store.", file=sys.stderr)
        return 1
    removed = _remove_entry(store_dir, args.id)
    if removed is None:
        print(f"Entry '{args.id}' not found in {args.scope} store.", file=sys.stderr)
        return 1
    print(f'YKWIM removed ({args.scope}): "{removed["trigger"]}" [id: {removed["id"]}]')
    return 0


def cmd_move(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    src_scope = "project" if args.to == "global" else "global"
    src_dir = _store_dir_for(src_scope, cwd, create=False)
    if not src_dir:
        print(f"Entry '{args.id}' not found in {src_scope} store.", file=sys.stderr)
        return 1
    removed = _remove_entry(src_dir, args.id)
    if removed is None:
        print(f"Entry '{args.id}' not found in {src_scope} store.", file=sys.stderr)
        return 1
    dst_dir = _init_store(args.to, cwd)
    moved = dict(removed)
    moved["updated"] = datetime.date.today().isoformat()
    _upsert_entry(dst_dir, moved, action="move")
    print(f'YKWIM moved "{moved["trigger"]}" [id: {moved["id"]}] from {src_scope} to {args.to}')
    return 0


def cmd_undo(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    store_dir = _store_dir_for(args.scope, cwd, create=False)
    if not store_dir:
        print(f"Nothing to undo in {args.scope} store.", file=sys.stderr)
        return 1
    record = _pop_history(store_dir)
    if record is None:
        print(f"Nothing to undo in {args.scope} store.", file=sys.stderr)
        return 1
    entries = _read_store_entries(store_dir)
    entry_id = record.get("id")
    before = record.get("before")
    remaining = [e for e in entries if e["id"] != entry_id]
    if isinstance(before, dict):
        remaining.append(before)
    _write_store_entries(store_dir, remaining)
    print(f"YKWIM undid {record.get('action', 'change')} for '{entry_id}' ({args.scope})")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    output = render_context(cwd)
    if output:
        sys.stdout.write(output)
    return 0


def cmd_mine(args: argparse.Namespace) -> int:
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import ykwim_mine

    paths = [Path(p) for p in args.path] if args.path else None
    candidates = ykwim_mine.mine_transcripts(
        paths=paths,
        auto=args.auto,
        harness=args.harness,
        limit=args.limit,
        days=args.days,
    )
    if args.json:
        print(json.dumps(candidates, indent=2))
        return 0
    if not candidates:
        print("No candidate corrections found.")
        return 0
    print(f"Found {len(candidates)} candidate correction(s):\n")
    for idx, c in enumerate(candidates, 1):
        print(f"### {idx}. [{c['harness']}] cue: `{c['matched_cue']}`")
        print(f"- **Source:** `{c['source_file']}`")
        if c.get("prior_assistant"):
            print(f"- **Prior assistant:** {c['prior_assistant']}")
        print(f"- **User correction:** {c['user_correction']}\n")
    return 0


def build_hook_payload(harness: str, cwd: Path) -> dict:
    cfg = load_effective_config(cwd)
    if not cfg["enabled"]:
        return {}

    rendered = render_context(cwd).strip()
    tracked_note = (
        " Project `.ykwim/meanings.md` is git-tracked shared: ALWAYS ask confirmation before editing project meanings."
        if cfg["project_tracked_shared"]
        else ""
    )
    directive = (
        f"YKWIM is active (mode: {cfg['capture_mode']}). "
        "Watch for user corrections of misunderstandings during this session. "
        "Always finish the user's task first; capture durable corrections per the `ykwim` skill "
        "(auto-save + 1-line undoable notice for clear durable rules; ask 1-line yes/no for ambiguous ones)."
        f"{tracked_note}"
    )
    text = f"{rendered}\n\n{directive}" if rendered else directive

    if harness == "claude-code":
        return {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": text,
            }
        }
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": text,
                }
            }
        ]
    }


def _read_hook_stdin() -> dict:
    if sys.stdin.isatty():
        return {}
    try:
        raw = sys.stdin.read()
    except OSError:
        return {}
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def cmd_hook(args: argparse.Namespace) -> int:
    stdin_data = _read_hook_stdin()
    if args.cwd:
        cwd = Path(args.cwd)
    elif isinstance(stdin_data.get("cwd"), str) and stdin_data["cwd"].strip():
        cwd = Path(stdin_data["cwd"])
    elif isinstance(stdin_data.get("workspacePaths"), list) and stdin_data["workspacePaths"]:
        first_ws = stdin_data["workspacePaths"][0]
        cwd = Path(first_ws) if isinstance(first_ws, str) and first_ws.strip() else Path.cwd()
    else:
        cwd = Path.cwd()

    payload = build_hook_payload(args.harness, cwd)
    print(json.dumps(payload))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ykwim", description="You Know What I Mean (YKWIM) local store CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize global or project YKWIM store")
    p_init.add_argument("--scope", choices=("global", "project"), default="global")
    p_init.add_argument("--cwd", help="Working directory for project discovery")
    p_init.add_argument("--shared", action="store_true", help="Prepare project store for team git tracking")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Show effective YKWIM status")
    p_status.add_argument("--cwd", help="Working directory for project discovery")
    p_status.add_argument("--json", action="store_true", help="Output JSON")
    p_status.set_defaults(func=cmd_status)

    p_on = sub.add_parser("on", help="Enable YKWIM")
    p_on.add_argument("--scope", choices=("global", "project"), default="global")
    p_on.add_argument("--cwd", help="Working directory for project discovery")
    p_on.set_defaults(func=lambda a: cmd_toggle(a, True))

    p_off = sub.add_parser("off", help="Disable YKWIM")
    p_off.add_argument("--scope", choices=("global", "project"), default="global")
    p_off.add_argument("--cwd", help="Working directory for project discovery")
    p_off.set_defaults(func=lambda a: cmd_toggle(a, False))

    p_add = sub.add_parser("add", help="Add or update a YKWIM meaning")
    p_add.add_argument("--trigger", required=True, help="Phrase or situation trigger")
    p_add.add_argument("--mean", required=True, help="What the user really means")
    p_add.add_argument("--not-mean", default="", help="What NOT to do")
    p_add.add_argument("--category", default=CATEGORIES[0], help="Category heading")
    p_add.add_argument("--scope", choices=("global", "project"), default="global")
    p_add.add_argument("--id", help="Optional slug ID")
    p_add.add_argument("--source", default="live-correction", help="Origin of this meaning")
    p_add.add_argument("--cwd", help="Working directory for project discovery")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List saved YKWIM meanings")
    p_list.add_argument("--scope", choices=("all", "global", "project"), default="all")
    p_list.add_argument("--cwd", help="Working directory for project discovery")
    p_list.add_argument("--json", action="store_true", help="Output JSON")
    p_list.set_defaults(func=cmd_list)

    p_remove = sub.add_parser("remove", help="Remove a YKWIM meaning by ID")
    p_remove.add_argument("--id", required=True, help="Entry slug ID")
    p_remove.add_argument("--scope", choices=("global", "project"), default="global")
    p_remove.add_argument("--cwd", help="Working directory for project discovery")
    p_remove.set_defaults(func=cmd_remove)

    p_move = sub.add_parser("move", help="Move an entry between global and project stores")
    p_move.add_argument("--id", required=True, help="Entry slug ID")
    p_move.add_argument("--to", choices=("global", "project"), required=True, help="Target scope")
    p_move.add_argument("--cwd", help="Working directory for project discovery")
    p_move.set_defaults(func=cmd_move)

    p_undo = sub.add_parser("undo", help="Undo the last store mutation")
    p_undo.add_argument("--scope", choices=("global", "project"), default="global")
    p_undo.add_argument("--cwd", help="Working directory for project discovery")
    p_undo.set_defaults(func=cmd_undo)

    p_render = sub.add_parser("render", help="Output compact prompt context for active meanings")
    p_render.add_argument("--cwd", help="Working directory for project discovery")
    p_render.set_defaults(func=cmd_render)

    p_mine = sub.add_parser("mine", help="Read-only scan of past transcripts for candidate corrections")
    p_mine.add_argument("--auto", action="store_true", help="Auto-discover local harness transcript stores")
    p_mine.add_argument("--path", action="append", default=[], help="Explicit file or directory path (repeatable)")
    p_mine.add_argument(
        "--harness",
        choices=("claude-code", "codex", "gemini-cli", "antigravity", "generic"),
        help="Optional harness format hint",
    )
    p_mine.add_argument("--limit", type=int, default=30, help="Maximum candidates to return")
    p_mine.add_argument("--days", type=int, default=90, help="Only scan files modified within N days")
    p_mine.add_argument("--json", action="store_true", help="Output JSON")
    p_mine.set_defaults(func=cmd_mine)

    p_hook = sub.add_parser("hook", help="Emit harness-compliant SessionStart hook JSON")
    p_hook.add_argument("--harness", choices=("claude-code", "antigravity"), required=True)
    p_hook.add_argument("--cwd", help="Optional explicit working directory override")
    p_hook.set_defaults(func=cmd_hook)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
