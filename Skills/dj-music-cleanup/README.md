# DJ Music Cleanup

Review new DJ downloads, clean up artist and title tags, and check genres before applying changes to Apple Music on macOS. The skill works with an AI agent that can read local files and run Python. Online research uses the agent’s browsing tools.


## Choose your agents

From the repository root, run the offline installer with Python 3.11 or newer.

```sh
python3 Skills/dj-music-cleanup/scripts/install.py
```

Select one or more numbers, or pass names directly. For example, `python3 Skills/dj-music-cleanup/scripts/install.py claude-code gemini-cli antigravity codex` installs for those four local agents. Other choices include Antigravity CLI, Cursor, GitHub Copilot, OpenCode and Goose.

- Use `--dry-run` to see destinations. The default scope is your user account. Add `--project /path/to/project` for project scope. Agents sharing a directory use a single copy. Existing destinations are never overwritten.
- Choose `claude` for Claude web or desktop. Upload the resulting `dj-music-cleanup.zip` from the current directory in Claude’s Skills settings. Review the bundled preferences before uploading. No upload is automatic.
- Start a new session and ask “Use dj-music-cleanup setup.” Local Music changes require a Mac with approved access. Hosted chat can review exported lists. Gemini support targets Gemini CLI.
- The portable Agent Skills folder contains SKILL.md, preferences and scripts. Installation copies these files only. It does not edit music or grant permissions.

## Install from Gill Skills

```bash
npx skills@latest add lyricsandbeats/Gill-Skills --skill dj-music-cleanup -g
```

Omit `-g` for project-only installation. Open a new Codex session in that project and ask **“Use $dj-music-cleanup setup.”**

## Choose your rules

- Select your music folder and a playlist of up to 1,000 songs, such as Recently Added. Grant folder and Music Automation access when macOS prompts you.
- Choose how to handle collaborations, featured artists, capitalization, albums and mix names. Automatic “(Original Mix)” labels are off by default.
- Rank sources such as Beatport, Bandcamp, SoundCloud, DJ pools, official labels or custom sites. You can also work offline. Access to paid services requires your own account.

Settings are stored locally in `~/.config/dj-music-cleanup/profile.json`. Ask the skill to show or change your preferences at any time.

## Review and apply

> Review yesterday’s imports. Skip full albums, preserve named remixes and flag uncertain genres. Show me the changes before editing.

The agent prepares a before-and-after review with evidence and confidence ratings. For example, “Artist – Track (Club Mix) [Official Audio]” becomes “Track (Club Mix)” when the artist credit matches.

After approval, the helper checks the plan and current tags, backs up originals, and applies edits in small batches. It checks Music’s persistent IDs and reads back the changes. Keep backups until you verify the results. **Apple Music may rename or move files** when media organization is enabled. Check any DJ software that references those paths.

## Requirements and testing

Live edits require macOS, Apple Music, Python 3.11 or newer, and local automation access. Install FFmpeg and ffprobe for independent audio and tag verification. On other systems, ask the agent to review an exported CSV or XML file.

The [standalone project](https://github.com/lyricsandbeats/dj-music-cleanup) includes an offline test suite. Keep private profiles, plans, music and backups outside this repository.
