# You Know What I Mean (`ykwim`)

Part of [`lyricsandbeats/Gill-Skills`](../../README.md).

A portable, harness-agnostic Agent Skill that learns what you *actually* mean when you correct an agent—so you don't have to keep repeating *"remember this for next time"*.

- **Hybrid capture:** Auto-saves clear durable preferences with a terse one-line undoable notice; asks a quick one-line yes/no confirmation when a correction might be a one-off.
- **Layered private memory:** Global meanings live in `~/.ykwim/meanings.md`; optional per-project overrides live in `<repo>/.ykwim/meanings.md` (excluded via `.git/info/exclude` by default, never committed into `Gill-Skills`).
- **Setup & catch-up:** Seed from writing examples/phrasing samples or scan past local transcripts across Claude Code, Codex, Gemini CLI, and Antigravity (read-only, secret-redacted, human-approved before saving).
- **Zero-dependency CLI:** Bundled Python 3.10+ stdlib script (`scripts/ykwim.py`) handles toggling (`on`/`off`), deduplication, conflict updates, undo, compact rendering, and transcript pre-filtering.
- **Optional harness adapters:** Opt-in `SessionStart` hook and instruction snippets under `adapters/` inject active meanings automatically when YKWIM is switched on.

## Install

```bash
# Global install via npx skills (interactive agent picker)
npx skills@latest add lyricsandbeats/Gill-Skills --skill ykwim -g

# Bypass agent auto-detection (universal ~/.agents/skills/)
npx skills@latest add lyricsandbeats/Gill-Skills --skill ykwim -g -a universal

# Target specific agents non-interactively
npx skills@latest add lyricsandbeats/Gill-Skills --skill ykwim -g -a claude-code -a codex

# Project-only install (current repo)
npx skills@latest add lyricsandbeats/Gill-Skills --skill ykwim
```

*(In Claude Code, run `/reload-skills` if you install during an active session.)*

## Quick Start

1. **Initialize your private global store:**
   ```bash
   python3 <SKILL_DIR>/scripts/ykwim.py init
   ```
   *(Optional project layer: add `--scope project` inside a repo, or `--scope project --shared` for a team-tracked `.ykwim/meanings.md` while keeping `config.json` and `.history.jsonl` ignored.)*

2. **Optional — wire automatic session-start injection:**
   ```bash
   bash <SKILL_DIR>/adapters/setup-adapter.sh --harness <claude-code|antigravity|codex|gemini-cli|all>
   ```
   Add `--dry-run` to preview changes first. Existing configs are preserved and backed up with timestamped `.bak` files.

3. **Optional — seed from writing examples or past conversations:**
   Ask your agent: *"Set up YKWIM"* or run the read-only transcript miner directly:
   ```bash
   python3 <SKILL_DIR>/scripts/ykwim.py mine --auto --limit 30 --days 90
   ```

## On/Off Switch & Daily Commands

```bash
python3 <SKILL_DIR>/scripts/ykwim.py status
python3 <SKILL_DIR>/scripts/ykwim.py off                    # disable globally
python3 <SKILL_DIR>/scripts/ykwim.py off --scope project    # disable in current repo
python3 <SKILL_DIR>/scripts/ykwim.py on                     # re-enable
python3 <SKILL_DIR>/scripts/ykwim.py list                   # merged global + project meanings
python3 <SKILL_DIR>/scripts/ykwim.py undo                   # revert last change
```

You can also override the switch for a single session with `YKWIM_ENABLED=0` or `YKWIM_ENABLED=1`, and change `"capture_mode"` in `~/.ykwim/config.json` between `"hybrid"` (default), `"confirm"`, and `"auto"`.

## Requirements

- Standalone `SKILL.md` works in any Agent Skills-compatible harness (falls back to direct Markdown edits in `~/.ykwim/meanings.md`).
- Helper CLI (`scripts/ykwim.py`) and miner (`scripts/ykwim_mine.py`) require **Python 3.10+** (stdlib only, zero third-party packages).
- Adapter installer (`adapters/setup-adapter.sh`) requires `bash` and `python3`.

## Keep Private Data Out of Git

YKWIM stores your personal meanings outside this repository in `${YKWIM_HOME:-~/.ykwim}/`. In project mode, `.ykwim/` is added to `.git/info/exclude` by default so your personal repo preferences stay private. If you explicitly opt into `--shared`, `.ykwim/.gitignore` keeps `config.json` and `.history.jsonl` local, and YKWIM always asks for confirmation before modifying a git-tracked `.ykwim/meanings.md`.
