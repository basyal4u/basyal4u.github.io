import copy
import unittest
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import refresh_research as r

class DiscoveryTest(unittest.TestCase):
    def raw(self, name='Ganga Prasad', coauthor='David Zeng', affiliation=''):
        return {'type':'proceedings-article','author':[{'given':name,'family':'Basyal','affiliation':[{'name':affiliation}]},{'given':coauthor.split()[0],'family':coauthor.split()[-1]}],'title':['New & verified study'],'container-title':['Conference'],'DOI':'10.1234/test','published':{'date-parts':[[2026]]}}
    def test_affiliation_and_coauthor_verification(self):
        self.assertEqual(r.crossref_record(self.raw())['type'],'Conference')
        self.assertIsNone(r.crossref_record(self.raw('Unrelated','Some Person')))
        self.assertIsNone(r.crossref_record(self.raw('Ganga Prasad','Some Person')))
        self.assertIsNotNone(r.crossref_record(self.raw('Ganga','Some Person','Dakota State University')))
    def test_deduplicate_and_preserve(self):
        row=r.crossref_record(self.raw()); data={'items':[row],'mentions':[]}
        copyrow=copy.deepcopy(row);copyrow['doi']='10.1234/other';copyrow['title']='New and verified study';copyrow['url']=row['url']
        r.merge(data,[copyrow,row],[])
        self.assertEqual(len(data['items']),1)
        r.merge(data,[],[])
        self.assertEqual(data['items'][0],row)
    def test_static_escape(self):
        row=r.crossref_record(self.raw());row['title']='<script>bad</script>';d={'items':[row],'mentions':[],'updated':'2027-01-01'}
        page=r.static_html(d,'<strong id="orbitCount">14<br></strong><!-- PUB_FALLBACK_START --><!-- PUB_FALLBACK_END -->')
        self.assertIn('id="orbitCount">1',page);self.assertIn('&lt;script&gt;',page);self.assertNotIn('<script>bad',page)

    def test_repository_rss_named_candidates_only(self):
        feed=b'<rss><channel><item><title>A new conference presentation</title><author>Ganga Prasad Basyal</author><link>https://scholar.dsu.edu/bispapers/999/</link></item><item><title>Unrelated research</title><author>Someone Else</author><link>https://scholar.dsu.edu/bispapers/998/</link></item></channel></rss>'
        with patch.object(r,'get',return_value=feed):
            self.assertEqual(r.repository_rss('https://scholar.dsu.edu'),['https://scholar.dsu.edu/bispapers/999/'])
    def test_official_news_categories_relative_links_and_author(self):
        page=b'<a href="2027/01/test.html">Latest research</a><a href="2027/01/other.html">Someone else</a>'
        def get(url,**kwargs):
            if url.endswith(('business-info-systems.html','research.html','all-news.html')):return page
            if url.endswith('test.html'):return b'<main><h1>Faculty presentation</h1><p>Professor Ganga Prasad Basyal presented a proposal.</p></main>'
            return b'<main><h1>Unrelated</h1><p>Other scholar</p></main>'
        with patch.object(r,'get',side_effect=get):
            rows=r.dsu_news(set())
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['url'],'https://dsu.edu/news/2027/01/test.html')

    def test_apostrophe_versions_deduplicate(self):
        a=r.crossref_record(self.raw());b=copy.deepcopy(a)
        a["title"]="Salesperson’s relationship";b["title"]="Salesperson's relationship";b["doi"]="10.1234/version";b["url"]="https://doi.org/10.1234/version"
        data={"items":[a],"mentions":[]}
        r.merge(data,[b],[])
        self.assertEqual(len(data["items"]),1)
