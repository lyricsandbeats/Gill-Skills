#!/usr/bin/env bash
set -euo pipefail

# Optional adapter setup helper for You Know What I Mean (YKWIM).
# Preserves existing harness configs, writes timestamped .bak backups,
# and is safe to re-run (idempotent).

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
YKWIM_PY="$SKILL_DIR/scripts/ykwim.py"

HARNESS=""
SCOPE="global"
TARGET_CWD="$(pwd)"
DRY_RUN="0"

usage() {
  cat <<'EOF'
Usage: bash setup-adapter.sh --harness <claude-code|antigravity|codex|gemini-cli|all> [--scope global|project] [--cwd PATH] [--dry-run]
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --harness)
      HARNESS="${2:-}"
      shift 2
      ;;
    --scope)
      SCOPE="${2:-}"
      shift 2
      ;;
    --cwd)
      TARGET_CWD="${2:-}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN="1"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "$HARNESS" ]]; then
  echo "Error: --harness is required." >&2
  usage >&2
  exit 2
fi

if [[ "$SCOPE" != "global" && "$SCOPE" != "project" ]]; then
  echo "Error: --scope must be 'global' or 'project'." >&2
  exit 2
fi

python3 - "$HARNESS" "$SCOPE" "$TARGET_CWD" "$YKWIM_PY" "$DRY_RUN" <<'PY'
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

harness, scope, target_cwd_raw, ykwim_py, dry_run_raw = sys.argv[1:6]
dry_run = dry_run_raw == "1"
home = Path.home()
target_cwd = Path(target_cwd_raw).resolve()
stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")

START_MARK = "<!-- ykwim:start -->"
END_MARK = "<!-- ykwim:end -->"


def backup_if_exists(path: Path) -> None:
    if path.exists():
        bak = path.with_name(f"{path.name}.bak.{stamp}")
        shutil.copy2(path, bak)


def write_text_safe(path: Path, content: str) -> None:
    if dry_run:
        print(f"[dry-run] Would update {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    backup_if_exists(path)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
    print(f"Updated {path}")


def read_json_obj(path: Path) -> dict:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise SystemExit(f"Expected JSON object in {path}")
    return data


def install_claude_code() -> None:
    path = (home / ".claude" / "settings.json") if scope == "global" else (target_cwd / ".claude" / "settings.json")
    data = read_json_obj(path)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise SystemExit(f"Expected 'hooks' object in {path}")
    ss = hooks.setdefault("SessionStart", [])
    if not isinstance(ss, list):
        raise SystemExit(f"Expected 'hooks.SessionStart' array in {path}")

    cmd = f"python3 {ykwim_py} hook --harness claude-code"
    entry = {"hooks": [{"type": "command", "command": cmd, "timeout": 10}]}

    filtered = []
    for item in ss:
        if isinstance(item, dict) and isinstance(item.get("hooks"), list):
            if any("ykwim.py hook --harness claude-code" in str(h.get("command", "")) for h in item["hooks"] if isinstance(h, dict)):
                continue
        filtered.append(item)
    filtered.append(entry)
    hooks["SessionStart"] = filtered
    write_text_safe(path, json.dumps(data, indent=2) + "\n")


def install_antigravity() -> None:
    path = (home / ".gemini" / "config" / "hooks.json") if scope == "global" else (target_cwd / ".agents" / "hooks.json")
    data = read_json_obj(path)
    cmd = f"python3 {ykwim_py} hook --harness antigravity"
    data["ykwim"] = {
        "SessionStart": [
            {
                "type": "command",
                "command": cmd,
                "timeout": 10,
            }
        ]
    }
    write_text_safe(path, json.dumps(data, indent=2) + "\n")


def install_markdown(path: Path) -> None:
    block = "\n".join([
        START_MARK,
        "## YKWIM (You Know What I Mean)",
        f"If `ykwim` is installed, run `python3 {ykwim_py} render` at the start of a session and apply any active meanings it prints (it prints nothing when switched off).",
        "When active and the user corrects a misunderstanding, follow the `ykwim` skill: finish the user's task first, then auto-save clear durable preferences with a one-line undoable notice or ask a one-line yes/no confirmation when ambiguous.",
        END_MARK,
    ])
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    pattern = re.compile(rf"{re.escape(START_MARK)}.*?{re.escape(END_MARK)}", re.DOTALL)
    if pattern.search(existing):
        updated = pattern.sub(block, existing)
    elif existing:
        sep = "\n\n" if not existing.endswith("\n\n") else ""
        if existing.endswith("\n") and not existing.endswith("\n\n"):
            sep = "\n"
        updated = f"{existing}{sep}{block}\n"
    else:
        updated = f"{block}\n"
    write_text_safe(path, updated)


def install_codex() -> None:
    path = (home / ".codex" / "AGENTS.md") if scope == "global" else (target_cwd / "AGENTS.md")
    install_markdown(path)


def install_gemini_cli() -> None:
    path = (home / ".gemini" / "GEMINI.md") if scope == "global" else (target_cwd / "GEMINI.md")
    install_markdown(path)


handlers = {
    "claude-code": install_claude_code,
    "antigravity": install_antigravity,
    "codex": install_codex,
    "gemini-cli": install_gemini_cli,
}

if harness == "all":
    for fn in handlers.values():
        fn()
elif harness in handlers:
    handlers[harness]()
else:
    raise SystemExit(f"Unsupported harness: {harness}")
PY
