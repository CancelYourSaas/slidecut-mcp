"""Slide photos: Unsplash search, image URLs and local files.

Unsplash needs env UNSPLASH_ACCESS_KEY (https://unsplash.com/oauth/applications); demo apps get 50 requests an hour.
Per the Unsplash API guidelines every used photo is credited (credit() -> render results and caption.txt) and its
download endpoint is pinged when the photo is first used.
"""

import hashlib
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("SLIDECUT_HOME", "~/.slidecut")).expanduser()
API = "https://api.unsplash.com"
REF = "utm_source=slidecut&utm_medium=referral"
UA = {"User-Agent": "slidecut-mcp"}
MAX_BYTES = 40 << 20


def local_path(p: str) -> Path:
    """Linux paths, and Windows paths (C:\\...) when running under WSL."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)", p.strip())
    if m:
        p = f"/mnt/{m[1].lower()}/{m[2].replace(chr(92), '/')}"
    return Path(p).expanduser().resolve()


def win_path(p: Path) -> str | None:
    m = re.match(r"^/mnt/([a-z])/(.*)", str(p))
    return f"{m[1].upper()}:\\{m[2].replace('/', chr(92))}" if m else None


def _api(url: str) -> dict:
    key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if not key:
        raise RuntimeError("UNSPLASH_ACCESS_KEY is not set: create an app at https://unsplash.com/oauth/applications "
                           "and put its Access Key in the MCP server's env. Local files and image URLs work without it.")
    if any(ch.isspace() for ch in key):  # never let a pasted multi-line value reach an error message
        raise RuntimeError("UNSPLASH_ACCESS_KEY contains whitespace or several lines; set it to the Access Key alone")
    req = urllib.request.Request(url, headers={**UA, "Accept-Version": "v1"})
    req.add_unredirected_header("Authorization", f"Client-ID {key}")  # never forwarded to a redirect target
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read()[:300].decode(errors="replace")
        if e.code == 429 or "rate limit" in body.lower():
            raise RuntimeError("Unsplash rate limit reached (demo apps get 50 requests an hour). Photos already "
                               "found or used are cached and still work; try new searches later.") from e
        if e.code in (401, 403):
            raise RuntimeError(f"Unsplash refused the request ({e.code}): check UNSPLASH_ACCESS_KEY. {body}") from e
        raise RuntimeError(f"Unsplash API error {e.code}: {body}") from e


def _meta(pid: str) -> Path:
    return HOME / "unsplash" / f"{pid}.json"


def _save_meta(p: dict) -> None:
    f = _meta(p["id"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(p), encoding="utf-8")


def unsplash_id(ref: str) -> str | None:
    """'unsplash:<id>' or an unsplash.com/photos/<slug-id> link -> photo id."""
    if m := re.fullmatch(r"unsplash:([\w-]{6,})", ref.strip()):
        return m[1]
    if m := re.fullmatch(r"https?://(?:www\.)?unsplash\.com/photos/([\w-]+)/?(?:\?.*)?", ref.strip()):
        return m[1][-11:]  # ids are the last 11 characters of the slug and may contain '-'
    return None


def search(query: str, count: int = 12, orientation: str = "portrait") -> list[dict]:
    q = {"query": query, "per_page": max(1, min(count, 30)), "content_filter": "high"}
    if orientation != "any":
        q["orientation"] = orientation
    out = []
    for p in _api(f"{API}/search/photos?{urllib.parse.urlencode(q)}")["results"]:
        _save_meta(p)  # render reuses it: no second API call per photo
        out.append({"photo": f"unsplash:{p['id']}", "about": p.get("alt_description") or p.get("description") or "",
                    "by": p["user"]["name"], "size": f"{p['width']}x{p['height']}", "thumb": p["urls"]["small"]})
    return out


def credit(meta: dict) -> dict:
    u = meta["user"]
    return {"text": f"Photo by {u['name']} on Unsplash", "photographer": u["name"],
            "photographer_url": f"{u['links']['html']}?{REF}", "unsplash_url": f"https://unsplash.com/?{REF}"}


def is_image(head: bytes) -> bool:
    return head[:3] == b"\xff\xd8\xff" or head[:8] == b"\x89PNG\r\n\x1a\n" or head[:6] in (b"GIF87a", b"GIF89a") \
        or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"Image over {MAX_BYTES >> 20} MB: {url}")
    if not is_image(data[:16]):
        raise ValueError(f"Not a JPEG/PNG/WebP/GIF image: {url}")
    part = dest.with_name(f"{dest.name}.{os.getpid()}-{threading.get_ident()}.part")  # parallel renders don't collide
    part.write_bytes(data)
    part.replace(dest)


def track(meta: dict) -> None:
    """Count a use of an Unsplash photo (API guideline: ping download_location when a photo is used)."""
    _api(meta["links"]["download_location"])


def fetch(ref: str) -> tuple[Path, dict | None]:
    """Local file for a photo ref ('unsplash:<id>', an unsplash.com link, an image URL or a path), plus the Unsplash
    metadata (None for URLs and files). The caller counts the use with track()."""
    if pid := unsplash_id(ref):
        mf = _meta(pid)
        meta = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else _api(f"{API}/photos/{pid}")
        _save_meta(meta)
        f = HOME / "photos" / f"unsplash-{pid}.jpg"
        if not f.exists():
            raw = meta["urls"]["raw"]
            _download(raw + ("&" if "?" in raw else "?") + "w=1600&fm=jpg&q=85&fit=max", f)
        return f, meta
    if re.match(r"https?://", ref.strip()):
        ext = Path(urllib.parse.urlparse(ref).path).suffix.lower()
        f = HOME / "photos" / f"url-{hashlib.sha1(ref.encode()).hexdigest()[:16]}{ext if ext in ('.jpg', '.jpeg', '.png', '.webp') else '.jpg'}"
        if not f.exists():
            _download(ref.strip(), f)
        return f, None
    p = local_path(ref)
    if not p.is_file():
        raise FileNotFoundError(f"Photo not found: {ref} (use 'unsplash:<id>' from find_photos, an image URL or a file path)")
    return p, None
