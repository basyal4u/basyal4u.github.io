import copy
import unittest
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
