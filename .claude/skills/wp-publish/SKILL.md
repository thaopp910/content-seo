---
name: wp-publish
description: Publish a finished article from this repo to WordPress through Claude in Chrome. Reads the article Markdown/HTML, uploads both images to the Media Library, builds the post in the Gutenberg editor with proper blocks, sets the featured image and the Rank Math meta description, and saves it as a draft. Use when the user asks to publish or upload an article to WordPress ("đăng bài lên WordPress", "publish bài này", "lên bài", "đăng lên wp").
---

# WordPress Publisher

Take an article that `seo-article` already produced and build it as a WordPress post, using the user's own logged-in Chrome session. Default outcome: a saved **draft** the user reviews and publishes.

## Settings

`config.json` next to this file holds the defaults.

| Key | Default | Meaning |
|---|---|---|
| `site` | empty | WordPress base URL, e.g. `https://example.com`. If empty, ask the user once and write it into `config.json`. |
| `status` | `draft` | Never publish live unless the user says so in this conversation. |
| `seo_plugin` | `rank-math` | Where the meta description goes. |
| `editor` | `block` | Gutenberg. |
| `images` | `upload` | Both images go into the Media Library, not hotlinked. |
| `default_category` | null | Set only if the user names a category. |

## 1. Pick the article and prepare the payload

Default to the article the user just finished. With no name given, use the newest `articles/*.md`.

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md
```

This writes `<slug>.wp.html` (body HTML), `<slug>.wp.json` (title, meta description, main keyword, image paths, alt text) and `<slug>.wp.txt` (one JSON payload with the HTML inside). Read the JSON output it prints. Check the title, the meta description, the main keyword, and that both image files exist. If an image path is `null`, tell the user which file is missing and stop.

The body HTML on purpose has no meta description line, no H1, and no featured image. The title becomes the post title, the featured image is set as featured media, and the meta description goes to Rank Math.

## 2. Open Chrome and check the login

1. `mcp__chrome__chrome_status`. If it is not connected, run the `ccchrome` skill first.
2. `mcp__chrome__navigate` to `<site>/wp-admin/`.
3. If the URL lands on `wp-login.php`, stop and ask the user to log in in that tab, then continue. Never type credentials.
4. Confirm the user can publish: `mcp__chrome__javascript_eval` with
   `JSON.stringify({user: document.body.className.match(/\buser-[\w-]+/)?.[0], admin: location.pathname})`
   is enough as a sanity check that wp-admin rendered.

## 3. Upload the two images and the payload

The browser uploader is the deterministic path. For each of the three files (featured image, body image, `<slug>.wp.txt`):

1. `mcp__chrome__navigate` to `<site>/wp-admin/media-new.php?browser-uploader=1`
2. `mcp__chrome__upload_file` with selector `#async-upload` and the absolute path from the JSON
3. `mcp__chrome__click` on `#html-upload` and wait for the page to load

The `.txt` payload is a temporary file that the admin page fetches same-origin. Delete that attachment in step 6. The user's media library is a live library: do not delete anything else.

Then collect the IDs and URLs in one call on the same page:

```js
(async () => {
  const q = s => wp.apiFetch
    ? wp.apiFetch({path: `/wp/v2/media?search=${encodeURIComponent(s)}&per_page=20&orderby=id&order=desc`})
    : fetch(`/wp-json/wp/v2/media?search=${encodeURIComponent(s)}&per_page=20&orderby=id&order=desc`, {credentials: 'same-origin'}).then(r => r.json());
  const r = await q('<slug>');
  return JSON.stringify(r.map(m => ({id: m.id, slug: m.slug, url: m.source_url})));
})()
```

`wp.apiFetch` may not be loaded on media pages, hence the fallback. Pick the newest match for each file by its slug: `<slug>-featured` (featured image), `<slug>` (body image), `<slug>-wp` or similar for the `.txt`. If a slug came back with a `-1`, `-2` suffix, an older copy already existed, so use the one you just uploaded (highest id).

Now regenerate the HTML so the body image points at the Media Library copy, and re-upload the payload with that fix:

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md \
  --body-url "<body image source_url>" --body-id <body image id>
```

Upload the refreshed `<slug>.wp.txt` the same way (WordPress keeps the older one, so take the newest id). Doing the payload upload last avoids a second round trip.

## 4. Build the post in the editor

`mcp__chrome__navigate` to `<site>/wp-admin/post-new.php`, then one call:

```js
(async () => {
  const p = await (await fetch('<payload source_url>?v=' + Math.random(), {credentials: 'same-origin'})).json();
  const blocks = wp.blocks.rawHandler({HTML: p.html});
  wp.data.dispatch('core/block-editor').resetBlocks(blocks);
  wp.data.dispatch('core/editor').editPost({title: p.title, slug: p.slug, featured_media: <featured id>});
  return JSON.stringify({
    title: p.title,
    blocks: blocks.length,
    kinds: [...new Set(blocks.map(b => b.name))],
    bad: blocks.filter(b => b.name === 'core/missing' || b.isValid === false).map(b => b.name)
  });
})()
```

Check the result before moving on:
- `bad` must be empty. If not, report it instead of saving.
- `kinds` should contain `core/heading`, `core/paragraph`, `core/list`, `core/table`, `core/image`.
- `blocks` should be roughly the number of paragraphs plus headings, so a 1,000 word article gives about 40 to 55.

If the fetch fails (a plugin blocked the `.txt`, or the file 404s), fall back to filling the code editor by hand: press `Cmd + Shift + Alt + M` (`mcp__chrome__press_key` with key `m` and modifiers `["meta","shift","alt"]`), then `mcp__chrome__fill` on `.editor-post-text-editor` with the contents of `<slug>.wp.html`, then run the `rawHandler` + `resetBlocks` lines above on `wp.data.select('core/editor').getEditedPostContent()`. Pasting with `Cmd + V` does not work, the key event never reaches the clipboard.

## 5. Meta description, keyword, category

Rank Math first, through its own store:

```js
(() => {
  const d = wp.data.dispatch('rank-math');
  if (!d) return 'no-store';
  d.updateDescription && d.updateDescription('<meta description>');
  d.updateKeywords && d.updateKeywords('<main keyword>');
  const s = wp.data.select('rank-math');
  return JSON.stringify({desc: s.getDescription && s.getDescription(), kw: s.getKeywords && s.getKeywords()});
})()
```

Verify the values came back. If the store is missing or the values stay empty, do it in the UI: click the **Rank Math SEO** button in the editor top bar, use `mcp__chrome__find` for "Edit Snippet", click it, then `mcp__chrome__fill` the Description field. Always confirm with a screenshot that the snippet preview shows the description.

Set a category only if the user named one: open the sidebar Categories panel and tick it, or
`wp.data.dispatch('core/editor').editPost({categories: [<id>]})` after looking the id up with
`wp.apiFetch({path: '/wp/v2/categories?search=<name>'})`.

## 6. Save, verify, clean up

1. Save the draft: `wp.data.dispatch('core/editor').savePost()` and wait for it.
2. Read back the saved state:
   ```js
   (() => { const p = wp.data.select('core/editor').getCurrentPost();
     return JSON.stringify({id: p.id, status: p.status, link: p.link, featured: p.featured_media, slug: p.slug}); })()
   ```
   `status` must be `draft` (unless the user asked to publish) and `featured` must be the uploaded image id, not 0.
3. `mcp__chrome__take_screenshot` of the editor so the user can see headings, the body image, and the table rendered as blocks.
4. Delete the temporary payload attachment, and only that one:
   ```js
   wp.apiFetch({path: '/wp/v2/media/<payload id>?force=true', method: 'DELETE'}).then(r => r.deleted)
   ```
   Also remove the local temp file: `rm articles/<slug>.wp.txt`.
5. Publishing live happens only on an explicit ask. Then use `editPost({status: 'publish'})` + `savePost()`, or click **Publish** in the UI, and report the live URL.

## 7. Report back

Reply in the user's language (usually Vietnamese) with:
- the edit link `<site>/wp-admin/post.php?post=<id>&action=edit` and the preview link
- what was set: title, slug, block count, featured image id, body image now served from the Media Library, Rank Math description and focus keyword
- anything left for the user: category, tags, internal links, publish button
- any step that failed and what you tried instead
