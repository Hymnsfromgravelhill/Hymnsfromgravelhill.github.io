#!/usr/bin/env python3
"""Convert a hymn book in the legacy JSON format (a bare list of hymns, as used by
PopGTN's Hymnbooks repository and the Basic Bible app) into this site's TXT format.

Usage:
    python tools/json_to_txt.py SOURCE.json hymnals/OUT.txt --title "Book title" [options]

Options:
    --info HTML          About text for the book (shown on the site's About panel)
    --refs-as-topline    The source's "meter" holds a scripture reference (e.g. "23.37"),
                         shown as "Ref. 23.37" above the hymn instead of as a metre
    --chorus-first       Print the chorus once before the verses (Tamil pallavi style)
                         instead of after every verse; its first line becomes the title

The TXT layout written here: hymn number, title, top line (reference / notes),
author line, metre, blank line, then the verses separated by blank lines; a line
holding only "c" starts a chorus. A "(C)" marker in the source becomes a "© " in
front of the title, the same as the site does for its other books.
"""
import argparse
import html
import json
import re
import sys

# Lines that are only a label in the Tamil books, not words to sing:
# பல்லவி = refrain, அனுபல்லவி = second refrain, கண்ணிகள் / சரணங்கள் = verses.
LABELS = ("பல்லவி", "அனுபல்லவி", "கண்ணிகள்", "சரணங்கள்")
SECTION_WORDS = {"title", "additionalinfo", "index", "firstlineistitle", "usetoptext",
                 "usebottomtext", "usemeter", "lyrics", "tags", "categories", "audiourl", "audio"}


def clean(line):
    s = str(line or "").replace("\ufeff", "").replace("\r", "").rstrip()
    lead = len(s) - len(s.lstrip(" \t"))
    s = s.strip()
    if not s:
        return ""
    s = html.escape(s, quote=False)
    if lead:
        s = "&nbsp;&nbsp;&nbsp;" + s
    # A line that is only digits after a blank line would be read as a new hymn number,
    # and a line like "--lyrics" as a section header: keep them as words.
    if re.fullmatch(r"\d+", s):
        s = "(" + s + ")"
    if s.startswith("--") and s[2:].strip().lower() in SECTION_WORDS:
        s = "&#8209;&#8209;" + s[2:]
    return s


def strip_label(lines):
    """Tidy Tamil section labels in a refrain: a label on the first line is dropped (keeping any
    words written after it, as in "பல்லவி : ..."), a label on the last line (the heading for the
    verses that follow) is dropped, and a label in the middle is kept as an italic heading."""
    def label_of(text):
        t = text.replace("\ufeff", "").strip()
        for lab in LABELS:
            if t == lab:
                return lab, ""
            if t.startswith(lab) and t[len(lab):].lstrip().startswith(":"):
                return lab, t[len(lab):].lstrip()[1:].strip()
        return None, None
    out = list(lines)
    if out:
        lab, rest = label_of(out[0])
        if lab:
            out = ([rest] if rest else []) + out[1:]
    if out and label_of(out[-1])[0] and not label_of(out[-1])[1]:
        out = out[:-1]
    return [("<i>" + l.strip() + "</i>") if (label_of(l)[0] and not label_of(l)[1]) else l for l in out]


def is_junk(verse):
    words = [str(x).strip() for x in verse if str(x).strip()]
    return not words or words == ["s"]


def block(lines):
    out = [l if (l.startswith("<i>") and l.endswith("</i>")) else clean(l) for l in lines]
    # No blank lines inside a block: a blank line ends a verse on the site.
    return [l for l in out if l]


def convert(hymns, title, info, refs_as_topline, chorus_first):
    out = ["--title", title, "--additionalInfo", info or f"<p><b>{html.escape(title)}</b></p>",
           "--firstLineIsTitle", "false", "--useTopText", "true", "--useBottomText", "true",
           "--useMeter", "true", "--lyrics"]
    seen = set()
    stats = {"hymns": 0, "dropped_junk_verses": 0, "dropped_labels": 0, "copyright_marked": 0}
    for h in sorted(hymns, key=lambda x: int(x["id"])):
        num = int(h["id"])
        if num in seen:
            continue
        seen.add(num)
        verses = [v for v in (h.get("verses") or [])]
        n_before = len(verses)
        verses = [v for v in verses if not is_junk(v)]
        stats["dropped_junk_verses"] += n_before - len(verses)
        chorus = list(h.get("chorus") or [])
        stripped = strip_label(chorus)
        if stripped != chorus:
            stats["dropped_labels"] += 1
        chorus = block(stripped)
        added = block(h.get("addedChorus") or [])

        copyright_mark = False
        vblocks = []
        for v in verses:
            lines = [l for l in v if str(l).strip().upper() != "(C)"]
            if len(lines) != len(v):
                copyright_mark = True
            b = block(lines)
            if b:
                vblocks.append(b)

        t = str(h.get("title") or "").replace("\ufeff", "").strip()
        if chorus_first and chorus and vblocks:
            # The refrain is printed first, so it names the song (as in Tamil hymn book indexes).
            t = html.unescape(re.sub(r"<[^>]*>", "", chorus[0]).replace("&nbsp;", " ")).strip()
        if not t or t == "s" or t.upper() == "(C)":
            first = (vblocks[0][0] if vblocks else (chorus[0] if chorus else ""))
            t = html.unescape(first.replace("&nbsp;", " ")).strip()
        t = re.sub(r"[,;:\-–—]+$", "", t).strip()
        if copyright_mark:
            stats["copyright_marked"] += 1
            t = "© " + t

        meter = str(h.get("meter") or "").strip()
        # Some sources put the metre (e.g. "8.7.8.7.:8.8.8.7.") as a one-line first verse.
        if vblocks and len(vblocks[0]) == 1 and re.fullmatch(r"[\d.:]+[A-Za-z. ]{0,4}[\d.:]*", vblocks[0][0]) \
                and re.search(r"\d+\.\d+", vblocks[0][0]):
            meter = meter or vblocks[0][0]
            vblocks = vblocks[1:]
        top = ""
        if refs_as_topline and re.fullmatch(r"\d+\.\d+", meter):
            top, meter = f"Ref. {meter}", ""
        author = str(h.get("author") or "").strip()
        tune = str(h.get("tuneName") or "").strip()
        if tune:
            top = (top + " · " if top else "") + "Tune: " + html.escape(tune)

        out += ["", str(num), html.escape(t), top,
                f'<div class="author">{html.escape(author)}</div>' if author else "",
                html.escape(meter), ""]
        body = []
        if not vblocks and chorus:
            body.append(chorus)                   # chorus-only song: just the words
        elif chorus_first:
            if chorus:
                body.append(["c"] + chorus)
            body += vblocks
        else:
            for v in vblocks:
                body.append(v)
                if chorus:
                    body.append(["c"] + chorus)
        if added:
            body.append(["c", "<i>Optional chorus:</i>"] + added)
        for i, b in enumerate(body):
            out += b
            out.append("")
        stats["hymns"] += 1
    return "\n".join(out).rstrip("\n") + "\n\n", stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--title", required=True)
    ap.add_argument("--info", default="")
    ap.add_argument("--refs-as-topline", action="store_true")
    ap.add_argument("--chorus-first", action="store_true")
    a = ap.parse_args()
    hymns = json.load(open(a.source, encoding="utf-8"))
    if isinstance(hymns, dict):
        hymns = hymns.get("hymns", [])
    text, stats = convert(hymns, a.title, a.info, a.refs_as_topline, a.chorus_first)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(a.out, stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
