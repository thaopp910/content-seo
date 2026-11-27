---
name: wp-publish
description: Publish a finished article from this repo to WordPress through Claude in Chrome. Reads the article Markdown, uploads both images to the Media Library, builds the post as real Gutenberg blocks, sets the featured image and the Rank Math meta description, and saves it as a draft. Use when the user asks to publish or upload an article to WordPress ("đăng bài lên WordPress", "publish bài này", "lên bài", "đăng lên wp").
---

# WordPress Publisher

Take an article that `seo-article` already produced and build it as a WordPress post, using the user's own logged-in Chrome session. Default outcome: a saved **draft** the user reviews and publishes.

Verified end to end on root-ai.com (WordPress 6.9, Gutenberg, Rank Math) on 2026-11-27: a 1,184 word article became 46 clean blocks with 0 invalid.

## Settings

`config.json` next to this file holds the defaults.

| Key | Default | Meaning |
|---|---|---|
| `site` | `https://root-ai.com` | WordPress base URL. If empty, ask the user once and write it into `config.json`. |
| `status` | `draft` | Never publish live unless the user says so in this conversation. |
| `seo_plugin` | `rank-math` | Where the meta description goes. |
| `editor` | `block` | Gutenberg. Existing posts on the site are block posts, not Elementor, so block output matches them. |
| `images` | `upload` | Both images go into the Media Library, not hotlinked. |
| `default_category` | null | Set only if the user names a category. |
| `role` | `author` | The logged-in account on root-ai.com is **Silvia Heart**, role `author`. |

The author role has `upload_files`, `edit_posts`, `publish_posts` and `delete_posts`, which covers
this whole flow. It has no `manage_categories`, so an existing category can be assigned but a new
one cannot be created. The admin menu shows no Rank Math entry for this role, yet Rank Math is
installed and its editor panel and data store work.

## 1. Prepare the article

Default to the article the user just finished. With no name given, use the newest `articles/*.md`.

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md
```

It writes `<slug>.wp.html` (body HTML), `<slug>.wp.json` (title, meta description, main keyword, image paths, alt text) and `<slug>.wp.txt` (the same thing as one JSON payload). Read the printed JSON. Check the title, the meta description, the main keyword, and that both image files exist. If an image path is `null`, say which file is missing and stop.

The body HTML on purpose has no meta description line, no H1 and no featured image. The title becomes the post title, the featured image becomes featured media, the meta description goes to Rank Math.

## 2. Open Chrome, check the account, check for a duplicate

1. `mcp__chrome__chrome_status`. If it is not connected, run the `ccchrome` skill first.
2. `mcp__chrome__navigate` to `<site>/wp-admin/`. If it lands on `wp-login.php`, stop and ask the user to log in in that tab. Never type credentials.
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

Do the same for the body image id. Pick the newest id per file: `<slug>-featured` and `<slug>`. A
`-1` or `-2` suffix in a slug means an older copy already existed, so take the highest id.

Now regenerate the body HTML so the body image points at the Media Library copy:

```bash
python3 .claude/skills/wp-publish/scripts/prepare_post.py articles/<slug>.md \
  --body-url "<body image source_url>" --body-id <body image id>
```

## 4. Build the post in the editor

`mcp__chrome__navigate` to `<site>/wp-admin/post-new.php`, then send the body HTML in one
`mcp__chrome__javascript_eval` call, inside a backtick template literal:

```js
(() => {
  const HTML = `<paste the whole contents of <slug>.wp.html here>`;
  const blocks = wp.blocks.rawHandler({HTML});
  wp.data.dispatch('core/block-editor').resetBlocks(blocks);
  wp.data.dispatch('core/editor').editPost({title: '<title>', slug: '<slug>', featured_media: <featured id>});
  const counts = {};
  blocks.forEach(b => counts[b.name] = (counts[b.name] || 0) + 1);
  return JSON.stringify({blocks: blocks.length, counts,
    bad: blocks.filter(b => b.name === 'core/missing' || b.isValid === false).map(b => b.name)});
})()
```

`rawHandler` is the function Gutenberg itself uses for pasted HTML, so the result is identical to a
manual paste. Before sending, confirm the HTML has no backtick and no `${`, which would break the
template literal: `grep -c '`' articles/<slug>.wp.html; grep -c '\${' articles/<slug>.wp.html`.

Check the result before saving:
- `bad` must be empty.
- `counts` should hold `core/paragraph`, `core/heading`, `core/list`, `core/table`, `core/image` and no `core/html`. A `core/html` block means some HTML did not map to a block.
- Verified on 6.9: a plain `<table>` becomes `core/table`, while a `<figure class="wp-block-table">` wrapper degrades it to `core/html`. A plain `<figure><img class="wp-image-ID"><figcaption>` becomes a clean `core/image` with url, alt, caption and the attachment id. `prepare_post.py` emits exactly that, so do not "improve" it with wp-block classes or width attributes.
- Block count lands near 46 for a 1,200 word article.

### Why not a payload file

An earlier design uploaded `<slug>.wp.txt` to the Media Library and let the admin page fetch it
same-origin. On root-ai.com that fails: both `.txt` and `.csv` are rejected with "Sorry, you are not
allowed to upload this file type", the site only accepts images. Keep the inline route above unless
a site turns out to allow text uploads. Two other routes are dead ends, already tested: `Cmd + V`
never reaches the clipboard through the debugger API, and an https page cannot fetch a local server
on `127.0.0.1`.

## 5. Meta description and keyword

```js
(() => {
  const DESC = '<meta description>', KW = '<main keyword>';
  const d = wp.data.dispatch('rank-math'), s = wp.data.select('rank-math');
  if (!d) return 'no-store';
  d.updateDescription(DESC);
  d.updateSerpDescription(DESC);
  d.updateKeywords(KW);
  d.updateSelectedKeyword(KW);
  return JSON.stringify({desc: s.getDescription(), serp: s.getSerpDescription(), kw: s.getKeywords()});
})()
```

All four actions exist and persist. Rank Math does not expose its meta over REST, so the way to
confirm it saved is to reload the edit page and read `wp.data.select('rank-math').getDescription()`
again, which step 6 does.

Set a category only if the user named one: `wp.data.dispatch('core/editor').editPost({categories: [<id>]})`
after looking the id up with `wp.apiFetch({path: '/wp/v2/categories?search=<name>'})`. The author
role cannot create a category, so if the name does not exist, say so instead of picking a near match.

## 6. Save, verify, clean up

1. `(async () => { await wp.data.dispatch('core/editor').savePost(); const p = wp.data.select('core/editor').getCurrentPost(); return JSON.stringify({id: p.id, status: p.status, slug: p.slug, featured: p.featured_media}); })()`
   `status` must be `draft` and `featured` must be the uploaded id, not 0.
2. Reload `<site>/wp-admin/post.php?post=<id>&action=edit` and verify what survived the save:
   block count, 0 invalid, `featured_media`, and the Rank Math description and keyword from the store.
3. `mcp__chrome__take_screenshot`, plus one with `mcp__chrome__scroll` to `figure.wp-block-image img`, so the user sees the body image and the captions.
4. `rm articles/<slug>.wp.html articles/<slug>.wp.json articles/<slug>.wp.txt`
5. A "The backup of this post in your browser is different" notice in the editor is leftover local autosave from the empty auto-draft. Ignore it, never click **Restore the backup**.
6. Publishing live happens only on an explicit ask. Then `editPost({status: 'publish'})` + `savePost()`, and report the live URL.

## 7. Report back

Reply in the user's language (usually Vietnamese) with:
- the edit link `<site>/wp-admin/post.php?post=<id>&action=edit`
- what was set: title, slug, block count, featured image id, body image served from the Media Library, alt text on both, Rank Math description and focus keyword, Rank Math score if visible
- what is left for the user: category, tags, internal links, the Publish button
- any step that failed and what you did instead
