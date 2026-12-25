"""BentoLoop one-link builder.

Paste one link (Instagram / Linktree / website) and the builder fetches it,
reads the title, meta description, Open Graph image and outbound links, then
assembles a bento page: profile tile + smart-link tiles for every link it
finds. No API key needed. A BYOK LLM slot (settings: llm_api_key +
llm_api_url, OpenAI-compatible) can sharpen the bio/theme pick when set;
without it the local parse is used as-is.
"""
import hashlib
import json
import re
import urllib.request
import urllib.error
from urllib.parse import urljoin, urlparse

from widgets import classify_url

THEMES = ["midnight", "paper", "aurora", "neon", "obsidian", "forest", "sunset", "mono"]
UA = {"User-Agent": "Mozilla/5.0 (BentoLoop builder; +https://github.com/DennyBoy07/bentoloop)"}


def fetch_html(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(1_500_000)
            charset = r.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace"), r.geturl()
    except Exception as e:
        return "", url


def parse_page(html_text, base_url):
    """Lightweight meta/link extraction without hard deps (regex + html.parser)."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.title = ""
            self.in_title = False
            self.meta = {}
            self.links = []
            self.text_bits = []

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "title":
                self.in_title = True
            if tag == "meta":
                k = a.get("property") or a.get("name") or ""
                if k and a.get("content"):
                    self.meta[k.lower()] = a["content"]
            if tag == "a" and a.get("href"):
                href = urljoin(base_url, a["href"])
                if href.startswith("http"):
                    self.links.append(href)

        def handle_endtag(self, tag):
            if tag == "title":
                self.in_title = False

        def handle_data(self, data):
            if self.in_title:
                self.title += data
            t = data.strip()
            if t and len(self.text_bits) < 200:
                self.text_bits.append(t)

    p = P()
    try:
        p.feed(html_text or "")
    except Exception:
        pass
    return p


def suggest_theme(seed):
    h = int(hashlib.md5(seed.encode()).hexdigest()[:8], 16)
    return THEMES[h % 5]  # one of the five named own.page themes


def build_from_link(url, llm=None):
    """Return (page_dict, tiles_list). tiles are (type, size, data)."""
    url = (url or "").strip()
    if not url.startswith("http"):
        url = "https://" + url
    html_text, final_url = fetch_html(url)
    p = parse_page(html_text, final_url)
    host = urlparse(final_url).netloc.replace("www.", "")
    title = (p.meta.get("og:title") or p.title or host).strip()
    bio = (p.meta.get("og:description") or p.meta.get("description") or "").strip()
    avatar = p.meta.get("og:image") or ""
    if avatar and avatar.startswith("/"):
        avatar = urljoin(final_url, avatar)

    # optional BYOK LLM polish: rewrite bio / pick theme from page text
    theme = suggest_theme(final_url)
    if llm:
        try:
            polished = llm.polish(title, bio, " ".join(p.text_bits[:40]))
            if polished.get("bio"):
                bio = polished["bio"][:280]
            if polished.get("theme") in THEMES:
                theme = polished["theme"]
        except Exception:
            pass

    tiles = []
    tiles.append(("profile", "wide", {"name": title, "bio": bio, "avatar_url": avatar}))
    seen = set()
    for link in p.links:
        if link.rstrip("/") == final_url.rstrip("/"):
            continue
        key = link.split("?")[0].rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        wtype, data = classify_url(link)
        # skip bare navigation / asset links
        if wtype == "link" and any(s in link for s in ("/login", "/signup", "/privacy", "/terms", "/cookies")):
            continue
        size = "wide" if wtype in ("video", "music") else "small"
        tiles.append((wtype, size, data))
        if len(tiles) >= 14:
            break
    if len(tiles) == 1:
        tiles.append(("link", "small", {"url": final_url, "label": host}))
    slug = re.sub(r"[^a-z0-9]+", "-", host.split(".")[0].lower()).strip("-") or "mypage"
    page = {"slug": slug, "title": title, "bio": bio, "avatar_url": avatar, "theme": theme}
    return page, tiles


class BYOKLLM:
    """Minimal OpenAI-compatible chat client for the optional polish step."""

    def __init__(self, api_key, api_url="https://api.openai.com/v1/chat/completions", model="gpt-4o-mini"):
        self.api_key = api_key
        self.api_url = api_url
        self.model = model

    def polish(self, title, bio, text):
        body = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content": "Rewrite a link-in-bio bio in under 280 characters and pick one theme from midnight, paper, aurora, neon, obsidian, forest, sunset, mono. Reply ONLY as JSON: {\"bio\": \"...\", \"theme\": \"...\"}"},
                {"role": "user", "content": f"Title: {title}\nBio: {bio}\nPage text: {text[:1500]}"},
            ],
            "temperature": 0.3,
        }).encode()
        req = urllib.request.Request(
            self.api_url, data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            out = json.loads(r.read().decode())
        content = out["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", content, re.S)
        return json.loads(m.group(0)) if m else {}
