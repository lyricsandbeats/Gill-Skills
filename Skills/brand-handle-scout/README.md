# Brand Handle Scout (`brand-handle-scout`)

Part of [`lyricsandbeats/gill-skills`](../../README.md).

A portable, pure-Markdown Agent Skill (`SKILL.md`) that turns any compatible LLM or CLI agent into a naming and availability scout. Feed in a one-sentence project pitch, tick the social platforms you care about, and let the agent brainstorm non-generic names, check `.com` domain availability, detect iOS App Store title collisions, probe handle parity, and prepare a human-in-the-loop launch packet.

* **Pure Markdown, zero dependencies:** Works natively across both CLI agents (via built-in `curl` / MCP tools) and chat environments.
* **Built-in iOS App Store collision check:** Queries Apple's free, zero-auth iTunes Search API to flag exact and adjacent US App Store title collisions before you commit to a name.
* **Selectable platform checklist:** Check only the networks you plan to launch on—dynamically enforces platform rules (like X's 15-character username cap).
* **Human-in-the-loop safety:** Read-only availability checks run automatically; domain purchases and account setups always pause for explicit approval.

## Install

Use `skills@latest` so the CLI automatically skips project-only targets (like PromptScript) during global installs:

```bash
# Global install via npx skills (interactive agent picker)
npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout -g

# Bypass agent auto-detection (install to universal ~/.agents/skills/)
npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout -g -a universal

# Project-only install (current repo)
npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout

# Target specific agents non-interactively
npx skills@latest add lyricsandbeats/gill-skills --skill brand-handle-scout -g -a claude-code -a codex
```

> **Note on PromptScript:** If you see a `PromptScript does not support global skill installation` warning, your terminal ran a cached CLI older than `v1.7.5`. Re-run with `npx --yes skills@latest ...` to force the latest version, pass `-a universal`, or target your agents explicitly.

## How It Works

### 1. Intake & Selectable Platform Checklist

When invoked, the skill asks for a quick pitch, vibe, whether you're launching on the iOS App Store, and which platforms you want to target:

* **Core Social (pre-selected by default):** Instagram, TikTok, X / Twitter, YouTube
* **Emerging & Community (optional):** Bluesky, Threads, Snapchat, Whatnot, Reddit
* **Builder & B2B (optional):** LinkedIn (company pages), GitHub
* **Custom Platforms:** Add any additional URL templates on the fly (e.g., `twitch.tv/<handle>`)

**Smart constraints applied automatically:**

* Checking **X** enforces a strict **15-character limit** on all generated candidates for 1:1 handle parity.
* Enabling **iOS App Store** keeps names concise for Apple's 30-character App Name/Subtitle limits and <= 13-character home screen icon labels.
* Checking **Bluesky** flags that your `.com` domain can be verified directly as your `@yourdomain.com` handle.
* Checking **Threads** accounts for Instagram handle mirroring.

### 2. Collision-Filtered Brainstorming

Generates 10–15 non-generic candidates grouped by angle (action-verb, archival/spatial, compound brandables), pre-filtered against direct App Store/web collisions and awkward phonetics.

### 3. Live Availability Verification

* **In CLI Agents:** Queries public RDAP (`rdap.verisign.com` / `rdap.org`) or the Porkbun API via `curl`, checks Apple's public iTunes Search API (`itunes.apple.com/search`) for US App Store collisions, and probes your selected social platforms—returning a compact green/red Markdown matrix. Login-walled or bot-protected platforms (such as Instagram or X) are flagged honestly as `VERIFY_MANUALLY` instead of false positives.
* **In Chat Environments:** Performs web and `apps.apple.com` collision checks and outputs a clean, one-per-line bulk-search list (ready for Porkbun Bulk Search or Namecheap Beast Mode) plus direct handle-check links.

### 4. Gated Execution (Human-in-the-Loop)

Nothing is purchased or registered without your explicit sign-off. Once you pick a winner, the agent generates a ready-to-use launch packet (project email format, bio, display name, signup URLs, plus App Store Connect 30-char title/subtitle and 100-char keyword metadata when iOS is enabled) and, if configured in a local CLI setup, can run a Porkbun `dryRun: true` cost preview or assist with browser setup paused at CAPTCHA/2FA.

## Usage Examples

Invoke it directly with `/brand-handle-scout` (where supported) or ask naturally in your agent:

```text
/brand-handle-scout
I'm building a cross-platform mobile and web app that collects saves from Instagram, X, TikTok, and YouTube.
I want a standard-priced .com, a clean US iOS App Store name, and matching handles on Instagram, TikTok, X, YouTube, and Bluesky.
```

```text
Use brand-handle-scout to check stashmysaves, stashmysocial, and 5 fresh archival-style backups
across .com, the iOS App Store, Instagram, TikTok, X, and YouTube.
```

## Optional: Exact Pricing & Gated Registration via Porkbun

Out of the box, no API keys are required—CLI agents fall back to public RDAP lookups and Apple's zero-auth iTunes Search API via `curl`.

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