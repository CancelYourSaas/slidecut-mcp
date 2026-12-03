# slidecut-mcp

An MCP server that makes TikTok and Instagram photo slideshows (carousels). Your AI agent writes the slides and
picks the photos. Slidecut renders 1080 px JPEGs that look like the slideshows people post by hand, and can also
make an MP4.

- 9 layouts: big outlined text on a photo, photo grid, list, text-message chat, labels pinned on a photo,
  book/product rating, quote, notes-app page, and a product plug slide
- Text styles: `outline` (classic TikTok), `shadow`, `plain`, `box` (white boxes behind each line), `hand` (handwriting)
- Text shrinks or grows to fit and stays out of the bottom 20%, where TikTok shows the caption
- Photo search on Unsplash, with attribution and download tracking; image URLs and local files also work
- A contact sheet comes back with every render, so the agent can check its own work
- Output: `01.jpg`, `02.jpg`, ..., `caption.txt` (caption + photo credits), `slideshow.json`, and `slideshow.mp4` on request

Examples: `../_samples/slidecut-examples/index.html` (8 formats, regenerate with `examples/make_examples.py`).

## Tools

| Tool | What it does |
|---|---|
| `find_photos(query, count, orientation)` | Unsplash search. Returns `unsplash:<id>` refs and a numbered preview sheet |
| `render_slideshow(title, slides, aspect, accent, caption, video, seconds_per_slide, music)` | Renders the slides. The same title overwrites the same folder |
| `layouts()` | Lists layouts, which fields each one reads, text styles and sizes |

A slide: `{layout, text, sub, badge, credit, items, photo, icon, style, position, darken, bg}`.
`*word*` in text gets the accent color. `items` are strings or `{text, note, photo, at}`.

```json
{"layout": "text", "text": "how to be a good friend to *an introvert*", "photo": "unsplash:abc123def45", "position": 0.3}
```

## Install

```bash
uv sync
uv run playwright install chromium   # once
claude mcp add slidecut-mcp -s user -e UNSPLASH_ACCESS_KEY=<access key> \
  -- uv run --directory /path/to/slidecut-mcp slidecut-mcp
```

Copy or symlink `skills/slidecut` into `~/.claude/skills/`. The skill holds the workflow, the format library and the
copy rules.

| Env | Default | |
|---|---|---|
| `UNSPLASH_ACCESS_KEY` | | Needed for `find_photos` and `unsplash:` refs. Create an app at https://unsplash.com/oauth/applications. Demo apps get 50 requests an hour |
| `SLIDECUT_OUTPUT_DIR` | `~/slidecut` | Where slideshows go |
| `SLIDECUT_HOME` | `~/.slidecut` | Photo and metadata cache |

Needs ffmpeg on PATH for `video: true`.

## All-Access

Slidecut is part of All-Access. `find_photos` and `render_slideshow` need a key (`CYS1...`); `layouts` stays free.

Add a key with `slidecut-mcp login <key>` (for a uv checkout: `uv run slidecut-mcp login <key>`), which stores it in
`~/.config/cancelyoursaas/licence` (mode 0600). Or set the `CANCELYOURSAAS_KEY` env var, which wins over the file.
Keys are verified offline. `slidecut-mcp licence` shows the current status. Without a key, a gated tool refuses with a message
saying how to get one: https://cancelyoursaas.com/#pricing

## Notes

- Unsplash: every used photo is credited in the results and in `caption.txt`. The download endpoint is pinged the
  first time a photo is downloaded. Cached photos reused in later slideshows are not counted again.
- Nothing is posted anywhere. Upload the JPEGs in TikTok's photo mode, or the MP4.
- Fonts: TikTok Sans and Caveat, both SIL Open Font License (licenses in `slidecut/fonts`).

Tests: `uv run --group dev pytest -q` (renders every layout offline; no API key needed).
