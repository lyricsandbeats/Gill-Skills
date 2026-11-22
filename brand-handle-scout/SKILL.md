---
name: brand-handle-scout
description: Brainstorm brand names, check .com domain availability, verify social media handle parity across user-selected platforms, and prepare gated domain and account registration workflows. Use when the user wants to name a new app, product, or project, find an available .com domain, check username availability across Instagram, TikTok, X, YouTube, Bluesky, Threads, Snapchat, Whatnot, LinkedIn, or GitHub, or claim matching social handles.
---

# Brand Handle Scout

A portable, pure-Markdown skill for brainstorming non-generic project names, checking standard-priced domain availability, verifying social handle parity across a user-selected platform checklist, and executing gated domain or account setup across chat and CLI agents.

## When to Use

- The user wants to name a new web app, mobile app, brand, or creative project.
- The user needs an available .com domain (avoiding aftermarket premium pricing) with matching social handles.
- The user wants to verify username availability across specific social networks before committing to a brand name.
- The user wants to automate domain lookup and prepare a gated registration workflow in a CLI agent or chat session.

## Step 1: Project and Platform Intake

Collect only the missing details before brainstorming:

1. **Project Pitch and Vibe:** One-sentence description, target audience, and aesthetic direction (for example: minimalist, playful, archival, retro-tech).
2. **Domain Constraints:** Default to `.com` at standard registration pricing (exclude aftermarket broker listings).
3. **Selectable Platform Checklist:** Present the following grouped checklist so the user can pick which platforms to check and claim. Pre-select Core Social by default unless the user specifies otherwise.

**Core Social (default on):**

- [x] Instagram (`instagram.com/<handle>`)
- [x] TikTok (`tiktok.com/@<handle>`)
- [x] X / Twitter (`x.com/<handle>`)
- [x] YouTube (`youtube.com/@<handle>`)

**Emerging and Community (optional):**

- [ ] Bluesky (`<handle>.bsky.social` or custom `.com` verification)
- [ ] Threads (`threads.net/@<handle>`)
- [ ] Snapchat (`snapchat.com/add/<handle>`)
- [ ] Whatnot (`whatnot.com/user/<handle>`)
- [ ] Reddit (`reddit.com/u/<handle>`)

**Builder and B2B (optional):**

- [ ] LinkedIn (`linkedin.com/company/<handle>`)
- [ ] GitHub (`github.com/<handle>`)

**Custom Platforms (optional):**

- Allow the user to add any extra platform URL templates (for example: `twitch.tv/<handle>`).

### Dynamic Constraint Rules

Apply these rules automatically based on the user's selected checkboxes:

- **X selected:** Enforce a strict 15-character maximum on candidate handles so 1:1 parity works everywhere.
- **Bluesky selected:** Note that buying the `.com` domain allows setting `@yourdomain.com` directly as the Bluesky handle, even if `<handle>.bsky.social` is taken.
- **Threads selected:** Note that Threads mirrors the Instagram username.
- **LinkedIn selected:** Check company page slugs (`/company/<handle>`) rather than personal profiles.

## Step 2: Candidate Generation and Collision Filtering

Generate 10 to 15 strong, non-generic name and domain candidates grouped by clear angles (for example: action-verb phrases, spatial/library nouns, compound brandables).

Before presenting the list:

- Filter out names that collide with active direct competitors on the iOS App Store, Google Play, or web.
- Filter out awkward phonetics, apostrophe ambiguity, or handles exceeding the strictest selected platform character limit.
- Explain in one concise line why each candidate fits the product.

## Step 3: Live Availability Verification

### In a CLI Agent (Shell or MCP Access Available)

Run live domain and handle checks directly using your built-in shell (`curl`) or connected registrar MCP tools without needing a separate bundled script:

1. **Domain Availability (Porkbun API preferred, RDAP fallback):**
   - If `PORKBUN_API_KEY` and `PORKBUN_SECRET_API_KEY` are set in the environment, POST to `https://api.porkbun.com/api/json/v3/domain/checkDomain/<domain>` with `{"apikey": "$PORKBUN_API_KEY", "secretapikey": "$PORKBUN_SECRET_API_KEY"}` to check availability, exact price, and whether it is a premium aftermarket listing.
   - If no registrar API keys are set, query public RDAP (`curl -s -o /dev/null -w "%{http_code}" https://rdap.verisign.com/com/v1/domain/<domain>` for `.com`, or `https://rdap.org/domain/<domain>` for other TLDs). HTTP `404` indicates likely unregistered (verify standard price before buying); HTTP `200` indicates registered.
2. **Social Handle Probes:**
   - Probe only the platforms the user selected in Step 1 (for example: `https://github.com/<handle>`, `https://www.youtube.com/@<handle>`, `https://bsky.app/profile/<handle>.bsky.social`, `https://www.tiktok.com/@<handle>`).
   - Because Instagram, X, Threads, LinkedIn, and TikTok frequently serve HTTP `200` login walls or bot-block responses (`401`/`403`/`429`/`999`), mark ambiguous responses honestly as `VERIFY_MANUALLY` and never claim an unverified handle is open.

### In a Chat Environment (No Shell Access)

- Use web search to flag active competitors or indexed social profiles.
- Output a clean, one-per-line copy-paste block of domains ready for Porkbun Bulk Search or Namecheap Beast Mode (with "Hide Premium" enabled).
- Output direct profile URLs for the user's ticked platforms alongside a quick Namechk (`namechk.com`) or Instant Username Search (`instantusername.com`) link.

### Output Format

Present results as a compact Markdown matrix:

| Candidate | .com Status | Selected Handles | Verdict |
| :--- | :--- | :--- | :--- |

## Step 4: Gated Execution (Human-in-the-Loop)

Never spend money, purchase a domain, or create external accounts without explicit confirmation from the user after they pick a winning name.

1. **Domain Purchase (CLI / MCP):** If Porkbun API credentials or the Porkbun MCP server (`npx @porkbunllc/mcp-server`) are connected, run a dry-run (`dryRun: true`) first to display the exact registration price, then register only after the user explicitly approves.
2. **Social Handle Claiming:** Generate a ready-to-use launch packet for only the platforms the user ticked:
   - Suggested dedicated project email format (for example: `hello@yourdomain.com`).
   - Consistent display name, 150-character bio, and URL field.
   - Direct signup links for each selected platform.
   - If local browser automation (such as Playwright) is available and approved, open visible browser tabs pre-filled with the project email and pause at CAPTCHA or 2FA prompts for the user to complete.

## Gotchas

- **Do not trust HTTP 200 blindly on social platforms:** Instagram, TikTok, and X frequently serve HTTP 200 login pages or soft 404s. Always surface `VERIFY_MANUALLY` when a response is ambiguous.
- **Do not recommend aftermarket domains as standard options:** Flag premium broker listings clearly so the user does not fall in love with a $3,000 domain when they want a $12 registration.
- **Respect X's 15-character limit:** If X is ticked in the checklist, reject any handle over 15 characters early instead of discovering the mismatch at signup.
