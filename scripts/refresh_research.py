"""Refresh public academic metadata; retain verified records on outage.
No credentials, personal identifiers, citation-metric scraping or full-text copies.
"""
import argparse
import datetime as dt
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/"data/publications.json"
PAGE = ROOT/"research.html"
UA = "AcademicPortfolioMetadata/2.1 (+https://gangabasyal.com/)"
NAME = {"ganga prasad basyal", "ganga basyal", "g p basyal", "ganga p basyal", "g p b basyal"}
INSTITUTIONS = ("dakota state university", "black hills state university")
COLLABORATORS = {"piyush vyas", "prathamesh muzumdar", "david zeng", "bhaskar prasad rimal", "bhaskar p rimal", "george kurian", "om ar el gayar", "omar el gayar", "muhammet sait dinc", "muhammet dinc", "bijay shakya"}

def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())

def norm(value):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", re.sub(r"[’‘ʼ']","",clean(value))).encode("ascii","ignore").decode().lower()))

def is_basyal(name, affiliation, others):
    n=norm(name)
    if n not in NAME: return False
    return any(i in norm(affiliation) for i in INSTITUTIONS) or bool(set(map(norm,others)) & COLLABORATORS)

def get(url, limit=3_000_000, timeout=18):
    with urlopen(Request(url,headers={"User-Agent":UA,"Accept":"application/json, application/atom+xml, text/html, */*"}),timeout=timeout) as r:
        # Avoid unintended redirect fetches outside the official source hosts.
        if urlsplit(r.url).hostname != urlsplit(url).hostname: raise ValueError("Unexpected redirect")
        raw=r.read(limit+1)
        if len(raw)>limit: raise ValueError("Metadata response too large")
        return raw

def make_record(title, authors, year, kind, venue, url, source, doi="", oa=False):
    title=clean(title); authors=[clean(a) for a in authors if clean(a)]; venue=clean(venue)
    if not title or not authors or not venue or not 1990<=year<=dt.date.today().year+1 or urlsplit(url).scheme!="https": return None
    uid="discovered-"+hashlib.sha256((doi or norm(title)).lower().encode()).hexdigest()[:16]
    record=dict(id=uid,title=title,authors="; ".join(authors),year=year,type=kind,venue=venue,url=url,openAccess=oa,topics=[],tldr=f"Bibliographic metadata from {source}. Follow the source link for details.",citation=f'{"; ".join(authors)} ({year}). {title}. {venue}. {url}',source=source)
    if doi: record["doi"]=doi
    return record

def crossref_record(raw):
    kind={"journal-article":"Journal","proceedings-article":"Conference","posted-content":"Preprint","dissertation":"Dissertation","book-chapter":"Chapter"}.get(raw.get("type"))
    if not kind: return None
    authors=raw.get("author") or []
    names=[clean(f'{a.get("given","")} {a.get("family","")}') for a in authors]
    if not any(is_basyal(name," ".join(clean(f.get("name")) for f in a.get("affiliation",[]) if isinstance(f,dict)),names[:idx]+names[idx+1:]) for idx,(a,name) in enumerate(zip(authors,names))):return None
    year=next((r["date-parts"][0][0] for k in ("published","published-print","published-online","issued") if isinstance((r:=raw.get(k)),dict) and r.get("date-parts") and r["date-parts"][0]),0)
    doi=raw.get("DOI","")
    if not re.fullmatch(r"10\.\d{4,9}/[^\s<>]+",doi):return None
    return make_record((raw.get("title") or [""])[0],names,int(year),kind,(raw.get("container-title") or [raw.get("publisher") or "Crossref"])[0],"https://doi.org/"+doi,"Crossref",doi)

def crossref():
    url="https://api.crossref.org/works?"+urlencode({"query.author":"Ganga Prasad Basyal","rows":100})
    items=json.loads(get(url))["message"]["items"]
    return [r for x in items if (r:=crossref_record(x))]

def arxiv():
    ns={"a":"http://www.w3.org/2005/Atom","x":"http://arxiv.org/schemas/atom"}
    url="https://export.arxiv.org/api/query?"+urlencode({"search_query":'au:"Ganga Prasad Basyal" OR au:"Ganga Basyal"',"max_results":50,"sortBy":"submittedDate","sortOrder":"descending"})
    root=ET.fromstring(get(url))
    out=[]
    for ent in root.findall("a:entry",ns):
        authors=ent.findall("a:author",ns); names=[a.findtext("a:name","",ns) for a in authors]
        if not any(is_basyal(name,a.findtext("x:affiliation","",ns),names[:i]+names[i+1:]) for i,(a,name) in enumerate(zip(authors,names))):continue
        pid=ent.findtext("a:id","",ns).split("/abs/")[-1];pid=re.sub(r"v\d+$","",pid)
        if not re.fullmatch(r"(?:[a-z.-]+/\d{7}|\d{4}\.\d{4,5})",pid):continue
        year=ent.findtext("a:published","",ns)[:4]
        if not year.isdigit():continue
        doi=ent.findtext("x:doi","",ns) or "10.48550/arXiv."+pid
        r=make_record(ent.findtext("a:title","",ns),names,int(year),"Preprint","arXiv:"+pid,"https://arxiv.org/abs/"+pid,"arXiv",doi,True)
        if r:out.append(r)
    return out

class Meta(HTMLParser):
    def __init__(self, raw):
        super().__init__();self.meta={};self.links=[];self.main=[];self.active=0;self.heading=False;self.h1=[];self.skip=0
        self.feed(raw.decode("utf-8",errors="replace"))
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and a.get("content"):
            self.meta.setdefault((a.get("name") or a.get("property") or "").lower(),[]).append(a["content"])
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag in ("main","article"): self.active+=1
        if tag=="h1":self.heading=True
        if tag in ("script","style","nav","footer"):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ("main","article") and self.active:self.active-=1
        if tag=="h1":self.heading=False
        if tag in ("script","style","nav","footer") and self.skip:self.skip-=1
    def handle_data(self,data):
        if self.active and not self.skip:self.main.append(data)
        if self.heading and not self.skip:self.h1.append(data)
    def one(self,key):return clean((self.meta.get(key) or [""])[0])

def repository_rss(base):
    # Digital Commons publishes an official recent-accessions RSS feed. Only
    # consider named candidates before following any item links.
    root=ET.fromstring(get(base+"/recent.rss"))
    if root.tag.rsplit("}",1)[-1].lower() not in ("rss","rdf"):raise ValueError("Unexpected repository feed")
    links=[]
    for item in root.iter():
        if item.tag.rsplit("}",1)[-1]!="item":continue
        contents=clean(" ".join(item.itertext()))
        if not re.search(r"\b(?:Ganga(?:\s+Prasad)?\s+Basyal|Basyal,\s*Ganga(?:\s+Prasad)?)\b",contents,re.I):continue
        for part in item:
            if part.tag.rsplit("}",1)[-1]=="link" and part.text:links.append(part.text.strip())
    return links

def repository(base, host, label, existing):
    # Official Digital Commons author query; no crawling unrelated papers.
    url=base+"/do/search/?"+urlencode({"q":"author_lname:Basyal AND author_fname:Ganga","start":0,"context":"all"})
    try:
        page=Meta(get(url)); raw_links=page.links
        if not any(re.fullmatch(r"/[a-z0-9_/-]+/\d+/?",urlsplit(urljoin(base,l)).path,re.I) for l in raw_links):
            raw_links=repository_rss(base)
    except Exception:
        # An unavailable author search is not a reason to erase prior records.
        # A separately published official feed is a supported discovery route.
        raw_links=repository_rss(base)
    links=set()
    for link in raw_links:
        u=urlsplit(urljoin(base,link))
        if u.hostname==host and re.fullmatch(r"/[a-z0-9_/-]+/\d+/?",u.path,re.I) and "/do/" not in u.path:
            links.add("https://"+host+u.path.rstrip("/")+"/")
    result=[]
    for link in sorted(links)[:20]:
        if link.rstrip("/") in existing:continue
        try:meta=Meta(get(link))
        except Exception:continue
        names=meta.meta.get("citation_author",[])
        if not any(is_basyal(name," ".join(meta.meta.get("citation_author_institution",[])),names[:i]+names[i+1:]) or norm(name)=="ganga prasad basyal" for i,name in enumerate(names)):continue
        title=meta.one("citation_title"); date=meta.one("citation_publication_date") or meta.one("citation_date");year=re.search(r"\b(19\d{2}|20\d{2})\b",date)
        venue=meta.one("citation_conference_title") or meta.one("citation_journal_title") or meta.one("citation_dissertation_institution") or label
        if not title or not year:continue
        kind="Presentation" if "treos" in link.lower() else "Dissertation" if "/theses/" in link else "Conference" if host=="aisel.aisnet.org" or meta.one("citation_conference_title") else "Research"
        r=make_record(title,names,int(year.group()),kind,venue,link,label,meta.one("citation_doi"),True)
        if r:result.append(r)
    return result

def dsu_news(existing):
    base="https://dsu.edu"; links=[]; seen=set(); checked=0
    # The full archive can exceed the response budget. Use the university's
    # official Business/IS and Research news categories first, plus all news.
    for path in ("/news/business-info-systems.html","/news/research.html","/news/all-news.html"):
        try:index=Meta(get(base+path,limit=8_000_000,timeout=12))
        except Exception:continue
        local=[]
        for link in index.links:
            u=urlsplit(urljoin(base+path,link))
            if u.hostname in ("dsu.edu","www.dsu.edu") and re.fullmatch(r"/news/20\d\d/\d\d/[^/]+\.html",u.path,re.I):
                canonical=base+u.path
                if canonical not in local:local.append(canonical)
        if local:
            checked+=1
            for canonical in local[:25]:
                if canonical not in seen:seen.add(canonical);links.append(canonical)
    if not checked:raise ValueError("News categories have no accessible article listings")
    result=[]; attempted=0; available=0
    for link in links[:30]:
        if link in existing:continue
        attempted+=1
        try:m=Meta(get(link,timeout=8));available+=1
        except Exception:continue
        if not re.search(r"\bGanga(?:\s+Prasad)?\s+Basyal\b",clean(" ".join(m.main)),re.I):continue
        title=clean(" ".join(m.h1)) or m.one("og:title")
        if not title:continue
        date=re.search(r"/(20\d\d/\d\d)/",link).group(1).replace("/","-")
        result.append(dict(title=title,date=date,url=link,source="Dakota State University",summary="Official university news article naming Professor Basyal."))
    if attempted and not available:raise ValueError("News articles unavailable")
    return result

def merge(data, records, mentions):
    items=data["items"];titles={norm(x["title"]) for x in items};dois={x.get("doi","").lower() for x in items if x.get("doi")};urls={x["url"].rstrip("/") for x in items}
    for r in records:
        if norm(r["title"]) in titles or r.get("doi","").lower() in dois or r["url"].rstrip("/") in urls:continue
        items.append(r);titles.add(norm(r["title"]));urls.add(r["url"].rstrip("/"))
        if r.get("doi"):dois.add(r["doi"].lower())
    items.sort(key=lambda x:(-x["year"],norm(x["title"])))
    cur=data.setdefault("mentions",[]);seen={x["url"].lower().rstrip("/") for x in cur}
    for m in mentions:
        if m["url"].lower().rstrip("/") not in seen:cur.append(m);seen.add(m["url"].lower().rstrip("/"))
    cur.sort(key=lambda x:x["date"],reverse=True)

def static_html(data, page):
    e=html.escape; records=[]
    for r in data["items"]:
        related="".join(f' · <a href="{e(v["url"],quote=True)}" target="_blank" rel="noopener noreferrer">{e(v["label"])} ↗</a>' for v in r.get("relatedVersions",[]) if urlsplit(v.get("url","")).scheme=="https" and urlsplit(v.get("url","")).hostname)
        records.append(f'<article class="pub-record"><div class="pub-year"><strong>{r["year"]}</strong><span>{e(r["type"])}</span></div><div class="pub-body"><a class="pub-title" href="{e(r["url"],quote=True)}" target="_blank" rel="noopener noreferrer">{e(r["title"])} ↗</a><p class="pub-authors">{e(r["authors"])}</p><p class="pub-venue">{e(r["venue"])}{related}</p><details class="citation-details"><summary>Bibliography entry</summary><p>{e(r["citation"])}</p></details></div></article>')
    mentions=[f'<article class="card"><div class="eyebrow">{e(m["source"])} · {e(m["date"])}</div><h3><a href="{e(m["url"],quote=True)}" target="_blank" rel="noopener noreferrer">{e(m["title"])} ↗</a></h3><p>{e(m["summary"])}</p></article>' for m in data.get("mentions",[])]
    for marker,values in [("PUB",records),("MENTION",mentions)]:
        page=re.sub(f"<!-- {marker}_FALLBACK_START -->.*?<!-- {marker}_FALLBACK_END -->",lambda _:f"<!-- {marker}_FALLBACK_START -->"+"".join(values)+f"<!-- {marker}_FALLBACK_END -->",page,flags=re.S)
    for id_ in ("pubCount","outputMetric","orbitCount"):
        page=re.sub(f'(id="{id_}">)\\d+',lambda m:m.group(1)+str(len(records)),page)
    years=[r["year"] for r in data["items"]]
    page=re.sub(r"unique works · \d{4}–\d{4}",f"unique works · {min(years)}–{max(years)}",page)
    page=re.sub(r'(id="researchUpdated">)Last consolidated: [^<]+',lambda m:m.group(1)+"Last consolidated: "+data["updated"],page)
    return page

def main(render_only=False):
    data=json.loads(DATA.read_text())
    if not render_only:
        prior=(len(data["items"]),len(data.get("mentions",[])));records=[];mentions=[];states={};existing={r["url"].rstrip("/") for r in data["items"]}
        for name,fetcher in [("Crossref",crossref),("arXiv",arxiv),("DSU Beadle Scholar",lambda:repository("https://scholar.dsu.edu","scholar.dsu.edu","DSU Beadle Scholar",existing)),("AIS eLibrary",lambda:repository("https://aisel.aisnet.org","aisel.aisnet.org","AIS eLibrary",existing)),("DSU News",lambda:dsu_news({m["url"] for m in data.get("mentions",[])}))]:
            try:
                rows=fetcher();states[name]="checked";(mentions if name=="DSU News" else records).extend(rows)
            except Exception as exc:
                states[name]="unavailable";print(f"{name}: {type(exc).__name__}"+(f" HTTP {exc.code}" if hasattr(exc,"code") else "")+"; retaining previous records")
        merge(data,records,mentions)
        today=dt.datetime.now(dt.timezone.utc).date().isoformat()
        data["discovery"]={"checkedAt":today,"sources":states}
        if prior!=(len(data["items"]),len(data["mentions"])):data["updated"]=today
        DATA.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
    PAGE.write_text(static_html(data,PAGE.read_text()))
    print(f'{len(data["items"])} works; {len(data.get("mentions",[]))} professional mentions')

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--render-only",action="store_true");main(p.parse_args().render_only)
