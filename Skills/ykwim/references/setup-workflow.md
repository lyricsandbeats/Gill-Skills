# YKWIM Setup & Catch-Up Workflow

Use this workflow when the user asks to set up, initialize, train, or seed YKWIM from writing examples or past conversations.

## 1. Initialize Storage

1. Initialize the user's global private store:
   ```bash
   python3 <skill_dir>/scripts/ykwim.py init
   ```
2. Optionally initialize a project store inside a repo:
   - Private (default, adds `.ykwim/` to `.git/info/exclude`):
     ```bash
     python3 <skill_dir>/scripts/ykwim.py init --scope project
     ```
   - Team-shared (commits `.ykwim/meanings.md`, ignores `.history.jsonl` and `config.json`):
     ```bash
     python3 <skill_dir>/scripts/ykwim.py init --scope project --shared
     ```

## 2. Path A — Writing Examples & Phrasing Samples

When the user pastes example prompts, style notes, or points to local Markdown/text files:
1. Read only what the user provided.
2. Extract recurring shorthand, implicit scope defaults, and communication preferences.
3. Present a compact candidate table with columns: `Trigger`, `I mean`, `Not`, `Category`, `Scope (global/project)`.
4. **Approval gate:** Save ONLY entries the user explicitly approves or edits:
   ```bash
   python3 <skill_dir>/scripts/ykwim.py add \
     --trigger "..." --mean "..." --not-mean "..." \
     --category "..." --scope global \
     --source writing-sample
   ```

## 3. Path B — Mine Past Conversations (Read-Only)

1. Run the read-only miner CLI (auto-discovers Claude Code, Codex, Gemini CLI, and Antigravity local transcript stores, or scans explicit `--path` exports):
   ```bash
   python3 <skill_dir>/scripts/ykwim.py mine --auto --limit 30 --days 90
   # Or explicit file/dir:
   python3 <skill_dir>/scripts/ykwim.py mine --path /path/to/export.md
   ```
   The miner skips tool outputs, sidechains/subagents, and system injections, and redacts common secret patterns before printing.
2. Synthesize deduplicated candidate meanings from the compact digest (drop one-off task corrections).
3. Present candidates to the user for approval/editing.
4. **Approval gate:** Never auto-save mined candidates. Save ONLY approved items with `--source mined-transcript`.

## 4. Path C — Optional Harness Adapters

Offer to install the thin session-start adapter so YKWIM loads automatically at the start of each session:
```bash
bash <skill_dir>/adapters/setup-adapter.sh --harness <claude-code|antigravity|codex|gemini-cli|all>
```
Pass `--dry-run` first if the user wants to preview config changes. Existing hooks and rules are preserved and backed up with timestamped `.bak` files.
