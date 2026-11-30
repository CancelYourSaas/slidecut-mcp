---
name: slidecut
description: Make TikTok / Instagram photo slideshows (carousels) with the slidecut-mcp tools - hook slide, content slides and a product plug slide, rendered to JPEGs (and optionally an MP4) from real photos. Use when the user asks for a slideshow, carousel, photo post, "TikTok slides", a remix of a slideshow that went viral, or marketing slides for an app or product.
---

# Slideshows that read like a person made them

Tools: `find_photos(query)` (Unsplash, returns a numbered sheet), `render_slideshow(title, slides, ...)`, `layouts()`.
A slide is `{layout, text, sub, badge, credit, items, photo, icon, style, position, darken, bg}`; `layouts()` says
which fields each layout reads. `*word*` colors a word with the accent; `\n` breaks a line.

## Workflow

1. Pin down the product, the audience and one format from the library below. If the user shows a slideshow that
   worked, remix it (see Remix) instead of picking cold.
2. Write every slide's text first, as plain lines. Check it against the copy rules. Run the ai-detector
   `analyze_text` tool on the slide text plus caption when it is available, and rewrite flagged lines.
3. Find photos: one `find_photos` per subject, specific queries ("salmon rice bowl overhead", "open book coffee
   window light"). Look at the sheet and pick by number. Keep one look across the slideshow (same light, same palette).
4. `render_slideshow`. Read the warnings and the contact sheet. Fix text that shrank, sits on a face, or fights a
   busy photo (`position`, `darken` 0.2-0.4, `style: "box"`). Re-render with the same title to overwrite.
5. Hand over the folder, `caption.txt` (caption + photo credits) and how to post: TikTok photo mode, pick a sound in
   the app. Never post for the user.

## Format library

| Format | Hook pattern | Slides |
|---|---|---|
| Phase plan | "how to eat/train/sleep for each <phase/season/day>" | text cover, one `grid` per phase (4-6 photo items, 2-5 word notes), plug |
| Lessons from someone | "<n> lines from <author> I reread every week" | text cover, `quote` per line, `notes` recap, plug |
| Text-message opener | a compliment or question someone sent | `chat` (2-4 bubbles), then `list`/`grid` with the answer |
| Ranked picks | "<n> <books/apps/tools> worth <small commitment>" | text cover, `rating` per pick (score + one-line why), product as one pick |
| Methods that worked | "the <study/saving/workout> methods that actually worked for me" | text cover, `text` per method with `badge: "works best for: ..."` |
| Notes to self | "notes to self (after <experience>)" | `notes` (style `hand` for a personal feel), 5-8 short lines |
| Build a plate/setup | "build a <breakfast/desk/bag> that <outcome>" | `labels` on one strong photo, a `list` with the why |
| Numbered advice | "how to <love/support/deal with> <specific person>" lowercase | one `text` tip per slide on mood photos, `sub` = an example line in quotes |
| Things I stopped | "<n> things I stopped doing that <outcome>" | `text` per item, `list` recap |
| This for that | "swap this for that" | `grid` with 2 items per slide |
| Starter pack | "<niche> starter pack" | one `grid` with 4-6 items |
| Day with timestamps | "my <role> day, honestly" | `text` per moment with `badge: "6:40 am"` |
| Red / green flags | "green flags in a <coworker/app/gym>" | `list` with 🚩 / 🟢 lines |
| What changed | "what changed after 30 days of <habit>" | `list` with `+`/`-` lines, `notes` close |

Plug slide: the product shows up as one useful tip or pick, usually last or second-to-last: icon, name, a plain
benefit (`sub`), `badge` like "free on iOS". It should read like a recommendation, not an ad.

## Copy rules

- Hook slide: a specific promise to a specific person, 4-12 words. Never promise what the slides don't deliver.
- One idea per slide. Main line 4-14 words, `sub` up to 15. An example in quotes beats an abstraction.
- Write like someone posting for friends: lowercase is fine, contractions, concrete nouns and numbers.
- Banned: unlock, game-changer, elevate, transform, journey, dive into, hack, level up, secret, ultimate, must-have,
  seamless, revolutionary, "stop scrolling", "you won't believe", "this changed my life", "era".
- No invented facts, stats, quotes or testimonials. Quotes must be real and attributed; prefer public-domain
  translations. Health and money: common-sense tips only, no medical or financial claims.
- Caption: one line that restates the hook in different words, 3-5 specific hashtags. Render appends photo credits.

## Photos and looks

- Stock photos can't show the user's product. For the plug slide, use the real app icon (`icon`) or a real screenshot.
- Text needs a calm area: put it over sky, wall or table (`position`), or darken. Faces: keep text off them.
- `outline` reads on anything; `box` is the TikTok background style; `shadow` suits quotes; `hand` suits notes.
- Accent: one color per slideshow, used on 1-3 words per slide at most.
- 9:16 for TikTok; 4:5 for Instagram carousels.

## Remix a slideshow that worked

The user shares screenshots or describes it. Write down its hook pattern, slide count, words per slide, layout per
slide, photo mood and where the product appears. Then write a new one for the user's product: new words, new
photos, same structure. Never copy another creator's text or images, or their exact sequence of points.
