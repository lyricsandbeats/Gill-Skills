# Gill Skills (`gill-skills`)

A personal collection of portable, pure-Markdown [Agent Skills](https://skills.sh) (`SKILL.md`) built to work across CLI agents (**Claude Code, Goose, Codex, OpenCode, Gemini CLI, Cursor**, and others) as well as chat environments.

## Quick Install (`npx skills`)

Use the open Agent Skills CLI to browse and install skills from this repository.

* **Interactive Picker (choose skills + target agents):**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills -g
  ```

* **Install a specific skill directly:**
  ```bash
  npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout -g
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

---

## Available Skills

| Skill | Description | Docs |
| :--- | :--- | :--- |
| **`brand-handle-scout`** | Brainstorm non-generic project names, check standard-priced `.com` availability, verify handle parity across a selectable social platform checklist, and prepare gated launch packets. | [README](./skills/brand-handle-scout/README.md) · [SKILL.md](./skills/brand-handle-scout/SKILL.md) |

---

## Managing Installed Skills

```bash
# List installed global skills
npx skills list -g

# Pull the latest updates for all installed skills
npx skills update

# Remove a specific skill
npx skills remove brand-handle-scout
```

---

## Repository Structure

```text
gill-skills/
├── README.md
└── skills/
    └── brand-handle-scout/
        ├── SKILL.md     # Core Agent Skill instructions and workflow
        └── README.md    # Detailed usage, examples, and optional API/MCP setup
```

## Adding a New Skill

1. Create a new folder under `skills/<skill-name>/`.
2. Add a `SKILL.md` file with valid `name` and `description` YAML frontmatter.
3. *(Optional)* Add a skill-specific `README.md` inside that folder for extra setup notes or examples.
4. Add a row to the **Available Skills** table above and push to `main`.