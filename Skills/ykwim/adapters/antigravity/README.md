# YKWIM Adapter for Antigravity

Automatically injects your active YKWIM meanings and hybrid capture reminder at `SessionStart` using Antigravity's strict protojson hook contract (emits `{}` when YKWIM is switched off).

## Automatic Setup

From wherever `ykwim` is installed (for example `~/.gemini/config/skills/ykwim` or `~/.agents/skills/ykwim`):

```bash
bash <SKILL_DIR>/adapters/setup-adapter.sh --harness antigravity
```

Use `--scope project --cwd /path/to/repo` to write `.agents/hooks.json` in a single workspace, or add `--dry-run` to preview without writing.

## Manual Setup

Merge the `"ykwim"` entry from [`hooks.snippet.json`](./hooks.snippet.json) into `~/.gemini/config/hooks.json` (or `<repo>/.agents/hooks.json`), updating the path if you installed `ykwim` elsewhere.
