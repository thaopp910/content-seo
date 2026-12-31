---
name: seo-article
description: Write an English SEO blog article from a title + outline (H2/H3) and keyword list, following the team's content rules (word cap, keyword density, question-style H2s, short sentences, no em dash, scannable layout, FAQ limits, one external link), then deliver it as rich text on the clipboard ready to paste into Google Docs. Use when the user pastes an outline/brief and asks to write an SEO article ("viết bài", "viết bài SEO", "write article from outline").
---

# SEO Article Writer

Turn a brief (title, outline, keywords) into a publish-ready English article with real depth, and deliver it as rich text the user pastes into Google Docs.

## 1. Collect inputs

Read these from the user's message. Use the defaults when something is missing; ask only if the title or outline is missing.

| Input | Default |
|---|---|
| Title (H1) | required |
| Outline (H2/H3) | required |
| Main keyword | taken from the title |
| Secondary keywords | none |
| Max words | 1,200 (whole article, headings included). If the brief says 1,000, the user accepts going up to 1,200 when the extra words add depth. |
| Keyword density | 1% for the main keyword |

Notes written inside the outline (often in Vietnamese, e.g. `> H2 viết dạng câu hỏi`) are rules. Apply them, never print them in the article.

**The approved outline comes first.** If the user did not paste one, read the **Outlines** cell (column K) and **Note for Outlines** (column L) of the keyword's row in that site's tab of the keyword sheet (see `wp-publish` step 3b for access). Follow its title, H2/H3s, order, and bullet notes. Only two changes are allowed without asking: turning an H2 into a question, and merging an H2 that repeats another section. Report every merge to the user.

## 2. Research before writing

Always research before writing a single line. Never write from memory alone.

1. Use WebSearch and WebFetch on every topic in the outline: how the thing works, current steps and menu paths, limits, prices, versions, and common problems.
2. Prefer official sources (vendor support pages, documentation, standards bodies, Wikipedia). Cross-check any claim that only one source makes.
3. Read what top-ranking pages cover for the main keyword, to find gaps and real user problems. Do not copy them.
4. Keep a short source list in the scratchpad (claim, source URL). Every specific fact in the article (menu path, number, version, price, requirement) must trace back to a source.
5. If research cannot confirm a fact, leave it out or phrase it generally. Do not guess.
6. After drafting, do a fact-check pass: go through every specific claim in the draft and match it to a source in the list. Fix or remove anything that does not match. Accuracy matters more than word count.

## 2b. Same keyword on another site: write a different article

The sites share keywords. Copying, or rewording an existing version, is not allowed. The **ideas** must differ, not just the wording.

1. Before drafting, run `find articles outlines output -name '*<slug>*'` and look for close variants of the keyword too. If the user says another site has it live, read that page.
2. If a version exists, read it in full and list its angle, main points, examples, tables, and recommendations. Then write a plan with a different angle and mostly different points. **An approved outline stays as it is**: keep its title, sections, and order, and put the difference into the content (examples, reasoning, criteria, data, tables, advice). Never swap in your own structure. If the outline itself is close to the other version's, tell the user and propose changes before writing.
3. Write from fresh research, never with the old article as the base. Intro, examples, tables, tips, FAQ questions, conclusion, meta description, and both photos must all be new. Shared must-have facts (a price, an official step) stay accurate, but explain them through the new angle.
4. **Never overwrite the other version.** Save this one as `articles/<site>/<slug>.md`, with images in `articles/<site>/images/` (same file names). Use that path in every later command.
5. After drafting, run:
   ```bash
   python3 .claude/skills/seo-article/scripts/check_overlap.py <new.md> <other version .md or .html>
   ```
   Rewrite until it passes. The script only catches copied wording, so also compare section by section: if a section makes the same points in the same order as the other version, replace its content.

## 3. Writing rules

**Headings**
- H2s are active questions ("How Can Users Fix...?"), not statements. Rewrite outline H2s that are not questions.
- Keep H3 method names from the outline unless they break a rule.
- All H1, H2, and H3 headings use Title Case, FAQ questions included ("Does Any Laptop Work as a Monitor?"). Capitalize every word except articles (a, an, the), short conjunctions (and, but, or, nor), and prepositions of three letters or fewer (as, at, by, for, in, of, on, to, via), unless it is the first word. Prepositions of four letters or more are capitalized (With, Into, From, Without).
- Headings are never bold. No `**` inside H1, H2, or H3 text (FAQ questions included). The clipboard script also forces headings to normal weight.
- FAQ questions must cover new ground. Never ask about something an H2 already answers (sign-up steps, timing, purchase rules, etc.). If an outline FAQ repeats body content, replace it with a new question.
- FAQ H3s must not all start the same way. Mix openers: "Does...", "Is it possible...", "How does...", "Which...", "What...". Never all "Can I...".

**Depth (the user's top complaint is "nội dung nông")**
- Do not just list facts. For each point, say why it matters, what it is good or bad at, and when to choose it.
- Add concrete detail: exact menu paths, real limits (e.g. "USB 2.0 cards top out at 1080p 30 fps"), costs as ranges, and gotchas (e.g. PS5 HDCP causes a black screen).
- Explain causes, not only fixes ("Lag usually comes from the network, while a black screen points to settings").
- End sections with a short recommendation ("Competitive players should choose X. Casual players can start with Y.").

**Length**
- Respect the max word count. Plan a budget per section before writing.
- Give each H2 as much depth as the budget allows. If the word cap makes ~200 words per H2 impossible (e.g. 7 H2s under 1,000 words), keep the cap and tell the user which sections are short and what cap would fix it.
- Each FAQ answer: max 80 words (aim for 25 to 50).

**Sentences and flow**
- Short sentences. Aim for under 20 words, never over 25.
- No em dash (—) and no en dash (–) anywhere. Use periods, commas, or "while".
- Use connecting words between sentences and paragraphs: However, As a result, Meanwhile, Similarly, In addition, Fortunately, Still, Now, Otherwise.
- Every H2 opens with 1 to 2 lead sentences before its first H3, list, or table. Give context or a real-world angle ("Gamers often want to... when the TV is busy"), not just facts.
- Lead naturally into the next block ("Now, let's look at each method in practice.").

**Scannable layout (avoid walls of text)**
- Paragraphs of 1 to 3 sentences.
- Use numbered steps for procedures, bullets for checklists and mistakes, tables for comparisons and problem/cause/fix.
- Aim for at least 2 tables and several lists per article.
- Bold only labels in bullets and UI paths (e.g. **Settings > System**). Do not bold keywords, except the main keyword in the intro and the conclusion, which must be bold.

**Keywords**
- Main keyword: about 1% density, so aim for 0.9% to 1.2% (1,000 words means about 10 uses, 1,200 words about 11 to 13). It must appear, in bold, in the intro and the conclusion.
- The exact main keyword phrase must reach about 1% on its own. The user's SEO tool counts only the exact phrase, not variants (a past article showed 0.31% there while variants made it 1.17% here). Plan 8 to 10 exact uses per 1,000 words from the first draft. Variants are extra, never a substitute. The first `--main` passed to the checker is treated as the exact phrase and is checked separately.
- Count each use only once. "how to reset HP laptop" is one use, not one for the full phrase plus one for "reset HP laptop" inside it. The checker now counts this way. If you ever count by hand, use the same rule.
- Image alt text and captions do not count toward density.

**Keyword placement (natural, evenly spread, never stuffed)**

The density stays at 1%. What changes is *where* the uses go. Past articles crammed 4 to 5 uses into the first 150 words (H1, intro, first H2, its lead, first H3, only 5 to 30 words apart) and then went 200 to 500 words without one. That reads as stuffing even at 1%.

- **Plan the spots before writing.** Divide the word target by the number of uses to get the average gap (1,200 words / 12 uses = one use every ~100 words). Map each use to a section so they land roughly that far apart: intro, then one per H2 section, one or two in the FAQ, one in the conclusion.
- **Spacing.** At least 50 words between any two uses (the H1 does not count). No stretch longer than 2.5 times the average gap without a use. The checker enforces both and prints the gaps.
- **One use per paragraph, at most.** A heading and the first sentence under it never both carry the keyword.
- **Headings: few, not stacked.** Besides the H1, put the keyword in at most 2 to 3 H2/H3 headings across the article (an FAQ question counts). Never in two neighboring headings, and never in an H3 right under an H2 that has it.
- **It must fit the sentence grammatically.** If the sentence reads oddly when you say it aloud, rewrite it. A question-shaped keyword ("how to stop shoes from squeaking") is a clause, not a noun. Never use it as a subject or after an article or preposition:
  - Wrong: "The first step in how to stop shoes from squeaking costs nothing." / "So, how to stop shoes from squeaking depends on the cause." / "Sometimes how to stop shoes from squeaking comes down to a repair."
  - Right: "If you want to know how to stop shoes from squeaking, start with the insole." / "Learning how to stop shoes from squeaking saves a trip to the cobbler." / "This guide shows how to stop shoes from squeaking on any floor."
  - "Near me" and other search-style keywords fit best in headings, FAQ questions, or as the search itself ("A quick search for fish market near me shows...").
- **Vary the frame.** Do not reuse the same lead-in twice ("Here is how to...", "This is how to..."). Rotate between "learn / know / figure out / shows / explains / wondering / if you want to".
- **Where to add a missing use.** Put it in the longest stretch the checker reports, inside a paragraph that has no use yet, in a sentence where it adds meaning. Never add a throwaway question opener ("Does X work? Mostly yes.") just to hit the count.
- Short variants ("reset an HP laptop", "reset your HP laptop") are extra natural uses, and the same spacing rules apply to them.
- Secondary keywords: each appears at least once, naturally, in body text. If one already appears in a heading, that counts and you can skip it.

**Accuracy and naming**
- Capitalize brands and product names correctly: Samsung, Android, iPhone, iPad, macOS, Windows, AirPlay, Wi-Fi, USB-C, HDMI, PS5, Xbox, Nintendo Switch, YouTube, etc.
- State only facts confirmed in the research step (menu paths, OS versions, prices as ranges). Drop any claim you could not verify.

**External links**
- Add exactly 1 external link, anchored on the claim or term it supports. Mention other tools and brands by name without linking.
- **Link to a study, research, or news.** Search for it on purpose: PubMed/PMC, journals, university or government research pages, then established news outlets. The page must really support the sentence it is linked from, so open and read it first.
- **Never link to a competitor or a blog post with the same search intent as the article** (another "best...", "how to...", or "near me" page on the topic), however authoritative it looks. If the page could rank for our keyword, do not link it.
- **Never link to a `.pdf` URL.** Link the study's normal web page (abstract or full text) instead.
- **Wikipedia is a last resort**, only for the PBN sites (Vanity, HealthiestCities, Botlanta) on a non-academic topic, after a real search finds no fitting study or news. Tell the user when you use it and why.

**Structure**
1. Meta description at the very top, before the H1, written as `> Meta description: ...`. Max 160 characters, includes the exact main keyword, and works as a one-line pitch of the article.
2. H1 title
3. Intro (50 to 80 words, includes the main keyword)
4. H2 sections in outline order
5. FAQs (H2) with H3 questions
6. Conclusion (40 to 70 words, includes the main keyword, ends with a clear takeaway)

## 4. Draft and check

1. Write the draft as Markdown in the repo at `articles/<slug>.md`.
2. Run the checker:
   ```bash
   python3 .claude/skills/seo-article/scripts/check_article.py articles/<slug>.md \
     --max-words 1200 --main "laptop as monitor" --main "laptop as a monitor" \
     --secondary "how to use a laptop as a monitor" --secondary "how to use laptop as second monitor"
   ```
   Pass the exact main keyword as the first `--main`, then every variant (e.g. `--main "how to reset hp laptop" --main "reset an hp laptop" --main "reset your hp laptop"`). Overlapping variants are counted once, so the reported density is the real one. The check fails outside 0.85% to 1.3% for a 1% target. If density is low, add a natural use in the longest keyword-free stretch the checker reports.
3. Fix every FAIL (word count, dashes, density, keyword spacing, keyword twice in a paragraph, keyword forced in as a noun, missing intro/conclusion keyword, missing secondary keyword, FAQ over 80 words, long sentences, more than 1 external link). Re-run until it passes.
   - "only N words apart": move one of the two uses to the next section that lacks one, or swap it for a pronoun or plain wording ("these fixes", "the noise").
   - "N words without the keyword": add one natural use in that stretch.
   - "forced in as a noun": rewrite the sentence with a frame like "if you want to know how to...", or drop that use and place it elsewhere.
4. Finally, read the intro and the first H2 aloud. If the keyword shows up more than twice in the first ~150 words, thin it out.

See `references/example-article.md` for an article that shows the writing rules (its Wikipedia link is older than the external link rule above, so do not copy that part).

## 5. Add images

Every article gets exactly 2 images: 1 featured image and 1 body image. Source them from Unsplash (free photos only, never Unsplash+) or Pexels.

1. Find candidates with WebFetch on `https://unsplash.com/s/photos/<query>?orientation=landscape` (Pexels blocks automated access without an API key). Download small previews and look at them before choosing.
   - Pick bright, clear photos where the subject fills the frame. Skip dark shots with large empty areas.
   - For the featured image, prefer a source that is already about 3:2 (check the preview's size), so resizing to 1200 x 800 does not cut off the subject. Never use a portrait photo as the featured image.
   - After resizing, look at both final files. If the subject is cut off or the frame is mostly empty, choose another photo.
2. Open the chosen photo's page and confirm the photographer and "Free to use under the Unsplash License".
3. Put both images in the Markdown in this exact format:

   ```markdown
   **Featured image** (1200 x 800, file: <main-keyword-slug>-featured.jpg)

   Alt text: <describes the photo, contains the main keyword>

   ![<same alt text>](https://images.unsplash.com/photo-<id>?w=1200&h=800&fit=crop&q=80&fm=jpg)

   *<caption sentence containing the main keyword> (Image by [Unsplash](<photo page URL>))*
   ```

   - Featured image block goes right after the meta description, before the H1. Size 1200 x 800.
   - Body image block goes around the middle of the article (about 50% of the words), never in the first H2 near the top. Place it between paragraphs or before an H3 in the section that sits at the halfway point, and pick a photo that fits that section. Size 800 x 535 (`?w=800&h=535&fit=crop&q=80&fm=jpg`).
   - Alt text and caption must both contain the main keyword. The visible `Alt text:` line sits above the image, the caption below it.
   - For Pexels, the caption ends with `(Image by [Pexels](<photo page URL>))`.
4. Save both files to `articles/images/`, named after the main keyword with hyphens. Download a larger source first (e.g. `?w=1800&q=90&fm=jpg`, use `curl --max-time 45`), then resize and compress:
   ```bash
   python3 .claude/skills/seo-article/scripts/fit_image.py <src> articles/images/<main-keyword-slug>-featured.jpg --width 1200 --height 800 --max-kb 200
   python3 .claude/skills/seo-article/scripts/fit_image.py <src> articles/images/<main-keyword-slug>.jpg --width 800 --height 535 --max-kb 100
   ```
   Featured: exactly 1200 x 800, max 200 KB. Body: exactly 800 x 535, max 100 KB.

The checker ignores image blocks, so credit links do not count against the 1 external link.

## 6. Deliver as rich text

The user pastes the article into Google Docs themselves. Do not use the Google Drive/Docs connectors (they need an OAuth login the user prefers to skip), unless the user asks for it.

```bash
python3 .claude/skills/seo-article/scripts/md_to_clipboard.py articles/<slug>.md
```

This writes `articles/<slug>.html`, copies it to the macOS clipboard as rich text, and opens it in the browser. The meta description, H1, article body, and images are copied. The "Featured image (...)" label and the "Alt text:" lines stay in the .md file (alt text is still set on each image). Add `--full` to copy everything. Tell the user to open a blank Google Doc (`docs.new`) and press **Cmd + V**. Headings, lists, tables, bold, links, and images carry over. In WordPress, pasted images stay hotlinked from Unsplash and do not enter the Media Library, so the user uploads the saved files from `articles/images/` instead. If the clipboard gets overwritten, they can press Cmd + A, Cmd + C on the opened HTML page.

## 7. Report back

Reply in the user's language (usually Vietnamese) with:
- That the article is on the clipboard, ready to paste into Google Docs, plus the file paths (article and both image files).
- If another site has the same keyword: how this version differs in angle and ideas, plus the overlap result.
- The external link: URL, what kind of source it is (study, research, news), and what it supports.
- Checker results: total words, main keyword count and density, words per H2.
- Any trade-off made (e.g. H2s under 200 words because of the word cap) and the main sources used. Flag any fact where sources disagreed.
