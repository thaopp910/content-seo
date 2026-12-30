#!/usr/bin/env python3
"""Turn an article Markdown file into WordPress-ready pieces.

Usage:
  prepare_post.py articles/<slug>.md
      [--site HOST] [--body-url URL] [--body-id ID]
      [--read-more-url URL --read-more-title TITLE] [--clipboard]

Writes next to the input:
  <slug>.wp.html  body HTML for the WordPress editor (no meta line, no H1, no featured image)
  <slug>.wp.json  title, meta description, main keyword, slug, image files + alt + caption
  <slug>.wp.txt   the same JSON with the body HTML inside it, as one .txt payload

The .txt payload is what gets uploaded to the WordPress Media Library, so the admin page can
fetch it same-origin and build the post from it. Delete that attachment after publishing.
Pass --clipboard to also copy the body HTML to the clipboard, for a manual paste.

The first image block in the Markdown is the featured image and is kept out of the body.
The second one is the body image. Use --featured-url / --body-url / --body-id after the
files are uploaded to the Media Library, to point the HTML at the WordPress copies.

--read-more-url / --read-more-title add one internal link, a related post already live on the
same site, as an italic line: ">>> Read more: <linked title>". It goes at the end of the middle
body H2 section (FAQs and Conclusion do not count), right before the next H2.

A site with "feature_image_line": true gets "Feature image: <link>" as the first paragraph of the
body, right under the title. The link is the Unsplash photo page from the featured image caption.

Captions are always italic. featured_image.caption_html in the JSON is the caption to save on the
featured image in the Media Library. The gray background of the Read more line is not in the HTML:
rawHandler can drop inline styles, so SKILL.md step 4 sets it on the block.

Every <a> gets target="_blank" rel="noreferrer noopener": all links open in a new tab.

--site picks the target site from config.json (default: its "site"). The site's "h2_numbering"
decides the H2 numbers: "all" (1. … n. Conclusion included), "no-conclusion" (numbers up to and
including FAQs, Conclusion bare), or "none".
"""
import html
import json
import os
import re
import subprocess
import sys


def inl(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*([^*]+?)\*(?![*\w])", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def plain(s):
    """Markdown inline -> plain text (for alt text and captions stored in JSON)."""
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)
    return s.replace("**", "").replace("*", "").strip()


def caption_html(caption):
    """Captions are always italic, credit link included (user's rule, 2026-12-30)."""
    return f"<em>{inl(caption.replace('*', ''))}</em>" if caption else ""


def figure(src, alt, caption, img_id=None):
    """Plain <figure> on purpose: Gutenberg's rawHandler turns it into a clean core/image
    block, and reads the attachment id back out of the wp-image-<id> class. A
    wp-block-image class or a width attribute only ends up duplicated in the block."""
    img_cls = f' class="wp-image-{img_id}"' if img_id else ""
    cap = f"<figcaption>{caption_html(caption)}</figcaption>" if caption else ""
    return (
        f'<figure><img src="{html.escape(src, quote=True)}" '
        f'alt="{html.escape(alt, quote=True)}"{img_cls}/>{cap}</figure>'
    )


def parse(lines):
    """Split the Markdown into metadata, image blocks, and body lines."""
    meta_desc, title, images, body = "", "", [], []
    i, pending_alt = 0, ""
    while i < len(lines):
        l = lines[i]
        m = re.match(r"> Meta description: (.*)", l)
        if m:
            meta_desc = m.group(1).strip()
            i += 1
            continue
        if l.startswith(("**Featured image**", "**Body image**")):
            i += 1
            continue
        m = re.match(r"Alt text: (.*)", l)
        if m:
            pending_alt = m.group(1).strip()
            i += 1
            continue
        m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)$", l.strip())
        if m:
            alt = m.group(1).strip() or pending_alt
            caption, j = "", i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and re.match(r"^\*[^*].*\*$", lines[j].strip()):
                caption = lines[j].strip()[1:-1]
                i = j
            images.append({"alt": alt, "src": m.group(2), "caption": caption})
            body.append({"image": len(images) - 1})
            pending_alt = ""
            i += 1
            continue
        m = re.match(r"# (.*)", l)
        if m:
            title = plain(m.group(1))
            i += 1
            continue
        body.append(l)
        i += 1
    return meta_desc, title, images, body


CONCLUSION_H2 = re.compile(r"^(conclusion|final thoughts|wrapping up|bottom line)\b", re.I)
CLOSING_H2 = re.compile(r"^(faqs?\b|frequently asked|conclusion|final thoughts|wrapping up|bottom line)", re.I)


def read_more(url, title):
    return (f'<p><em>&gt;&gt;&gt; Read more: <a href="{html.escape(url, quote=True)}">'
            f"{html.escape(title, quote=False)}</a></em></p>")


def feature_image_url(images):
    """The Unsplash photo page linked in the featured image caption, e.g.
    "(Image by [Unsplash](https://unsplash.com/photos/PG9FDJfKKsY))"."""
    if not images:
        return None
    m = re.search(r"\((https?://(?:www\.)?unsplash\.com/photos/[^)\s]+)\)", images[0]["caption"])
    return m.group(1) if m else None


def feature_line(url):
    u = html.escape(url, quote=True)
    return f'<p>Feature image: <a href="{u}">{u}</a></p>'


def new_tab(page):
    """Every link in the post, internal and external, opens in a new tab (user's rule, 2026-12-01).
    Same attributes WordPress writes for "Open in new tab"."""
    return re.sub(r'<a href="([^"]*)">', r'<a href="\1" target="_blank" rel="noreferrer noopener">', page)


def render(body, images, urls, numbering="all"):
    """Body lines -> WordPress HTML. The featured image (index 0) is dropped.

    H2 numbers follow the site's style (see --site). H3s stay unnumbered. A number already in
    the Markdown is stripped first, so the count is always continuous."""
    out, i, h2 = [], 0, 0
    h2_pos = []  # (index in out, heading text without number)
    while i < len(body):
        l = body[i]
        if isinstance(l, dict):
            idx = l["image"]
            if idx > 0:
                img = images[idx]
                src = urls.get("body_url") or img["src"]
                out.append(figure(src, img["alt"], img["caption"], urls.get("body_id")))
            i += 1
            continue
        m = re.match(r"(#{2,3}) (.*)", l)
        if m:
            n = len(m.group(1))
            text = m.group(2).replace("**", "")
            if n == 2:
                bare = re.sub(r"^\d+\.\s*", "", text)
                h2_pos.append((len(out), bare))
                text = bare
                if numbering == "all" or (numbering == "no-conclusion" and not CONCLUSION_H2.match(bare)):
                    h2 += 1
                    text = f"{h2}. " + bare
            out.append(f"<h{n}>{inl(text)}</h{n}>")
            i += 1
            continue
        if l.startswith("|"):
            rows = []
            while i < len(body) and isinstance(body[i], str) and body[i].startswith("|"):
                if not re.match(r"\|[-| :]+\|$", body[i]):
                    rows.append([c.strip() for c in body[i].strip("|").split("|")])
                i += 1
            t = "<table>"
            if rows:
                t += "<thead><tr>" + "".join(f"<th>{inl(c)}</th>" for c in rows[0]) + "</tr></thead>"
                t += "<tbody>"
                for r in rows[1:]:
                    t += "<tr>" + "".join(f"<td>{inl(c)}</td>" for c in r) + "</tr>"
                t += "</tbody>"
            out.append(t + "</table>")
            continue
        if l.startswith("- ") or re.match(r"\d+\. ", l):
            ol = not l.startswith("- ")
            items = []
            while i < len(body) and isinstance(body[i], str) and (
                re.match(r"\d+\. ", body[i]) if ol else body[i].startswith("- ")
            ):
                items.append(re.sub(r"^(- |\d+\. )", "", body[i]))
                i += 1
            tg = "ol" if ol else "ul"
            out.append(f"<{tg}>" + "".join(f"<li>{inl(x)}</li>" for x in items) + f"</{tg}>")
            continue
        if re.match(r"^\*[^*].*\*$", l.strip()):
            out.append(f"<p>{inl(l.strip())}</p>")
            i += 1
            continue
        if l.strip():
            out.append(f"<p>{inl(l)}</p>")
        i += 1

    if urls.get("read_more_url") and urls.get("read_more_title"):
        content = [k for k, (_, t) in enumerate(h2_pos) if not CLOSING_H2.match(t)]
        if not content:
            sys.exit("No body H2 to place the Read more link under.")
        k = content[(len(content) + 1) // 2 - 1]
        at = h2_pos[k + 1][0] if k + 1 < len(h2_pos) else len(out)
        out.insert(at, read_more(urls["read_more_url"], urls["read_more_title"]))
    if urls.get("feature_url"):
        out.insert(0, feature_line(urls["feature_url"]))
    return "\n\n".join(out)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    src = args[0]
    opt = lambda n: args[args.index(n) + 1] if n in args else None
    urls = {
        "body_url": opt("--body-url"),
        "body_id": opt("--body-id"),
        "read_more_url": opt("--read-more-url"),
        "read_more_title": opt("--read-more-title"),
    }

    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")))
    host = re.sub(r"^https?://|/.*$", "", opt("--site") or cfg["site"])
    site = cfg.get("sites", {}).get(host)
    if site is None:
        sys.exit(f"Site {host} is not in config.json 'sites': {', '.join(cfg.get('sites', {}))}")
    numbering = site.get("h2_numbering", "all")
    if urls["body_url"] and ("/wp-content/uploads/" not in urls["body_url"] or not urls["body_id"]):
        sys.exit("--body-url must be the Media Library copy (…/wp-content/uploads/…) and needs --body-id.")

    lines = open(src, encoding="utf-8").read().splitlines()
    meta_desc, title, images, body = parse(lines)
    stem = re.sub(r"\.md$", "", os.path.basename(src))
    feature_url = None
    if site.get("feature_image_line"):
        feature_url = feature_image_url(images)
        if not feature_url:
            sys.exit("Featured image caption has no Unsplash photo link (unsplash.com/photos/...), "
                     "needed for the 'Feature image:' line.")
        urls["feature_url"] = feature_url
    page = new_tab(render(body, images, urls, numbering))

    # Main keyword: the first bolded phrase in the intro (the article rules require it there).
    main_kw = ""
    for l in body:
        if isinstance(l, str) and l.strip() and not l.startswith("#"):
            m = re.search(r"\*\*(.+?)\*\*", l)
            if m:
                main_kw = plain(m.group(1)).rstrip("?.!")
            break

    img_dir = os.path.join(os.path.dirname(src), "images")
    def local(name):
        p = os.path.join(img_dir, name)
        return os.path.abspath(p) if os.path.exists(p) else None

    info = {
        "site": host,
        "h2_numbering": numbering,
        "slug": stem,
        "title": title,
        "meta_description": meta_desc,
        "main_keyword": main_kw,
        "featured_image": {
            "unsplash_url": feature_url,
            "file": local(f"{stem}-featured.jpg"),
            "alt": images[0]["alt"] if images else "",
            "caption": plain(images[0]["caption"]) if images else "",
            "caption_html": new_tab(caption_html(images[0]["caption"])) if images else "",
        },
        "body_image": {
            "file": local(f"{stem}.jpg"),
            "alt": images[1]["alt"] if len(images) > 1 else "",
            "caption": plain(images[1]["caption"]) if len(images) > 1 else "",
        },
        "words": len(re.findall(r"\b[\w'-]+\b", re.sub(r"<[^>]+>", " ", page))),
        "html_file": os.path.abspath(os.path.join(os.path.dirname(src), f"{stem}.wp.html")),
    }

    open(info["html_file"], "w", encoding="utf-8").write(page)
    json_file = re.sub(r"\.wp\.html$", ".wp.json", info["html_file"])
    open(json_file, "w", encoding="utf-8").write(json.dumps(info, indent=2, ensure_ascii=False))

    payload_file = re.sub(r"\.wp\.html$", ".wp.txt", info["html_file"])
    payload = {
        "slug": info["slug"],
        "title": info["title"],
        "meta_description": info["meta_description"],
        "main_keyword": info["main_keyword"],
        "html": page,
    }
    open(payload_file, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False))
    info["payload_file"] = payload_file

    if "--clipboard" in args:
        subprocess.run(["pbcopy"], input=page.encode("utf-8"), check=True)

    print(json.dumps(info, indent=2, ensure_ascii=False))
    print(f"\nWrote {info['html_file']}, {json_file} and {payload_file}")
    for name in ("featured_image", "body_image"):
        cap = info[name]["caption"]
        if not cap:
            print(f"WARNING: {name} has no caption. Add one with the main keyword to the .md.")
        elif main_kw and main_kw.lower() not in cap.lower():
            print(f"WARNING: {name} caption does not contain the main keyword '{main_kw}'.")
    if not urls["body_url"]:
        print("Body image still points at the original URL. Re-run with --body-url/--body-id after the upload.")
    if not urls["read_more_url"]:
        print("No Read more link yet. Pick a related live post and re-run with --read-more-url/--read-more-title.")


if __name__ == "__main__":
    main()
