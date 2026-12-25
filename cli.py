"""BentoLoop CLI — create/list/export pages and show stats from the terminal."""
import argparse
import json
import sys

from builder import build_from_link
from exporters import export_json, export_static_html
from store import Store


def main():
    ap = argparse.ArgumentParser(prog="bentoloop")
    ap.add_argument("--db", default="bentoloop.db")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("create-page"); p.add_argument("slug"); p.add_argument("--title", default="")
    p = sub.add_parser("build-from-link"); p.add_argument("url")
    sub.add_parser("list-pages")
    p = sub.add_parser("stats"); p.add_argument("slug"); p.add_argument("--days", type=int, default=None)
    p = sub.add_parser("export"); p.add_argument("slug"); p.add_argument("--html", action="store_true")
    p = sub.add_parser("serve"); p.add_argument("--port", type=int, default=5000)

    args = ap.parse_args()
    store = Store(args.db)

    if args.cmd == "create-page":
        pid = store.create_page(args.slug, args.title)
        print(f"created page {args.slug} (id {pid})")
    elif args.cmd == "build-from-link":
        page, tiles = build_from_link(args.url)
        slug = page["slug"]
        n = 1
        while store.get_page_by_slug(slug):
            n += 1
            slug = f"{page['slug']}-{n}"
        pid = store.create_page(slug, page["title"], page["bio"], page["avatar_url"], page["theme"])
        for wtype, size, data in tiles:
            store.add_tile(pid, wtype, size, data)
        print(f"built page /{slug} with {len(tiles)} tiles, theme {page['theme']}")
    elif args.cmd == "list-pages":
        for pg in store.list_pages():
            print(f"{pg['slug']:20s} {pg['title'][:40]:40s} theme={pg['theme']} published={bool(pg['published'])}")
    elif args.cmd == "stats":
        page = store.get_page_by_slug(args.slug)
        if not page:
            print("no such page", file=sys.stderr); return 1
        print(json.dumps(store.stats(page["id"], days=args.days), indent=2))
    elif args.cmd == "export":
        page = store.get_page_by_slug(args.slug)
        if not page:
            print("no such page", file=sys.stderr); return 1
        tiles = store.list_tiles(page["id"])
        if args.html:
            print(export_static_html(page, tiles))
        else:
            print(export_json(page, tiles))
    elif args.cmd == "serve":
        from app import create_app
        create_app(args.db).run(host="127.0.0.1", port=args.port, debug=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
