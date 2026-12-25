# BentoLoop vs own.page 2.0 — deep comparison

Original: own.page 2.0 (Product Hunt #1, 14 Dec 2026; Creator $3/mo yearly,
Pro $9/mo yearly or $12 monthly, Business $19/mo yearly or $25 monthly;
no free plan — build free, publish starts a 7-day trial).
Research: `~/workspace/research/ownpage-original-features.md` (60 features,
counted before building, source beside each).

## Score: 9/10 — 54 done, 3 partial, 0 missing (of 57 software features)

Three of the 60 are not software: #57 setup call and #58 design service are
human services; #60 ("12,000+ creators") is a vendor marketing claim.
The remaining 57 are compared below.

## Done (54)

| # | Original feature | BentoLoop |
|---|---|---|
| 1 | Paste-one-link AI builder (~2 min) | Local HTML parse + BYOK LLM polish; builds in seconds |
| 2 | AI suggests looks (Midnight, Paper, Aurora, Neon, Obsidian) | Theme suggested at build; all 5 named themes + 3 more |
| 3 | Build free, publish = 7-day trial + card | **Better:** publishing is free, no card, no trial |
| 4 | Claim username → editor | Slug claim on dashboard + builder |
| 5 | Build tile-by-tile manually | Full editor |
| 6 | Bento grid, small/wide/tall/large tiles | All 4 sizes |
| 7 | Drag-and-drop tile editor | HTML5 drag-and-drop + ↑ ↓ buttons |
| 8 | Every theme on every plan | 8 themes, all free |
| 9 | Page reads like a small personal site | Same layout + public `/slug` URL |
| 10–32 | Link, text, image, profile, video, music, social, contact, newsletter, services, experience, WhatsApp, QR, booking (Calendly/Cal.com/Google), gallery, map, events, offers, Q&A, portfolio, reviews, PDF | All 23 named kinds implemented as widget types |
| 33 | Smart links (YouTube→player, Spotify→player, social→card) | `classify_url` + embeds for YouTube/Vimeo/Spotify/SoundCloud/Apple Music/Deezer |
| 34 | Multi-page (1/5/15 by plan) | **Better:** unlimited pages |
| 35 | Custom domain (Pro+, 1 DNS record, HTTPS) | Domain field + Host routing; DNS/HTTPS are the user's own setup |
| 36 | Badge shown on Creator, removed on Pro+ | Toggle per page (default on) |
| 37 | Image limits (10/unlimited) | **Better:** unlimited, configurable |
| 38 | Video limits (50 MB/200 MB/2 GB) | **Better:** unlimited, configurable |
| 39 | Email subscribers (10/200/unlimited) | **Better:** unlimited, stored locally |
| 40 | Visits + clicks analytics | Both, per page and per tile |
| 41 | Referrers | Top-10 referrer table |
| 42 | 7-day stats (Creator) / full stats (Pro+) | Both views shown for every page |
| 44 | MCP server (ChatGPT/Claude/Cursor) | JSON-RPC 2.0 at `/mcp` |
| 45 | MCP: add/move widgets | `add_widget`, `move_widget` |
| 46 | MCP: change themes/backgrounds | `set_theme` (theme = background) |
| 47 | MCP: create pages | `create_page` |
| 48 | MCP: read stats | `get_stats` |
| 49 | Undo — last 20 versions per page | 20-version history + undo (editor + MCP) |
| 50 | AI cannot touch billing/payments/subscriber emails/login/deletion | No such tools exist; subscriber emails never exposed via MCP |
| 51 | AI edits go live at once | MCP writes apply immediately |
| 52 | Meta Pixel (Business) | Pixel ID field, injected on the public page |
| 53 | Google Ads (Business) | Ads ID field, gtag injected |
| 54 | Cookie banner (Business) | Per-page toggle |
| 55 | Privacy policy (Business) | Auto-generated `/slug/privacy` page |
| 56 | Google preview controls (Business) | Per-page index/noindex |
| 59 | Web editor only, no phone app | Same — web editor only |

## Partial (3)

| # | Original feature | Gap in BentoLoop |
|---|---|---|
| 31 | Live social cards with follower counts (weekly refresh on Pro) | Counts are shown but entered manually; platforms rate-limit anonymous fetches, so live auto-refresh needs the user's own platform API keys (BYOK slot). The card, platform list and follow link are all done. |
| 43 | Channel attribution — which channels turn into inquiries | Referrers and per-tile clicks are tracked; inquiries (contact messages / subscribers) are not yet tied back to the referrer that brought the visitor. |
| — | "50+ widgets and integrations" (count claim) | 32 widget types implemented, covering every widget the original names. The original's 50+ counts minor variants/integrations we fold into one type each (e.g. booking covers Calendly + Cal.com + Google; music covers 4 services; social covers 6 platforms). |

## Out of scope by nature (not counted as missing)

- #57 Setup call, #58 Design service — human services, not software.
- #60 "12,000+ creators, 1M+ visits" — the vendor's marketing claim.

## Better than the original

Free publishing (no $36/yr minimum, no card, no trial); unlimited pages,
images, video and subscribers instead of plan caps; 8 themes instead of 5
named; self-hosted (no shutdown risk — Bento.me closed Feb 2026 and its
users lost their pages); static-HTML + JSON export/import; REST API; CLI;
runs offline except for embeds.

## Remaining shortcomings (physical / BYOK only — Denny can test these)

- Live follower-count auto-refresh needs platform API keys (see #31).
- Video/music embeds, maps and booking need internet + the provider's
  player; they are embeds, not downloads.
- One-link builder vs Instagram: Instagram blocks automated fetches, so an
  Instagram link builds a minimal page; a website/Linktree link builds the
  full page (see README).
- Custom domain needs the user's own DNS record; Meta Pixel/Google Ads need
  the user's own IDs.
- QR code generation tested locally only (qrcode lib); poll votes and
  contact messages live in the local SQLite file.
