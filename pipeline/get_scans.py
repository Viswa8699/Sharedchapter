"""Takes the scanned books named in queue/scans.txt out of Tamil Wikisource's public dump: scans/<name>.json.xz, {page: [proofreading level, wikitext]}.
Run by get-scans.yml, which keeps them on the branch "scans"; pipeline/scan_book.py makes books of them."""
import bz2, collections, json, lzma, os, re, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__))
from find_books import get

want = {x.strip() for x in open("queue/scans.txt", encoding="utf-8") if x.strip()}; os.makedirs("scans", exist_ok=True)
with get("https://dumps.wikimedia.org/tawikisource/latest/tawikisource-latest-pages-articles.xml.bz2", 300) as r, open("/tmp/d.bz2", "wb") as f:
    while b := r.read(1 << 20): f.write(b)
pages, title, ns = collections.defaultdict(dict), "", ""
for _, el in ET.iterparse(bz2.open("/tmp/d.bz2")):
    tag = el.tag.rsplit("}", 1)[-1]
    if tag == "title": title = el.text or ""
    elif tag == "ns": ns = el.text
    elif tag == "text":
        t, name = el.text or "", title.partition(":")[2]; book, _, n = name.rpartition("/")
        if ns == "250" and book in want and n.isdigit(): q = re.search(r'pagequality level="(\d)"', t); pages[book][int(n)] = [int(q[1]) if q else 1, t]
        elif ns == "252" and name in want: pages[name][0] = [0, t]
    elif tag == "page": el.clear()
for b, p in pages.items():
    with lzma.open(f"scans/{b.replace('/', '_')}.json.xz", "wt", encoding="utf-8") as f: json.dump(p, f, ensure_ascii=False)
print(len(pages), "of", len(want), "books")
