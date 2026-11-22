# Brand Handle Scout (`brand-handle-scout`)

A portable, pure-Markdown [Agent Skill](https://skills.sh) (`SKILL.md`) that turns any compatible LLM or CLI agent into a naming and availability scout. Give it a one-sentence project pitch, tick the social platforms you care about, and let the agent brainstorm non-generic names, check `.com` domain availability, probe handle parity, and prepare a human-in-the-loop launch packet.

- **Pure Markdown, zero dependencies:** Works natively across both CLI agents (via built-in `curl` / MCP tools) and chat environments.
- **Selectable platform checklist:** Check only the networks you plan to launch on—dynamically enforces platform rules (like X's 15-character username cap).
- **Human-in-the-loop safety:** Read-only availability checks run automatically; domain purchases and account setups always pause for explicit approval.

---

## Quick Install (`npx skills`)

Install globally across all projects using the open Agent Skills CLI—this launches an interactive picker to wire the skill into **Claude Code, Goose, Codex, OpenCode, Gemini CLI, Cursor**, and other detected agents:

```bash
npx skills@latest add lyricsandbeats/brand-handle-scout -g
```

### Other Install Options

- **Project-only install (current repo):**
  ```bash
  npx skills@latest add lyricsandbeats/brand-handle-scout
  ```
- **Target specific agents non-interactively:**
  ```bash
  npx skills@latest add lyricsandbeats/brand-handle-scout -g --agent claude-code --agent codex
  ```
- **Install from a local clone:**
  ```bash
  npx skills@latest add ./brand-handle-scout -g
  ```

*(In Claude Code, run `/reload-skills` if you installed it during an active session.)*

---

## How It Works

### 1. Intake & Selectable Platform Checklist
When invoked, the skill asks for a quick pitch, vibe, and which platforms you want to target:

- **Core Social (pre-selected by default):** Instagram, TikTok, X / Twitter, YouTube
- **Emerging & Community (optional):** Bluesky, Threads, Snapchat, Whatnot, Reddit
- **Builder & B2B (optional):** LinkedIn (company pages), GitHub
- **Custom Platforms:** Add any additional URL templates on the fly (e.g., `twitch.tv/<handle>`)

**Smart constraints applied automatically:**
- Checking **X** enforces a strict **15-character limit** on all generated candidates for 1:1 handle parity.
- Checking **Bluesky** flags that your `.com` domain can be verified directly as your `@yourdomain.com` handle.
- Checking **Threads** accounts for Instagram handle mirroring.

### 2. Collision-Filtered Brainstorming
Generates 10–15 non-generic candidates grouped by angle (action-verb, archival/spatial, compound brandables), pre-filtered against direct App Store/web collisions and awkward phonetics.

### 3. Live Availability Verification
- **In CLI Agents:** Queries public RDAP (`rdap.verisign.com` / `rdap.org`) or the Porkbun API via `curl`, and probes your selected social platforms—returning a compact green/red Markdown matrix. Login-walled or bot-protected platforms (such as Instagram or X) are flagged honestly as `VERIFY_MANUALLY` instead of false positives.
- **In Chat Environments:** Performs web collision checks and outputs a clean, one-per-line bulk-search list (ready for Porkbun Bulk Search or Namecheap Beast Mode) plus direct handle-check links.

### 4. Gated Execution (Human-in-the-Loop)
Nothing is purchased or registered without your explicit sign-off. Once you pick a winner, the agent generates a ready-to-use launch packet (project email format, bio, display name, signup URLs) and, if configured in a local CLI setup, can run a Porkbun `dryRun: true` cost preview or assist with browser setup paused at CAPTCHA/2FA.

---

## Usage Examples

Invoke it directly with `/brand-handle-scout` (where supported) or ask naturally in your agent:

```text
/brand-handle-scout
I'm building a cross-platform mobile and web app that collects saves from Instagram, X, TikTok, and YouTube.
I want a standard-priced .com and matching handles on Instagram, TikTok, X, YouTube, and Bluesky.
```

```text
Use brand-handle-scout to check stashmysaves, stashmysocial, and 5 fresh archival-style backups
across .com, Instagram, TikTok, X, and YouTube.
```

---

## Optional: Exact Pricing & Gated Registration via Porkbun

Out of the box, no API keys are required—CLI agents fall back to public RDAP lookups via `curl`.

To get exact registration pricing, filter out `$2,000+` aftermarket premium domains, and enable gated registration:

1. Generate an API key pair in **Porkbun → Account → API Access**.
2. Export them in your shell (or inject via 1Password CLI with `op run`):
   ```bash
   export PORKBUN_API_KEY="pk1_..."
   export PORKBUN_SECRET_API_KEY="sk1_..."
   ```
3. *(Optional)* Connect the official Porkbun MCP server to Claude Code or Cursor for `dryRun: true` cost previews and approved registrations:
   ```bash
   npx @porkbunllc/mcp-server
   ```

---

## Managing the Skill

```bash
# List installed global skills
npx skills list -g

# Pull the latest updates
npx skills update

# Remove the skill
npx skills remove brand-handle-scout
```

---

## Repository Structure

```text
brand-handle-scout/
├── SKILL.md    # Core Agent Skill instructions and workflow
└── README.md   # Installation and usage documentation
```