"""BentoLoop MCP server — JSON-RPC 2.0 over HTTP (POST /mcp).

Same tool surface as own.page's MCP server: add/move widgets, change themes
and backgrounds, create pages, read stats, undo. Same safety boundary: the
tools cannot touch billing, payments, subscriber email addresses, login
methods or account deletion — this app has none of those, and the tools
simply do not expose them.
"""
import json

TOOLS = [
    {"name": "list_pages", "description": "List all bento pages",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "create_page", "description": "Create a new bento page",
     "inputSchema": {"type": "object", "properties": {
         "slug": {"type": "string"}, "title": {"type": "string"},
         "bio": {"type": "string"}, "theme": {"type": "string"}},
      "required": ["slug"]}},
    {"name": "add_widget", "description": "Add a widget tile to a page",
     "inputSchema": {"type": "object", "properties": {
         "slug": {"type": "string"}, "type": {"type": "string"},
         "size": {"type": "string"}, "data": {"type": "object"}},
      "required": ["slug", "type"]}},
    {"name": "move_widget", "description": "Move a widget one step earlier or later",
     "inputSchema": {"type": "object", "properties": {
         "tile_id": {"type": "integer"}, "direction": {"type": "integer"}},
      "required": ["tile_id", "direction"]}},
    {"name": "set_theme", "description": "Change a page's theme",
     "inputSchema": {"type": "object", "properties": {
         "slug": {"type": "string"}, "theme": {"type": "string"}},
      "required": ["slug", "theme"]}},
    {"name": "get_stats", "description": "Read a page's visit/click/subscriber stats",
     "inputSchema": {"type": "object", "properties": {
         "slug": {"type": "string"}, "days": {"type": "integer"}},
      "required": ["slug"]}},
    {"name": "undo", "description": "Undo the last change to a page (20-version history)",
     "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}},
      "required": ["slug"]}},
]


def handle_rpc(store, payload):
    """Handle one JSON-RPC 2.0 request dict; return the response dict."""
    method = payload.get("method")
    params = payload.get("params") or {}
    req_id = payload.get("id")

    def ok(result):
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({"protocolVersion": "2024-11-05",
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "bentoloop", "version": "1.0.0"}})
    if method == "notifications/initialized":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            return ok({"content": [{"type": "text", "text": json.dumps(call_tool(store, name, args))}]})
        except ValueError as e:
            return err(-32602, str(e))
        except Exception as e:
            return err(-32603, str(e))
    return err(-32601, f"Method not found: {method}")


def call_tool(store, name, args):
    if name == "list_pages":
        return [{"slug": p["slug"], "title": p["title"], "theme": p["theme"],
                 "published": bool(p["published"])} for p in store.list_pages()]
    if name == "create_page":
        slug = args["slug"]
        if store.get_page_by_slug(slug):
            raise ValueError(f"Page '{slug}' already exists")
        pid = store.create_page(slug, args.get("title", ""), args.get("bio", ""),
                                theme=args.get("theme", "midnight"))
        return {"page_id": pid, "slug": slug}
    if name == "add_widget":
        from widgets import WIDGET_TYPES
        page = store.get_page_by_slug(args["slug"])
        if not page:
            raise ValueError(f"No page '{args['slug']}'")
        wtype = args["type"]
        if wtype not in WIDGET_TYPES:
            raise ValueError(f"Unknown widget type '{wtype}'")
        size = args.get("size") or WIDGET_TYPES[wtype][1]
        tid = store.add_tile(page["id"], wtype, size, args.get("data") or {})
        return {"tile_id": tid, "type": wtype}
    if name == "move_widget":
        if not store.move_tile(int(args["tile_id"]), int(args["direction"])):
            raise ValueError("Move failed (tile missing or at the edge)")
        return {"moved": True}
    if name == "set_theme":
        from builder import THEMES
        page = store.get_page_by_slug(args["slug"])
        if not page:
            raise ValueError(f"No page '{args['slug']}'")
        if args["theme"] not in THEMES:
            raise ValueError(f"Unknown theme '{args['theme']}'")
        store.update_page(page["id"], theme=args["theme"])
        store.snapshot(page["id"])
        return {"slug": args["slug"], "theme": args["theme"]}
    if name == "get_stats":
        page = store.get_page_by_slug(args["slug"])
        if not page:
            raise ValueError(f"No page '{args['slug']}'")
        return store.stats(page["id"], days=args.get("days"))
    if name == "undo":
        page = store.get_page_by_slug(args["slug"])
        if not page:
            raise ValueError(f"No page '{args['slug']}'")
        if not store.undo(page["id"]):
            raise ValueError("Nothing to undo")
        return {"undone": True}
    raise ValueError(f"Unknown tool '{name}'")
