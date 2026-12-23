---
name: ykwim
description: >-
  Use when the user corrects a misunderstanding, defines personal shorthand or
  standing preferences, asks to remember/forget/undo/toggle/view learned
  meanings, or asks to set up or train YKWIM from writing examples or past
  conversations.
---

# You Know What I Mean (YKWIM)

Learn what the user actually means when they correct you, store it privately in layered Markdown (`~/.ykwim/meanings.md` global, `<repo>/.ykwim/meanings.md` project), and apply it in future sessions—without interrupting their work.

**Core rule:** Always complete the user's actual task first. Keep YKWIM output to **one terse footer line**.

## Hybrid Capture Decision

When switched on (`capture_mode: "hybrid"` default), classify each user message:

1. **Ignore (zero YKWIM output):** Normal iterations (*"make padding 12px"*), one-off task facts (*"timeout 5s"*), or typo fixes.
2. **Auto-save + 1-line notice (high confidence):** User explicitly defines recurring shorthand, scope, or standing rules (*"when I say X, I mean Y"*, *"never do Z when I say X"*), OR repeats an earlier correction—**and** target file is NOT git-tracked shared. Run `add`, then append:
   > `YKWIM saved (<scope>): "<trigger>" → <meaning>. Say "forget that" or "make that project-only" to change.`
3. **Ask 1-line confirmation (ambiguous OR git-tracked shared):** Correction could be one-off (*"give me 3 bullets instead of a full doc"*), OR `project_tracked_shared` is true. Do NOT write yet. Append:
   - Ambiguous: `YKWIM: Remember that "<trigger>" → <meaning> for future sessions? (yes / project-only / skip)`
   - Tracked shared: `YKWIM: .ykwim/meanings.md is git-tracked. Add "<trigger>" → <meaning> for the team, save globally, or skip?`

**Conflicts:** Reuse `--id <existing-slug>` with `add` so the entry updates in place (previous version is saved for `undo`). Never append a duplicate.

**Scope:** Default `global` for phrasing, tone, and general habits. Use `project` for repo-specific commands, branches, or domain terms.

## Quick Reference

Invoke through `python3` (if Python is unavailable, edit `~/.ykwim/meanings.md` or `.ykwim/meanings.md` directly in the same bullet format):

| Action | Command (`python3 <skill_dir>/scripts/ykwim.py ...`) |
| --- | --- |
| Status / on / off | `status` · `on [--scope project]` · `off [--scope project]` |
| Init global / project | `init` · `init --scope project [--shared]` |
| Add or update | `add --trigger "X" --mean "Y" [--not-mean "Z"] [--category "Shorthand & Vocabulary\|Intent & Scope Defaults\|Communication & Output Style"] [--scope global\|project] [--id slug]` |
| List / remove / move | `list` · `remove --id slug [--scope project]` · `move --id slug --to global\|project` |
| Undo last change | `undo [--scope global\|project]` |
| Render active context | `render [--cwd PATH]` |
| Mine past chats | `mine --auto [--limit 30 --days 90]` or `mine --path <file_or_dir>` |

## References

- **Hybrid rubric, scope rules, rationalization counters:** [references/capture-rules.md](./references/capture-rules.md)
- **Setup, writing samples, transcript mining, adapters:** [references/setup-workflow.md](./references/setup-workflow.md)
