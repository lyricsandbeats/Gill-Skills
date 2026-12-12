# DJ Music Cleanup

Review new DJ downloads, clean up artist and title tags, and check genres before applying changes to Apple Music on macOS. The skill works with an AI agent that can read local files and run Python. Online research uses the agent’s browsing tools.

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
