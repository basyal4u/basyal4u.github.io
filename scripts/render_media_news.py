"""Render the personal news site using curated, credited stories and verified university mentions."""
import html
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "professional.html"
START = "<!-- MEDIA_STORIES_START -->"
END = "<!-- MEDIA_STORIES_END -->"
CATEGORIES = {"Conferences", "Student success", "University news", "Recognition"}

def esc(value):
    return html.escape(str(value or ""), quote=True)

def safe(url):
    u = urlsplit(str(url or ""))
    return str(url) if u.scheme == "https" and u.hostname and not u.username and not u.password else ""

def identity(url):
    u = urlsplit(str(url or ""))
    return (u.hostname or "").lower().removeprefix("www.") + u.path.lower().rstrip("/")

def stories(manual, mentions):
    items = [dict(x) for x in manual]
    seen = {identity(s["url"]) for x in items for s in x["links"]}
    for m in mentions:
        if not safe(m.get("url")) or identity(m["url"]) in seen:
            continue
        date = str(m.get("date", ""))
        if not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", date):
            continue
        items.append({
            "id": "mention-" + str(len(items) + 1), "date": date, "dateLabel": date,
            "category": "University news", "venue": m["source"], "title": m["title"],
            "summary": m["summary"], "body": "",
            "cover": "University news", "sourceNote": "Official university coverage.",
            "links": [{"label": "Read original coverage", "url": m["url"]}]
        })
        seen.add(identity(m["url"]))
    return sorted(items, key=lambda x: x["date"], reverse=True)

def card(story):
    ident = esc(story["id"])
    cat = story["category"] if story["category"] in CATEGORIES else "University news"
    title, cover = esc(story["title"]), esc(story["cover"])
    photo = story.get("image", {})
    graphic = f'<div class="media-art-label"><span>{esc(story["date"][:4])}</span><strong>{cover}</strong></div>'
    credit = ""
    if safe(photo.get("url")):
        fit = "media-contain" if photo.get("fit") == "contain" else "media-photo"
        graphic += f'<img class="{fit}" src="{esc(photo["url"])}" alt="{esc(photo["alt"])}" loading="lazy" decoding="async" referrerpolicy="no-referrer">'
        if safe(photo.get("source")):
            credit = f'<figcaption><a href="{esc(photo["source"])}" target="_blank" rel="noopener noreferrer">{esc(photo["credit"])}</a></figcaption>'
    body = f'<p>{esc(story["body"])}</p>' if story.get("body") else ""
    note = f'<p class="media-source-note">{esc(story["sourceNote"])}</p>' if story.get("sourceNote") else ""
    links = "".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["label"])} <span aria-hidden="true">↗</span></a>' for s in story["links"] if safe(s.get("url")))
    return f"""<article class="media-card" id="{ident}" data-category="{esc(cat)}">
<figure class="media-figure"><div class="media-cover">{graphic}</div>{credit}</figure>
<div class="media-card-content"><div class="media-meta"><span>{esc(cat)}</span><time datetime="{esc(story["date"])}">{esc(story["dateLabel"])}</time></div>
<p class="media-venue">{esc(story["venue"])}</p><h2>{title}</h2><p class="media-summary">{esc(story["summary"])}</p>{body}{note}
<div class="media-sources" aria-label="Original sources">{links}</div></div></article>"""

def render():
    curated = json.loads((ROOT/"data/media-news.json").read_text())["items"]
    data = json.loads((ROOT/"data/publications.json").read_text())
    rows = stories(curated, data.get("mentions", []))
    page = PAGE.read_text()
    if page.count(START) != 1 or page.count(END) != 1:
        raise ValueError("Missing unique news markers")
    page = re.sub(re.escape(START)+r".*?"+re.escape(END),
        lambda _: START+"\n"+"\n".join(map(card, rows))+"\n"+END, page, flags=re.S)
    page = re.sub(r'(id="mediaCount">)\d+', lambda m: m.group(1)+str(len(rows)),page)
    PAGE.write_text(page)
    print(f"Rendered {len(rows)} personal news stories")

if __name__ == "__main__":
    render()
