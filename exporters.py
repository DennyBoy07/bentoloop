"""BentoLoop exporters — static HTML export + JSON backup/restore."""
import json

from widgets import render_tile

THEME_CSS = {
    "midnight": ("#0b0f1a", "#e8ecf4", "#1a2233", "#7c5cff", "#ffffff"),
    "paper": ("#f7f3ea", "#1c1a16", "#ffffff", "#b3541e", "#ffffff"),
    "aurora": ("#0d1b2a", "#e0fbfc", "#1b3a4b", "#3fd68c", "#06281a"),
    "neon": ("#0a0a0a", "#f5f5f5", "#161616", "#39ff6a", "#000000"),
    "obsidian": ("#121212", "#e5e5e5", "#1f1f1f", "#e0a458", "#121212"),
    "forest": ("#0f1f14", "#e6f2e8", "#1c3324", "#7fb069", "#0f1f14"),
    "sunset": ("#2b1a2e", "#ffe8d6", "#3d2440", "#ff8c42", "#2b1a2e"),
    "mono": ("#ffffff", "#111111", "#f0f0f0", "#111111", "#ffffff"),
}


def theme_vars(theme):
    bg, fg, card, accent, on_accent = THEME_CSS.get(theme, THEME_CSS["midnight"])
    return (f"--bg:{bg};--fg:{fg};--card:{card};--accent:{accent};"
            f"--on-accent:{on_accent};")


def export_static_html(page, tiles):
    """One self-contained HTML file for a page (offline share / backup)."""
    body = "".join(
        f'<div class="tile {t["size"]}">{render_tile(t["type"], t["data"], t["id"], page["slug"])}</div>'
        for t in tiles
    )
    badge = "" if not page.get("badge") else '<p class="badge">Made with BentoLoop — free bento pages</p>'
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>{page["title"] or page["slug"]}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{{theme_vars(page.get("theme", "midnight"))}}}
body{{background:var(--bg);color:var(--fg);font-family:system-ui,sans-serif;margin:0;padding:24px}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;max-width:720px;margin:auto}}
.tile{{background:var(--card);border-radius:16px;padding:16px;overflow:hidden}}
.tile.small{{grid-column:span 1}}.tile.wide{{grid-column:span 2}}
.tile.tall{{grid-row:span 2}}.tile.large{{grid-column:span 2;grid-row:span 2}}
img{{max-width:100%;border-radius:12px}}iframe{{width:100%;border:0;border-radius:12px}}
a{{color:var(--accent)}}.badge{{text-align:center;opacity:.6;font-size:12px}}
h1{{text-align:center}}.bio{{text-align:center;opacity:.8}}
@media(max-width:600px){{.tile.wide,.tile.large{{grid-column:span 4}}.tile.small{{grid-column:span 2}}}}
</style></head><body>
<h1>{page["title"] or page["slug"]}</h1>
<p class="bio">{page.get("bio") or ""}</p>
<div class="grid">{body}</div>{badge}</body></html>"""


def export_json(page, tiles):
    return json.dumps({"app": "bentoloop", "version": 1, "page": page, "tiles": tiles},
                      indent=2)


def import_json(store, payload):
    """Restore a page from an export_json blob. Returns the new slug."""
    page = payload["page"]
    slug = page["slug"]
    base, n = slug, 1
    while store.get_page_by_slug(slug):
        n += 1
        slug = f"{base}-{n}"
    pid = store.create_page(slug, page.get("title", ""), page.get("bio", ""),
                            page.get("avatar_url", ""), page.get("theme", "midnight"))
    for t in payload.get("tiles", []):
        store.add_tile(pid, t["type"], t.get("size", "small"), t.get("data") or {})
    store.update_page(pid, published=page.get("published", 0), badge=page.get("badge", 1))
    return slug
