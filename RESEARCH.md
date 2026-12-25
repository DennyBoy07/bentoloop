# BentoLoop — research notes

Original: **own.page 2.0** — bento link-in-bio builder.
- Product Hunt #1 on 14 Dec 2026 (401 points, 96 comments).
- Pricing: Creator $3/mo billed yearly ($36/yr, yearly only); Pro $9/mo yearly
  ($108/yr) or $12 monthly; Business $19/mo yearly ($228/yr) or $25 monthly.
- **No free plan** — build free, publish starts a 7-day trial (card required).
- Vendor claims: 12,000+ creators, 1M+ visits.
- Full feature list (60 features, counted before building, source beside
  each): `~/workspace/research/ownpage-original-features.md`.

Sources: own.page homepage/pricing/AI-connector page/llms.txt via
innoviumtechnologies.com (15 Dec 2026); aitoolgyaan.org review;
toolscout-e2i.pages.dev (15 Dec 2026); appsinsight.co review (22 Dec 2026);
`~/workspace/research/trending-free-wanted.md` (17 Dec 2026).

Existing free clones: none at own.page's level. Partial only: LinkStack
(3.9k★, link list, not bento), LittleLink (3.1k★, static button list),
Linky (799★, drag-and-drop bento, small, self-host-only), bento-self (8★),
linkbase (2★). None has the AI one-link builder, 50+ widgets, MCP chat
editing, multi-page, analytics or custom domain. No self-hosted or
open-source version of own.page exists.

Why YES (triage): a bento page is static HTML/CSS grid + drag-and-drop
editor + click analytics — no model, no paid feed, no copyrighted content.
The one-link AI build is a BYOK LLM slot (local HTML parsing works with no
key). Bento.me shut down 13 Feb 2026 (Linktree bought it), so displaced
bento users are actively hunting a free home.

## Clone: BentoLoop

- Stack: Flask 3 + SQLite, zero-setup (`python app.py`).
- 32 widget types, 8 themes, multi-page, analytics, newsletter + inbox,
  MCP server (JSON-RPC), 20-version undo, custom domain, Meta Pixel /
  Google Ads slots, cookie banner, privacy page, static HTML + JSON export,
  REST API, CLI.
- Tests: 10 pytest tests (store CRUD + undo cap + analytics, widget
  registry + smart-link classification, builder parse, MCP tools,
  full app routes incl. custom-domain routing, export/import roundtrip).
- Self-score: **9/10** — 54 done, 3 partial, 0 missing (see COMPARISON.md).
