"""BentoLoop — free, self-hosted own.page 2.0 clone.

Paste one link, AI (local parse, optional BYOK LLM) builds your bento
link-in-bio page. 32 widget types, 8 themes, multi-page, analytics,
newsletter subscribers, MCP chat editing, undo (20 versions), custom domain,
Meta Pixel / Google Ads slots, cookie banner, static HTML export.

Run:  python app.py   (or: python cli.py serve)
"""
import json
import os
import re
import urllib.request
from pathlib import Path

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_file, send_from_directory, url_for)

from builder import BYOKLLM, THEMES, build_from_link
from exporters import export_json, export_static_html, import_json
from mcp_server import handle_rpc
from store import Store
from widgets import WIDGET_TYPES, classify_url, qr_data_uri, render_tile

BASE = Path(__file__).resolve().parent
RESERVED = {"dashboard", "builder", "editor", "analytics", "settings", "api",
            "mcp", "static", "go", "poll", "upload", "export", "import",
            "subscribers", "inbox", "favicon.ico"}


def create_app(db_path=None):
    app = Flask(__name__, template_folder=str(BASE / "templates"),
                static_folder=str(BASE / "static"))
    app.config["UPLOAD_FOLDER"] = str(BASE / "uploads")
    store = Store(db_path or str(BASE / "bentoloop.db"))
    app.store = store

    def llm_client():
        key = store.get_setting("llm_api_key")
        if not key:
            return None
        return BYOKLLM(key, store.get_setting("llm_api_url") or
                       "https://api.openai.com/v1/chat/completions",
                       store.get_setting("llm_model") or "gpt-4o-mini")

    # -- dashboard / builder -------------------------------------------------
    @app.route("/")
    def dashboard():
        # custom domain: a page whose custom_domain matches this Host is
        # served at the domain root, like own.page serves yourname pages.
        host_page = store.get_page_by_domain(request.host)
        if host_page:
            return _public_page(host_page)
        pages = store.list_pages()
        for p in pages:
            p["tiles"] = len(store.list_tiles(p["id"]))
            p["stats"] = store.stats(p["id"])
        return render_template("dashboard.html", pages=pages)

    @app.route("/builder", methods=["GET", "POST"])
    def builder():
        if request.method == "POST":
            url = request.form.get("url", "").strip()
            if not url:
                return render_template("builder.html", error="Paste a link first.")
            page, tiles = build_from_link(url, llm_client())
            slug = page["slug"]
            n = 1
            while store.get_page_by_slug(slug):
                n += 1
                slug = f"{page['slug']}-{n}"
            pid = store.create_page(slug, page["title"], page["bio"],
                                    page["avatar_url"], page["theme"])
            for wtype, size, data in tiles:
                store.add_tile(pid, wtype, size, data)
            return redirect(url_for("editor", slug=slug))
        return render_template("builder.html")

    @app.route("/page/new", methods=["POST"])
    def page_new():
        slug = re.sub(r"[^a-z0-9-]+", "-", request.form.get("slug", "").lower()).strip("-")
        if not slug or slug in RESERVED or store.get_page_by_slug(slug):
            return redirect(url_for("dashboard"))
        store.create_page(slug, request.form.get("title", ""),
                          theme=request.form.get("theme", "midnight"))
        return redirect(url_for("editor", slug=slug))

    @app.route("/page/<slug>/delete", methods=["POST"])
    def page_delete(slug):
        page = store.get_page_by_slug(slug)
        if page:
            store.delete_page(page["id"])
        return redirect(url_for("dashboard"))

    # -- editor --------------------------------------------------------------
    @app.route("/editor/<slug>")
    def editor(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        tiles = store.list_tiles(page["id"])
        return render_template("editor.html", page=page, tiles=tiles,
                               widgets=WIDGET_TYPES, themes=THEMES,
                               versions=store.version_count(page["id"]))

    @app.route("/editor/<slug>/settings", methods=["POST"])
    def editor_settings(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        fields = {k: request.form.get(k, "") for k in
                  ("title", "bio", "avatar_url", "theme", "custom_domain",
                   "pixel_id", "ads_id", "robots")}
        fields["published"] = 1 if request.form.get("published") else 0
        fields["badge"] = 1 if request.form.get("badge") else 0
        fields["cookie_banner"] = 1 if request.form.get("cookie_banner") else 0
        if fields["theme"] not in THEMES:
            fields["theme"] = page["theme"]
        store.update_page(page["id"], **fields)
        store.snapshot(page["id"])
        return redirect(url_for("editor", slug=slug))

    @app.route("/editor/<slug>/tile/add", methods=["POST"])
    def tile_add(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        wtype = request.form.get("type", "link")
        if wtype not in WIDGET_TYPES:
            abort(400)
        size = request.form.get("size") or WIDGET_TYPES[wtype][1]
        data = {}
        for name, _label, kind in WIDGET_TYPES[wtype][2]:
            data[name] = request.form.get(f"f_{name}", "")
        if wtype == "qr" and data.get("target_url"):
            data["_qr"] = qr_data_uri(data["target_url"])
        store.add_tile(page["id"], wtype, size, data)
        return redirect(url_for("editor", slug=slug))

    @app.route("/tile/<int:tile_id>/edit", methods=["POST"])
    def tile_edit(tile_id):
        tile = store.get_tile(tile_id)
        if not tile:
            abort(404)
        page = store.get_page(tile["page_id"])
        data = dict(tile["data"])
        for name, _label, kind in WIDGET_TYPES[tile["type"]][2]:
            if f"f_{name}" in request.form:
                data[name] = request.form.get(f"f_{name}", "")
        if tile["type"] == "qr" and data.get("target_url"):
            data["_qr"] = qr_data_uri(data["target_url"])
        store.update_tile(tile_id, size=request.form.get("size") or tile["size"], data=data)
        return redirect(url_for("editor", slug=page["slug"]))

    @app.route("/tile/<int:tile_id>/delete", methods=["POST"])
    def tile_delete(tile_id):
        tile = store.get_tile(tile_id)
        if not tile:
            abort(404)
        page = store.get_page(tile["page_id"])
        store.delete_tile(tile_id)
        return redirect(url_for("editor", slug=page["slug"]))

    @app.route("/tile/<int:tile_id>/move/<direction>", methods=["POST"])
    def tile_move(tile_id, direction):
        tile = store.get_tile(tile_id)
        if not tile:
            abort(404)
        page = store.get_page(tile["page_id"])
        store.move_tile(tile_id, 1 if direction == "down" else -1)
        return redirect(url_for("editor", slug=page["slug"]))

    @app.route("/tile/<int:tile_id>/position/<int:pos>", methods=["POST"])
    def tile_position(tile_id, pos):
        tile = store.get_tile(tile_id)
        if not tile:
            abort(404)
        store.reorder_tile(tile_id, pos)
        return jsonify({"ok": True})

    @app.route("/tile/<int:tile_id>/refresh-rss", methods=["POST"])
    def tile_refresh_rss(tile_id):
        tile = store.get_tile(tile_id)
        if not tile or tile["type"] != "rss":
            abort(404)
        page = store.get_page(tile["page_id"])
        items = fetch_rss(tile["data"].get("feed_url", ""))
        data = dict(tile["data"])
        data["_items"] = items[: int(tile["data"].get("max_items") or 5)]
        store.update_tile(tile_id, data=data)
        return redirect(url_for("editor", slug=page["slug"]))

    @app.route("/editor/<slug>/undo", methods=["POST"])
    def editor_undo(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        store.undo(page["id"])
        return redirect(url_for("editor", slug=slug))

    @app.route("/upload", methods=["POST"])
    def upload():
        f = request.files.get("file")
        slug = request.form.get("slug", "")
        if not f or not f.filename:
            return redirect(url_for("editor", slug=slug))
        name = re.sub(r"[^A-Za-z0-9._-]", "_", f.filename)
        dest = Path(app.config["UPLOAD_FOLDER"]) / name
        f.save(dest)
        return redirect(url_for("editor", slug=slug) + f"?uploaded=/uploads/{name}")

    @app.route("/uploads/<name>")
    def uploaded(name):
        return send_from_directory(app.config["UPLOAD_FOLDER"], name)

    # -- public page ---------------------------------------------------------
    def _public_page(page):
        store.record_visit(page["id"], request.referrer or "")
        tiles = store.list_tiles(page["id"])
        html_tiles = "".join(
            f'<div class="tile {t["size"]}" data-tid="{t["id"]}">'
            f'{render_tile(t["type"], t["data"], t["id"], page["slug"])}</div>'
            for t in tiles)
        return render_template("public.html", page=page, tiles_html=html_tiles,
                               theme=page["theme"])

    @app.route("/<slug>")
    def public_page(slug):
        if slug in RESERVED:
            abort(404)
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        if not page["published"]:
            return render_template("public.html", page=page, tiles_html="",
                                   theme=page["theme"], preview=True), 200
        return _public_page(page)

    @app.route("/<slug>/privacy")
    def privacy(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return render_template("privacy.html", page=page)

    @app.route("/go/<int:tile_id>")
    def go(tile_id):
        tile = store.get_tile(tile_id)
        if not tile:
            abort(404)
        store.record_click(tile["page_id"], tile_id)
        url = tile["data"].get("url") or tile["data"].get("profile_url") or \
            tile["data"].get("booking_url") or tile["data"].get("file_url") or \
            tile["data"].get("payment_url") or tile["data"].get("link_url") or "/"
        return redirect(url)

    @app.route("/poll/<int:tile_id>/<int:idx>", methods=["POST"])
    def poll_vote(tile_id, idx):
        tile = store.get_tile(tile_id)
        if not tile or tile["type"] != "poll":
            abort(404)
        page = store.get_page(tile["page_id"])
        opts = [o for o in (tile["data"].get("options") or "").splitlines() if o.strip()]
        if idx >= len(opts):
            abort(400)
        data = dict(tile["data"])
        votes = list(data.get("votes") or [0] * len(opts))
        votes[idx] = votes[idx] + 1
        data["votes"] = votes
        store.update_tile(tile_id, data=data)
        return redirect(f"/{page['slug']}")

    @app.route("/<slug>/subscribe", methods=["POST"])
    def subscribe(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        store.subscribe(page["id"], request.form.get("email", ""))
        return redirect(f"/{slug}?subscribed=1")

    @app.route("/<slug>/contact", methods=["POST"])
    def contact(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        store.add_message(page["id"], request.form.get("name", ""),
                          request.form.get("email", ""), request.form.get("message", ""))
        return redirect(f"/{slug}?sent=1")

    # -- analytics / subscribers / inbox / settings ---------------------------
    @app.route("/analytics/<slug>")
    def analytics(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return render_template("analytics.html", page=page,
                               stats7=store.stats(page["id"], days=7),
                               stats_all=store.stats(page["id"]))

    @app.route("/subscribers/<slug>")
    def subscribers(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return render_template("subscribers.html", page=page,
                               subs=store.list_subscribers(page["id"]))

    @app.route("/inbox/<slug>")
    def inbox(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return render_template("inbox.html", page=page,
                               messages=store.list_messages(page["id"]))

    @app.route("/settings", methods=["GET", "POST"])
    def settings():
        if request.method == "POST":
            for k in ("llm_api_key", "llm_api_url", "llm_model",
                      "max_images", "max_video_mb", "max_pages"):
                store.set_setting(k, request.form.get(k, ""))
            return redirect(url_for("settings"))
        vals = {k: store.get_setting(k) for k in
                ("llm_api_key", "llm_api_url", "llm_model",
                 "max_images", "max_video_mb", "max_pages")}
        return render_template("settings.html", vals=vals)

    # -- export / import ------------------------------------------------------
    @app.route("/export/<slug>")
    def export_html(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        html_doc = export_static_html(page, store.list_tiles(page["id"]))
        path = BASE / f"{slug}.html"
        path.write_text(html_doc)
        return send_file(path, as_attachment=True, download_name=f"{slug}.html")

    @app.route("/export/<slug>.json")
    def export_json_route(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return jsonify(json.loads(export_json(page, store.list_tiles(page["id"]))))

    @app.route("/import", methods=["GET", "POST"])
    def import_page():
        if request.method == "POST":
            try:
                payload = json.loads(request.form.get("json", "") or
                                     request.files["file"].read().decode())
                slug = import_json(store, payload)
                return redirect(url_for("editor", slug=slug))
            except Exception as e:
                return render_template("import.html", error=str(e))
        return render_template("import.html")

    # -- MCP + REST API --------------------------------------------------------
    @app.route("/mcp", methods=["POST"])
    def mcp():
        payload = request.get_json(force=True, silent=True) or {}
        return jsonify(handle_rpc(store, payload))

    @app.route("/api/pages")
    def api_pages():
        return jsonify([{"slug": p["slug"], "title": p["title"], "theme": p["theme"],
                         "published": bool(p["published"]),
                         "tiles": len(store.list_tiles(p["id"]))}
                        for p in store.list_pages()])

    @app.route("/api/pages/<slug>")
    def api_page(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        return jsonify({"page": page, "tiles": store.list_tiles(page["id"])})

    @app.route("/api/pages/<slug>/tiles", methods=["POST"])
    def api_tile_add(slug):
        page = store.get_page_by_slug(slug)
        if not page:
            abort(404)
        body = request.get_json(force=True, silent=True) or {}
        wtype = body.get("type", "link")
        if wtype not in WIDGET_TYPES:
            abort(400)
        tid = store.add_tile(page["id"], wtype, body.get("size") or WIDGET_TYPES[wtype][1],
                             body.get("data") or {})
        return jsonify({"tile_id": tid}), 201

    return app


def fetch_rss(feed_url):
    """Best-effort RSS/Atom fetch -> [{title, link}]. No key needed."""
    items = []
    try:
        req = urllib.request.Request(feed_url, headers={"User-Agent": "BentoLoop/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read(500_000).decode("utf-8", errors="replace")
        import xml.etree.ElementTree as ET
        root = ET.fromstring(raw)
        for el in root.iter("item"):
            t = el.findtext("title") or ""
            l = el.findtext("link") or ""
            if t:
                items.append({"title": t.strip(), "link": l.strip()})
        if not items:
            for el in root.iter("{http://www.w3.org/2005/Atom}entry"):
                t = el.findtext("{http://www.w3.org/2005/Atom}title") or ""
                link_el = el.find("{http://www.w3.org/2005/Atom}link")
                l = link_el.get("href") if link_el is not None else ""
                if t:
                    items.append({"title": t.strip(), "link": l.strip()})
    except Exception:
        pass
    return items


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
