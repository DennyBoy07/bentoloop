"""BentoLoop widget library — 32 widget types.

Each type has a label, a default bento size (small 1x1, wide 2x1, tall 1x2,
large 2x2), form fields for the editor, and a renderer that turns stored
data into public-page HTML. All user text is escaped on render.
"""
import base64
import html
import io
import json
import re
from urllib.parse import urlparse, parse_qs

# (id, label, default size, fields)
# field kinds: text, url, textarea, number, select, items
WIDGET_TYPES = {
    "link": ("Link", "small", [("url", "Link URL", "url"), ("label", "Label", "text")]),
    "button": ("Button (big CTA)", "wide", [("url", "Link URL", "url"), ("label", "Button text", "text")]),
    "text": ("Text", "wide", [("heading", "Heading", "text"), ("body", "Body text", "textarea")]),
    "image": ("Image", "large", [("image_url", "Image URL", "url"), ("caption", "Caption", "text"), ("link_url", "Link on click (optional)", "url")]),
    "profile": ("Profile", "wide", [("name", "Name", "text"), ("bio", "Bio", "textarea"), ("avatar_url", "Photo URL", "url")]),
    "video": ("Video player", "wide", [("video_url", "YouTube / Vimeo URL", "url"), ("title", "Title (optional)", "text")]),
    "music": ("Music player", "wide", [("music_url", "Spotify / SoundCloud / Apple Music / Deezer URL", "url")]),
    "social": ("Social card", "small", [("platform", "Platform", "select:instagram,youtube,tiktok,x,linkedin,github"), ("profile_url", "Profile URL", "url"), ("followers", "Follower count (shown as entered)", "text")]),
    "contact": ("Contact form", "tall", [("title", "Title", "text"), ("email_to", "Send replies to (shown as note)", "text")]),
    "newsletter": ("Newsletter signup", "wide", [("title", "Title", "text"), ("subtitle", "Subtitle", "text")]),
    "services": ("Services & prices", "tall", [("items", "One per line: Name | Price | Duration | Note", "items")]),
    "experience": ("Experience", "tall", [("items", "One per line: Role | Company | Period | Logo URL", "items")]),
    "whatsapp": ("WhatsApp", "small", [("phone", "Phone number (with country code)", "text"), ("message", "Prefilled message", "text")]),
    "qr": ("QR code", "small", [("target_url", "URL the QR code opens", "url"), ("label", "Label under the code", "text")]),
    "booking": ("Booking", "wide", [("provider", "Provider", "select:calendly,calcom,google"), ("booking_url", "Booking link / embed URL", "url"), ("label", "Label", "text")]),
    "gallery": ("Gallery", "large", [("image_urls", "Image URLs, one per line", "textarea")]),
    "map": ("Map", "wide", [("address", "Address or place", "text")]),
    "events": ("Events", "tall", [("items", "One per line: Title | Date | Location | Link", "items")]),
    "offers": ("Offers", "wide", [("items", "One per line: Title | Discount | Code | Link", "items")]),
    "qa": ("Q&A", "tall", [("items", "One per line: Question | Answer", "items")]),
    "portfolio": ("Portfolio", "large", [("items", "One per line: Title | Image URL | Link", "items")]),
    "reviews": ("Reviews", "wide", [("items", "One per line: Author | Text | Stars 1-5", "items")]),
    "pdf": ("PDF download", "small", [("file_url", "PDF URL (upload in the editor)", "url"), ("label", "Label", "text")]),
    "countdown": ("Countdown", "wide", [("target_date", "Target date (YYYY-MM-DD)", "text"), ("label", "Label", "text")]),
    "divider": ("Divider", "small", [("text", "Text (optional)", "text")]),
    "poll": ("Poll", "wide", [("question", "Question", "text"), ("options", "Options, one per line", "textarea")]),
    "embed": ("Custom embed", "wide", [("html", "Embed HTML / iframe code", "textarea")]),
    "email": ("Email", "small", [("email", "Email address", "text"), ("label", "Label", "text")]),
    "phone": ("Phone", "small", [("phone", "Phone number", "text"), ("label", "Label", "text")]),
    "location": ("Location card", "wide", [("address", "Address", "text"), ("label", "Label", "text")]),
    "donate": ("Donate / tip", "small", [("payment_url", "Payment link URL", "url"), ("label", "Label", "text"), ("note", "Note (optional)", "text")]),
    "rss": ("Latest posts (RSS)", "wide", [("feed_url", "RSS / Atom feed URL", "url"), ("max_items", "How many posts (max 5)", "number")]),
}

SIZES = {"small": "1x1", "wide": "2x1", "tall": "1x2", "large": "2x2"}


def esc(v):
    return html.escape(str(v or ""), quote=True)


def parse_items(text):
    """'A | B | C' lines -> list of lists."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            out.append([p.strip() for p in line.split("|")])
    return out


def items_to_text(items):
    return "\n".join(" | ".join(map(str, it)) for it in items)


def youtube_id(url):
    try:
        u = urlparse(url)
        if "youtu.be" in u.netloc:
            return u.path.strip("/")
        if "youtube.com" in u.netloc:
            q = parse_qs(u.query)
            if "v" in q:
                return q["v"][0]
            m = re.search(r"/(embed|shorts|live)/([^/?#]+)", u.path)
            if m:
                return m.group(2)
    except Exception:
        pass
    return None


def vimeo_id(url):
    m = re.search(r"vimeo\.com/(?:video/)?(\d+)", url or "")
    return m.group(1) if m else None


def music_embed(url):
    """Return (embed_url, height) for a music link, or None."""
    url = url or ""
    if "open.spotify.com" in url:
        m = re.search(r"open\.spotify\.com/(track|album|playlist|episode)/([A-Za-z0-9]+)", url)
        if m:
            return (f"https://open.spotify.com/embed/{m.group(1)}/{m.group(2)}", 152)
    if "soundcloud.com" in url:
        return (f"https://w.soundcloud.com/player/?url={html.escape(url, quote=True)}", 166)
    if "music.apple.com" in url:
        return (url.replace("music.apple.com", "embed.music.apple.com"), 150)
    if "deezer.com" in url:
        m = re.search(r"deezer\.com/(?:us/)?(track|album|playlist)/(\d+)", url)
        if m:
            return (f"https://widget.deezer.com/widget/dark/{m.group(1)}/{m.group(2)}", 150)
    return None


def qr_data_uri(url):
    try:
        import qrcode
        img = qrcode.make(url or "https://example.com")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def render_tile(wtype, data, tile_id=None, page_slug=""):
    """Public-page HTML for one tile. `data` is the tile's stored dict."""
    d = data or {}
    t = wtype

    if t == "link":
        return (f'<a class="tile-link" href="{esc(d.get("url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">{esc(d.get("label") or d.get("url"))} &rarr;</a>')
    if t == "button":
        return (f'<a class="tile-btn" href="{esc(d.get("url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">{esc(d.get("label") or "Visit")}</a>')
    if t == "text":
        return f'<h3>{esc(d.get("heading"))}</h3><p>{esc(d.get("body"))}</p>'
    if t == "image":
        img = f'<img src="{esc(d.get("image_url"))}" alt="{esc(d.get("caption"))}" loading="lazy">'
        if d.get("link_url"):
            img = f'<a href="{esc(d["link_url"])}" target="_blank" rel="noopener">{img}</a>'
        return img + (f'<p class="cap">{esc(d.get("caption"))}</p>' if d.get("caption") else "")
    if t == "profile":
        av = (f'<img class="avatar" src="{esc(d["avatar_url"])}" alt="">' if d.get("avatar_url") else "")
        return f'{av}<h3>{esc(d.get("name"))}</h3><p>{esc(d.get("bio"))}</p>'
    if t == "video":
        yid = youtube_id(d.get("video_url", ""))
        vid = vimeo_id(d.get("video_url", ""))
        if yid:
            return (f'<iframe src="https://www.youtube-nocookie.com/embed/{yid}" '
                    f'allowfullscreen loading="lazy"></iframe>'
                    + (f'<p class="cap">{esc(d.get("title"))}</p>' if d.get("title") else ""))
        if vid:
            return (f'<iframe src="https://player.vimeo.com/video/{vid}" '
                    f'allowfullscreen loading="lazy"></iframe>'
                    + (f'<p class="cap">{esc(d.get("title"))}</p>' if d.get("title") else ""))
        return f'<a href="{esc(d.get("video_url"))}" target="_blank" rel="noopener">▶ {esc(d.get("title") or "Watch video")}</a>'
    if t == "music":
        emb = music_embed(d.get("music_url", ""))
        if emb:
            url, h = emb
            return f'<iframe src="{url}" height="{h}" loading="lazy"></iframe>'
        return f'<a href="{esc(d.get("music_url"))}" target="_blank" rel="noopener">♪ Listen</a>'
    if t == "social":
        plat = (d.get("platform") or "instagram").lower()
        fol = f'<span class="followers">{esc(d.get("followers"))} followers</span>' if d.get("followers") else ""
        return (f'<a class="social-card" href="{esc(d.get("profile_url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">'
                f'<span class="plat">{esc(plat.title())}</span>{fol}<span class="follow">Follow &rarr;</span></a>')
    if t == "contact":
        return (f'<h3>{esc(d.get("title") or "Get in touch")}</h3>'
                f'<form method="post" action="/{esc(page_slug)}/contact">'
                f'<input name="name" placeholder="Your name" required>'
                f'<input name="email" type="email" placeholder="Your email" required>'
                f'<textarea name="message" placeholder="Your message" required></textarea>'
                f'<button type="submit">Send</button></form>'
                + (f'<p class="cap">Replies go to {esc(d.get("email_to"))}</p>' if d.get("email_to") else ""))
    if t == "newsletter":
        return (f'<h3>{esc(d.get("title") or "Newsletter")}</h3>'
                f'<p>{esc(d.get("subtitle") or "Get new posts by email.")}</p>'
                f'<form method="post" action="/{esc(page_slug)}/subscribe">'
                f'<input name="email" type="email" placeholder="you@example.com" required>'
                f'<button type="submit">Subscribe</button></form>')
    if t == "services":
        rows = "".join(
            f'<li><b>{esc(i[0])}</b>'
            f'{" — " + esc(i[1]) if len(i) > 1 and i[1] else ""}'
            f'{" · " + esc(i[2]) if len(i) > 2 and i[2] else ""}'
            f'{"<br><span class=muted>" + esc(i[3]) + "</span>" if len(i) > 3 and i[3] else ""}</li>'
            for i in parse_items(d.get("items", "")))
        return f'<h3>Services</h3><ul class="rows">{rows}</ul>'
    if t == "experience":
        rows = "".join(
            f'<li><b>{esc(i[0])}</b> at {esc(i[1]) if len(i) > 1 else ""}'
            f'{" · " + esc(i[2]) if len(i) > 2 and i[2] else ""}</li>'
            for i in parse_items(d.get("items", "")))
        return f'<h3>Experience</h3><ul class="rows">{rows}</ul>'
    if t == "whatsapp":
        url = f"https://wa.me/{re.sub(r'[^0-9]', '', d.get('phone', ''))}"
        if d.get("message"):
            from urllib.parse import quote
            url += "?text=" + quote(d["message"])
        return (f'<a class="tile-btn wa" href="{url}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">💬 WhatsApp</a>')
    if t == "qr":
        uri = d.get("_qr") or qr_data_uri(d.get("target_url", ""))
        img = f'<img class="qr" src="{uri}" alt="QR code">' if uri else ""
        return img + (f'<p class="cap">{esc(d.get("label"))}</p>' if d.get("label") else "")
    if t == "booking":
        prov = d.get("provider") or "calendly"
        label = esc(d.get("label") or f"Book a call ({prov})")
        return (f'<a class="tile-btn" href="{esc(d.get("booking_url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">📅 {label}</a>')
    if t == "gallery":
        imgs = "".join(
            f'<img src="{esc(u.strip())}" loading="lazy">' for u in (d.get("image_urls") or "").splitlines() if u.strip())
        return f'<div class="gallery">{imgs}</div>'
    if t == "map":
        from urllib.parse import quote
        q = quote(d.get("address", ""))
        return (f'<iframe src="https://www.openstreetmap.org/export/embed.html?'
                f'bbox=-0.5%2C-0.5%2C0.5%2C0.5&layer=mapnik&marker=0%2C0" loading="lazy"></iframe>'
                f'<p class="cap">📍 {esc(d.get("address"))} — '
                f'<a href="https://www.openstreetmap.org/search?query={q}" target="_blank" rel="noopener">Open map</a></p>')
    if t == "events":
        parts = []
        for i in parse_items(d.get("items", "")):
            s = f"<li><b>{esc(i[0])}</b>"
            if len(i) > 1 and i[1]:
                s += " · " + esc(i[1])
            if len(i) > 2 and i[2]:
                s += " · " + esc(i[2])
            if len(i) > 3 and i[3]:
                s += f' — <a href="{esc(i[3])}" target="_blank" rel="noopener">Details</a>'
            parts.append(s + "</li>")
        return "<h3>Events</h3><ul class=\"rows\">" + "".join(parts) + "</ul>"
    if t == "offers":
        parts = []
        for i in parse_items(d.get("items", "")):
            s = f"<li><b>{esc(i[0])}</b>"
            if len(i) > 1 and i[1]:
                s += " — " + esc(i[1])
            if len(i) > 2 and i[2]:
                s += " · code: <code>" + esc(i[2]) + "</code>"
            if len(i) > 3 and i[3]:
                s += f' — <a href="{esc(i[3])}" target="_blank" rel="noopener">Claim</a>'
            parts.append(s + "</li>")
        return "<h3>Offers</h3><ul class=\"rows\">" + "".join(parts) + "</ul>"
    if t == "qa":
        rows = "".join(
            f'<details><summary>{esc(i[0])}</summary><p>{esc(i[1]) if len(i) > 1 else ""}</p></details>'
            for i in parse_items(d.get("items", "")))
        return f'<h3>Q&A</h3>{rows}'
    if t == "portfolio":
        cards = []
        for i in parse_items(d.get("items", "")):
            link = esc(i[2]) if len(i) > 2 and i[2] else "#"
            img = f'<img src="{esc(i[1])}" loading="lazy">' if len(i) > 1 and i[1] else ""
            cards.append(f'<a class="pf" href="{link}" target="_blank" rel="noopener">{img}<span>{esc(i[0])}</span></a>')
        return "<h3>Work</h3><div class=\"portfolio\">" + "".join(cards) + "</div>"
    if t == "reviews":
        rows = "".join(
            f'<li>“{esc(i[1]) if len(i) > 1 else ""}”<br><span class="muted">— {esc(i[0])}'
            f'{" · " + "★" * int(i[2]) if len(i) > 2 and str(i[2]).isdigit() else ""}</span></li>'
            for i in parse_items(d.get("items", "")))
        return f'<h3>Reviews</h3><ul class="rows">{rows}</ul>'
    if t == "pdf":
        return (f'<a class="tile-btn" href="{esc(d.get("file_url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">📄 {esc(d.get("label") or "Download PDF")}</a>')
    if t == "countdown":
        return (f'<h3>{esc(d.get("label") or "Countdown")}</h3>'
                f'<p class="countdown" data-target="{esc(d.get("target_date"))}">'
                f'{esc(d.get("target_date"))}</p>')
    if t == "divider":
        return f'<hr><p class="cap">{esc(d.get("text"))}</p>' if d.get("text") else "<hr>"
    if t == "poll":
        opts = [o.strip() for o in (d.get("options") or "").splitlines() if o.strip()]
        votes = d.get("votes") or [0] * len(opts)
        total = sum(votes) or 1
        rows = "".join(
            f'<li><form method="post" action="/poll/{tile_id}/{i}" style="display:inline">'
            f'<button type="submit">{esc(o)}</button></form> '
            f'{votes[i] if i < len(votes) else 0} votes ({round((votes[i] if i < len(votes) else 0) * 100 / total)}%)</li>'
            for i, o in enumerate(opts))
        return f'<h3>{esc(d.get("question"))}</h3><ul class="rows">{rows}</ul>'
    if t == "embed":
        return d.get("html") or ""
    if t == "email":
        return (f'<a class="tile-link" href="mailto:{esc(d.get("email"))}">✉️ '
                f'{esc(d.get("label") or d.get("email"))}</a>')
    if t == "phone":
        return (f'<a class="tile-link" href="tel:{esc(re.sub(r"[^0-9+]", "", d.get("phone", "")))}">📞 '
                f'{esc(d.get("label") or d.get("phone"))}</a>')
    if t == "location":
        from urllib.parse import quote
        q = quote(d.get("address", ""))
        return (f'<h3>{esc(d.get("label") or "Find me")}</h3><p>📍 {esc(d.get("address"))}</p>'
                f'<a href="https://www.openstreetmap.org/search?query={q}" target="_blank" rel="noopener">Open in Maps &rarr;</a>')
    if t == "donate":
        return (f'<a class="tile-btn" href="{esc(d.get("payment_url"))}" target="_blank" rel="noopener" '
                f'data-tile="{tile_id}" data-goto="/go/{tile_id}">☕ {esc(d.get("label") or "Support me")}</a>'
                + (f'<p class="cap">{esc(d.get("note"))}</p>' if d.get("note") else ""))
    if t == "rss":
        items = d.get("_items") or []
        rows = "".join(
            f'<li><a href="{esc(i.get("link", ""))}" target="_blank" rel="noopener">{esc(i.get("title", ""))}</a></li>'
            for i in items[: int(d.get("max_items") or 5)])
        hint = "" if items else '<p class="cap">No posts fetched yet — use Refresh in the editor.</p>'
        return f'<h3>Latest posts</h3><ul class="rows">{rows}</ul>{hint}'
    return f'<p>{esc(d.get("label") or t)}</p>'


def classify_url(url):
    """Smart-link classification: a pasted URL -> best widget type + data."""
    url = (url or "").strip()
    low = url.lower()
    if "youtube.com" in low or "youtu.be" in low or "vimeo.com" in low:
        return "video", {"video_url": url}
    if any(s in low for s in ("spotify.com", "soundcloud.com", "music.apple.com", "deezer.com")):
        return "music", {"music_url": url}
    if any(s in low for s in ("instagram.com", "tiktok.com", "x.com", "twitter.com",
                              "linkedin.com", "github.com", "facebook.com", "youtube.com")):
        plat = "instagram"
        for p in ("instagram", "youtube", "tiktok", "linkedin", "github", "facebook"):
            if p in low:
                plat = p
                break
        if "x.com" in low or "twitter.com" in low:
            plat = "x"
        return "social", {"platform": plat, "profile_url": url}
    if "calendly.com" in low:
        return "booking", {"provider": "calendly", "booking_url": url}
    if "cal.com" in low:
        return "booking", {"provider": "calcom", "booking_url": url}
    if "wa.me" in low or "whatsapp.com" in low:
        return "whatsapp", {"phone": "", "message": ""}
    if low.endswith((".pdf",)):
        return "pdf", {"file_url": url, "label": "Download"}
    if low.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        return "image", {"image_url": url}
    if low.startswith("mailto:"):
        return "email", {"email": url[7:]}
    return "link", {"url": url, "label": urlparse(url).netloc or url}
