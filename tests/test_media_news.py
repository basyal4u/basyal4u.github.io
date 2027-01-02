import copy
import json
import re
import unittest
from pathlib import Path
from scripts import render_media_news as media

ROOT=Path(__file__).resolve().parents[1]
class MediaNewsTest(unittest.TestCase):
    def setUp(self):
        self.curated=json.loads((ROOT/"data/media-news.json").read_text())["items"]
        self.publications=json.loads((ROOT/"data/publications.json").read_text())
        self.page=(ROOT/"professional.html").read_text()
    def test_snapshot_is_consistent(self):
        metrics=self.publications["metrics"]
        self.assertTrue(metrics["verifiedAt"])
        for filename in ("index.html","research.html","research-profiles.html"):
            text=(ROOT/filename).read_text()
            for key in ("citations","hIndex","i10Index"):
                self.assertIn(f'data-scholar-metric="{key}">{metrics[key]}<',text,filename)
            self.assertNotIn('>279<',text)
    def test_editorial_cards_and_dates(self):
        rows=media.stories(self.curated,self.publications["mentions"])
        self.assertEqual(len(rows),len({r["id"] for r in rows}))
        self.assertEqual([r["date"] for r in rows],sorted([r["date"] for r in rows],reverse=True))
        self.assertIn(f'id="mediaCount">{len(rows)}<',self.page)
        self.assertEqual(self.page.count('class="media-card"'),len(rows))
        for row in rows:
            self.assertIn(row["category"],media.CATEGORIES)
            self.assertTrue(row["links"])
            self.assertTrue(all(media.safe(link["url"]) for link in row["links"]))
    def test_correct_conference_roles(self):
        student=next(x for x in self.curated if x["id"]=="mwais-2026")
        self.assertIn("led a conference presentation",student["summary"])
        self.assertIn("mentor and coauthor",student["summary"])
        self.assertTrue(any('mwais2026/38' in link["url"] for link in student["links"]))
        icis=next(x for x in self.curated if x["id"]=="icis-2025-treo")
        self.assertIn("2025",icis["date"])
        self.assertNotIn("2026",icis["date"])
        self.assertIn("not an event photograph",icis["image"]["credit"])
    def test_automatic_mentions_dedupe_and_escape(self):
        original=media.stories(self.curated,self.publications["mentions"])
        new={"title":"<script>bad</script>","date":"2027-01-01","source":"DSU","summary":"New verified story","url":"https://dsu.edu/news/2027/01/new.html"}
        updated=media.stories(self.curated,self.publications["mentions"]+[new,copy.copy(new)])
        self.assertEqual(len(updated),len(original)+1)
        self.assertIn("&lt;script&gt;",media.card(updated[0]))
        self.assertNotIn("<script>",media.card(updated[0]))
        self.assertFalse(media.safe("javascript:alert(1)"))
    def test_photographs_are_credited(self):
        photos=[row for row in self.curated if row.get("image")]
        self.assertGreaterEqual(len(photos),2)
        for row in photos:
            self.assertTrue(media.safe(row["image"]["source"]))
            self.assertTrue(media.safe(row["image"]["url"]))
            self.assertTrue(row["image"]["credit"])
            self.assertTrue(row["image"]["alt"])
            self.assertIn("figcaption",media.card(row))
    def test_nav_keeps_personal_news_separate(self):
        site=(ROOT/"assets/js/site.js").read_text()
        self.assertIn('professional.html">My News</a>',site)
        self.assertIn('news.html">Student Signal</a>',site)
        self.assertIn('professional-background.html',self.page)
        self.assertNotIn('scholar.google.com/citations?user=',self.page)
