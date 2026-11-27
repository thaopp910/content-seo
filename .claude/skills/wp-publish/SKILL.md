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
| `site` | `https://root-ai.com` | WordPress base URL. If empty, ask the user once and write it into `config.json`. |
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
4. Confirm the account and its rights:
   `wp.apiFetch({path: '/wp/v2/users/me?context=edit'}).then(u => JSON.stringify({id: u.id, roles: u.roles, caps: Object.keys(u.capabilities)}))`

On root-ai.com the account is **Silvia Heart, role `author`** (WordPress 6.9). That means:
- `upload_files`, `edit_posts`, `publish_posts`, `delete_posts` are there, so uploading, drafting and cleanup all work.
- No `manage_categories`, so an existing category can be assigned but a new one cannot be created. Ask the user to add it themselves.
- The admin menu shows no Rank Math entry for this role, but Rank Math is installed and its editor panel and data store work.

`wp.apiFetch` is available on every wp-admin page here and carries the REST nonce. A plain
`fetch('/wp-json/wp/v2/...')` without the nonce comes back `401 rest_not_logged_in`, so always go
through `wp.apiFetch` for REST, and keep plain `fetch` for reading the uploaded payload file only.

## 3. Upload the two images and the payload

The browser uploader is the deterministic path. For each of the three files (featured image, body image, `<slug>.wp.txt`):

1. `mcp__chrome__navigate` to `<site>/wp-admin/media-new.php?browser-uploader=1`
2. `mcp__chrome__upload_file` with selector `#async-upload` and the absolute path from the JSON
3. `mcp__chrome__click` on `#html-upload` and wait for the page to load

Both selectors are confirmed on root-ai.com, where the upload limit is 4 GB. If a security plugin
rejects the `.txt` payload, use the code editor fallback in step 4 instead.

The `.txt` payload is a temporary file that the admin page fetches same-origin. Delete that attachment in step 6. The user's media library is a live library: do not delete anything else.

Then collect the IDs and URLs in one call on the same page:

```js
wp.apiFetch({path: '/wp/v2/media?search=<slug>&per_page=20&orderby=id&order=desc'})
  .then(r => JSON.stringify(r.map(m => ({id: m.id, slug: m.slug, url: m.source_url}))))
```

Pick the newest match for each file by its slug: `<slug>-featured` (featured image), `<slug>` (body image), `<slug>-wp` or similar for the `.txt`. If a slug came back with a `-1`, `-2` suffix, an older copy already existed, so use the one you just uploaded (highest id).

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
- A `core/html` block means some HTML did not map to a real block. Verified on WordPress 6.9: a
  plain `<table>` becomes `core/table`, while wrapping it in `<figure class="wp-block-table">`
  degrades it to `core/html`. A plain `<figure><img class="wp-image-ID"><figcaption>` becomes a
  clean `core/image` carrying url, alt, caption and the attachment id. `prepare_post.py` emits
  exactly that markup, so do not "improve" it with wp-block classes or width attributes.
- `blocks` should be roughly the number of paragraphs plus headings, so a 1,000 word article gives about 40 to 55.

If the fetch fails (a plugin blocked the `.txt`, or the file 404s), fall back to filling the code editor by hand: press `Cmd + Shift + Alt + M` (`mcp__chrome__press_key` with key `m` and modifiers `["meta","shift","alt"]`), then `mcp__chrome__fill` on `.editor-post-text-editor` with the contents of `<slug>.wp.html`, then run the `rawHandler` + `resetBlocks` lines above on `wp.data.select('core/editor').getEditedPostContent()`. Pasting with `Cmd + V` does not work, the key event never reaches the clipboard.

## 5. Meta description, keyword, category

Rank Math first, through its own store:

The `rank-math` store exists on root-ai.com with these actions confirmed: `updateDescription`,
`updateSerpDescription`, `updateKeywords`, `updateSelectedKeyword`, and the matching `get*`
selectors.

```js
(() => {
  const d = wp.data.dispatch('rank-math'), s = wp.data.select('rank-math');
  if (!d) return 'no-store';
  d.updateDescription('<meta description>');
  d.updateSerpDescription && d.updateSerpDescription('<meta description>');
  d.updateKeywords('<main keyword>');
  d.updateSelectedKeyword && d.updateSelectedKeyword('<main keyword>');
  return JSON.stringify({desc: s.getDescription(), serp: s.getSerpDescription && s.getSerpDescription(), kw: s.getKeywords()});
})()
```

Which of the two description actions Rank Math actually saves is not confirmed yet, so set both,
then open the **Rank Math SEO** panel in the editor and check the snippet preview before saving.
If the store route leaves the field empty, fill it in the UI: open that panel, `mcp__chrome__find`
for "Edit Snippet", click it, then `mcp__chrome__fill` the Description field. Always confirm with a
screenshot that the snippet preview shows the description.

Set a category only if the user named one: `wp.data.dispatch('core/editor').editPost({categories: [<id>]})`
after looking the id up with `wp.apiFetch({path: '/wp/v2/categories?search=<name>'})`. The author
role cannot create a category, so if the name does not exist, say so instead of guessing a close one.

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
