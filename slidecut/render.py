"""Slides as HTML/CSS rendered to JPEG in headless Chromium (Playwright); optional MP4 with ffmpeg.

Slides arrive as dicts with photos already resolved to file:// URIs (server.py does that). Text sizes are in px for
a 1080-wide slide; a fit pass in the page shrinks each block until it fits the TikTok-safe area.
"""

import html
import math
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

FONTS = Path(__file__).parent / "fonts"
SIZES = {"9:16": (1080, 1920), "3:4": (1080, 1440), "4:5": (1080, 1350), "1:1": (1080, 1080)}
LAYOUTS = {
    "text": "Big text on a photo: covers, hooks, numbered tips. Reads text, sub, badge (pill above the text), style, "
            "position, darken.",
    "grid": "Title + 2-6 items in a grid, each with its own photo and caption (foods, products, a starter pack). "
            "text = title, items = [{text, note, photo}], sub = footer.",
    "list": "Title + lines on a card or photo: checklists, '+protein' tags (lines starting with + get the accent), "
            "steps. text = title, items = lines (str or {text, note}), badge, sub = footer.",
    "chat": "Text-message bubbles. items = 'them: ...' / 'me: ...' (alternates when there is no prefix), "
            "sub = timestamp above the bubbles, text = optional title.",
    "labels": "One photo with labels pinned on it (a plate, an outfit, a desk setup). text = title at the top, "
              "items = [{text, note, at: [x%, y%]}] (placed in a ring when at is missing), sub = bottom line.",
    "rating": "A book or product with a score. photo = the cover (drawn from text + credit when missing), "
              "text = name, credit = author/brand, badge = score like '9/10', sub = one-line review.",
    "quote": "A quote: text = the quote, credit = who said it, sub = context. Photo optional (darkened).",
    "notes": "Phone notes-app page: text = title, sub = date line, items = lines. style 'hand' = handwriting. "
             "With a photo the note sits on it as a card.",
    "plug": "Product slide, usually last: icon = app icon (a letter tile when missing), text = name, sub = tagline, "
            "badge = e.g. 'free on iOS', items = up to 3 features, photo = optional background.",
}
STYLES = {"outline": "white text, thick black outline (classic TikTok)", "shadow": "white text, soft shadow",
          "plain": "no effect", "box": "dark text on white rounded boxes, line by line", "hand": "handwriting font"}
# layout: (default style, darken over a photo, background color without a photo)
DEFAULTS = {"text": ("outline", 0.1, "111111"), "grid": ("plain", 0.55, "F4EFE6"), "list": ("plain", 0.6, "F4EFE6"),
            "chat": ("outline", 0.35, "000000"), "labels": ("outline", 0.0, "111111"), "rating": ("plain", 0, "F4EFE6"),
            "quote": ("shadow", 0.5, "111111"), "notes": ("plain", 0.15, "F4EFE6"), "plug": ("plain", 0.5, "111111")}
COVERS = ["1F4E3D", "1E3A5F", "7A1F2B", "9A6A12", "2D2D2D", "4C2A85", "0F5257"]


def hexcolor(s: str) -> str:
    s = s.strip().lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", s):
        raise ValueError(f"Color must be #RRGGBB, got {s!r}")
    return s.upper()


def _lum(h: str) -> float:
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def _shade(h: str, k: float) -> str:
    return "".join(f"{int(int(h[i:i + 2], 16) * k):02X}" for i in (0, 2, 4))


def _t(s: str | None) -> str:
    """Escape; *word* -> accent color; newline -> line break."""
    s = html.escape(s or "").replace("\n", "<br>")
    return re.sub(r"\*(?=\S)([^*<]+?)(?<=\S)\*", r"<em>\1</em>", s)  # '5 * 3 * 2' stays plain


def _ring(r: float, n: int) -> str:
    return ",".join(f"{r * math.cos(2 * math.pi * i / n):.3f}em {r * math.sin(2 * math.pi * i / n):.3f}em 0 #000"
                    for i in range(n))


def _css(c: dict, bg: str) -> str:
    return f"""
@font-face{{font-family:TT;src:url('{(FONTS / "TikTokSans.ttf").as_uri()}');font-weight:300 900}}
@font-face{{font-family:Hand;src:url('{(FONTS / "Caveat.ttf").as_uri()}');font-weight:400 700}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{c['W']}px;height:{c['H']}px;overflow:hidden}}
body{{position:relative;font-family:TT,'Noto Color Emoji',sans-serif;background:#{bg};color:{c['fg']}}}
em{{font-style:normal;color:#{c['hi']}}}
.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.dark{{position:absolute;inset:0;background:#000}}
.icon{{position:absolute;top:5%;left:6%;width:120px;height:120px;border-radius:24%;object-fit:cover;box-shadow:0 6px 24px rgba(0,0,0,.4)}}
.safe{{position:absolute;left:7%;right:7%;top:7%;bottom:20%;display:flex;flex-direction:column}}
.blk{{flex:none}} .big,.sub,.gt,.lt,.ct,.qt,.rt,.rs,.ltop,.lbot,.pnm,.ps{{text-wrap:balance}} .c{{text-align:center}} .l{{text-align:left}}
.outline{{color:#fff;text-shadow:{_ring(.075, 16)},{_ring(.04, 12)}}}
.shadow{{color:#fff;text-shadow:0 .04em .25em rgba(0,0,0,.7)}}
.box .ln{{background:#fff;color:#111;padding:.05em .3em;border-radius:.16em;-webkit-box-decoration-break:clone;box-decoration-break:clone;line-height:1.55}}
.box em{{color:inherit;box-shadow:inset 0 -.36em 0 #{c['acc']}}}
.hand{{font-family:Hand,TT,sans-serif}}
.badge{{display:inline-block;background:#{c['acc']};color:{c['ink']};font-weight:800;border-radius:999px;padding:.22em .8em;font-size:.42em;margin-bottom:.6em;text-shadow:none;font-family:TT}}
.big{{font-weight:800;line-height:1.14}} .hand .big{{font-weight:700;line-height:1}}
.sub{{font-weight:600;font-size:.56em;line-height:1.25;margin-top:.6em}}
.foot{{font-weight:600;font-size:.5em;line-height:1.25;margin-top:.8em;opacity:.85}}
.gt{{font-weight:900;line-height:1.08;margin-bottom:.5em}}
.grid{{display:grid;gap:.5em .35em}}
.cell img,.ph{{display:block;width:100%;object-fit:cover;border-radius:.28em}} .ph{{background:#{c['acc']}55}}
.cap{{font-weight:800;font-size:.58em;margin-top:.3em;line-height:1.12}}
.note{{font-size:.44em;opacity:.78;line-height:1.2;margin-top:.12em;font-weight:500}}
.lt{{font-weight:900;font-size:1.15em;line-height:1.08;margin-bottom:.55em}}
.li{{font-weight:700;line-height:1.22;margin:.34em 0}} .li .note{{font-size:.7em}}
.ct{{font-weight:800;font-size:1.35em;text-align:center;line-height:1.12;margin-bottom:.7em}}
.stamp{{text-align:center;font-size:.48em;opacity:.7;margin-bottom:.7em;font-weight:600}}
.chat{{display:flex;flex-direction:column;gap:.3em}}
.b{{max-width:78%;padding:.45em .75em;border-radius:1em;line-height:1.22;font-weight:500}}
.them{{align-self:flex-start;background:#E9E9EB;color:#111;border-bottom-left-radius:.25em}}
.me{{align-self:flex-end;background:#0A84FF;color:#fff;border-bottom-right-radius:.25em}}
.ltop{{position:absolute;left:7%;right:7%;top:6%;font-size:80px;font-weight:900;line-height:1.08}}
.lbot{{position:absolute;left:7%;right:7%;bottom:21%;font-size:50px;font-weight:700;line-height:1.2}}
.pill{{position:absolute;transform:translate(-50%,-50%);background:#fff;color:#111;font-weight:800;font-size:42px;padding:.3em .7em;border-radius:999px;box-shadow:0 .12em .5em rgba(0,0,0,.4);white-space:nowrap;line-height:1.1}}
.pill::before{{content:"";display:inline-block;width:.42em;height:.42em;border-radius:50%;background:#{c['acc']};margin-right:.4em;vertical-align:.08em}}
.pn{{display:block;font-size:.62em;font-weight:600;opacity:.7;margin-left:.82em}}
.cover{{display:block;margin:0 auto .55em;height:8.4em;max-width:100%;border-radius:.1em;box-shadow:0 .25em .9em rgba(0,0,0,.4)}}
.cv{{width:5.6em;display:flex;flex-direction:column;justify-content:space-between;padding:.8em .45em;color:#fff;text-align:center;border-left:.2em solid rgba(0,0,0,.28)}}
.cvt{{font-weight:900;font-size:.62em;line-height:1.08;text-transform:uppercase}}
.cva{{font-size:.34em;font-weight:700;opacity:.85;text-transform:uppercase;letter-spacing:.14em}}
.rt{{font-weight:900;font-size:.95em;line-height:1.1}} .rc{{font-size:.55em;opacity:.7;font-weight:600;margin-top:.15em}}
.score{{display:inline-block;margin-top:.45em;background:#{c['acc']};color:{c['ink']};font-weight:900;font-size:.85em;padding:.1em .6em;border-radius:.3em}}
.rs{{font-size:.56em;line-height:1.3;margin-top:.6em;font-weight:500}}
.qm{{font:900 2.8em/1 Georgia,"Times New Roman",serif;height:.5em;color:#{c['hi']}}}
.qt{{font-weight:700;line-height:1.2}} .qc{{font-size:.55em;font-weight:700;margin-top:.8em;opacity:.92}}
.notes{{background:#FFFDF7;color:#111;border-radius:.55em;padding:.85em .9em 1em;box-shadow:0 .3em 1.4em rgba(0,0,0,{0.3 if c['photo'] else 0.08})}}
.notes em{{color:#{c['hi_light']}}}
.nh{{color:#D99A1E;font-weight:600;font-size:.6em;margin-bottom:.7em;font-family:TT}}
.nt{{font-weight:800;font-size:1.05em;line-height:1.12}} .nd{{color:#8A8A8A;font-size:.46em;margin:.35em 0 .75em;font-family:TT}}
.nl{{font-size:.78em;line-height:1.3;margin:.28em 0;font-weight:500}}
.hand .nt{{font-weight:700;font-size:1.3em}} .hand .nl{{font-size:1.05em;line-height:1.12;font-weight:600}}
.bigicon{{display:block;margin:0 auto .45em;width:3.6em;height:3.6em;border-radius:22%;object-fit:cover;box-shadow:0 .2em .9em rgba(0,0,0,.45)}}
.letter{{display:flex;align-items:center;justify-content:center;color:{c['ink']};background:linear-gradient(135deg,#{c['acc']},#{_shade(c['acc'], .6)})}}
.letter span{{font-size:2.1em;font-weight:900}}
.pnm{{font-weight:900;font-size:1.1em;line-height:1.1}} .ps{{font-size:.6em;font-weight:600;opacity:.9;margin-top:.3em;line-height:1.25}}
.pb{{display:inline-block;margin-top:.65em;background:#{c['acc']};color:{c['ink']};font-weight:800;font-size:.5em;padding:.3em .9em;border-radius:999px}}
.pf{{font-size:.5em;font-weight:600;margin-top:.5em}}
"""


def _safe(s: dict, c: dict, inner: str, fs: int, cls: str, grow: bool = False) -> str:
    """Block inside the TikTok-safe area (7% top, 20% bottom for the caption); position 0 = top, 1 = bottom."""
    p = s.get("position", 0.5)
    return (f'<div class=safe><div style="flex:{p}"></div>'
            f'<div class="blk {cls}" data-fit="{0.73 * c["H"]:.0f}"{" data-grow" if grow else ""} style="font-size:{fs}px">{inner}</div>'
            f'<div style="flex:{1 - p}"></div></div>')


def _badge(s: dict) -> str:
    return f'<div><span class=badge>{_t(s["badge"])}</span></div>' if s.get("badge") else ""


def _note(it: dict) -> str:
    return f'<div class=note>{_t(it["note"])}</div>' if it.get("note") else ""


def _text(s, c):
    ln = (lambda x: f"<span class=ln>{x}</span>") if c["style"] == "box" else (lambda x: x)
    inner = (_badge(s) + f'<div class=big>{ln(_t(s["text"]))}</div>'
             + (f'<div class=sub>{ln(_t(s["sub"]))}</div>' if s.get("sub") else ""))
    return _safe(s, c, inner, 130 if c["style"] == "hand" else 100, f"c {c['style']}")


def _grid(s, c):
    n = len(s["items"])
    cols = 1 if n == 1 else 2 if n <= 4 else 3
    ih = {1: 7.5, 2: 4.3, 3: 3.0}[cols]
    cells = "".join(
        "<div class=cell>" + (f'<img src="{it["photo"]}" style="height:{ih}em">' if it.get("photo")
                              else f'<div class=ph style="height:{ih}em"></div>')
        + f'<div class=cap>{_t(it["text"])}</div>{_note(it)}</div>' for it in s["items"])
    inner = (_badge(s) + (f'<div class=gt>{_t(s["text"])}</div>' if s.get("text") else "")
             + f'<div class=grid style="grid-template-columns:repeat({cols},1fr)">{cells}</div>'
             + (f'<div class=foot>{_t(s["sub"])}</div>' if s.get("sub") else ""))
    return _safe(s, c, inner, 84, f"c {c['style']}", grow=True)


def _plus(h: str) -> str:
    """A leading '+' takes the accent; the line itself stays readable on busy photos."""
    return re.sub(r"^(\s*)\+", r"\1<em>+</em>", h)


def _list(s, c):
    lis = "".join(f'<div class=li>{_plus(_t(it["text"]))}{_note(it)}</div>'
                  for it in s["items"])
    inner = (_badge(s) + (f'<div class=lt>{_t(s["text"])}</div>' if s.get("text") else "") + lis
             + (f'<div class=foot>{_t(s["sub"])}</div>' if s.get("sub") else ""))
    return _safe(s, c, inner, 84, f"l {c['style']}", grow=True)


def _chat(s, c):
    bub = []
    for k, it in enumerate(s["items"]):
        m = re.match(r"\s*(me|them)\s*:\s*(.*)", it["text"], re.I | re.S)
        who, txt = (m[1].lower(), m[2]) if m else ("them" if k % 2 == 0 else "me", it["text"])
        bub.append(f'<div class="b {who}">{_t(txt)}</div>')
    inner = ((f'<div class="ct {c["style"]}">{_t(s["text"])}</div>' if s.get("text") else "")
             + (f'<div class=stamp>{_t(s["sub"])}</div>' if s.get("sub") else "")
             + f'<div class=chat>{"".join(bub)}</div>')
    return _safe(s, c, inner, 64, "", grow=True)


def _labels(s, c):
    items, out = s["items"], []
    for k, it in enumerate(items):
        if it.get("at"):
            x, y = it["at"]
        else:  # ring around the middle, starting top-left
            a = -0.75 * math.pi + 2 * math.pi * k / len(items)
            x, y = 50 + 27 * math.cos(a), 46 + 19 * math.sin(a)
        out.append(f'<div class=pill style="left:{min(max(x, 3), 97):.1f}%;top:{min(max(y, 3), 97):.1f}%">'
                   + _t(it["text"]) + (f'<span class=pn>{_t(it["note"])}</span>' if it.get("note") else "") + "</div>")
    top = f'<div class="ltop c {c["style"]}" data-fit="{0.2 * c["H"]:.0f}">{_t(s["text"])}</div>' if s.get("text") else ""
    bot = f'<div class="lbot c {c["style"]}">{_t(s["sub"])}</div>' if s.get("sub") else ""
    return top + "".join(out) + bot


def _rating(s, c):
    if s.get("photo"):
        cover = f'<img class=cover src="{s["photo"]}">'
    else:  # drawn cover, color picked from the title so it is stable across renders
        col = COVERS[sum(map(ord, s.get("text", ""))) % len(COVERS)]
        cover = (f'<div class="cover cv" style="background:#{col}"><div class=cvt>{_t(s.get("text"))}</div>'
                 f'<div class=cva>{_t(s.get("credit"))}</div></div>')
    inner = (cover + f'<div class=rt>{_t(s.get("text"))}</div>'
             + (f'<div class=rc>{_t(s["credit"])}</div>' if s.get("credit") else "")
             + (f'<div class=score>{_t(s["badge"])}</div>' if s.get("badge") else "")
             + (f'<div class=rs>{_t(s["sub"])}</div>' if s.get("sub") else ""))
    return _safe(s, c, inner, 84, f"c {c['style']}", grow=True)


def _quote(s, c):
    inner = (_badge(s) + f'<div class=qm>&ldquo;</div><div class=qt>{_t(s["text"])}</div>'
             + (f'<div class=qc>&mdash; {_t(s["credit"])}</div>' if s.get("credit") else "")
             + (f'<div class=foot>{_t(s["sub"])}</div>' if s.get("sub") else ""))
    return _safe(s, c, inner, 90, f"c {c['style']}")


def _notes(s, c):
    inner = ("<div class=nh>&lsaquo; Notes</div>" + (f'<div class=nt>{_t(s["text"])}</div>' if s.get("text") else "")
             + (f'<div class=nd>{_t(s["sub"])}</div>' if s.get("sub") else "<div class=nd></div>")
             + "".join(f'<div class=nl>{_t(it["text"])}</div>' for it in s["items"]))
    return _safe(s, c, inner, 80, "l notes" + (" hand" if c["style"] == "hand" else ""), grow=True)


def _plug(s, c):
    icon = (f'<img class=bigicon src="{s["icon"]}">' if s.get("icon")
            else f'<div class="bigicon letter"><span>{html.escape((s.get("text") or "?")[:1].upper())}</span></div>')
    inner = (icon + f'<div class=pnm>{_t(s.get("text"))}</div>'
             + (f'<div class=ps>{_t(s["sub"])}</div>' if s.get("sub") else "")
             + (f'<div><span class=pb>{_t(s["badge"])}</span></div>' if s.get("badge") else "")
             + "".join(f'<div class=pf>&check; {_t(it["text"])}</div>' for it in s["items"][:3]))
    return _safe(s, c, inner, 96, f"c {c['style']}", grow=True)


BUILD = {"text": _text, "grid": _grid, "list": _list, "chat": _chat, "labels": _labels, "rating": _rating,
         "quote": _quote, "notes": _notes, "plug": _plug}


def page(s: dict, W: int, H: int, accent: str) -> str:
    """One slide as a standalone HTML document."""
    style, dark0, bg0 = DEFAULTS[s["layout"]]
    bg = s.get("bg") or bg0
    photo = s.get("photo") if s["layout"] != "rating" else None  # rating uses its photo as the cover
    dark_ui = bool(photo) or _lum(bg) < 0.5
    hi_light = accent if _lum(accent) < 0.55 else _shade(accent, 0.55)  # accent text readable on light paper
    c = {"W": W, "H": H, "style": s.get("style") or style, "fg": "#fff" if dark_ui else "#111", "acc": accent,
         "hi": accent if dark_ui else hi_light, "hi_light": hi_light, "photo": bool(photo),
         "ink": "#111" if _lum(accent) > 0.55 else "#fff"}
    under = ""
    if photo:
        d = s["darken"] if s.get("darken") is not None else dark0
        under = f'<img class=bg src="{photo}">' + (f'<div class=dark style="opacity:{d}"></div>' if d else "")
    over = f'<img class=icon src="{s["icon"]}">' if s.get("icon") and s["layout"] != "plug" else ""
    return (f"<!doctype html><html><head><meta charset=utf-8><style>{_css(c, bg)}</style></head>"
            f"<body>{under}{BUILD[s['layout']](s, c)}{over}</body></html>")


FIT_JS = """() => {
  const bad = [];
  for (const el of document.querySelectorAll('[data-fit]')) {
    const max = +el.dataset.fit, over = () => el.scrollHeight > max + 1 || el.scrollWidth > el.clientWidth + 1;
    const start = parseFloat(getComputedStyle(el).fontSize);
    let fs = start;
    while (over() && fs > start * 0.45) { fs *= 0.96; el.style.fontSize = fs + 'px'; }
    if ('grow' in el.dataset) {  // content layouts: fill free space, up to 1.5x
      while (!over() && fs < start * 1.5 && el.scrollHeight < max * 0.82) { fs *= 1.04; el.style.fontSize = fs + 'px'; }
      if (over()) { fs /= 1.04; el.style.fontSize = fs + 'px'; }
    }
    if (over()) bad.push('text does not fit even at 45% size: cut words');
    else if (fs < start * 0.62) bad.push(`text shrunk to ${Math.round(fs / start * 100)}%: shorter text reads better`);
  }
  for (const el of document.querySelectorAll('.pill')) {  // keep pinned labels inside the frame
    const r = el.getBoundingClientRect(), W = innerWidth;
    const dx = r.left < 24 ? 24 - r.left : r.right > W - 24 ? W - 24 - r.right : 0;
    if (dx) el.style.marginLeft = dx + 'px';
  }
  if ([...document.images].some(i => !i.naturalWidth)) bad.push('an image did not load (unsupported format?)');
  return bad;
}"""


def _install_chromium():
    """First-run download of Playwright's Chromium. Progress goes to stderr: stdout is the MCP channel."""
    print("slidecut: downloading Chromium for rendering (first run only, can take a minute)...", file=sys.stderr, flush=True)
    r = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], stdin=subprocess.DEVNULL,
                       stdout=sys.stderr, stderr=sys.stderr)
    if r.returncode:
        raise RuntimeError(f"`playwright install chromium` failed (exit {r.returncode}); run it manually, then retry")


@contextmanager
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:
            if "Executable doesn't exist" not in str(e):
                raise
            _install_chromium()
            b = p.chromium.launch()
        try:
            yield b
        finally:
            b.close()


def render(slides: list[dict], out_dir: Path, aspect: str, accent: str) -> tuple[list[Path], list[str]]:
    """Write 01.jpg, 02.jpg, ... into out_dir, replacing the old numbered slides only once all new ones rendered.
    Returns files + warnings."""
    W, H = SIZES[aspect]
    work = out_dir / ".html"
    work.mkdir(parents=True, exist_ok=True)
    files, warns = [], []
    with browser() as b:
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, s in enumerate(slides, 1):
            f = work / f"{i:02d}.html"
            f.write_text(page(s, W, H, accent), encoding="utf-8")
            pg.goto(f.as_uri(), wait_until="load")
            pg.evaluate("document.fonts.ready.then(() => 0)")
            warns += [f"slide {i}: {w}" for w in pg.evaluate(FIT_JS)]
            pg.screenshot(path=str(work / f"{i:02d}.jpg"), type="jpeg", quality=92)
    for old in out_dir.glob("[0-9][0-9].jpg"):
        old.unlink()
    for i in range(1, len(slides) + 1):
        files.append((work / f"{i:02d}.jpg").replace(out_dir / f"{i:02d}.jpg"))
    return files, warns


def sheet(srcs: list[str], labels: list[str], work: Path, height: int = 480, width: int = 1800) -> bytes:
    """Contact sheet (JPEG bytes) of images (file:// or https URLs) with a label under each."""
    cells = "".join(f'<figure><img src="{u}" style="height:{height}px"><figcaption>{html.escape(t)}</figcaption></figure>'
                    for u, t in zip(srcs, labels))
    work.mkdir(parents=True, exist_ok=True)
    f = work / "sheet.html"
    f.write_text("<!doctype html><meta charset=utf-8><style>"
                 f"@font-face{{font-family:TT;src:url('{(FONTS / 'TikTokSans.ttf').as_uri()}')}}"
                 f"body{{margin:0;padding:12px;width:{width}px;background:#1b1b1b;color:#eee;font:600 22px TT,sans-serif;"
                 "display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start}"
                 "figure{margin:0} img{display:block;border-radius:6px} figcaption{padding:6px 2px 0}"
                 f"</style><body>{cells}", encoding="utf-8")
    with browser() as b:
        pg = b.new_page(viewport={"width": width + 24, "height": 300})
        pg.goto(f.as_uri(), wait_until="load")
        return pg.screenshot(full_page=True, type="jpeg", quality=80)


def video(files: list[Path], out: Path, W: int, H: int, seconds: float, music: Path | None = None) -> float:
    """Slides as an MP4: `seconds` each, 0.35 s cross-fades, optional music (looped, faded out). Returns duration."""
    X, n = 0.35, len(files)
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
    for k, f in enumerate(files):
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{seconds + (X if k < n - 1 else 0):.3f}", "-i", str(f)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    fc = [f"[{k}:v]scale={W}:{H},setsar=1,format=yuv420p[v{k}]" for k in range(n)]
    last = "v0"
    for k in range(1, n):  # each join starts k*seconds into the output, so every slide shows `seconds` in total
        fc.append(f"[{last}][v{k}]xfade=transition=fade:duration={X}:offset={k * seconds:.3f}[x{k}]")
        last = f"x{k}"
    total = n * seconds
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]"]
    if music:
        cmd += ["-map", f"{n}:a", "-af", f"afade=t=out:st={max(total - 1.5, 0):.3f}:d=1.5", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-t", f"{total:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.strip()[-800:]}")
    return total
