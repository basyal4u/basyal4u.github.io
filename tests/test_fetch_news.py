import datetime as dt
import io
import json
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from scripts import fetch_news as news


SLOAN = next(source for source in news.SOURCES if source["name"] == "MIT Sloan")
HBR = next(source for source in news.SOURCES if source["name"] == "Harvard Business Review")
GOOGLE = next(source for source in news.SOURCES if source["name"] == "Google AI")


def story(source, title, age=0):
    return {
        "source": source,
        "id": title,
        "title": title,
        "url": f"https://example.com/{title.replace(' ', '-')}",
        "published": (news.NOW - dt.timedelta(days=age)).isoformat(),
        "summary": f"Summary for {title}",
        "image": "",
    }


class NewsImporterTests(unittest.TestCase):
    def test_google_summary_uses_article_description(self):
        item = ET.fromstring("""
            <item xmlns:media="http://search.yahoo.com/mrss/">
              <media:description>Abstract intersecting boxes</media:description>
              <description><![CDATA[<img src="diagram.png">Enroll in the AI Evaluation Intensive.]]></description>
            </item>
        """)
        self.assertEqual(news.item_summary(item), "Enroll in the AI Evaluation Intensive.")
        item.remove(item.find("description"))
        self.assertEqual(news.item_summary(item), "")

    def test_hugging_face_uses_blog_intro_and_survives_page_error(self):
        item = {
            "title": "New benchmark",
            "url": "https://huggingface.co/blog/new-benchmark",
            "category": "AI & ML",
            "image": "",
            "summary": news.NO_SUMMARY,
        }
        page = b"""
            <meta property="og:description" content="Generic site description">
            <meta property="og:image" content="https://huggingface.co/cover.png">
            <p>Here is a long unrelated paragraph that appeared outside the actual blog post.</p>
            <div class="blog-content prose"><p>Links | Models | Data</p>
            <p>The authors introduce a <b>multilingual benchmark</b> for evaluating voice agents across nine supported languages.</p>
            </div>
        """
        with patch.object(news.urllib.request, "urlopen", side_effect=OSError("Timed out")):
            news.enrich_hugging_face(item)
        self.assertEqual(item["summary"], news.NO_SUMMARY)
        with patch.object(news.urllib.request, "urlopen", return_value=io.BytesIO(page)):
            news.enrich_hugging_face(item)
        self.assertIn("multilingual benchmark", item["summary"])
        self.assertEqual(item["image"], "https://huggingface.co/cover.png")

    def test_hbr_atom_resolves_relative_links_and_uses_published_date(self):
        atom = b"""
            <feed xmlns="http://www.w3.org/2005/Atom">
              <entry><title>Sponsored</title><link href="/sponsored/a"/></entry>
              <entry>
                <title>Business strategy</title><link rel="self" href="/wrong"/>
                <link rel="alternate" href="/2026/12/business-strategy"/>
                <updated>2026-12-08T12:00:00Z</updated><published>2026-12-07T12:00:00Z</published>
                <summary type="html">&lt;p&gt;An introduction to business strategy.&lt;/p&gt;</summary>
              </entry>
            </feed>
        """
        with patch.object(news.urllib.request, "urlopen", return_value=io.BytesIO(atom)):
            entry, = news.fetch(HBR)
        self.assertEqual(entry["url"], "https://hbr.org/2026/12/business-strategy")
        self.assertEqual(entry["published"], "2026-12-07T12:00:00+00:00")
        self.assertEqual(entry["summary"], "An introduction to business strategy.")

    def test_empty_feed_tries_second_endpoint(self):
        rss = b"""
            <rss><channel><item><title>Business research</title>
            <link>https://news.mit.edu/example</link></item></channel></rss>
        """
        with patch.object(news.urllib.request, "urlopen", side_effect=[
            io.BytesIO(b"<rss><channel/></rss>"), io.BytesIO(rss)
        ]):
            entry, = news.fetch(SLOAN)
        self.assertEqual(entry["sourceUrl"], SLOAN["fallback_urls"][0])

    def test_failed_source_keeps_recent_cache_alongside_fresh_stories(self):
        cached = story("MIT Sloan", "Recent business story", age=2)
        stale = story("MIT Sloan", "Stale business story", age=31)
        faculty = story("Professor Basyal", "Faculty story", age=60)
        fresh = story("Google AI", "Fresh AI story")

        def fetch(source):
            if source == SLOAN:
                raise urllib.error.HTTPError(source["url"], 503, "Unavailable", {}, None)
            return [fresh]

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "news.json"
            output.write_text(json.dumps({"items": [cached, stale, faculty]}), encoding="utf-8")
            with patch.multiple(news, OUTPUT=output, SOURCES=[SLOAN, GOOGLE], fetch=fetch):
                news.main()
            result = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(result["items"], [fresh, cached, faculty])
        self.assertEqual([source["status"] for source in result["sources"]], ["cached", "ok"])
        self.assertEqual(result["sources"][0]["detail"], "HTTP 503")

    def test_total_outage_keeps_previous_briefing(self):
        previous = json.dumps({"items": [story("MIT Sloan", "Older issue", age=60)]})
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "news.json"
            output.write_text(previous, encoding="utf-8")
            with patch.multiple(news, OUTPUT=output, SOURCES=[SLOAN]):
                with patch.object(news, "fetch", side_effect=OSError("Timed out")):
                    news.main()
            self.assertEqual(output.read_text(encoding="utf-8"), previous)

    def test_story_limit_preserves_business_and_deduplicates(self):
        ai = [story("Google AI", f"AI story {index}") for index in range(40)]
        business = story("MIT Sloan", "Business story", age=10)
        duplicate = {**ai[0], "title": "Alternate headline"}
        selected = news.select_stories([*ai, duplicate, business])
        self.assertEqual(len(selected), 36)
        self.assertIn(business, selected)
        self.assertEqual(len({item["url"] for item in selected}), 36)


if __name__ == "__main__":
    unittest.main()
