# DJ Music Cleanup

Review new DJ downloads, clean up artist and title tags, and check genres before applying changes to Apple Music on macOS. The skill works with an AI agent that can read local files and run Python. Online research uses the agent’s browsing tools.


## Rekordbox playlist organizer

Ask “Use $dj-music-cleanup rekordbox setup. Learn my genre folders, skip event sets and show the last six months.” This workflow runs independently of Apple Music. It needs Python 3.11+ and a fresh Rekordbox collection XML with track IDs and playlist membership. Keep exports, settings and reports private.

From the folder containing SKILL.md, run the first command to list folder and playlist numbers. Replace the sample numbers below with the ones from **your** export. Repeat each flag for multiple paths.

```sh
python3 scripts/dj.py rekordbox setup collection.xml
python3 scripts/dj.py rekordbox setup collection.xml --include 2 --exclude 5 --months 6
python3 scripts/dj.py rekordbox settings
python3 scripts/dj.py rekordbox learn collection.xml --out patterns
python3 scripts/dj.py rekordbox review collection.xml --out review
python3 scripts/dj.py rekordbox audit collection.xml --out audit
```

Setup saves the selected paths locally in `~/.config/dj-music-cleanup/rekordbox.json`. Use `--config PATH` consistently for alternate profiles. Setup refuses to overwrite existing settings. Edit the JSON to update preferences. Add `--primary-only` during setup to suppress secondary suggestions. Paths use arrays, so a slash in a playlist name is safe. For an explicit mapping set `"rules": {"House": [["Dance","House"],["Dance","Warm Up"]]}`. The first path is primary. Only included playlists qualify.

- **Learn** counts unique filed IDs per genre and shows destination counts in learned.json. The default primary needs five matching tracks and 65% agreement. Top ties are held. Secondary suggestions require three matches and 25% agreement. These are heuristics, not confidence probabilities.
- **Review** uses Date Added and includes albums. Rows with missing dates are flagged separately. **Audit** looks across the collection for filing gaps and potential overlaps. Neither command changes tags.
- **Approve** exact destinations by copying chosen path arrays into each row’s `approved` list in plan.json. For example, use `"approved": [["Dance","House"]]`. Leave other rows empty. Check the final plan and calculate its SHA256 locally. The digest binds the reviewed file to the command. It cannot establish consent on its own.
- **Apply** prepares batches.json and optional M3U8 files for groups with accessible local audio. It never writes to Rekordbox. Use a compatible desktop agent or place the selected tracks manually. Each group file references existing audio. Importing a file can create a separate playlist. Keep the original XML for comparison.
- **Verify** needs a new export after placement. It checks every approved addition by track ID, location and playlist path plus total collection size. Investigate any discrepancy before retrying.

```sh
python3 -c "import hashlib; print(hashlib.sha256(open('review/plan.json','rb').read()).hexdigest())"
python3 scripts/dj.py rekordbox apply collection.xml --plan review/plan.json --approve REVIEWED_SHA256 --out ready
python3 scripts/dj.py rekordbox verify after.xml --plan ready/batches.json --out checked
```

Use fresh output folders for each run. Changed exports or profiles require a new review. For recovery, compare the original export and batches.json with the new export. Remove only confirmed new playlist memberships after approval. Never remove collection records or media.

Compatibility is based on XML structure. Tested with a Rekordbox 5 export on macOS. Real 6/7 exports and Windows desktop interaction still need validation. Unsupported keys and ambiguous paths stop the run. Live controls depend on the host agent. Hosted sessions can review provided exports if Python and file access are available.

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

Live Apple Music edits require macOS, Apple Music, Python 3.11 or newer, and local automation access. Install FFmpeg and ffprobe for independent audio and tag verification. On other systems, ask the agent to review an exported CSV or XML file.

The [standalone project](https://github.com/lyricsandbeats/dj-music-cleanup) includes an offline test suite. Keep private profiles, plans, music and backups outside this repository.
