#!/usr/bin/env python3
"""html_to_docx.py <article.html> <images_dir> <out.docx>

Used by wp-publish step 6b to put a Word copy of a root-ai.com article in the OneDrive RootAI folder.

Rebuild the seo-article HTML (p, h1-h3, b, i, a, img, ul/ol/li, table) as a Word document,
the way a paste of that HTML into Word would look: real Heading 1-3 styles (not bold),
inline bold/italic/links, bullet and numbered lists, grid tables, embedded images.
Images come from <images_dir>: the first <img> takes the *-featured file, later ones the other file;
if the folder has no match the image is downloaded from its src.
"""
import io
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, RGBColor

src, img_dir, out = sys.argv[1:4]
doc = Document()
sec = doc.sections[0]
TEXT_W = sec.page_width - sec.left_margin - sec.right_margin


def add_link(par, url, text, bold=False, italic=False):
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    st = OxmlElement("w:rStyle")
    st.set(qn("w:val"), "Hyperlink")
    rpr.append(st)
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0563C1"); rpr.append(color)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rpr.append(u)
    if bold:
        rpr.append(OxmlElement("w:b"))
    if italic:
        rpr.append(OxmlElement("w:i"))
    r.append(rpr)
    t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    par._p.append(h)



class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.par = None
        self.fmt = {"b": 0, "i": 0}
        self.link = None
        self.link_text = ""
        self.list_kind = []
        self.table = None
        self.row = None
        self.cell_th = False
        self.cell = None
        self.heading = None
        self.imgs = []

    # paragraph helpers
    def new_par(self, style=None):
        self.par = doc.add_paragraph(style=style)
        return self.par

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "p":
            self.new_par()
        elif tag in ("h1", "h2", "h3"):
            self.heading = int(tag[1])
            self.par = doc.add_heading(level=self.heading)
        elif tag in ("ul", "ol"):
            self.list_kind.append(tag)
        elif tag == "li":
            self.new_par("List Bullet" if self.list_kind[-1] == "ul" else "List Number")
        elif tag in ("b", "strong"):
            self.fmt["b"] += 1
        elif tag in ("i", "em"):
            self.fmt["i"] += 1
        elif tag == "a":
            self.link = a.get("href")
            self.link_text = ""
        elif tag == "img":
            self.imgs.append(a)
            if self.par is None:
                self.new_par()
            run = self.par.add_run()
            run.add_picture(io.BytesIO(load_image(a["src"], len(self.imgs))), width=TEXT_W)
        elif tag == "table":
            self.table = []
        elif tag == "tr":
            self.row = []
            self.table.append(self.row)
        elif tag in ("td", "th"):
            self.cell = {"th": tag == "th", "runs": []}
            self.row.append(self.cell)

    def handle_endtag(self, tag):
        if tag in ("p", "li"):
            self.par = None
        elif tag in ("h1", "h2", "h3"):
            self.heading = None
            self.par = None
        elif tag in ("ul", "ol"):
            self.list_kind.pop()
        elif tag in ("b", "strong"):
            self.fmt["b"] -= 1
        elif tag in ("i", "em"):
            self.fmt["i"] -= 1
        elif tag == "a":
            if self.cell is not None:
                self.cell["runs"].append((self.link_text, bool(self.fmt["b"]), bool(self.fmt["i"]), self.link))
            elif self.par is not None:
                add_link(self.par, self.link, self.link_text, bool(self.fmt["b"]), bool(self.fmt["i"]))
            self.link = None
        elif tag in ("td", "th"):
            self.cell = None
        elif tag == "table":
            self.flush_table()
            self.table = None

    def handle_data(self, data):
        if self.table is not None and self.cell is None:
            return
        if not data.strip() and self.par is None and self.cell is None:
            return
        if self.link is not None:
            self.link_text += data
            return
        if self.cell is not None:
            self.cell["runs"].append((data, bool(self.fmt["b"]), bool(self.fmt["i"]), None))
            return
        if self.par is None:
            return
        r = self.par.add_run(data)
        if self.heading:
            r.bold = False
            r.font.color.rgb = RGBColor(0, 0, 0)
        else:
            r.bold = bool(self.fmt["b"]) or None
            r.italic = bool(self.fmt["i"]) or None

    def flush_table(self):
        rows = self.table
        cols = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=cols)
        t.style = "Table Grid"
        for ri, row in enumerate(rows):
            for ci, cell in enumerate(row):
                p = t.cell(ri, ci).paragraphs[0]
                for text, b, i, href in cell["runs"]:
                    if href:
                        add_link(p, href, text, b or cell["th"], i)
                    else:
                        r = p.add_run(text)
                        r.bold = (b or cell["th"]) or None
                        r.italic = i or None
        doc.add_paragraph()


def load_image(url, n):
    files = sorted(f for f in os.listdir(img_dir) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    featured = [f for f in files if "-featured" in f]
    body = [f for f in files if "-featured" not in f]
    pick = (featured if n == 1 else body)
    if pick:
        return open(os.path.join(img_dir, pick[0]), "rb").read()
    return urllib.request.urlopen(url, timeout=30).read()


# Heading styles: black, not bold, like the pasted HTML (font-weight:normal).
for lvl in (1, 2, 3):
    st = doc.styles[f"Heading {lvl}"]
    st.font.bold = False
    st.font.color.rgb = RGBColor(0, 0, 0)

P().feed(open(src, encoding="utf-8").read())
doc.save(out)
print(out)
