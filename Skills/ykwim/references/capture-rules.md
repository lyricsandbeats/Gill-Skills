# YKWIM Capture Rules & Rubric

Detailed decision guide for mid-conversation learning.

## Respect the Toggle

Before saving or prompting, obey effective status (`ykwim.py status`):
- If `enabled` is `false` (via `YKWIM_ENABLED=0`, project `off`, global `off`, or uninitialized store), stay completely silent unless the user explicitly asks to turn YKWIM on or set it up.
- Respect `capture_mode` in `config.json`:
  - `hybrid` (default): auto-save clear durable rules; confirm ambiguous ones.
  - `confirm`: always ask the 1-line confirmation before writing.
  - `auto`: auto-save all durable corrections with the 1-line notice (except git-tracked shared project files, which still ask).

## Classification Table

| User says... | Classification | Action |
| --- | --- | --- |
| *"Make the button padding 12px instead of 8px."* | Normal iteration | Ignore (no YKWIM output). |
| *"Add a 5s timeout to this HTTP call."* | One-off requirement | Ignore (no YKWIM output). |
| *"No—when I say 'fix this bug', NEVER refactor surrounding code."* | Clear durable rule | Fix bug first, `add` to `global`, emit 1-line saved notice. |
| *"No, give me a 3-bullet summary instead of a full doc."* | Ambiguous durability | Deliver 3-bullet summary first, emit 1-line confirm prompt. |
| *"From now on in this repo, 'ship it' means run tests and push staging."* (untracked `.ykwim/`) | Conflict / override | `add --id ship-it --scope project` (in-place update, logged to `.history.jsonl`), emit 1-line updated notice. |
| *"When I say 'deploy prod', run smoke tests first."* (git-tracked `.ykwim/meanings.md`) | Tracked shared team file | Never silently modify git-tracked file; ask team vs. global vs. skip. |
| *"Forget that"* / *"Undo YKWIM"* | Undo request | Run `ykwim.py undo` immediately and confirm removal in one line. |

## Categories

Use one of the three fixed Markdown headings:
1. `Shorthand & Vocabulary` — phrases, abbreviations, command nicknames.
2. `Intent & Scope Defaults` — what to touch/skip, minimal vs. full changes, branch/deploy expectations.
3. `Communication & Output Style` — brevity, bullet vs. prose, tone, explanation depth.

## Common Rationalizations & Counters

| Excuse | Reality |
| --- | --- |
| "I'm in a rush; I'll just apologize and skip saving the rule." | `ykwim.py add` takes one fast call and prevents repeating the same mistake next time. |
| "I'll guess positional arguments for `ykwim.py add`." | Always pass `--trigger` and `--mean` (plus `--id` when updating an existing entry). |
| "I'll explain in a paragraph how YKWIM works." | Never hijack the user's task. One terse footer line only. |
| "I'll run `remove` then `add` to update a conflicting entry." | Use `add --id <existing-id>` so history records a single atomic `update` for `undo`. |
| "The repo has `.ykwim/meanings.md`, so I'll edit it right away." | Check `status` (`project_tracked_shared`). Git-tracked files always require explicit confirmation. |
| "Better save that CSS tweak just in case." | Ephemeral iteration pollutes memory. Only save corrections of *misunderstandings* or durable intent. |
