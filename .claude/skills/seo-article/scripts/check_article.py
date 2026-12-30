#!/usr/bin/env python3
"""Check a Markdown SEO article against the team's writing rules."""
import argparse
import re
import sys


def words(text):
    text = re.sub(r"\]\([^)]*\)", "]", text)  # drop link URLs
    text = re.sub(r"[#*|>\[\]`]+|-{2,}|^\s*-\s", " ", text, flags=re.M)
    return text.split()


def count(text, phrases):
    """Count keyword uses without double counting overlapping variants
    (e.g. "reset hp laptop" inside "how to reset hp laptop")."""
    if not phrases:
        return 0
    alts = sorted({p.lower() for p in phrases}, key=len, reverse=True)
    pattern = r"\b(?:" + "|".join(re.escape(p) for p in alts) + r")\b"
    return len(re.findall(pattern, text.lower()))


def kw_pattern(phrases):
    alts = sorted({p.lower() for p in phrases}, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in alts) + r")\b")


def positions(lines, phrases):
    """Return (word_index, line_no, snippet) for every keyword use, skipping the H1.
    The word index counts from the start of the article body, headings included."""
    pat = kw_pattern(phrases)
    out, offset = [], 0
    for no, line in enumerate(lines):
        if not line.startswith("# "):
            for m in pat.finditer(line.lower()):
                before = len(words(line[:m.start()]))
                snippet = line[max(0, m.start() - 40):m.end() + 30].strip()
                out.append((offset + before, no, snippet))
        offset += len(words(line))
    return out


# A question-shaped keyword ("how to ...", "what is ...") used as a noun reads as stuffing:
# "The first step in how to stop shoes from squeaking", "So, how to X depends on ...".
AWKWARD_BEFORE = r"(?:\bin|\bof|\bthe|\ba|\ban|\bsometimes|\bso,?|\bstep|\bat|\bfrom|\bwith)\s+$"
AWKWARD_AFTER = r"^\s+(?:is|are|depends|comes|starts|begins|means|works|requires|takes|matters|gets|becomes|can|will)\b"


def awkward_uses(lines, main):
    if not re.match(r"(how|what|why|where|when|which|who|can|does|is)\b", main.lower()):
        return []
    pat = kw_pattern([main])
    bad = []
    for line in lines:
        if line.startswith("#"):
            continue
        low = line.lower()
        for m in pat.finditer(low):
            head = low[:m.start()]
            # "Learning how to X gets easier" is fine: the gerund, not the keyword, is the subject.
            gerund = re.search(r"\b(?:learning|knowing|understanding|figuring out|working out)\s+$", head)
            if re.search(AWKWARD_BEFORE, head) or (not gerund and re.match(AWKWARD_AFTER, low[m.end():])):
                bad.append(line[max(0, m.start() - 40):m.end() + 30].strip())
    return bad


def sections(lines, level):
    """Yield (heading, body_lines) for headings of the given level."""
    prefix = "#" * level + " "
    head, body = None, []
    for line in lines:
        if line.startswith(prefix):
            if head:
                yield head, body
            head, body = line[len(prefix):].strip(), []
        elif re.match(r"#{1,%d} " % (level - 1), line):
            if head:
                yield head, body
            head, body = None, []
        elif head:
            body.append(line)
    if head:
        yield head, body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--max-words", type=int, default=1200)
    ap.add_argument("--main", action="append", default=[], help="main keyword (repeat for variants)")
    ap.add_argument("--secondary", action="append", default=[])
    ap.add_argument("--density", type=float, default=1.0, help="target main keyword density in percent")
    ap.add_argument("--max-sentence", type=int, default=25)
    ap.add_argument("--max-links", type=int, default=1, help="max external links")
    ap.add_argument("--min-gap", type=int, default=50, help="min words between two keyword uses (H1 excluded)")
    ap.add_argument("--max-gap-factor", type=float, default=2.5,
                    help="max stretch without the keyword, as a multiple of the average gap")
    args = ap.parse_args()

    raw = open(args.file, encoding="utf-8").read()
    fails = []

    # Every image needs an italic caption with the main keyword right below it.
    src_lines = [l.strip() for l in raw.splitlines() if l.strip()]
    for k, l in enumerate(src_lines):
        if not re.match(r"!\[[^\]]*\]\([^)]+\)$", l):
            continue
        cap = src_lines[k + 1] if k + 1 < len(src_lines) else ""
        if "(Image by [" not in cap:
            fails.append(f"Image has no caption: {l[:60]}...")
        else:
            if not re.match(r"\*[^*].*[^*]\*$", cap):
                fails.append(f"Image caption not in italics: {cap[:80]}...")
            if args.main and not count(cap, args.main):
                fails.append(f"Main keyword missing from image caption: {cap[:80]}...")

    # Image blocks (label, alt text line, image, "(Image by ...)" caption) are not body text or external links.
    raw = re.sub(r"^(\*\*(?:Featured|Body) image\*\*.*|Alt text: .*|!\[[^\]]*\]\([^)]*\)|\*.*\(Image by \[.*\*)\s*$", "", raw, flags=re.M)

    meta = re.search(r"^> Meta description: (.*)$", raw, flags=re.M)
    if not meta:
        fails.append("Missing '> Meta description:' line at the top")
    else:
        desc = meta.group(1).strip()
        print(f"Meta description: {len(desc)} characters (max 160)")
        if len(desc) > 160:
            fails.append(f"Meta description too long ({len(desc)} characters)")
        if args.main and not count(desc, args.main):
            fails.append("Main keyword missing from meta description")
        if not raw.lstrip().startswith("> Meta description:"):
            fails.append("Meta description must be the first line")
    # The meta line is not part of the article body.
    text = re.sub(r"^> Meta description: .*\n*", "", raw, flags=re.M)
    lines = text.splitlines()

    total = len(words(text))
    print(f"Total words: {total} (max {args.max_words})")
    if total > args.max_words:
        fails.append(f"Over word limit by {total - args.max_words}")

    links = re.findall(r"\]\((https?://[^)]+)\)", text)
    print(f"External links: {len(links)} (max {args.max_links})")
    if len(links) > args.max_links:
        fails.append(f"Too many external links ({len(links)})")

    if "—" in text or "–" in text:
        fails.append("Contains em dash or en dash")

    if args.main:
        hits = count(text, args.main)
        density = hits / total * 100 if total else 0
        print(f"Main keyword: {hits} uses, {density:.2f}% density (target {args.density}%)")
        if density < args.density * 0.85 or density > args.density * 1.3:
            fails.append(f"Main keyword density {density:.2f}% is far from {args.density}%")

        # The user's SEO tool counts only the exact phrase (the first --main), so check it separately.
        exact = count(text, [args.main[0]])
        exact_density = exact / total * 100 if total else 0
        print(f"Exact main keyword '{args.main[0]}': {exact} uses, {exact_density:.2f}% density")
        if exact_density < args.density * 0.85 or exact_density > args.density * 1.3:
            fails.append(f"Exact main keyword density {exact_density:.2f}% is far from {args.density}% (add or trim exact uses)")

        # Spread: uses must be spaced out, not clustered at the top with long empty stretches after.
        pos = positions(lines, args.main)
        if len(pos) > 1:
            avg = total / len(pos)
            max_gap = int(avg * args.max_gap_factor)
            gaps = [b[0] - a[0] for a, b in zip(pos, pos[1:])]
            print(f"Keyword spacing (words between uses, H1 excluded): {gaps}")
            print(f"  allowed: {args.min_gap} to {max_gap} (average {avg:.0f})")
            for (a, b, g) in zip(pos, pos[1:], gaps):
                if a[1] == b[1]:
                    fails.append(f"Keyword used twice in one paragraph: ...{b[2]}...")
                elif g < args.min_gap:
                    fails.append(f"Keyword uses only {g} words apart (min {args.min_gap}): ...{a[2]}... / ...{b[2]}...")
                elif g > max_gap:
                    fails.append(f"{g} words without the keyword (max {max_gap}) after: ...{a[2]}...")
        for s in awkward_uses(lines, args.main[0]):
            fails.append(f"Keyword forced in as a noun, rewrite the sentence: ...{s}...")

        paras = [l for l in lines if l.strip() and not l.startswith(("#", "|", "-", ">"))]
        if paras and not count(paras[0], args.main):
            fails.append("Main keyword missing from intro")
        concl = next((b for h, b in sections(lines, 2) if h.lower().startswith("conclusion")), None)
        if concl is None:
            fails.append("No Conclusion H2")
        elif not count("\n".join(concl), args.main):
            fails.append("Main keyword missing from conclusion")

    for kw in args.secondary:
        n = count(text, [kw])
        print(f"Secondary '{kw}': {n}")
        if not n:
            fails.append(f"Secondary keyword missing: {kw}")

    print("\nWords per H2:")
    for head, body in sections(lines, 2):
        print(f"  {len(words(chr(10).join(body))):4d}  {head}")
        if head.lower() not in ("faqs", "faq", "conclusion") and not head.endswith("?"):
            fails.append(f"H2 is not a question: {head}")

    small = {"a", "an", "the", "and", "but", "or", "nor", "as", "at", "by", "for", "in", "of", "on", "to", "via", "vs"}
    for line in lines:
        m = re.match(r"#{1,3} (.*)", line)
        if not m:
            continue
        if "**" in m.group(1) or "__" in m.group(1):
            fails.append(f"Heading must not be bold: {m.group(1)}")
        for k, w in enumerate(re.findall(r"[A-Za-z][\w'-]*", m.group(1))):
            # Brand casing like iPhone, eSIM, macOS is correct as written.
            if w[0].islower() and not any(c.isupper() for c in w[1:]) and (k == 0 or w.lower() not in small):
                fails.append(f"Heading not in Title Case ('{w}'): {m.group(1)}")
                break

    faq = next((b for h, b in sections(lines, 2) if h.lower().startswith("faq")), None)
    if faq:
        openers = []
        for q, ans in sections(faq, 3):
            n = len(words("\n".join(ans)))
            openers.append(q.split()[0].lower() + " " + (q.split()[1].lower() if len(q.split()) > 1 else ""))
            if n > 80:
                fails.append(f"FAQ answer over 80 words ({n}): {q}")
        if len(openers) > 1 and len(set(openers)) == 1:
            fails.append(f"All FAQ questions start with '{openers[0]}'")

    for line in lines:
        if line.startswith(("#", "|")):
            continue
        for s in re.split(r"(?<=[.!?:])\s+", line):
            n = len(words(s))
            if n > args.max_sentence:
                fails.append(f"Long sentence ({n} words): {s[:80]}...")

    print()
    if fails:
        for f in fails:
            print("FAIL:", f)
        sys.exit(1)
    print("PASS: all checks")


if __name__ == "__main__":
    main()
