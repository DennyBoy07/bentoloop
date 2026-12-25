"""BentoLoop tests — store, widgets, builder, MCP, app routes, export."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, fetch_rss
from builder import build_from_link, parse_page, suggest_theme
from exporters import export_json, export_static_html, import_json
from mcp_server import handle_rpc
from store import Store
from widgets import WIDGET_TYPES, classify_url, music_embed, render_tile, youtube_id


def test_widget_registry_covers_named_types():
    # every widget type named in the own.page research must exist
    for t in ("link", "text", "image", "profile", "video", "music", "social",
              "contact", "newsletter", "services", "experience", "whatsapp",
              "qr", "booking", "gallery", "map", "events", "offers", "qa",
              "portfolio", "reviews", "pdf", "countdown", "divider", "poll",
              "embed", "email", "phone", "location", "donate", "rss"):
        assert t in WIDGET_TYPES, t
    assert len(WIDGET_TYPES) >= 30


def test_classify_url_smart_links():
    assert classify_url("https://www.youtube.com/watch?v=abc123")[0] == "video"
    assert classify_url("https://youtu.be/abc123")[0] == "video"
    assert classify_url("https://vimeo.com/123456")[0] == "video"
    assert classify_url("https://open.spotify.com/track/abc")[0] == "music"
    assert classify_url("https://soundcloud.com/artist/track")[0] == "music"
    assert classify_url("https://instagram.com/someone")[0] == "social"
    assert classify_url("https://calendly.com/someone/30min")[0] == "booking"
    assert classify_url("https://cal.com/someone")[0] == "booking"
    assert classify_url("https://example.com/file.pdf")[0] == "pdf"
    assert classify_url("https://example.com/photo.jpg")[0] == "image"
    assert classify_url("mailto:a@b.com")[0] == "email"
    assert classify_url("https://example.com/blog")[0] == "link"


def test_youtube_and_music_embeds():
    assert youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    url, _ = music_embed("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC")
    assert "open.spotify.com/embed/track/4uLU6hMCjMI75M1A2tKUQC" in url
    assert music_embed("https://example.com/nope") is None


def test_render_tile_escapes_and_renders():
    h = render_tile("link", {"url": "https://example.com", "label": "<script>alert(1)</script>"}, 1)
    assert "<script>" not in h and "https://example.com" in h
    h = render_tile("video", {"video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}, 2)
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in h
    h = render_tile("services", {"items": "Haircut | $20 | 30 min | Wash included"}, 3)
    assert "Haircut" in h and "$20" in h
    h = render_tile("qa", {"items": "Do you ship? | Yes, worldwide"}, 4)
    assert "Do you ship?" in h and "Yes, worldwide" in h
    h = render_tile("countdown", {"target_date": "2027-01-01", "label": "Launch"}, 5)
    assert "2027-01-01" in h
    h = render_tile("map", {"address": "Connaught Place, Delhi"}, 6)
    assert "Connaught Place" in h and "openstreetmap.org" in h


def test_store_crud_versions_undo(tmp_path):
    s = Store(str(tmp_path / "t.db"))
    pid = s.create_page("demo", "Demo Page", "bio", theme="paper")
    assert s.get_page_by_slug("demo")["theme"] == "paper"
    t1 = s.add_tile(pid, "link", "small", {"url": "https://a.com", "label": "A"})
    t2 = s.add_tile(pid, "text", "wide", {"heading": "Hi", "body": "there"})
    assert len(s.list_tiles(pid)) == 2
    assert s.move_tile(t1, 1) is True
    assert s.list_tiles(pid)[0]["id"] == t2
    assert s.move_tile(t1, 1) is False  # already last
    # drag-and-drop reorder to an absolute position
    assert s.reorder_tile(t1, 0) is True
    assert s.list_tiles(pid)[0]["id"] == t1
    assert s.reorder_tile(999999, 0) is False
    # custom domain lookup
    s.update_page(pid, custom_domain="jane.example.com")
    assert s.get_page_by_domain("jane.example.com:5000")["slug"] == "demo"
    assert s.get_page_by_domain("other.example.com") is None
    s.update_tile(t2, data={"heading": "Changed", "body": "x"})
    assert s.get_tile(t2)["data"]["heading"] == "Changed"
    assert s.undo(pid) is True
    assert s.get_tile(t2)["data"]["heading"] == "Hi"
    # version cap: 25 snapshots -> only 20 kept
    for i in range(25):
        s.add_tile(pid, "divider", "small", {"text": str(i)})
    assert s.version_count(pid) == 20
    # analytics
    s.record_visit(pid, "https://google.com")
    s.record_visit(pid, "")
    s.record_click(pid, t1)
    st = s.stats(pid)
    assert st["visits"] == 2 and st["clicks"] == 1
    assert any(r["r"] == "https://google.com" for r in st["referrers"])
    assert s.stats(pid, days=7)["visits"] == 2
    # subscribers + messages
    assert s.subscribe(pid, "fan@example.com") is True
    assert s.subscribe(pid, "fan@example.com") is False  # duplicate
    assert s.subscribe(pid, "not-an-email") is False
    s.add_message(pid, "Ana", "ana@x.com", "Hello!")
    assert len(s.list_messages(pid)) == 1
    # settings
    s.set_setting("llm_api_key", "sk-test")
    assert s.get_setting("llm_api_key") == "sk-test"


def test_builder_parse_and_theme():
    html_doc = ('<html><head><title>Jane Doe</title>'
                '<meta name="description" content="Photographer in Delhi">'
                '<meta property="og:image" content="https://example.com/jane.jpg">'
                '</head><body>'
                '<a href="https://instagram.com/janedoe">IG</a>'
                '<a href="https://www.youtube.com/watch?v=abc">YT</a>'
                '<a href="https://calendly.com/jane/30min">Book</a>'
                '</body></html>')
    p = parse_page(html_doc, "https://janedoe.example.com")
    assert p.title == "Jane Doe"
    assert p.meta["description"] == "Photographer in Delhi"
    assert len(p.links) == 3
    assert suggest_theme("https://janedoe.example.com") in (
        "midnight", "paper", "aurora", "neon", "obsidian")


def test_mcp_tools(tmp_path):
    s = Store(str(tmp_path / "m.db"))
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    names = [t["name"] for t in r["result"]["tools"]]
    for n in ("create_page", "add_widget", "move_widget", "set_theme",
              "get_stats", "undo", "list_pages"):
        assert n in names
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                       "params": {"name": "create_page", "arguments": {"slug": "mcp1", "title": "MCP"}}})
    assert "result" in r
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                       "params": {"name": "add_widget", "arguments": {"slug": "mcp1", "type": "link", "data": {"url": "https://x.com", "label": "X"}}}})
    assert "result" in r
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                       "params": {"name": "set_theme", "arguments": {"slug": "mcp1", "theme": "aurora"}}})
    assert "result" in r
    assert s.get_page_by_slug("mcp1")["theme"] == "aurora"
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                       "params": {"name": "get_stats", "arguments": {"slug": "mcp1"}}})
    assert json.loads(r["result"]["content"][0]["text"])["visits"] == 0
    # unknown tool -> error, not crash
    r = handle_rpc(s, {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                       "params": {"name": "delete_account", "arguments": {}}})
    assert "error" in r


def test_app_routes(tmp_path):
    app = create_app(str(tmp_path / "app.db"))
    c = app.test_client()
    assert c.get("/").status_code == 200
    assert c.get("/builder").status_code == 200
    assert c.get("/settings").status_code == 200
    # create a page via form, publish it, view it
    r = c.post("/page/new", data={"slug": "demo", "title": "Demo", "theme": "neon"},
               follow_redirects=True)
    assert r.status_code == 200 and b"Editing /demo" in r.data
    r = c.post("/editor/demo/tile/add",
               data={"type": "link", "size": "small",
                     "f_url": "https://example.com", "f_label": "Example"},
               follow_redirects=True)
    assert r.status_code == 200
    r = c.post("/editor/demo/settings",
               data={"title": "Demo", "bio": "hi", "avatar_url": "", "theme": "neon",
                     "custom_domain": "", "pixel_id": "", "ads_id": "",
                     "robots": "index", "published": "on", "badge": "on"},
               follow_redirects=True)
    assert r.status_code == 200
    r = c.get("/demo")
    assert r.status_code == 200 and b"Example" in r.data
    # visit recorded
    assert c.get("/analytics/demo").status_code == 200
    # click redirect records a click
    page = app.store.get_page_by_slug("demo")
    tile = app.store.list_tiles(page["id"])[0]
    r = c.get(f"/go/{tile['id']}")
    assert r.status_code == 302 and r.headers["Location"] == "https://example.com"
    # subscribe + contact
    assert c.post("/demo/subscribe", data={"email": "fan@example.com"}).status_code == 302
    assert c.post("/demo/contact", data={"name": "A", "email": "a@b.com",
                                         "message": "hi"}).status_code == 302
    assert c.get("/subscribers/demo").status_code == 200
    assert c.get("/inbox/demo").status_code == 200
    # API + MCP over HTTP
    assert c.get("/api/pages").status_code == 200
    assert c.get("/api/pages/demo").status_code == 200
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert r.status_code == 200 and "tools" in r.get_json()["result"]
    # export
    assert c.get("/export/demo").status_code == 200
    r = c.get("/export/demo.json")
    assert r.status_code == 200 and r.get_json()["page"]["slug"] == "demo"
    # drag-and-drop position endpoint
    r = c.post(f"/tile/{tile['id']}/position/0")
    assert r.status_code == 200 and r.get_json()["ok"] is True
    # custom domain: visiting the domain root serves the page, not the dashboard
    c.post("/editor/demo/settings",
           data={"title": "Demo", "bio": "hi", "avatar_url": "", "theme": "neon",
                 "custom_domain": "jane.example.com", "pixel_id": "", "ads_id": "",
                 "robots": "index", "published": "on", "badge": "on"})
    r = c.get("/", headers={"Host": "jane.example.com"})
    assert r.status_code == 200 and b"Example" in r.data
    r = c.get("/", headers={"Host": "localhost"})
    assert r.status_code == 200 and b"Your pages" in r.data
    # privacy page
    assert c.get("/demo/privacy").status_code == 200
    # unknown page 404
    assert c.get("/no-such-page").status_code == 404


def test_export_import_roundtrip(tmp_path):
    s = Store(str(tmp_path / "e.db"))
    pid = s.create_page("orig", "Orig", "bio", theme="sunset")
    s.add_tile(pid, "link", "small", {"url": "https://a.com", "label": "A"})
    s.add_tile(pid, "text", "wide", {"heading": "H", "body": "B"})
    page = s.get_page(pid)
    tiles = s.list_tiles(pid)
    html_doc = export_static_html(page, tiles)
    assert "Orig" in html_doc and "https://a.com" in html_doc
    blob = json.loads(export_json(page, tiles))
    slug = import_json(s, blob)
    assert slug.startswith("orig-")
    assert len(s.list_tiles(s.get_page_by_slug(slug)["id"])) == 2


def test_fetch_rss_bad_url_returns_empty():
    assert fetch_rss("https://invalid.example.invalid/feed.xml") == []
