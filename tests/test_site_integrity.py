"""Regression checks for the public website. Run: python -m unittest discover -s tests."""
import collections
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
# These binary assets are tracked in the Git repository; source-only test checkouts can omit them.
TRACKED_BINARY = {"assets/img/ganga-basyal-profile.jpg", "assets/video/ai-lab-quick-start.mp4"}

class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = collections.Counter()
        self.links = []
        self.canonical = []
        self.robots = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids[a["id"]] += 1
        if tag in {"a", "link", "script", "img", "source"} and ("href" in a or "src" in a):
            self.links.append(a.get("href", a.get("src")))
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href"))
        if tag == "meta" and a.get("name") == "robots":
            self.robots.append(a.get("content", ""))

class WebsiteTest(unittest.TestCase):
    def test_internal_links_and_anchors(self):
        pages = {f: Page(f) for f in ROOT.rglob("*.html")}
        for file, page in pages.items():
            self.assertFalse([k for k, n in page.ids.items() if n > 1], str(file))
            for link in page.links:
                with self.subTest(file=file.name, link=link):
                    parts = urlsplit(link)
                    if parts.scheme or parts.netloc:
                        continue
                    if not parts.path:
                        target = file
                    else:
                        target = ROOT / unquote(parts.path.lstrip("/")) if parts.path.startswith("/") else file.parent / unquote(parts.path)
                        if target.is_dir():
                            target = target / "index.html"
                        if not target.exists() and not target.suffix:
                            target = target.with_suffix(".html")
                    target = target.resolve()
                    self.assertTrue(target.exists() or target.relative_to(ROOT).as_posix() in TRACKED_BINARY)
                    if parts.fragment and target in pages:
                        self.assertIn(unquote(parts.fragment), pages[target].ids)

    def test_publication_and_project_fallback(self):
        data = json.loads((ROOT/"data/publications.json").read_text())
        html = (ROOT/"publications.html").read_text()
        self.assertIn(f'id="pubCount">{len(data["items"])}<', html)
        self.assertEqual(html.count('class="pub-record"'), len(data["items"]))
        projects = json.loads((ROOT/"data/projects.json").read_text())
        html = (ROOT/"research.html").read_text()
        self.assertEqual(html.count('class="card research-project"'), sum(map(len, projects.values())))
        self.assertEqual(html.count('View public record ↗'), sum(bool(x.get("url")) for group in projects.values() for x in group))
        self.assertNotIn('href="undefined"', html)

    def test_sitemap_and_identifiers(self):
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [node.text for node in ET.parse(ROOT/"sitemap.xml").findall(".//s:loc", ns)]
        self.assertTrue(all(url.startswith("https://gangabasyal.com/") for url in urls))
        self.assertIn("https://gangabasyal.com/research-profiles", urls)
        self.assertNotIn("https://gangabasyal.com/attendance", urls)
        for url in urls:
            slug=urlsplit(url).path.strip("/") or "index"
            self.assertEqual(Page(ROOT/(slug+".html")).canonical,[url])
        self.assertIn("https://gangabasyal.com/sitemap.xml", (ROOT/"robots.txt").read_text())
        for f in ROOT.glob("*.html"):
            self.assertIsNone(re.search(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b",f.read_text()),str(f))
        self.assertIn("noindex", Page(ROOT/"admin/index.html").robots[0])

    def test_public_practice_pages_are_labeled(self):
        names = ["ai-lab","stats-lab","neural-network-lab","chapter-3-machine-vision-lab","chapter-4-nlp-lab","chapter-7-healthcare-lab","future-labs"]
        for n in names:
            html=(ROOT/(n+".html")).read_text()
            self.assertIn("Public practice demonstration.",html,n)
            self.assertIn("https://labs.gangabasyal.com/",html,n)

if __name__=="__main__":
    unittest.main()
