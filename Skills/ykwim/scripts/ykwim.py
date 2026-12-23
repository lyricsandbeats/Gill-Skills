#!/usr/bin/env python3
"""You Know What I Mean (YKWIM) — layered local store, hook, and miner CLI.

Zero external dependencies (Python 3.10+ stdlib only).
Personal meanings live outside the skill repo in ${YKWIM_HOME:-~/.ykwim}/
and optional <project-root>/.ykwim/.
"""
from __future__ import annotations

import argparse
import json
import os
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


def cmd_init(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    target = _init_store(args.scope, cwd, shared=args.shared)
    mode = " (shared team mode)" if (args.scope == "project" and args.shared) else ""
    print(f"YKWIM initialized {args.scope} store at {target}{mode}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    cfg = load_effective_config(cwd)
    payload = {
        "enabled": cfg["enabled"],
        "enabled_source": cfg["enabled_source"],
        "capture_mode": cfg["capture_mode"],
        "max_injected_entries": cfg["max_injected_entries"],
        "global_dir": str(cfg["global_dir"]),
        "global_initialized": cfg["global_initialized"],
        "project_dir": str(cfg["project_dir"]) if cfg["project_dir"] else None,
        "project_tracked_shared": cfg["project_tracked_shared"],
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        state = "ON" if payload["enabled"] else "OFF"
        print(f"YKWIM: {state} (source: {payload['enabled_source']}, mode: {payload['capture_mode']})")
        print(f"Global store: {payload['global_dir']} ({'initialized' if payload['global_initialized'] else 'not initialized'})")
        if payload["project_dir"]:
            tracked = " [git-tracked shared]" if payload["project_tracked_shared"] else ""
            print(f"Project store: {payload['project_dir']}{tracked}")
        else:
            print("Project store: none")
    return 0


def cmd_toggle(args: argparse.Namespace, enabled: bool) -> int:
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    target = _set_enabled(enabled, args.scope, cwd)
    state = "ON" if enabled else "OFF"
    print(f"YKWIM switched {state} ({args.scope}: {target})")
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

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
