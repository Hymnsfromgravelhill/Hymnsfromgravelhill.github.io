#!/usr/bin/env python3
"""Build the hymn book repository for the From Gravel Hill Bible app from this site's hymn files.

    hymnals/*.txt  +  config.json  +  bible-repo/books.json
        ->  bible-repo/hymnals/<id>.json.gz   (hymnal v1 format, gzipped)
        ->  bible-repo/index.json             (the repository index the app reads)

The website, the Hymns from Gravel Hill Android app and the Bible app all read the same
hymnals/*.txt files, so a fix made there reaches all three after this script is run.

Usage (from the repository root):
    python tools/build_bible_repo.py            # write the files
    python tools/build_bible_repo.py --check    # only report whether bible-repo/ is up to date

Address to add in the Bible app (Hymns -> Hymn books -> Manage repositories -> Add repository):
    https://hymns.fromgravelhill.ca/bible-repo/index.json

Format: see "Hymnal repositories" in the bible-data repository (docs/repositories.md).
Based on the build script in PopGTN's Hymnbooks repository, with thanks.
"""
import argparse
import datetime
import gzip
import hashlib
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "bible-repo"
# Extra per-book option in books.json: "topLineIsAuthor": true when the line under the title is the author.
BOOK_FIELDS = ("id", "title", "shortTitle", "publisher", "publisherAddress", "publisherUrl",
               "edition", "year", "isbn", "language", "copyright", "permissionNotice", "rightsStatus")
MAX_BYTES = 20 * 1024 * 1024
MAX_HYMNS = 20000

SECTION_NAMES = {"title", "additionalinfo", "index", "firstlineistitle", "usetoptext", "usebottomtext",
                 "usemeter", "lyrics", "tags", "categories", "audiourl", "audio"}
CHORUS_MARKS = {"c", "chorus", "chorus:", "c."}
# A line that names an alternate chorus rather than being sung.
ALT_LABEL = re.compile(
    r"(?i)^\s*(\[\*\*.*\*\*\]|alternat\w*\s+(chorus|refrain)\s*:?|chorus\s+for\s+alternate\s+tune\s*:?)\s*$")


def clean_label(line):
    text = re.sub(r"^[\[\*\s]+|[\]\*\s:]+$", "", line).strip()
    return text[:1].upper() + text[1:] if text else "Alternate chorus"


# ---------- reading the site's TXT format (same rules as assets/js/app.js) ----------

def sections(text):
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    out, cur = {}, None
    for line in text.split("\n"):
        if line.startswith("--") and line[2:].strip().lower() in SECTION_NAMES:
            cur = line[2:].strip().lower()
            out.setdefault(cur, [])
            continue
        if cur:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def plain(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]*>", "", s)
    s = html.unescape(s).replace(" ", " ")
    return "\n".join(re.sub(r"[ \t]+", " ", x).strip() for x in s.split("\n")).strip()


def one_line(s):
    return re.sub(r"\s+", " ", plain(s)).strip()


def drop_end(s):
    return s[:-1] if s and s[-1] in ",-:;" else s


def parse_book(text):
    sec = sections(text)
    flag = lambda k: sec.get(k, "").strip().lower() == "true"
    first_is_title, use_top, use_bottom, use_meter = (flag("firstlineistitle"), flag("usetoptext"),
                                                     flag("usebottomtext"), flag("usemeter"))
    top_i = bottom_i = meter_i = 1
    lyric_i = 2
    if not first_is_title:
        lyric_i += 1; top_i += 1; bottom_i += 1; meter_i += 1
    if use_top:
        lyric_i += 1; bottom_i += 1; meter_i += 1
    if use_bottom:
        lyric_i += 1; meter_i += 1
    if use_meter:
        lyric_i += 1

    chunks, cur, prev = [], None, ""
    for line in sec.get("lyrics", "").split("\n"):
        t = line.strip()
        if re.fullmatch(r"\d+[A-Z]?", t) and prev.strip() == "" and 0 <= int(re.match(r"\d+", t).group()) <= 2000:
            cur = [line]
            chunks.append(cur)
        elif cur is not None:
            cur.append(line)
        prev = line

    hymns, seen = [], set()
    for lines in chunks:
        number = lines[0].strip()          # "94", or "94A" for a hymn inserted in the printed book
        if number in seen:
            continue
        seen.add(number)
        get = lambda i: lines[i] if 0 <= i < len(lines) else ""
        hymns.append({
            "number": number,
            "title_line": "" if first_is_title else get(1),
            "top": get(top_i) if use_top else "",
            "bottom": get(bottom_i) if use_bottom else "",
            "meter": get(meter_i) if use_meter else "",
            "lyrics": lines[lyric_i:],
            "first_is_title": first_is_title,
        })
    return sec, hymns


# ---------- converting one hymn to the hymnal v1 format ----------

def split_header(raw):
    """Pull author / tune name out of a header line; everything else becomes notes."""
    author = tune = ""
    s = raw or ""
    m = re.search(r'<div class="tuneName">(.*?)</div>', s, flags=re.I | re.S)
    if m:
        tune = one_line(m.group(1))
        s = s[:m.start()] + s[m.end():]
    m = re.search(r'<div class="author">(.*?)</div>', s, flags=re.I | re.S)
    if m:
        author = one_line(m.group(1))
        s = s[:m.start()] + s[m.end():]
    notes = []
    for part in plain(s).split("\n"):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"(?i)^author:\s*(.+)$", part)
        if m and not author:
            author = m.group(1).strip()
        else:
            notes.append(part)
    return author, tune, notes


def convert_hymn(h, top_is_author=False):
    blocks, buf, mode = [], [], "verse"

    def flush():
        nonlocal buf
        if buf:
            blocks.append((mode, buf))
        buf = []

    copyright_mark = False
    for raw in h["lyrics"]:
        t = plain(raw)
        if not t:
            flush(); mode = "verse"
            continue
        if t.lower() in CHORUS_MARKS:
            flush(); mode = "chorus"
            continue
        if t.upper() == "(C)":
            copyright_mark = True
            continue
        buf.append(t.replace("\n", " "))
    flush()

    # Lines such as "ALTERNATE CHORUS" or "[** McGranahan tune only **]" start an
    # alternate chorus: split them off a chorus block into their own labelled part.
    split = []
    for kind, lines in blocks:
        if kind != "chorus":
            split.append((kind, lines, None))
            continue
        cur, label = [], None
        for line in lines:
            if ALT_LABEL.match(line):
                if cur:
                    split.append(("chorus" if label is None else "alt", cur, label))
                cur, label = [], clean_label(line)
                continue
            cur.append(line)
        if cur:
            split.append(("chorus" if label is None else "alt", cur, label))

    verses, after, lead, alternates = [], [], [], []
    for kind, lines, label in split:
        if kind == "verse":
            verses.append(lines)
            after.append([])
        elif kind == "alt":
            alternates.append((label, lines, len(verses)))
        elif not verses:
            lead = lead + lines                 # chorus printed before the first verse
        else:
            after[-1] = after[-1] + lines       # the chorus sung after this verse

    sung = [c for c in [lead] + after if c]
    distinct = []
    for c in sung:
        if c not in distinct:
            distinct.append(c)
    chorus = distinct[0] if distinct else []
    # A chorus that changes through the song ("Die as I am" / "Left as I am" /
    # "Come as I am") is kept with its own verse instead of being shown as a verse.
    verse_choruses = after if len(distinct) > 1 else None

    alt_parts, seen_alt = [], []
    labels = [a[0] for a in alternates]
    for label, lines, at in alternates:
        if (label, lines) in seen_alt:
            continue                            # the same alternate printed after every verse
        seen_alt.append((label, lines))
        varies = len({tuple(l) for (lb, l, _) in alternates if lb == label}) > 1
        text = label or "Alternate chorus"
        if varies and at:
            text = f"{text} (after verse {at})"
        alt_parts.append({"label": text, "lines": lines})

    if h["first_is_title"]:
        title = next((l for _, b in blocks for l in b), "")
    else:
        title = one_line(h["title_line"])
    title = drop_end(title.strip())
    if copyright_mark and not title.startswith("©"):
        title = "© " + title

    author, tune, notes = "", "", []
    for i, raw in enumerate((h["top"], h["bottom"])):
        a, t, n = split_header(raw)
        if i == 0 and top_is_author and n and not a:
            a, n = n[0], n[1:]
        author = author or a
        tune = tune or t
        notes += n

    out = {"id": h["number"], "title": title}   # a lettered number is given a whole-number id later
    if author:
        out["author"] = author
    meter = one_line(h["meter"])
    if meter:
        out["meter"] = meter
    if tune:
        out["tuneName"] = tune
    if notes:
        out["notes"] = notes
    out["verses"] = verses
    out["chorus"] = chorus
    if verse_choruses is not None:
        out["verseChoruses"] = verse_choruses
    if alt_parts:
        out["alternateChoruses"] = alt_parts
    if not verses and not chorus:
        return None
    return out


# ---------- building the repository ----------

def build(check_only=False):
    meta = json.loads((OUT_DIR / "books.json").read_text(encoding="utf-8"))
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    names = {pathlib.PurePosixPath(d["path"]).name: d for d in config.get("datasets", [])}
    repo = meta["repo"]
    base = meta["baseUrl"].rstrip("/") + "/"
    old_index = {}
    if (OUT_DIR / "index.json").exists():
        try:
            old = json.loads((OUT_DIR / "index.json").read_text(encoding="utf-8"))
            old_index = {e["id"]: e for e in old.get("hymnals", [])}
        except (ValueError, KeyError):
            pass
    today = datetime.date.today().isoformat()
    (OUT_DIR / "hymnals").mkdir(parents=True, exist_ok=True)

    entries, errors, written, stale = [], [], set(), []
    for b in meta["books"]:
        src = ROOT / "hymnals" / b["source"]
        if not src.exists():
            errors.append(f"{b['source']}: file not found in hymnals/")
            continue
        cfg = names.get(b["source"], {})
        _, parsed = parse_book(src.read_text(encoding="utf-8"))
        hymns = [x for x in (convert_hymn(h, b.get("topLineIsAuthor", False)) for h in parsed) if x]
        # The app numbers hymns with whole numbers only. A lettered hymn such as "94A" goes after the
        # last hymn (next free number) and keeps its printed number in its title and notes.
        last = max([int(x["id"]) for x in hymns if str(x["id"]).isdigit()] or [0])
        for x in hymns:
            if str(x["id"]).isdigit():
                x["id"] = int(x["id"])
            else:
                last += 1
                printed = x["id"]
                x["id"] = last
                x["title"] = f"{x['title']} ({printed})"
                x["notes"] = [f"Number {printed} in the printed book."] + x.get("notes", [])
                # keep key order tidy
        hymns.sort(key=lambda x: x["id"])
        if not hymns:
            errors.append(f"{b['source']}: no hymns found")
            continue
        if len(hymns) > MAX_HYMNS:
            errors.append(f"{b['source']}: {len(hymns)} hymns is over {MAX_HYMNS}")

        info = dict(b)
        info.setdefault("title", cfg.get("name") or b["id"])
        info.setdefault("language", cfg.get("language", "en"))
        book = {k: info[k] for k in BOOK_FIELDS if k in info}
        book["takedownContact"] = info.get("takedownContact", repo["takedownContact"])
        doc = {"format": "hymnal", "schemaVersion": 1, "book": book, "hymns": hymns}
        raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        name = f"{b['id']}.json.gz"
        path = OUT_DIR / "hymnals" / name

        # Different Python / zlib versions (Windows, GitHub, ...) can compress the same text into
        # different bytes. So a book counts as changed only when its hymn content changed, and an
        # unchanged book keeps its existing .gz file (and so its checksum in index.json).
        existing = path.read_bytes() if path.exists() else None
        try:
            same = existing is not None and gzip.decompress(existing) == raw
        except OSError:
            same = False
        changed = not same
        if same:
            data = existing
        else:
            # mtime=0 leaves the build date out of the file.
            data = gzip.compress(raw, compresslevel=9, mtime=0)
            stale.append(name)
            if not check_only:
                path.write_bytes(data)
        if len(data) > MAX_BYTES:
            errors.append(f"{b['source']}: {len(data)} bytes is over 20 MB")
        written.add(name)

        prev = old_index.get(b["id"], {})
        entry = {k: info[k] for k in ("id", "title", "publisher", "language", "year", "rightsStatus") if k in info}
        entry["hymnCount"] = len(hymns)
        notice = info.get("permissionNotice") or info.get("copyright")
        if notice:
            entry["copyrightNotice"] = notice
        entry.update({
            "downloadUrl": base + "hymnals/" + name,
            "sizeBytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "schemaVersion": 1,
            "updatedAt": today if changed else prev.get("updatedAt", today),
        })
        entries.append(entry)

    for f in (OUT_DIR / "hymnals").glob("*.json.gz"):
        if f.name not in written:
            stale.append(f.name + " (no longer listed)")
            if not check_only:
                f.unlink()

    index = {"format": "basic-bible-repo", "schemaVersion": 1, "repo": repo, "hymnals": entries,
             "withdrawn": meta.get("withdrawn", []), "bibles": []}
    index_text = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
    index_path = OUT_DIR / "index.json"
    old_text = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    if check_only:
        # Dates alone don't make the index stale; compare everything else.
        strip = lambda t: re.sub(r'"updatedAt": "[^"]*"', "", t)
        if strip(old_text) != strip(index_text):
            stale.append("index.json")
    elif old_text != index_text:
        index_path.write_text(index_text, encoding="utf-8", newline="\n")

    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    if check_only:
        if stale:
            print("bible-repo/ is out of date. Run: python tools/build_bible_repo.py")
            for s in stale:
                print("  -", s)
            return 1
        print(f"bible-repo/ is up to date ({len(entries)} books).")
        return 1 if errors else 0
    print(f"Built {len(entries)} books -> bible-repo/ ({len(stale)} changed). Base address {base}")
    return 1 if errors else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="only report whether bible-repo/ is up to date")
    sys.exit(build(check_only=ap.parse_args().check))
