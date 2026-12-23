# YKWIM Adapter for Claude Code

Automatically injects your active YKWIM meanings and hybrid capture reminder at `SessionStart` (and stays completely silent when YKWIM is switched off).

## Automatic Setup

From wherever `ykwim` is installed (for example `~/.claude/skills/ykwim` or `~/.agents/skills/ykwim`):

```bash
bash <SKILL_DIR>/adapters/setup-adapter.sh --harness claude-code
```

Use `--scope project --cwd /path/to/repo` to write `.claude/settings.json` in a single repository, or add `--dry-run` to preview without writing.

## Manual Setup

Merge the snippet in [`settings.snippet.json`](./settings.snippet.json) into `~/.claude/settings.json` (replacing the script path if you installed `ykwim` in a different directory).
