---
name: wp-publish
description: Publish a finished article from this repo to WordPress through Claude in Chrome. Reads the article Markdown, uploads both images to the Media Library, builds the post as real Gutenberg blocks, sets the featured image and the Rank Math SEO title (= post title) and meta description, and saves it as a draft. On every site it also puts a Word (.docx) copy in that site's OneDrive folder (RootAI, Healthiest cities, Vanitynoapologies, botlanta). Use when the user asks to publish or upload an article to WordPress ("đăng bài lên WordPress", "publish bài này", "lên bài", "đăng lên wp"), or to put an article in its OneDrive Word folder ("cho lên folder rootai trên word", "up lên onedrive").
---

# WordPress Publisher

Take an article that `seo-article` already produced and build it as a WordPress post, using the user's own logged-in Chrome session. Default outcome: a saved **draft** the user reviews and publishes.

Verified end to end on root-ai.com (WordPress 6.9, Gutenberg, Rank Math) on 2026-11-27: a 1,184 word article became 46 clean blocks with 0 invalid.

## Settings

`config.json` next to this file holds the defaults. Private values (OneDrive share link and paths, contact emails) live in
`config.local.json`, which is git-ignored because the repo is public. Never move them back into
`config.json`.

| Key | Default | Meaning |
|---|---|---|
| `site` | `https://root-ai.com` | Fallback for `prepare_post.py` when `--site` is left out. The skill always passes `--site` (step 0). |
| `sites` | 4 sites | Per-site settings, keyed by host: `sheet_tab` (that site's tab in the keyword sheet), `h2_numbering` (see step 1), `wp_admin` (last known access). A site not listed here is refused by `prepare_post.py`: add it first. |
| `status` | `draft` | Never publish live unless the user says so in this conversation. |
| `seo_plugin` | `rank-math` | Where the meta description goes. |
| `editor` | `block` | Gutenberg. Existing posts on the site are block posts, not Elementor, so block output matches them. |
| `images` | `upload` | Both images go into the Media Library, not hotlinked. |
| `default_category` | null | Set only if the user names a category. |
| `sheet` | PBNs keyword sheet | SharePoint .xlsx used to pick the internal link: `url`, `sp_site`, `file_id`. The tab comes from `sites.<host>.sheet_tab`. |
| `role` | `author` | The logged-in account on root-ai.com is **Silvia Heart**, role `author`. |
| `sites.<host>.word_folder` | every site, in `config.local.json` | OneDrive folder for the Word copy (step 6b), kept out of git because the repo is public: `open_url` (the folder link the user gave), `base` and `folder` for the REST upload. |

The role notes below are for root-ai.com. On another site, check the account and role in step 2 the
first time, and add what you find to that site's entry in `config.json`.

The author role has `upload_files`, `edit_posts`, `publish_posts` and `delete_posts`, which covers
this whole flow. It has no `manage_categories`, so an existing category can be assigned but a new
one cannot be created. The admin menu shows no Rank Math entry for this role, yet Rank Math is
installed and its editor panel and data store work.

## 0. Pick the site

The same keyword can sit in several site tabs (e.g. "batana oil" is on both Vanity and
HealthiestCities), so never guess the site from the topic.

- The user named a site (root-ai, vanity, healthiest cities, botlanta…): use that host from `sites`.
- No site named: in step 3b's sheet read, look for the article's main keyword in every `sites` tab
  among rows that are not Live yet. If exactly one tab has it, use that site. Otherwise ask.

**Same keyword on two sites:** each site has its own article. If `articles/<site>/<slug>.md` exists for this
site, use it, with `articles/<site>/images/`, wherever a step says `articles/<slug>...`. Never publish
one site's article on another. If only another site's version exists, stop and say a new one must be written
with `seo-article` (section 2b).

Every later step uses that host as `<site>`, and passes `--site <host>` to `prepare_post.py`.

## 1. Prepare the article

Default to the article the user just finished. With no name given, use the newest `articles/*.md`.

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md --site <host>
```

It writes `<slug>.wp.html` (body HTML), `<slug>.wp.json` (title, meta description, main keyword, image paths, alt text, captions) and `<slug>.wp.txt` (the same thing as one JSON payload). Read the printed JSON. Check the title, the meta description, the main keyword, and that both image files exist. If an image path is `null`, say which file is missing and stop.

The body HTML on purpose has no meta description line, no H1 and no featured image. The title becomes the post title, the featured image becomes featured media, the meta description goes to Rank Math.

**H2 numbering (required, per site).** Each site keeps the style its live posts already use, set as
`sites.<host>.h2_numbering`:

| Site | `h2_numbering` | Result |
|---|---|---|
| root-ai.com | `all` | `1. …` up to `6. FAQs`, `7. Conclusion` |
| vanitynoapologies.com | `no-conclusion` | `1. …` up to `6. FAQs`, then `Conclusion` with no number |
| botlanta.org | `no-conclusion` | same as Vanity |
| healthiestcities.org | `none` | no numbers on any H2 |

H3s are never numbered. `prepare_post.py` adds the numbers itself and strips any number already in
the Markdown, so the `.md` file stays unnumbered. Before building the post, check it:
`grep -o '<h2>[^<]*' articles/<slug>.wp.html` must match the site's row above, with no gap.

**Feature image line (every site).** A site with `sites.<host>.feature_image_line: true` (all four sites since
2026-12-03: root-ai.com and the PBNs Vanity, HealthiestCities, Botlanta; turn it on for any new site too) gets this as the very first paragraph of the body, right under the title:

```html
<p>Feature image: <a href="https://unsplash.com/photos/PG9FDJfKKsY">https://unsplash.com/photos/PG9FDJfKKsY</a></p>
```

The link is the Unsplash photo page from the featured image caption ("Image by [Unsplash](…)"),
not the images.unsplash.com file URL. It also shows as `featured_image.unsplash_url` in the printed
JSON. If the caption has no `unsplash.com/photos/` link, the script stops: find the photo page and
add it to the caption in the `.md` first. Check: `head -1 articles/<slug>.wp.html`.

## 2. Open Chrome, check the account, check for a duplicate

1. `mcp__chrome__chrome_status`. If it is not connected, run the `ccchrome` skill first.
2. `mcp__chrome__navigate` to `<site>/wp-admin/`. If it lands on `wp-login.php`, stop and ask the user to log in in that tab. Never type credentials.
   If it lands on a Cloudflare page ("Attention Required!", "Sorry, you have been blocked"), the
   site's firewall is refusing this machine's IP. Stop and tell the user: they need the company VPN
   or an IP allowlist entry. Do not retry in a loop. On 2026-11-30 this was the case for Vanity,
   HealthiestCities and Botlanta, while their public pages and `/wp-json/` stayed reachable.
3. Confirm the account: `wp.apiFetch({path: '/wp/v2/users/me?context=edit'}).then(u => JSON.stringify({id: u.id, roles: u.roles}))`
4. Check the article is not already on the site, because the user publishes by hand too:
   ```js
   wp.apiFetch({path: '/wp/v2/posts?slug=<slug>&status=any&_fields=id,status,link'}).then(r => JSON.stringify(r))
   ```
   A hit means the post exists. Stop and ask whether to update that post or skip, instead of creating a second one with a `-2` slug.

`wp.apiFetch` carries the REST nonce and is available on `wp-admin` pages such as `index.php`,
`media-new.php` and the editor, but **not** on `upload.php`. A plain `fetch('/wp-json/...')` without
the nonce returns `401 rest_not_logged_in`, so always use `wp.apiFetch` for REST.

## 3. Upload the two images

**Images only go in through Media > Add New.** Upload the local files from `articles/images/`, then
use the Media Library copy everywhere. Never paste an image into the editor, never use "Insert from
URL", and never leave an `<img>` pointing at the original source (Unsplash or any other site). In the
finished post, every image must have a Media Library id and a URL under
`<site>/wp-content/uploads/`. Steps 4 and 6 check this.

For the featured image, then the body image:

1. `mcp__chrome__navigate` to `<site>/wp-admin/media-new.php?browser-uploader=1`
2. `mcp__chrome__upload_file`, selector `#async-upload`, absolute path from the JSON
3. `mcp__chrome__click` on `#html-upload`, which lands on `upload.php` when it worked

Then back on `media-new.php?browser-uploader=1`, read the ids and set the alt text, which WordPress
uses for the featured image on archive pages:

```js
(async () => {
  const m = await wp.apiFetch({path: '/wp/v2/media?search=<slug>&per_page=20&orderby=id&order=desc&_fields=id,slug,source_url'});
  return JSON.stringify(m);
})()
```

```js
wp.apiFetch({path: '/wp/v2/media/<featured id>', method: 'POST', data: {alt_text: '<featured alt>'}})
```

Do the same for the body image id.

**Featured image caption (required, every site).** Also save the caption on the featured image, so
its Caption field in the Media Library is never empty. Send `featured_image.caption_html` from the
JSON: the caption sentence with the main keyword plus the photo credit, already in italics.

```js
wp.apiFetch({path: '/wp/v2/media/<featured id>', method: 'POST', data: {caption: `<featured_image.caption_html>`}})
  .then(m => m.caption.raw)
```

The result must start with `<em>` and contain the main keyword. If `prepare_post.py` printed a
caption WARNING, fix the caption in the `.md` and re-run it first.

Pick the newest id per file: `<slug>-featured` and `<slug>`. A
`-1` or `-2` suffix in a slug means an older copy already existed, so take the highest id.

## 3b. Pick one internal link from the keyword sheet (required)

Every post gets exactly one internal link to a related article from the same website tab of the
team's keyword sheet. That article must already be **Live** on this same site. The link is an
italic line `>>> Read more: <title>`, with the title hyperlinked:

```html
<p><em>&gt;&gt;&gt; Read more: <a href="https://root-ai.com/chick-fil-a-kids-eat-free" target="_blank" rel="noreferrer noopener">Chick-fil-A Kids Eat Free: Which Nights and Locations Offer It?</a></em></p>
```

The whole line is italic, including `>>> Read more:`. Only the title is linked. The paragraph has a
light gray background, `#f5f5f5` (user's rule, 2026-12-30), which step 4 sets on the block. This same
format is used on every site. Older posts on Vanity, HealthiestCities and Botlanta use other box
colors and bold text. Do not copy those. Like every link in
the post, it opens in a new tab (see "Links open in a new tab" in step 4).

1. Open the sheet in a new tab: `mcp__chrome__new_tab` with `sheet.url` from `config.json`. It is
   an .xlsx on SharePoint, and the user's Microsoft login in Chrome handles access. If it lands on a
   Microsoft sign-in page, ask the user to sign in in that tab. Never type credentials.
2. Read `scripts/sheet_live_pages.js` and send its whole contents in one `mcp__chrome__javascript_eval`
   on that tab. Excel Online draws the grid inside an iframe, so reading the page text does not work.
   The script instead downloads the file through the SharePoint REST API and unzips it in the page.
   Before sending, set the `CFG` line at the bottom to the site: `tab` = `sites.<host>.sheet_tab`,
   `siteHost` = `<host>`. It returns only the rows of that tab (e.g. `7. Botlanta`) with Status
   `Live` and a URL in **Live Pages**: `[{row, kw, cat, title, url}]`. The other tabs are other
   websites, so never link into them.
3. Pick the single most related row:
   - same topic cluster first (Chili's kids eat free → another chain's "kids eat free" post),
     then the same Main Category, then a broader hub on the same subject;
   - never the article itself, and never a URL already linked in the body.
   Use the sheet's **Title** column as the link text. If it is empty, use the live post's title
   (`wp.apiFetch({path: '/wp/v2/posts?slug=<slug>&_fields=title'})`, with entities decoded).
4. Confirm the URL is published on the site:
   `wp.apiFetch({path: '/wp/v2/posts?slug=<linked slug>&status=publish&_fields=id,link'})` must
   return one post. If it does not, pick the next best row.

If the sheet cannot be read (sign-in, a new file id, a renamed tab), stop and tell the user instead
of picking a link from the site alone.

Now regenerate the body HTML so the body image points at the Media Library copy and the Read more
line is in place:

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md --site <host> \
  --body-url "<body image source_url>" --body-id <body image id> \
  --read-more-url "<linked url>" --read-more-title "<linked title>"
```

The script places the line at the end of the middle body H2 section, right before the next H2. With
5 body H2s it goes after section 3. FAQs and Conclusion do not count toward that middle. Check it:
`grep -c 'Read more' articles/<slug>.wp.html` must be `1`.

## 4. Build the post in the editor

`mcp__chrome__navigate` to `<site>/wp-admin/post-new.php`, then send the body HTML in one
`mcp__chrome__javascript_eval` call, inside a backtick template literal:

```js
(() => {
  const HTML = `<paste the whole contents of <slug>.wp.html here>`;
  const blocks = wp.blocks.rawHandler({HTML}).map(b =>
    b.name === 'core/paragraph' && /^<em>(>|&gt;){3} Read more:/.test(String(b.attributes.content))
      ? wp.blocks.createBlock('core/paragraph', {...b.attributes, style: {color: {background: '#f5f5f5'}}})
      : b);
  const gray = blocks.filter(b => b.attributes.style?.color?.background === '#f5f5f5').length;
  if (gray !== 1) return 'STOP: expected 1 gray Read more block, got ' + gray;
  const notMedia = blocks.filter(b => b.name === 'core/image' &&
    !(b.attributes.id && String(b.attributes.url).startsWith(location.origin + '/wp-content/uploads/')));
  if (notMedia.length) return 'STOP: image not from the Media Library: ' + notMedia.map(b => b.attributes.url).join(', ');
  wp.data.dispatch('core/block-editor').resetBlocks(blocks);
  wp.data.dispatch('core/editor').editPost({title: '<title>', slug: '<slug>', featured_media: <featured id>});
  const counts = {};
  blocks.forEach(b => counts[b.name] = (counts[b.name] || 0) + 1);
  return JSON.stringify({blocks: blocks.length, counts,
    bad: blocks.filter(b => b.name === 'core/missing' || b.isValid === false).map(b => b.name)});
})()
```

`rawHandler` is the function Gutenberg itself uses for pasted HTML, so the result is identical to a
manual paste, except that the Read more block also gets its gray background. Before sending, confirm the HTML has no backtick and no `${`, which would break the
template literal: `grep -c '`' articles/<slug>.wp.html; grep -c '\${' articles/<slug>.wp.html`.

Check the result before saving:
- `bad` must be empty. A `STOP:` result means the body image still points outside the Media
  Library: re-run step 3's `prepare_post.py` with `--body-url` and `--body-id`, never paste the image.
- H2 numbers match the site's `h2_numbering` row in step 1; H3s have no numbers.
- Exactly one `>>> Read more:` paragraph, in italics, on a `#f5f5f5` background, sitting before an H2 in the middle of the body.
- The body image caption is in italics (`<figcaption …><em>…</em></figcaption>`) and contains the main keyword.
- On a `feature_image_line` site, the first block is the `Feature image: <Unsplash link>` paragraph.
- Every link opens in a new tab: `wp.data.select('core/editor').getEditedPostContent().match(/<a [^>]*>/g)` all carry `target="_blank"` (see below).
- `counts` should hold `core/paragraph`, `core/heading`, `core/list`, `core/table`, `core/image` and no `core/html`. A `core/html` block means some HTML did not map to a block.
- Verified on 6.9: a plain `<table>` becomes `core/table`, while a `<figure class="wp-block-table">` wrapper degrades it to `core/html`. A plain `<figure><img class="wp-image-ID"><figcaption>` becomes a clean `core/image` with url, alt, caption and the attachment id. `prepare_post.py` emits exactly that, so do not "improve" it with wp-block classes or width attributes.
- Block count lands near 46 for a 1,200 word article.

### Links open in a new tab (required, user's rule since 2026-12-01)

Every link in the post, internal and external alike (the Read more link, source links in the
text, the image caption credits, the `Feature image:` link), carries
`target="_blank" rel="noreferrer noopener"`, the same attributes WordPress writes for "Open in new
tab". `prepare_post.py` adds them to every `<a>` itself (`new_tab()`), and `rawHandler` keeps them.
A link added by hand in the editor afterwards needs the same: tick "Open in new tab".

### Why not a payload file

An earlier design uploaded `<slug>.wp.txt` to the Media Library and let the admin page fetch it
same-origin. On root-ai.com that fails: both `.txt` and `.csv` are rejected with "Sorry, you are not
allowed to upload this file type", the site only accepts images. Keep the inline route above unless
a site turns out to allow text uploads. Two other routes are dead ends, already tested: `Cmd + V`
never reaches the clipboard through the debugger API, and an https page cannot fetch a local server
on `127.0.0.1`.

## 5. Rank Math: SEO title, meta description and keyword

```js
(() => {
  const TITLE = '<title>', DESC = '<meta description>', KW = '<main keyword>';
  const d = wp.data.dispatch('rank-math'), s = wp.data.select('rank-math');
  if (!d) return 'no-store';
  d.updateTitle(TITLE);
  d.updateSerpTitle(TITLE);
  d.updateDescription(DESC);
  d.updateSerpDescription(DESC);
  d.updateKeywords(KW);
  d.updateSelectedKeyword(KW);
  return JSON.stringify({title: s.getTitle(), desc: s.getDescription(), serp: s.getSerpDescription(), kw: s.getKeywords()});
})()
```

**The Rank Math SEO title is always the exact post title** (the article's H1, same as the WordPress
title), never the site's `%title% %sep% %sitename%` template or a rewrite (user's rule, 2026-12-01).
All six actions exist and persist. Rank Math does not expose its meta over REST, so the way to
confirm it saved is to reload the edit page and read `wp.data.select('rank-math').getDescription()`
again, which step 6 does.

Set a category only if the user named one: `wp.data.dispatch('core/editor').editPost({categories: [<id>]})`
after looking the id up with `wp.apiFetch({path: '/wp/v2/categories?search=<name>'})`. The author
role cannot create a category, so if the name does not exist, say so instead of picking a near match.

## 6. Save, verify, clean up

1. `(async () => { await wp.data.dispatch('core/editor').savePost(); const p = wp.data.select('core/editor').getCurrentPost(); return JSON.stringify({id: p.id, status: p.status, slug: p.slug, featured: p.featured_media}); })()`
   `status` must be `draft` and `featured` must be the uploaded id, not 0.
   Then attach both images to the post, so the Media Library shows them as "Uploaded to" this post
   and not "Unattached":
   `wp.apiFetch({path: '/wp/v2/media/<id>', method: 'POST', data: {post: <post id>}})`, once for the
   featured id and once for the body id. Each response must have `post` equal to the post id.
   A `savePost()` sent while an autosave is still running does nothing, yet it reports no failure.
   When you edit an existing draft, wait until `isSavingPost()` and `isAutosavingPost()` are both
   false, then save. Check the result over REST (`/wp/v2/posts/<id>?context=edit`, `content.raw`),
   not from the editor store.
2. Reload `<site>/wp-admin/post.php?post=<id>&action=edit` and verify what survived the save:
   block count, 0 invalid, `featured_media`, the Read more paragraph still saved with
   `background-color:#f5f5f5`, the italic captions, and the Rank Math title, description and keyword from the
   store (`getTitle()` must equal the post title). On the preview (`<site>/?p=<id>&preview=true`) the
   `<title>` tag must also equal the post title.
3. `mcp__chrome__take_screenshot`, plus one with `mcp__chrome__scroll` to `figure.wp-block-image img`, so the user sees the body image and the captions.
4. `rm articles/<slug>.wp.html articles/<slug>.wp.json articles/<slug>.wp.txt`
5. A "The backup of this post in your browser is different" notice in the editor is leftover local autosave from the empty auto-draft. Ignore it, never click **Restore the backup**.
6. Publishing live happens only on an explicit ask. Then `editPost({status: 'publish'})` + `savePost()`, and report the live URL.

## 6b. Word copy in the OneDrive folder (every site)

Every article also goes into that site's folder in the user's OneDrive as a Word file ("cho lên
folder rootai trên word"; since 2026-12-03 for all sites): root-ai.com → **RootAI**,
healthiestcities.org → **Healthiest cities**, vanitynoapologies.com → **Vanitynoapologies**,
botlanta.org → **botlanta**. The paths are `sites.<host>.word_folder` in `config.local.json`. It is the user's own copy, not Google Drive. Do this after the
draft is saved, or alone when the user only asks for the Word copy. Sites without
`sites.<host>.word_folder` in `config.local.json` skip this step.

1. Build the .docx from the seo-article output HTML (not from `<slug>.wp.html`: the Word copy keeps
   the meta description line, the featured image and caption, the H1, and unnumbered H2s, the
   same layout as the files already in that folder). The file name is the article title before the
   colon, e.g. `Kids Eat Free Thursday.docx`. Write it to the scratchpad:
   ```bash
   python3 .claude/skills/wp-publish/scripts/html_to_docx.py \
     output/rootai/<slug>/<slug>.html output/rootai/<slug>/images "<scratchpad>/<Short Title>.docx"
   ```
   For an article that lives in `articles/` (the PBN sites), build its HTML without touching the
   clipboard, and give the script a folder that holds only this article's two images (it picks the
   `*-featured` file first, so the shared `articles/images/` folder would mix articles up):
   ```bash
   mkdir -p "<scratchpad>/docx/<slug>/images" && cp articles/images/<slug>-featured.jpg articles/images/<slug>.jpg "<scratchpad>/docx/<slug>/images/"
   python3 -c "import sys; sys.path.insert(0,'.claude/skills/seo-article/scripts'); import md_to_clipboard as m; open('articles/<slug>.html','w',encoding='utf-8').write(m.convert(open('articles/<slug>.md',encoding='utf-8').read().splitlines()))"
   python3 .claude/skills/wp-publish/scripts/html_to_docx.py articles/<slug>.html "<scratchpad>/docx/<slug>/images" "<scratchpad>/docx/<slug>/<Short Title>.docx"
   ```
   Check it: `python3 -c "import docx,sys; d=docx.Document(sys.argv[1]); print(len(d.inline_shapes), len(d.tables)); [print(p.style.name, p.text) for p in d.paragraphs if p.style.name.startswith('Heading')]" "<file>"`
   → 2 images, the article's tables, and the H1/H2/H3 outline. Run python3 without `-I`: python-docx
   needs `typing_extensions` from the user site-packages.
2. `mcp__chrome__new_tab` with `word_folder.open_url`. If it lands on a Microsoft sign-in page, ask
   the user to sign in in that tab. Never type credentials. List the folder first and stop if a file
   with that name is already there (ask: replace, or keep both):
   `fetch(base + "/_api/web/GetFolderByServerRelativePath(decodedurl='" + folder + "')/Files?$select=Name", {headers: {Accept: 'application/json;odata=nometadata'}})`
3. Add a file input on that page with `mcp__chrome__javascript_eval`:
   `(() => { const i = document.createElement('input'); i.type = 'file'; i.id = '__cc_up'; document.body.appendChild(i); return 'ok'; })()`
   then `mcp__chrome__upload_file` with selector `#__cc_up` and the .docx path.
4. Read `scripts/onedrive_upload.js`, set its `CFG` line from `word_folder`, and send it whole in one
   `mcp__chrome__javascript_eval`. It uploads through SharePoint REST with `overwrite=false` and
   removes the input. `status` must be 200 and `length` the local file size.
5. Open it in Word Online to check it renders:
   `<base>/_layouts/15/Doc.aspx?sourcedoc=<folder>/<url-encoded file name>&action=default`. The page
   is blank for a second or two, so `mcp__chrome__wait_for` an `iframe` before the screenshot.
6. Put the Word link in the report.

Verified 2026-12-01 with `Kids Eat Free Thursday.docx` (259 KB, both images embedded), and on
2026-12-03 with `Scroll Lock on Laptop.docx` in Healthiest cities (209 KB).

## 7. Report back

Reply in the user's language (usually Vietnamese) with:
- the edit link `<site>/wp-admin/post.php?post=<id>&action=edit`
- what was set: title, slug, block count, featured image id, body image served from the Media Library, alt text and italic captions on both, Rank Math SEO title, description and focus keyword, Rank Math score if visible
- the Read more link: the linked title, its URL, its sheet row, and which section it sits after
- what is left for the user: category, tags, the Publish button
- the Word copy link in the site's OneDrive folder (step 6b)
- any step that failed and what you did instead
