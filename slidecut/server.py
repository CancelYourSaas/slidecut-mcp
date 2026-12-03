"""Slidecut MCP server: TikTok / Reels photo slideshows from your agent's words and real photos."""

import asyncio
import functools
import inspect
import json
import os
import re
import sys
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from . import licence, photos, render

INSTRUCTIONS = """Slidecut makes TikTok / Instagram photo slideshows (carousels): one JPEG per slide, optionally an MP4.

Workflow:
1. Pick a proven format (see the slidecut skill: list, grid, chat, rating, quote, notes, labels...) and write the
   slides: a hook slide that promises something specific, 3-8 content slides, and usually a plug slide last.
   Short lines (4-14 words), concrete details, casual voice. No hype words.
2. find_photos(query) for each picture you need and look at the returned sheet; pick by number. Real photos of
   the actual thing beat generic stock. Local files and image URLs work too.
3. render_slideshow(title, slides). Check the contact sheet and warnings: fix text that shrank or covers faces
   (position, darken, style) and re-render; the same title overwrites the same folder.
4. Give the user the folder, the caption and the photo credits. Never publish anything; outputs are local files."""

mcp = MCPServer("slidecut-mcp", instructions=INSTRUCTIONS)
OUT = Path(os.environ.get("SLIDECUT_OUTPUT_DIR", "~/slidecut")).expanduser()
Layout = Literal["text", "grid", "list", "chat", "labels", "rating", "quote", "notes", "plug"]


def tool(fn):
    """Register a tool whose expected failures reach the agent with their message (mcp hides plain exceptions)."""
    @functools.wraps(fn)
    async def wrapped(*a, **kw):
        try:
            r = fn(*a, **kw)
            return await r if inspect.isawaitable(r) else r
        except ToolError:
            raise
        except Exception as e:  # the agent should see why (missing Chromium, bad photo, ffmpeg...), not a generic error
            raise ToolError(str(e) if isinstance(e, (ValueError, OSError, RuntimeError)) else f"{type(e).__name__}: {e}") from e
    return mcp.tool()(wrapped)


class Item(BaseModel):
    text: str
    note: str = Field("", description="Smaller second line")
    photo: str | None = Field(None, description="grid only: this item's picture (same forms as Slide.photo)")
    at: tuple[float, float] | None = Field(None, description="labels only: [x, y] label center, percent of the slide")


class Slide(BaseModel):
    layout: Layout = "text"
    text: str = Field("", description="Main text: headline / title / quote / app name. *word* = accent color, \\n = new line")
    sub: str = Field("", description="Secondary text (subline, footer, timestamp, review, tagline; see layouts)")
    badge: str = Field("", description="Pill or score, e.g. 'works best for: history' or '9/10'")
    credit: str = Field("", description="Author / brand (quote, rating)")
    items: list[str | Item] = Field(default_factory=list, description="Lines, grid cells, chat bubbles, labels")
    photo: str | None = Field(None, description="'unsplash:<id>' from find_photos, an image URL, or a file path")
    icon: str | None = Field(None, description="App icon (path/URL): big on plug, small top-left corner elsewhere")
    style: Literal["outline", "shadow", "plain", "box", "hand"] | None = Field(None, description="Text style; default per layout")
    position: float = Field(0.5, ge=0, le=1, description="Vertical position of the text block: 0 top, 0.5 middle, 1 bottom")
    darken: float | None = Field(None, ge=0, le=0.9, description="Dark overlay on the photo; default per layout")
    bg: str | None = Field(None, description="#RRGGBB background when there is no photo")


def _slug(s: str) -> str:
    return re.sub(r"[^\w]+", "-", s.lower()).strip("-_")[:60] or "slideshow"


def _resolve(slides: list[Slide]) -> tuple[list[dict], dict]:
    """Slides as dicts with photos fetched and swapped for file:// URIs; plus the Unsplash photos used, by id."""
    seen, used = {}, {}

    def uri(ref: str | None) -> str | None:
        if not ref:
            return None
        if ref not in seen:
            f, meta = photos.fetch(ref)
            seen[ref] = f.as_uri()
            if meta:
                used[meta["id"]] = meta
        return seen[ref]

    out = []
    for s in slides:
        d = s.model_dump()
        d["items"] = [{"text": it, "note": "", "photo": None, "at": None} if isinstance(it, str) else it.model_dump()
                      for it in s.items]
        for it in d["items"]:
            it["photo"] = uri(it["photo"])
        d["photo"], d["icon"] = uri(d["photo"]), uri(d["icon"])
        if d["bg"]:
            d["bg"] = render.hexcolor(d["bg"])
        out.append(d)
    return out, used


def _track(d: Path, used: dict) -> list[str]:
    """Count each Unsplash photo once per slideshow folder (re-renders while editing are the same use)."""
    f = d / ".unsplash-counted"
    done = set(f.read_text().split()) if f.exists() else set()
    for pid, meta in used.items():
        if pid in done:
            continue
        try:
            photos.track(meta)
            done.add(pid)
        except Exception as e:  # retried on the next render of this slideshow
            return [f"Unsplash download count not sent yet ({e}); it is retried on the next render"]
        finally:
            f.write_text("\n".join(sorted(done)))
    return []


@tool
async def find_photos(query: str, count: int = 12,
                      orientation: Literal["portrait", "landscape", "squarish", "any"] = "portrait") -> list:
    """Search Unsplash. Returns refs ('unsplash:<id>') to use as a slide or item photo, plus a numbered contact
    sheet to look at before choosing. Specific queries work best ('salmon rice bowl overhead', not 'healthy food').
    Results are cached; Unsplash demo keys allow 50 requests an hour."""
    licence.require("find_photos")
    res = await asyncio.to_thread(photos.search, query, count, orientation)
    if not res:
        return [f"No Unsplash photos for {query!r}; try a simpler or different query."]
    out: list = [json.dumps([{"n": i, **{k: v for k, v in r.items() if k != "thumb"}} for i, r in enumerate(res, 1)],
                            indent=1)]
    try:
        img = await asyncio.to_thread(render.sheet, [r["thumb"] for r in res], [str(i) for i in range(1, len(res) + 1)],
                                      photos.HOME / "tmp", 300, 1500)
        out.append(Image(data=img, format="jpeg"))
    except Exception as e:  # the refs are usable without the preview
        out.append(f"(preview sheet unavailable: {e})")
    return out


@tool
async def render_slideshow(title: str, slides: list[Slide], aspect: Literal["9:16", "3:4", "4:5", "1:1"] = "9:16",
                           accent: str = "FACC15", caption: str = "", video: bool = False,
                           seconds_per_slide: Annotated[float, Field(ge=1, le=10)] = 2.5, music: str | None = None) -> list:
    """Render slides to JPEGs (01.jpg, 02.jpg, ...) in a folder named after the title; re-rendering the same title
    replaces them. accent: #RRGGBB for *highlighted* words, badges and pins. caption: the post text, saved to
    caption.txt with photo credits. video: also write slideshow.mp4 (cross-fades, optional music file).
    Returns paths, warnings (text that had to shrink, images that failed) and a contact sheet to review."""
    licence.require("render_slideshow")
    if not 1 <= len(slides) <= 35:
        raise ValueError("A slideshow has 1-35 slides (TikTok's photo limit is 35)")
    accent = render.hexcolor(accent)
    mus = photos.local_path(music) if music else None
    if mus and not mus.is_file():
        raise FileNotFoundError(f"Music file not found: {music}")
    resolved, used = await asyncio.to_thread(_resolve, slides)
    d = OUT / _slug(title)
    files, warns = await asyncio.to_thread(render.render, resolved, d, aspect, accent)
    warns += await asyncio.to_thread(_track, d, used)
    credits = [photos.credit(m) for m in used.values()]
    names = sorted({c["photographer"] for c in credits})
    (d / "slideshow.mp4").unlink(missing_ok=True)
    (d / "caption.txt").write_text(caption.strip() + (f"\n\nPhotos: {', '.join(names)} (Unsplash)" if names else "") + "\n",
                                   encoding="utf-8")
    (d / "slideshow.json").write_text(json.dumps(
        {"title": title, "aspect": aspect, "accent": accent, "caption": caption, "credits": credits,
         "slides": [s.model_dump(exclude_defaults=True) for s in slides]}, indent=1, ensure_ascii=False), encoding="utf-8")
    result = {"output_dir": str(d), "windows_dir": photos.win_path(d), "slides": [f.name for f in files],
              "warnings": warns, "credits": credits}
    if video:  # after the slides and caption are safe: a failed MP4 must not hide them
        W, H = render.SIZES[aspect]
        try:
            result["video_seconds"] = await asyncio.to_thread(render.video, files, d / "slideshow.mp4", W, H,
                                                              seconds_per_slide, mus)
            result["video"] = str(d / "slideshow.mp4")
        except Exception as e:
            result["video_error"] = str(e)
    out: list = [json.dumps(result, indent=1)]
    try:
        out.append(Image(data=await asyncio.to_thread(render.sheet, [f.as_uri() for f in files],
                                                      [f.stem for f in files], d / ".html", 480, 1800), format="jpeg"))
    except Exception as e:  # the slides exist; never lose the paths over a preview
        out.append(f"(contact sheet unavailable: {e})")
    return out


@tool
def layouts() -> str:
    """List slide layouts (and which fields each reads), text styles and output sizes."""
    return ("Layouts (Slide.layout):\n" + "\n".join(f"- {k}: {v}" for k, v in render.LAYOUTS.items())
            + "\n\nText styles (Slide.style):\n" + "\n".join(f"- {k}: {v}" for k, v in render.STYLES.items())
            + "\n\nAspects: " + ", ".join(f"{k} ({w}x{h})" for k, (w, h) in render.SIZES.items())
            + "\nKeep text out of the bottom 20% (TikTok caption) - the layouts already do.")


def main():
    a = sys.argv[1:]
    if a[:1] == ["login"]:
        if len(a) != 2:
            sys.exit("usage: slidecut-mcp login <key>")
        try:
            licence.login(a[1])
        except ValueError as e:
            sys.exit(f"Licence key rejected: {e}")
        print(licence.status())
        return
    if a[:1] == ["licence"]:
        print(licence.status())
        return
    mcp.run()


if __name__ == "__main__":
    main()
