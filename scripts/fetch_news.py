#!/usr/bin/env python3
"""Build the student news feed from public publisher RSS/Atom feeds."""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import hashlib
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "news.json"
NOW = dt.datetime.now(dt.timezone.utc)
STORIES_PER_SOURCE = 6
CACHE_MAX_AGE = dt.timedelta(days=30)
NO_SUMMARY = "Open the original source for the complete update."
FEED_ERRORS = (OSError, ET.ParseError, ValueError)

SOURCES = [
    {"name": "Hugging Face", "url": "https://huggingface.co/blog/feed.xml", "category": "AI & ML", "accent": "violet"},
    {"name": "Google AI", "url": "https://blog.google/technology/ai/rss/", "category": "AI & ML", "accent": "blue"},
    {"name": "Microsoft Research", "url": "https://www.microsoft.com/en-us/research/feed/", "category": "Research", "accent": "cyan"},
    {
        "name": "MIT Sloan",
        "url": "https://sloanreview.mit.edu/feed/",
        "fallback_urls": ("https://news.mit.edu/rss/school/management",),
        "category": "Business",
        "accent": "orange",
    },
    {
        "name": "Harvard Business Review",
        "url": "https://feeds.feedburner.com/harvardbusiness",
        "fallback_urls": ("https://feeds.harvardbusiness.org/harvardbusiness/",),
        "link_base": "https://hbr.org/",
        "category": "Business",
        "accent": "red",
    },
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "category": "Industry", "accent": "green"},
    {
        "name": "arXiv AI",
        "url": "https://rss.arxiv.org/rss/cs.AI",
        "fallback_urls": ("https://export.arxiv.org/rss/cs.AI",),
        "category": "Research",
        "accent": "navy",
    },
    {
        "name": "HBR IdeaCast",
        "url": "https://feeds.feedburner.com/harvardbusiness/ideacast",
        "fallback_urls": ("https://feeds.harvardbusiness.org/harvardbusiness/ideacast",),
        "category": "Podcast",
        "accent": "gold",
    },
]

TAGS = {
    "LLM": ("large language model", "llm", "language model", "gpt", "transformer"),
    "Generative AI": ("generative ai", "genai", "image generation", "text-to-image"),
    "Machine Learning": ("machine learning", "deep learning", "neural", "model training"),
    "Business": ("business", "management", "strategy", "leadership", "workplace", "customer"),
    "Information Systems": ("information system", "digital transformation", "enterprise", "cloud", "cyber"),
    "Responsible AI": ("responsible ai", "ethics", "bias", "fairness", "safety", "governance"),
    "Research": ("research", "study", "paper", "benchmark", "dataset"),
}


def local_name(node):
    return node.tag.rsplit("}", 1)[-1].lower()


def text_of(node, *names):
    for name in names:
        for child in node:
            if local_name(child) == name and child.text and child.text.strip():
                return child.text.strip()
    return ""


def clean(value, limit=360):
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) <= limit:
        return value
    return value[:limit].rsplit(" ", 1)[0] + "…"


def parse_date(value):
    if not value:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError, OverflowError):
        pass
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def item_link(node, base_url):
    for child in node:
        if local_name(child) != "link" or child.get("rel", "alternate") not in ("alternate", ""):
            continue
        href = (child.get("href") or child.text or "").strip()
        if href:
            link = urljoin(base_url, href)
            parsed = urlparse(link)
            if parsed.scheme in ("http", "https") and parsed.hostname:
                return link
    return ""


def item_summary(node):
    # Media RSS descriptions label images. RSS, Atom and iTunes descriptions
    # describe the story or episode.
    for tag in (
        "description",
        "{http://www.w3.org/2005/Atom}summary",
        "summary",
        "{http://www.itunes.com/dtds/podcast-1.0.dtd}summary",
        "{http://purl.org/rss/1.0/modules/content/}encoded",
        "{http://www.w3.org/2005/Atom}content",
        "content",
    ):
        child = node.find(tag)
        if child is not None:
            raw = child.text if not len(child) else ET.tostring(child, encoding="unicode")
            summary = clean(raw)
            if summary and summary != NO_SUMMARY:
                return summary
    return ""


class HuggingFaceIntro(HTMLParser):
    """Read editorial paragraphs and the sharing image from a public blog page."""

    def __init__(self):
        super().__init__()
        self.blog_depth = 0
        self.paragraph = None
        self.summary = ""
        self.image = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property") == "og:image":
            url = attrs.get("content") or ""
            if urlparse(url).scheme == "https":
                self.image = url
        if tag == "div" and (self.blog_depth or "blog-content" in (attrs.get("class") or "").split()):
            self.blog_depth += 1
        if tag == "p" and self.blog_depth and not self.summary:
            self.paragraph = []

    def handle_data(self, data):
        if self.paragraph is not None:
            self.paragraph.append(data)

    def handle_endtag(self, tag):
        if tag == "div" and self.blog_depth:
            self.blog_depth -= 1
        if tag == "p" and self.paragraph is not None:
            paragraph = " ".join("".join(self.paragraph).split())
            # Skip link lists, captions and short metadata above the introduction.
            if len(paragraph.split()) >= 12 and "|" not in paragraph and not paragraph.lower().startswith("figure "):
                self.summary = clean(paragraph)
            self.paragraph = None


def enrich_hugging_face(item):
    if item["summary"] != NO_SUMMARY:
        return
    parsed = urlparse(item["url"])
    if parsed.scheme != "https" or parsed.netloc != "huggingface.co" or not parsed.path.startswith("/blog/"):
        return
    try:
        request = web_request(item["url"], "text/html")
        with urllib.request.urlopen(request, timeout=6) as response:
            page = response.read(1024 * 1024).decode("utf-8", errors="replace")
        intro = HuggingFaceIntro()
        intro.feed(page)
        if intro.summary:
            item["summary"] = intro.summary
            item["tags"] = classify(item["title"], intro.summary, item["category"])
        item["image"] = item["image"] or intro.image
    except (OSError, ValueError) as exc:
        print(f"Hugging Face article metadata unavailable for {parsed.path}: {exc}")


def item_image(node):
    """Prefer publisher-supplied RSS media, then an image embedded in the summary."""
    for child in node.iter():
        tag = local_name(child)
        if tag == "feature-image-uri" and child.text and urlparse(child.text.strip()).scheme in ("http", "https"):
            return child.text.strip()
        url = child.attrib.get("url", "").strip()
        media_type = child.attrib.get("type", "").lower()
        medium = child.attrib.get("medium", "").lower()
        if url and (tag == "thumbnail" or tag == "image" or (tag in ("content", "enclosure") and (media_type.startswith("image") or medium == "image"))):
            if urlparse(url).scheme in ("http", "https"):
                return url
    raw = " ".join(child.text or "" for child in node.iter() if child.tag.rsplit("}", 1)[-1].lower() in {"description", "summary", "content", "encoded"})
    match = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)', raw or "", re.I)
    return html.unescape(match.group(1)) if match else ""


def classify(title, summary, fallback):
    haystack = f"{title} {summary}".lower()
    tags = [label for label, needles in TAGS.items() if any(n in haystack for n in needles)]
    if not tags:
        tags = [fallback]
    return tags[:3]


def web_request(url, accept):
    return urllib.request.Request(
        url,
        headers={"User-Agent": "BasyalStudentBrief/1.0", "Accept": accept},
    )


def fetch_feed(source, url):
    request = web_request(url, "application/rss+xml, application/atom+xml, text/xml")
    with urllib.request.urlopen(request, timeout=12) as response:
        root = ET.fromstring(response.read())
    if local_name(root) not in ("rss", "feed", "rdf"):
        raise ValueError("Response is not RSS or Atom")

    result = []
    for node in root.iter():
        if local_name(node) not in ("item", "entry"):
            continue
        title = clean(text_of(node, "title"), 180)
        link = item_link(node, source.get("link_base", url))
        if not title or not link:
            continue
        if source["name"] == "Harvard Business Review" and urlparse(link).path.startswith(("/sponsored/", "/podcast/")):
            continue
        summary = item_summary(node)
        date = parse_date(text_of(node, "pubdate", "published", "date", "updated")) or NOW
        result.append({
            "id": f"{urlparse(link).netloc}-{hashlib.sha1(link.encode()).hexdigest()[:14]}",
            "title": title,
            "summary": summary or NO_SUMMARY,
            "url": link,
            "source": source["name"],
            "sourceUrl": url,
            "category": source["category"],
            "tags": classify(title, summary, source["category"]),
            "published": date.astimezone(dt.timezone.utc).isoformat(),
            "accent": source["accent"],
            "readMinutes": max(2, min(12, round(len(summary.split()) / 180) + 1)),
            "image": item_image(node),
        })
        if len(result) == STORIES_PER_SOURCE:
            break
    if not result:
        raise ValueError("Feed returned no usable stories")
    return result


def fetch(source):
    for url in (source["url"], *source.get("fallback_urls", ())):
        try:
            result = fetch_feed(source, url)
        except FEED_ERRORS as exc:
            print(f"{source['name']} feed unavailable at {url}: {exc}")
            last_error = exc
            continue
        if source["name"] == "Hugging Face":
            with ThreadPoolExecutor(max_workers=STORIES_PER_SOURCE) as pool:
                list(pool.map(enrich_hugging_face, result))
        return result
    raise last_error


def load_previous():
    if OUTPUT.exists():
        try:
            return json.loads(OUTPUT.read_text(encoding="utf-8")).get("items", [])
        except json.JSONDecodeError:
            pass
    return []


def select_stories(items):
    # Keep one story per represented publisher before filling remaining slots
    # by recency, so high-volume feeds cannot crowd out business coverage.
    latest_by_source = {}
    seen_titles, seen_urls = set(), set()
    remaining = []
    for item in sorted(items, key=lambda row: row["published"], reverse=True):
        title = re.sub(r"\W+", " ", item["title"].lower()).strip()
        if title in seen_titles or item["url"] in seen_urls:
            continue
        seen_titles.add(title)
        seen_urls.add(item["url"])
        if item["source"] in latest_by_source:
            remaining.append(item)
        else:
            latest_by_source[item["source"]] = item
    selected = list(latest_by_source.values())
    return (selected + remaining)[:36]


def main():
    previous = load_previous()
    previous_by_id = {item["id"]: item for item in previous}
    items, health = [], []
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        futures = [pool.submit(fetch, source) for source in SOURCES]
        for source, future in zip(SOURCES, futures):
            name = source["name"]
            try:
                found = future.result()
                status = {"source": name, "status": "ok", "items": len(found)}
                for item in found:
                    old = previous_by_id.get(item["id"], {})
                    if item["summary"] == NO_SUMMARY and old.get("summary"):
                        item["summary"] = old["summary"]
                        item["tags"] = classify(item["title"], item["summary"], item["category"])
                    item["image"] = item["image"] or old.get("image", "")
            except FEED_ERRORS as exc:
                found = []
                for item in previous:
                    if item["source"] == name:
                        published = parse_date(item.get("published"))
                        if published and published >= NOW - CACHE_MAX_AGE:
                            found.append(item)
                found.sort(key=lambda row: row["published"], reverse=True)
                found = found[:STORIES_PER_SOURCE]
                status = {
                    "source": name,
                    "status": "cached" if found else "unavailable",
                    "items": len(found),
                    "detail": f"HTTP {exc.code}" if isinstance(exc, urllib.error.HTTPError) else str(exc),
                }
            items.extend(found)
            health.append(status)

    if not items and previous:
        print("No feeds or recent cached stories available. Keeping the existing briefing.")
        return

    faculty_items = [item for item in previous if item["source"] == "Professor Basyal"]
    items = sorted(faculty_items + select_stories(items), key=lambda row: row["published"], reverse=True)[:40]

    payload = {
        "generatedAt": NOW.isoformat(),
        "cadence": "Every 48 hours",
        "method": "Publisher feeds and public article excerpts; summaries link to original sources.",
        "sources": health,
        "items": items,
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(items)} stories from {sum(h['status'] == 'ok' for h in health)} sources")


if __name__ == "__main__":
    main()
