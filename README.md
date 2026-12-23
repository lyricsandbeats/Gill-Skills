# Gill Skills (`gill-skills`)

A personal collection of Markdown-based [Agent Skills](https://skills.sh) (`SKILL.md`) built to work across CLI agents (**Claude Code, Goose, Codex, OpenCode, Gemini CLI, Cursor**, and others) as well as chat environments.

## Quick Install (`npx skills`)

Use `skills@latest` so the CLI automatically skips project-only targets (like PromptScript) during global installs.

* **Interactive Picker (choose skills + target agents):**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills -g
  ```

* **Install a specific skill directly:**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout -g
  ```

* **Bypass agent auto-detection (install to universal `~/.agents/skills/`):**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills -g -a universal
  ```

* **Install all skills in this repo:**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills --all
  ```

* **Preview available skills without installing:**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills --list
  ```

*(Drop `-g` for a project-only install in your current repo. In Claude Code, run `/reload-skills` if you install a skill during an active session.)*

> **Note on PromptScript:** If you see a `PromptScript does not support global skill installation` warning, your terminal ran a cached CLI older than `v1.7.5`. Re-run with `npx --yes skills@latest ...` to force the latest version, pass `-a universal`, or target specific agents explicitly (e.g., `-a claude-code -a codex`).

---

## Available Skills

| Skill | Description | Docs |
| :--- | :--- | :--- |
| **`brand-handle-scout`** | Brainstorm non-generic project names, check standard-priced `.com` availability, detect iOS App Store title collisions via Apple's iTunes Search API, verify handle parity across a selectable social platform checklist, and prepare gated launch packets. | [README](./Skills/brand-handle-scout/README.md) · [SKILL.md](./Skills/brand-handle-scout/SKILL.md) |
| **`dj-music-cleanup`** | Organize Rekordbox playlists from XML, review DJ imports, clean up credits and mix names, research genres and apply approved tags in Apple Music on macOS. | [README](./Skills/dj-music-cleanup/README.md) · [SKILL.md](./Skills/dj-music-cleanup/SKILL.md) |
| **`ykwim`** | You Know What I Mean — learn from user corrections across sessions with hybrid auto-save/confirm capture, layered private Markdown memory, read-only multi-harness transcript mining, and optional `SessionStart` adapters. | [README](./Skills/ykwim/README.md) · [SKILL.md](./Skills/ykwim/SKILL.md) |

### Install DJ Music Cleanup

```bash
npx skills@latest add lyricsandbeats/Gill-Skills --skill dj-music-cleanup -g
```

For Claude ZIP upload, Claude Code, Gemini CLI, Antigravity and other targets, use the [multi-agent installer](./Skills/dj-music-cleanup/README.md#choose-your-agents). Start with “Use $dj-music-cleanup setup.” Live Apple Music editing requires macOS, Apple Music and Python 3.11+. You can also review an exported track list.

### Install You Know What I Mean (`ykwim`)

```bash
npx skills@latest add lyricsandbeats/Gill-Skills --skill ykwim -g
```

Zero-dependency Python 3.10+ helper CLI and optional harness adapters (`claude-code`, `antigravity`, `codex`, `gemini-cli`) are bundled inside [`Skills/ykwim/`](./Skills/ykwim/README.md).

---

## Update Gill Skills

Use Node.js 22.20 or newer. Run these commands with Git and npm available.

```sh
# Check installed global Gill skills
npx github:lyricsandbeats/Gill-Skills check

# Update installed global Gill skills
npx github:lyricsandbeats/Gill-Skills update

# Update a single Gill skill
npx github:lyricsandbeats/Gill-Skills update dj-music-cleanup

# Update one project installation from its project root
npx github:lyricsandbeats/Gill-Skills update brand-handle-scout --project
```

The command targets installations tracked by the skills CLI under this GitHub repository. Use the installed name for renamed skills. Manual ZIP uploads and copies use their original installation method. Checks run on demand. A check can return exit code 1 when updates are available, local changes are detected, or an error occurs. Read the printed result.

---

## Repository Structure

```text
gill-skills/
├── README.md
└── Skills/
    ├── dj-music-cleanup/  # Instructions, preferences and Apple Music helper
    ├── brand-handle-scout/
    │   ├── SKILL.md     # Core Agent Skill instructions and workflow
    │   └── README.md    # Detailed usage, examples, and optional API/MCP setup
    └── ykwim/
        ├── SKILL.md     # Core Agent Skill instructions and hybrid capture rules
        ├── README.md    # Install, setup, mining, toggle, and adapter docs
        ├── references/  # Capture rubric and setup/onboarding workflow
        ├── scripts/     # Zero-dependency Python CLI and transcript miner
        └── adapters/    # Optional session-start snippets and setup-adapter.sh
```

## Adding a New Skill

1. Create a new folder under `Skills/<skill-name>/`.
2. Add a `SKILL.md` file with valid `name` and `description` YAML frontmatter.
3. *(Optional)* Add a skill-specific `README.md` inside that folder for extra setup notes or examples.
4. Add a row to the **Available Skills** table above and push to `main`.