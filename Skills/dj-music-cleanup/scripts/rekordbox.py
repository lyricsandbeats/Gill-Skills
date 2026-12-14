"""Local Rekordbox XML workflow. No database access, imports or live writes."""
import argparse
import calendar
import collections
import datetime as dt
import hashlib
import html
import json
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(value):
    return re.sub(r"\s*/\s*", "/", " ".join(value.casefold().split()))


def load(path):
    data = path.read_bytes()
    require(b"<!DOCTYPE" not in data.upper() and b"\0" not in data,
            "Use a UTF-8 XML export without a DTD")
    root = ET.fromstring(data)
    tracks, lists = {}, {}
    require(root.find("COLLECTION") is not None, "Missing COLLECTION")
    for node in root.findall("COLLECTION/TRACK"):
        key = node.get("TrackID")
        require(key and key not in tracks, "Missing or duplicate TrackID")
        tracks[key] = {k: node.get(k, "") for k in
                       ("Name", "Artist", "Location", "DateAdded", "Genre", "Album")}
    require(tracks, "Empty collection")

    def walk(node, parent):
        for child in node.findall("NODE"):
            name = child.get("Name")
            require(name, "Missing playlist or folder name")
            label = parent + [name]
            if child.get("Type") == "0":
                walk(child, label)
                continue
            require(child.get("Type") == "1" and child.get("KeyType", "0") == "0",
                    "Unsupported playlist key format. Export using track IDs.")
            token = tuple(label)
            require(token not in lists, f"Ambiguous playlist path {label}")
            keys = {entry.get("Key") for entry in child.findall("TRACK")}
            require(keys <= tracks.keys(), f"Unknown track in {label}")
            lists[token] = keys

    roots = root.findall("PLAYLISTS/NODE")
    require(len(roots) == 1 and roots[0].get("Type") == "0", "Missing playlist root")
    walk(roots[0], [])
    require(lists, "No playlists found")
    return tracks, lists, digest(data)


def window(day, months):
    y, m = divmod(day.year * 12 + day.month - 1 - months, 12)
    return dt.date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))


def select(lists, config):
    selected = set()
    for field in ("include", "exclude"):
        for prefix in config[field]:
            require(isinstance(prefix, list) and prefix, "Choose a folder or playlist path")
            matches = {p for p in lists if p[:len(prefix)] == tuple(prefix)}
            require(matches, f"Missing path {prefix}. Run setup again.")
            if field == "include":
                selected.update(matches)
            else:
                selected.difference_update(matches)
    require(selected, "Select at least one playlist")
    return sorted(selected)


def analyze(tracks, lists, config, day, audit=False):
    paths = select(lists, config)
    membership = collections.defaultdict(set)
    for p in paths:
        for key in lists[p]:
            membership[key].add(p)
    counts = collections.defaultdict(collections.Counter)
    totals = collections.Counter()
    for key, current in membership.items():
        genre = normalize(tracks[key]["Genre"])
        if genre:
            counts[genre].update(current)
            totals[genre] += 1
    rules = {normalize(g): [tuple(p) for p in dest] for g, dest in config["rules"].items()}
    for g, dest in rules.items():
        require(g and dest and set(dest) <= set(paths), "Check genre rule destinations")
    learned = {}
    for g in sorted(set(totals) | set(rules)):
        ranked = sorted(counts[g], key=lambda p: (-counts[g][p], p))
        matches = [p for p in ranked if counts[g][p] >= 5 and counts[g][p] >= .65 * totals[g]]
        if len(matches) > 1 and counts[g][matches[0]] == counts[g][matches[1]]:
            matches = []
        primary = rules.get(g, matches)[:1]
        extra = rules[g][1:] if g in rules else [
            p for p in ranked if p not in primary and counts[g][p] >= 3
            and counts[g][p] >= .25 * totals[g]]
        learned[g] = dict(samples=totals[g], evidence=[[p, counts[g][p]] for p in ranked],
                          primary=primary, secondary=extra if primary and config["secondary"] else [])
    start = window(day, config["months"])
    rows = []
    for key, track in tracks.items():
        try:
            added = dt.date.fromisoformat(track["DateAdded"])
        except ValueError:
            added = None
        if not audit and added and not start <= added <= day:
            continue
        current = membership[key]
        rule = learned.get(normalize(track["Genre"]), {})
        primary = [p for p in rule.get("primary", []) if p not in current]
        secondary = [p for p in rule.get("secondary", []) if p not in current]
        status = "filed" if current else "unfiled"
        if current and primary:
            status = "check placement"
        if not added or not track["Location"] or not track["Name"]:
            status, primary, secondary = "check metadata", [], []
        if audit and not primary and not secondary and status == "filed":
            continue
        rows.append(dict(id=key, **track, status=status, current=sorted(current),
                         primary=primary, secondary=secondary, approved=[]))
    return learned, rows


def report(out, rows):
    fields = ["id", "Artist", "Name", "Album", "Genre", "DateAdded", "status",
              "current", "primary", "secondary"]
    def display(value):
        if isinstance(value, list):
            value = " · ".join(" › ".join(p) for p in value)
        return html.escape(value)
    with (out / "review.html").open("x", encoding="utf-8") as f:
        f.write("""<!doctype html><meta charset="utf-8"><title>Playlist review</title>
<style>body{font:15px system-ui;margin:3%;color:#15343b}table{border-collapse:collapse}
th,td{padding:10px;text-align:left}th{position:sticky;top:0;background:#15343b;color:white}
tr:nth-child(even){background:#eff7f6}input{padding:10px;width:18rem}</style>
<h1>Playlist review</h1><p>Suggestions only. Approve exact paths in plan.json.</p>
<input aria-label="Filter" placeholder="Filter by artist, genre or status" oninput="
for(const r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())">
<table><thead><tr>""")
        f.write("".join(f"<th>{k}</th>" for k in fields) + "</tr></thead><tbody>")
        for row in rows:
            f.write("<tr>" + "".join(f"<td>{display(row[k])}</td>" for k in fields) + "</tr>")
        f.write("</tbody></table>")


def prepare(plan, tracks, lists, config, source, out):
    require(plan["source"] == source and plan["config"] == config, "Source or settings changed")
    require(plan["mode"] in ("review", "audit"), "Unknown review mode")
    paths = set(select(lists, config))
    groups = collections.defaultdict(list)
    locations = collections.Counter(t["Location"] for t in tracks.values())
    seen = set()
    for row in plan["rows"]:
        if not row["approved"]:
            continue
        key = row["id"]
        t = tracks[key]
        require(key not in seen and all(row[k] == v for k, v in t.items()), "Duplicate or stale row")
        seen.add(key)
        require(t["Location"] and locations[t["Location"]] == 1 and t["Name"], "Ambiguous track")
        require(dt.date.fromisoformat(t["DateAdded"]) <= dt.date.today(), "Future date")
        if plan["mode"] == "review":
            require(dt.date.fromisoformat(t["DateAdded"]) >= window(dt.date.today(), config["months"]),
                    "Outside review window")
        dest = [tuple(p) for p in row["approved"]]
        require(len(set(dest)) == len(dest) and set(dest) <= paths, "Repeated or out-of-scope target")
        missing = tuple(sorted(p for p in dest if key not in lists[p]))
        if missing:
            groups[missing].append(dict(id=key, **t))
    require(groups, "No approved missing placements")
    batches = [dict(destinations=d, tracks=ts) for d, ts in groups.items()]
    save(out / "batches.json", dict(source=source, size=len(tracks), groups=batches))
    for i, batch in enumerate(batches, 1):
        lines = []
        for t in batch["tracks"]:
            loc = t["Location"]
            if not loc.startswith(("file://localhost/", "file:///")):
                break
            path = urllib.parse.unquote(loc.removeprefix("file://").removeprefix("localhost"))
            if re.match(r"^/[a-zA-Z]:/", path):
                path = path[1:]
            if any(c in path for c in "\r\n\0") or not Path(path).is_file():
                break
            lines.append(path)
        else:
            (out / f"group-{i}.m3u8").write_text("#EXTM3U\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(len(batches), "groups prepared. No live changes.")


def verify(manifest, tracks, lists, out):
    require(manifest["groups"], "No batches to verify")
    issues = []
    if len(tracks) != manifest["size"]:
        issues.append("Collection size changed")
    for group in manifest["groups"]:
        for t in group["tracks"]:
            key = t["id"]
            if tracks.get(key, {}).get("Location") != t["Location"]:
                issues.append([key, "identity changed"])
            for path in group["destinations"]:
                if key not in lists.get(tuple(path), set()):
                    issues.append([key, path, "missing"])
    save(out / "verification.json", dict(issues=issues))
    require(not issues, "Check verification.json")
    print("Verified approved memberships and collection size")


def main(args):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices="setup settings learn review audit apply verify".split())
    parser.add_argument("xml", type=Path, nargs="?")
    parser.add_argument("--config", type=Path, default=Path(os.getenv(
        "REKORDBOX_PROFILE", "~/.config/dj-music-cleanup/rekordbox.json")).expanduser())
    parser.add_argument("--include", action="append", type=int, default=[])
    parser.add_argument("--exclude", action="append", type=int, default=[])
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--primary-only", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--approve", help="SHA256 of reviewed plan.json")
    a = parser.parse_args(args)
    try:
        if a.action == "settings":
            print(a.config, json.dumps(read(a.config), indent=2))
            return
        require(a.xml, "Supply a collection XML export")
        tracks, lists, source = load(a.xml)
        if a.action == "setup":
            options = sorted({p[:i] for p in lists for i in range(1, len(p)+1)})
            for i, p in enumerate(options, 1):
                print(i, json.dumps(p, ensure_ascii=False))
            if not a.include:
                return
            require(all(1 <= k <= len(options) for k in a.include+a.exclude), "Invalid selection")
            cfg = dict(include=[list(options[k-1]) for k in a.include],
                       exclude=[list(options[k-1]) for k in a.exclude], months=a.months,
                       secondary=not a.primary_only, rules={})
            require(1 <= a.months <= 120, "Choose 1–120 months")
            select(lists, cfg)
            a.config.parent.mkdir(parents=True, exist_ok=True)
            save(a.config, cfg)
            print(a.config)
            return
        require(a.out, "Choose a fresh --out directory")
        if a.action == "verify":
            require(a.plan, "Supply --plan batches.json")
            require(read(a.plan)["source"] != source, "Export the collection again after placement")
            a.out.mkdir(parents=True)
            return verify(read(a.plan), tracks, lists, a.out)
        cfg = read(a.config)
        if a.action == "apply":
            require(a.plan and a.approve, "Supply --plan and --approve SHA256")
            raw = a.plan.read_bytes()
            require(digest(raw) == a.approve, "Plan digest mismatch")
            a.out.mkdir(parents=True)
            return prepare(json.loads(raw), tracks, lists, cfg, source, a.out)
        day = dt.date.today()
        learned, rows = analyze(tracks, lists, cfg, day, a.action == "audit")
        a.out.mkdir(parents=True)
        save(a.out / "learned.json", learned)
        if a.action != "learn":
            save(a.out / "plan.json", dict(source=source, config=cfg, mode=a.action,
                                           date=str(day), rows=rows))
            report(a.out, rows)
            print(dict(collections.Counter(r["status"] for r in rows)))
    except (ValueError, OSError, KeyError, TypeError, ET.ParseError) as exc:
        parser.error(str(exc))
