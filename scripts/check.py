"""Offline verification of a trusted candidate. No network or third-party Python package."""
import base64
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
BASE = 'https://cohortfold.korayoner.dev/'
PAGES = ['index.html', 'guide.html', 'trust.html']


def need(value, message):
    if not value:
        raise ValueError(message)


def command(*args):
    subprocess.run(args, cwd=ROOT, check=True)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.feed(path.read_text('utf8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def select(self, tag, key, val, attr='content'):
        values = [t.get(attr) for k,t in self.tags if k == tag and t.get(key) == val]
        need(len(values) == 1 and values[0], (tag, key, val))
        return values[0]


def check():
    if sys.version_info < (3, 11):
        raise SystemExit('Python 3.11 or newer required')
    py = [sys.executable, '-IB']
    command(*py, 'verify.py')
    command(*py, 'engine/scripts/verify_package.py', '--strict')
    command('node','scripts/kit/kit.mjs','check','web')
    command('node','scripts/site.mjs','--check')
    command('node','--check','web/site.js')
    command('node','scripts/check-history.mjs')
    for script in ('app.js','workspace.js','history-ui.js'):
        command('node','--check','engine/studio/'+script)
    version = (ROOT/'VERSION').read_text(encoding='utf-8').strip()
    need(re.fullmatch(r'\d+\.\d+\.\d+-rc\.\d+',version), 'unexpected version')
    with tempfile.TemporaryDirectory() as dest:
        command(*py,'engine/scripts/build_studio.py','--output',dest)
        for f in Path(dest).iterdir():
            need(f.read_bytes() == (ROOT/'engine/dist/studio'/f.name).read_bytes(), f.name)
    studio = (WEB/'studio.html').read_bytes()
    for kind in [b'style',b'script']:
        data, = re.findall(b'<'+kind+b'>(.*?)</'+kind+b'>', studio, re.S)
        digest = base64.b64encode(hashlib.sha256(data).digest())
        need(kind+b"-src 'sha256-"+digest+b"'" in studio[:1250], 'Studio CSP')
    need(b"connect-src 'none'" in studio[:1250] and b"worker-src blob:" in studio[:1250], 'network policy')
    need(b'noindex' in studio[:1500] and version.encode() in studio,'Studio privacy and version')
    page_map = {f:Page(WEB/f) for f in PAGES+['studio.html']}
    urls=[]
    for f, page in page_map.items():
        for kind,t in page.tags:
            link = t.get('href') or t.get('src')
            if not link:
                continue
            url=urlsplit(link)
            if url.scheme or url.netloc:
                need(url.scheme=='https' and kind in ('a','link') and (kind=='a' or t.get('rel')=='canonical'), link)
                continue
            dest=(WEB/(url.path or f)).resolve()
            need(dest.is_relative_to(WEB) and dest.is_file(), link)
            if url.fragment:
                target=page_map[dest.name]
                need(any(url.fragment in (a.get('id'),a.get('data-tab')) for _,a in target.tags), link)
        if f=='studio.html':
            continue
        url=BASE+('' if f=='index.html' else f)
        urls.append(url)
        need(page.select('link','rel','canonical','href')==url, 'canonical')
        need(page.select('meta','property','og:url')==url, 'social URL')
        need(page.select('meta','property','og:image')==BASE+'og.png', 'social image')
        need(page.select('meta','name','twitter:card')=='summary_large_image','Twitter card')
        need(sum(k=='h1' for k,_ in page.tags)==1, 'heading')
        html=(WEB/f).read_text(encoding='utf-8')
        need('noindex' not in html.lower() and 'private software review' not in html.lower(),f)
        graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',html).group(1))['@graph']
        need(graph[0]['url']==url and graph[0]['description']==page.select('meta','name','description'), 'page metadata')
        author=graph[1]['author']
        need(author=={'@type':'Person','name':'Koray Öner','url':'https://korayoner.dev/'}, 'author metadata')
        need(sum(k=='a' and 'author' in t.get('rel','').split() and t.get('href')==author['url']
                 for k,t in page.tags)==1, f+' author link')
        need(graph[1]['softwareVersion']==version and graph[2]['codeRepository']==graph[1]['sameAs'], 'source metadata')
    locs=[n.text for n in ET.parse(WEB/'sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
    need(locs==urls and BASE+'sitemap.xml' in (WEB/'robots.txt').read_text(encoding='utf-8'),'sitemap')
    need(struct.unpack('>II',(WEB/'og.png').read_bytes()[16:24])==(1200,630),'card dimensions')
    for name in ('LICENSE','NOTICE'):
        need((WEB/name).read_bytes()==(WEB/(name+'.txt')).read_bytes(), 'legal copy mismatch')
    need('noindex' in (WEB/'404.html').read_text(encoding='utf-8'), 'error page indexing')
    for path in [ROOT/'README.md', WEB/'guide.html']:
        text = path.read_text(encoding='utf-8')
        for name in ['SHA256SUMS', f'CohortFold-Source-{version}.zip', f'CohortFold-Web-{version}.zip']:
            need(name in text, f'missing release artifact in {path.name}')
        need('https://github.com/onerkoray/CohortFold/releases' in text, 'release catalogue')
    command(*py, 'engine/scripts/supply_chain.py')
    command(*py, 'scripts/test_archives.py')
    subprocess.run(['node','tests/studio/unit.mjs'], cwd=ROOT/'engine', check=True)
    for file in (WEB/'studio.html', ROOT/'engine/dist/ZeroLeak-Offline.html'):
        worker, = re.findall(rb'const WORKER_BASE64="([A-Za-z0-9+/=]+)"', file.read_bytes())
        wasm, = re.findall(rb'const WASM_BASE64="([A-Za-z0-9+/=]+)"', base64.b64decode(worker, validate=True))
        need(base64.b64decode(wasm, validate=True) == (ROOT/'engine/dist/zeroleak_wasm.wasm').read_bytes(),
             'embedded WASM mismatch')
    for path in (ROOT/'NOTICE', ROOT/'SECURITY.md', ROOT/'engine/studio/README-STUDIO.md',
                 ROOT/'engine/dist/studio/index.html', WEB/'NOTICE'):
        need(version in path.read_text(encoding='utf-8'), f'stale release label in {path.name}')
    config=json.loads((WEB/'vercel.json').read_text(encoding='utf-8'))
    headers=config['headers']
    index,alias=config['redirects']
    need(index==dict(source='/index.html',destination=BASE,permanent=True),'canonical index')
    need(alias==dict(source='/:path*',destination=BASE+':path*',permanent=True,
                     has=[dict(type='host',value='cohortfold.vercel.app')]),'canonical host')
    rules={h["source"]:{x["key"]:x["value"] for x in h["headers"]} for h in headers}
    need('X-Robots-Tag' not in rules['/(.*)'] and 'noindex' in rules['/studio.html']['X-Robots-Tag'], 'index settings')
    need("frame-ancestors 'none'" in rules['/(.*)']['Content-Security-Policy'], 'framing policy')
    static=(WEB/'_headers').read_text(encoding='utf-8')
    need(static.count('X-Robots-Tag')==1 and '/studio.html\n  X-Robots-Tag: noindex' in static,'static headers')
    for f in [ROOT/'brand/logo.svg' ,ROOT/'brand/history.svg',WEB/'favicon.svg']:
        ET.parse(f)
    for f in ROOT.rglob('*.md'):
        if any(x in f.parts for x in ['.git','node_modules','target','third-party-notices']):
            continue
        for path in re.findall(r'\]\(([^()\n# ]+)', f.read_text('utf8')):
            if not urlsplit(path).scheme:
                need((f.parent/path).is_file(),f'{f.name} {path}')
    print('PASS candidate, local links, CSP, regenerated Studio and search metadata')


if __name__ == '__main__':
    check()
