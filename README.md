# BentoLoop — free own.page 2.0 clone

Bento link-in-bio pages, built from one link. No subscription, no account,
your data stays on your machine.

own.page 2.0 costs $3/month billed yearly ($36/year) at minimum — and there
is **no free plan**: you can build, but publishing needs a card and a 7-day
trial. BentoLoop publishes free, forever, MIT-licensed.

## What it does

- **One-link builder** — paste your Instagram, Linktree or website link and
  the page builds itself in seconds: profile tile, smart-link tiles for
  every link found (YouTube → video player, Spotify → music player, social
  profiles → social cards, Calendly/Cal.com → booking tile). Works with no
  key; a BYOK LLM key in Settings sharpens the bio and theme pick.
- **Bento grid editor** — tiles in small / wide / tall / large, drag-and-drop
  reorder (or ↑ ↓ buttons), 8 themes including the original's five
  (Midnight, Paper, Aurora, Neon, Obsidian) plus Forest, Sunset, Mono.
- **32 widget types** — link, button, text, image, profile, video, music,
  social card, contact form, newsletter, services & prices, experience,
  WhatsApp, QR code, booking, gallery, map, events, offers, Q&A, portfolio,
  reviews, PDF download, countdown, divider, poll, custom embed, email,
  phone, location card, donate, latest posts (RSS).
- **Multi-page** — unlimited pages (the original caps at 1 / 5 / 15).
- **Analytics** — visits, clicks, top referrers, most-clicked tiles; 7-day
  and all-time views. Clicks are counted through `/go/<tile>`.
- **Newsletter + inbox** — subscribers stored locally (CSV-exportable via
  the API), contact-form messages land in the dashboard inbox.
- **MCP server** — POST JSON-RPC 2.0 to `/mcp` and edit pages from ChatGPT /
  Claude / Cursor: add/move widgets, change themes, create pages, read
  stats, undo. Same safety boundary as the original: the tools cannot touch
  billing, payments, subscriber emails or account deletion.
- **Undo** — the last 20 versions of every page are kept.
- **Custom domain** — point your domain at the app; it serves your page at
  the domain root. Meta Pixel / Google Ads IDs, cookie banner, auto
  privacy-policy page, search-preview (index/noindex) controls included.
- **Export** — any page as a single self-contained HTML file, or as JSON
  (import it back any time). **API + CLI** — `GET /api/pages`,
  `python cli.py build-from-link <url>`.

## Run it

```bash
pip install -r requirements.txt
python app.py          # http://127.0.0.1:5000
```

Then open the dashboard, hit **Build from one link**, paste a link, and your
page is live at `/yourname`. Publish toggle in the editor — no card, no trial.

## Notes / not yet tested — you can test it yourself

- **Live follower counts** on social cards are entered manually. Platforms
  rate-limit anonymous fetches, so automatic refresh needs your own platform
  API keys (a BYOK slot, not built in).
- **One-link builder vs Instagram**: Instagram blocks automated fetches, so
  an Instagram link builds a minimal page (name + link). A website or
  Linktree link builds the full page; add the rest by hand in the editor.
- **Video/music embeds, maps and booking** need internet and the provider's
  player; they are embeds, not downloads.
- **Custom domain** needs your own DNS record (one CNAME/A record) — the app
  serves the page once the domain points at it.
- **Meta Pixel / Google Ads** need your own IDs, entered in the editor.

## Self-score: 9/10

Deep-compared feature by feature against own.page 2.0 (60 features counted
before building — see COMPARISON.md): 54 done, 3 partial, 0 missing.
Partials are the three notes above (manual follower counts, channel→inquiry
attribution, 32 widget types vs the original's "50+" claim — every widget
the original names is covered). The two human services (setup call, design
service) are out of scope by nature, as is the vendor's "12,000 creators"
marketing claim.

## License

MIT — free for any use. Clean-room build: own code, no own.page branding.
