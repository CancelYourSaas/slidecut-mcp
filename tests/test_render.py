import subprocess

import pytest

from slidecut import photos, render, server


def probe(path, entries):
    return subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", entries, "-of", "csv=p=0", str(path)],
                                   text=True).strip()


@pytest.fixture(scope="module")
def photo(tmp_path_factory):
    f = tmp_path_factory.mktemp("p") / "photo.jpg"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=800x1200",
                    "-frames:v", "1", str(f)], check=True)
    return str(f)


def slides(photo):
    S = server.Slide
    return [
        S(layout="text", text="how to be a better friend\nto *your introvert friend*", photo=photo, badge="part 1"),
        S(layout="text", text="1. make plans with an end time", sub="'dinner till 8?' is a gift", photo=photo,
          style="box", position=0.2),
        S(layout="grid", text="what to eat before a long run", items=[
            server.Item(text="oats", note="2-3 h before", photo=photo), "banana", "toast + honey", "rice"]),
        S(layout="list", text="breakfast", items=["+protein", "+fibre", "eggs on rye", server.Item(text="berries", note="any")]),
        S(layout="chat", text="the text that started it", sub="Today 9:41",
          items=["them: you seem way less stressed lately", "me: i stopped checking email after 7"], photo=photo),
        S(layout="labels", text="a breakfast that lasts till lunch", photo=photo,
          items=[server.Item(text="eggs", at=(30, 40)), "avocado", "berries", server.Item(text="rye toast", note="fibre")]),
        S(layout="rating", text="Meditations", credit="Marcus Aurelius", badge="9/10", sub="short chapters, big ideas"),
        S(layout="rating", text="Walden", credit="Thoreau", badge="7/10", photo=photo),
        S(layout="quote", text="You have power over your mind, not outside events.", credit="Marcus Aurelius", photo=photo),
        S(layout="notes", text="notes to self", sub="12 March", items=["- drink water first", "- walk before screens"],
          style="hand"),
        S(layout="plug", text="Mossy", sub="a calm habit tracker", badge="free on iOS", items=["streaks", "widgets"]),
        S(layout="text", text="word " * 400),  # far too long: must warn, not crash
    ]


def test_every_layout_renders_at_the_right_size(tmp_path, photo):
    resolved, used = server._resolve(slides(photo))
    assert used == {}
    files, warns = render.render(resolved, tmp_path, "9:16", "FACC15")
    assert [f.name for f in files] == [f"{i:02d}.jpg" for i in range(1, 13)]
    for f in files:
        assert probe(f, "stream=width,height") == "1080,1920"
    assert any(w.startswith("slide 12:") for w in warns), warns
    assert not any(w.startswith(("slide 1:", "slide 3:", "slide 5:")) for w in warns), warns
    # re-render with fewer slides drops the old extra files
    files, _ = render.render(resolved[:2], tmp_path, "4:5", "7C3AED")
    assert sorted(p.name for p in tmp_path.glob("*.jpg")) == ["01.jpg", "02.jpg"]
    assert probe(files[0], "stream=width,height") == "1080,1350"


def test_video_length_and_sheet(tmp_path, photo):
    resolved, _ = server._resolve(slides(photo)[:3])
    files, _ = render.render(resolved, tmp_path, "9:16", "FACC15")
    total = render.video(files, tmp_path / "s.mp4", 1080, 1920, 2.0)
    assert abs(float(probe(tmp_path / "s.mp4", "format=duration")) - total) < 0.15 and total == 6.0
    assert render.sheet([f.as_uri() for f in files], ["1", "2", "3"], tmp_path)[:2] == b"\xff\xd8"


def test_refs_and_text():
    assert photos.unsplash_id("unsplash:Ab_cd-12345") == "Ab_cd-12345"
    assert photos.unsplash_id("https://unsplash.com/photos/a-bowl-of-oats-Ab_cd-12345") == "Ab_cd-12345"
    assert photos.unsplash_id("https://example.com/a.jpg") is None
    assert render._t("<b> *hi*\nyo") == "&lt;b&gt; <em>hi</em><br>yo"
    assert render._t("5 * 3 * 2") == "5 * 3 * 2"
    assert server._slug("日本語 2!") == "日本語-2" and server._slug("???") == "slideshow"
    assert photos.is_image(b"\xff\xd8\xff\xe0") and not photos.is_image(b"<!doctype html>")
    with pytest.raises(ValueError):
        render.hexcolor("red")
    with pytest.raises(FileNotFoundError):
        photos.fetch("/nope/missing.jpg")


def test_local_icons_are_sniffed(tmp_path):
    svg = tmp_path / "i.svg"
    svg.write_text('<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"/>')
    assert photos.fetch(str(svg))[0] == svg.resolve()
    txt = tmp_path / "a.txt"
    txt.write_text("just some text")
    with pytest.raises(ValueError):
        photos.fetch(str(txt))


@pytest.mark.parametrize("url", ["http://127.0.0.1/a.jpg", "http://10.0.0.5/a.jpg", "http://169.254.169.254/latest/meta-data",
                                 "http://100.64.0.1/a.jpg", "http://[::1]/a.jpg", "http://localhost/a.jpg"])
def test_fetch_rejects_non_public_urls(url, monkeypatch, tmp_path):
    monkeypatch.setattr(photos, "HOME", tmp_path)
    with pytest.raises(ValueError):
        photos.fetch(url)


def test_non_http_scheme_is_rejected():
    with pytest.raises(ValueError):
        photos.assert_public_http_url("file:///etc/passwd")


@pytest.mark.parametrize("url", ["http://127.0.0.1\\@public.com/a.jpg", "http://127.0.0.1%2f@public.com/a.jpg",
                                 "https://user:pw@images.unsplash.com/a.jpg", "https://images.unsplash.com/a\\b.jpg",
                                 "https://images.unsplash.com/a b.jpg", "https://images.unsplash.com/a\x00.jpg"])
def test_ambiguous_urls_are_rejected(url, monkeypatch):
    monkeypatch.setattr(photos.socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("93.184.216.34", 0))])
    with pytest.raises(ValueError):
        photos.assert_public_http_url(url)


def test_normal_public_url_passes(monkeypatch):
    monkeypatch.setattr(photos.socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("93.184.216.34", 0))])
    u = "https://images.unsplash.com:443/photo-1?ixid=abc&w=1080#frag"
    assert photos.assert_public_http_url(f"  {u}\n".strip()) == u
    assert photos.assert_public_http_url("http://[2606:4700::1111]:8080/a.jpg") == "http://[2606:4700::1111]:8080/a.jpg"


def test_redirect_to_private_address_is_rejected(monkeypatch):
    monkeypatch.setattr(photos.socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("127.0.0.1", 0))])
    req = photos.urllib.request.Request("http://example.com/a.jpg")
    with pytest.raises(ValueError):
        photos._SafeRedirect().redirect_request(req, None, 302, "Found", {}, "http://evil.test/a.jpg")


def test_connection_to_non_public_peer_is_refused(monkeypatch, tmp_path):
    """DNS rebinding: the up-front check passes, but the connection really lands on 127.0.0.1."""
    import http.server
    import threading
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(photos, "assert_public_http_url", lambda u: u)
        real = photos.socket.create_connection
        monkeypatch.setattr(photos.socket, "create_connection",
                            lambda addr, *a, **k: real(("127.0.0.1", addr[1]), *a, **k))
        with pytest.raises(ValueError, match="non-public"):
            photos._download(f"http://rebind.example:{srv.server_port}/a.jpg", tmp_path / "a.jpg")
    finally:
        srv.shutdown()
        srv.server_close()


def test_proxied_request_skips_the_peer_check():
    """Behind a proxy the peer is the proxy (often private); the up-front URL check still applies."""
    seen = []
    handler = photos._HTTPHandler()
    handler.do_open = lambda cls, req, **k: seen.append(cls)
    plain = photos.urllib.request.Request("http://example.com/a.jpg")
    handler.http_open(plain)
    proxied = photos.urllib.request.Request("http://example.com/a.jpg")
    proxied.set_proxy("127.0.0.1:3128", "http")
    handler.http_open(proxied)
    assert seen == [photos._HTTPConnection, photos.http.client.HTTPConnection]
    tunnel = photos.urllib.request.Request("https://example.com/a.jpg")
    tunnel.set_proxy("127.0.0.1:3128", "http")
    shandler = photos._HTTPSHandler()
    shandler.do_open = lambda cls, req, **k: seen.append(cls)
    shandler.https_open(tunnel)
    assert seen[-1] is photos.http.client.HTTPSConnection


def test_local_non_image_file_is_rejected(tmp_path):
    f = tmp_path / "secret.txt"
    f.write_text("not an image")
    with pytest.raises(ValueError):
        photos.fetch(str(f))
