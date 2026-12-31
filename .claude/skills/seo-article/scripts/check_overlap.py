#!/usr/bin/env python3
"""Compare a draft with another article on the same keyword (another site's version).

  check_overlap.py <draft.md> <other.md or .html> [more files...]

FAILs on copied wording: shared 6-word runs, identical H1/H2s, or the same photo.
Identical H3s are only a WARN, because product and place names can repeat.
It cannot see copied ideas in new words. That check is done by reading (SKILL.md section 2b).
"""
import argparse
import html
import re
import sys

RUN = 6


def load(path):
    text = open(path, encoding="utf-8").read()
    photos = set(re.findall(r"images\.unsplash\.com/(photo-[\w-]+)", text))
    if path.endswith((".html", ".htm")):
        text = re.sub(r"(?is)<(style|script|head)\b.*?</\1>", " ", text)
        heads = re.findall(r"(?is)<(h[1-3])[^>]*>(.*?)</h[1-3]>", text)
        text = re.sub(r"(?i)</?(p|h\d|li|td|th|tr|div|br)\b[^>]*>", "\n", text)
        text = re.sub(r"<[^>]+>", "", text)
        heads = [(int(t[1]), re.sub(r"<[^>]+>", "", h)) for t, h in heads]
    else:
        heads = [(len(m), h) for m, h in re.findall(r"(?m)^(#{1,3}) (.+)$", text)]
        text = re.sub(r"(?m)^\*\*(Featured|Body) image\*\*.*$", "", text)
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
        text = re.sub(r"\]\([^)]*\)", "]", text)
    return html.unescape(text), [(n, html.unescape(h)) for n, h in heads], photos


def tokens(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.lower().replace("\u2019", "'"))


def runs(text):
    """6-word runs, never crossing a line or table cell."""
    out = []
    for line in re.split(r"[\n|]", text):
        w = tokens(line)
        out += [tuple(w[i:i + RUN]) for i in range(len(w) - RUN + 1)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft")
    ap.add_argument("others", nargs="+")
    ap.add_argument("--max-percent", type=float, default=3.0, help="max shared 6-word runs, in percent of the draft")
    a = ap.parse_args()
    text, heads, photos = load(a.draft)
    mine = runs(text)
    failed = False
    for path in a.others:
        otext, oheads, ophotos = load(path)
        theirs = set(runs(otext))
        shared = [r for r in mine if r in theirs]
        pct = 100 * len(shared) / max(1, len(mine))
        skip = {"faqs", "conclusion"}
        known = {" ".join(tokens(h)) for _, h in oheads}
        repeat = [(n, h) for n, h in heads if " ".join(tokens(h)) in known - skip]
        same = [h for n, h in repeat if n < 3]
        same_h3 = [h for n, h in repeat if n == 3]
        same_photos = photos & ophotos
        print(f"== vs {path}")
        print(f"{'FAIL' if pct > a.max_percent else 'OK'}: {pct:.1f}% shared {RUN}-word runs (max {a.max_percent}%)")
        for r in list(dict.fromkeys(shared))[:15]:
            print("   -", " ".join(r))
        print(f"{'FAIL' if same else 'OK'}: {len(same)} identical H1/H2s", *same, sep="\n   - ")
        if same_h3:
            print(f"WARN: {len(same_h3)} identical H3s (fine only for proper names)", *same_h3, sep="\n   - ")
        print(f"{'FAIL' if same_photos else 'OK'}: {len(same_photos)} shared photos")
        failed |= pct > a.max_percent or bool(same) or bool(same_photos)
    sys.exit(failed)


if __name__ == "__main__":
    main()
