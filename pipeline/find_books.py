"""Looks through open book sources for Tamil books we do not have yet; imports nothing. Writes queue/found/*.json.

  wikisource.json  every scanned book of Tamil Wikisource (from Wikimedia's own dump, one download instead of thousands of
                   requests): author, year, categories, pages by proofreading level, and how many of its words no proofread book has
  gutenberg.json   Tamil books of Project Gutenberg      madurai.html  Project Madurai's own list
  archive.json     Tamil texts of the Internet Archive that carry a free licence or the public-domain mark
  storyweaver.json how many openly licensed Tamil children's stories StoryWeaver has
Run by find-books.yml. Each site's robots.txt is asked first."""
import bz2, collections, csv, glob, io, json, os, re, sys, time, urllib.parse, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET

UA = "SharedChapterBot/1.0 (https://sharedchapter.org; free Tamil reading)"
OUT = "queue/found"
WORD = re.compile(r"[\u0B80-\u0BFF]{3,}")


def get(url, timeout=120):
    u = urllib.parse.urlsplit(url); rp = urllib.robotparser.RobotFileParser()
    try: rp.parse(urllib.request.urlopen(urllib.request.Request(f"{u.scheme}://{u.netloc}/robots.txt", headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403): raise RuntimeError("robots.txt is closed to us")
        rp.parse([])
    if not rp.can_fetch(UA, url): raise RuntimeError("robots.txt does not allow " + url)
    time.sleep(1.5)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def plain(t):
    t = re.sub(r"<noinclude>.*?</noinclude>|<!--.*?-->|<ref[^>]*>.*?</ref>|<ref[^>]*/>", " ", t, flags=re.S)
    for _ in range(3): t = re.sub(r"\{\{[^{}|]*\|?([^{}]*)\}\}", r" \1 ", t)
    return re.sub(r"<[^>]+>|\[\[(?:[^\]|]*\|)?|\]\]|'{2,}", " ", t)


def wikisource():
    pages, index, used = collections.defaultdict(dict), {}, collections.defaultdict(set)
    with get("https://dumps.wikimedia.org/tawikisource/latest/tawikisource-latest-pages-articles.xml.bz2", 300) as r, open("/tmp/d.bz2", "wb") as f:
        while b := r.read(1 << 20): f.write(b)
    print("dump", os.path.getsize("/tmp/d.bz2") >> 20, "MB", flush=True)
    title = ns = None
    for _, el in ET.iterparse(bz2.open("/tmp/d.bz2")):
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "title": title = el.text or ""
        elif tag == "ns": ns = el.text
        elif tag == "text":
            t = el.text or ""
            if ns == "250":
                book, _, n = title.partition(":")[2].rpartition("/"); q = re.search(r'pagequality level="(\d)"', t)
                if n.isdigit(): pages[book][int(n)] = (int(q[1]) if q else 1, plain(t))
            elif ns == "252":
                g = lambda *k: next((m[1].strip()[:200] for x in k if (m := re.search(r"\|\s*" + x + r"\s*=([^\n]*)", t)) and m[1].strip()), "")
                index[title.partition(":")[2]] = {"title": g("Title"), "author": g("Author"), "year": g("Year"), "publisher": g("Publisher"), "progress": g("Progress"),
                                                  "cats": re.findall(r"\[\[(?:பகுப்பு|Category):([^\]|]+)", t), "raw": "" if "Author" in t else t[:300]}
            elif ns == "0":
                for m in re.finditer(r'<pages\s[^>]*index\s*=\s*"?([^"/>]+?\.(?:pdf|djvu))', t): used[m[1].strip().replace("_", " ")].add(title.split("/")[0])
        elif tag == "page": el.clear()
    print(len(index), "indexes", len(pages), "scans", flush=True)
    owner = {}   # word -> the one proofread book that has it, or True for several
    def add(words, who):
        for w in words: owner[w] = who if owner.get(w, who) == who else True
    for f in glob.glob("books/*/ta/*.md"):
        b = f.split("/")[1]
        if json.load(open(f"books/{b}/book.json", encoding="utf-8")).get("original_ta"): add(set(WORD.findall(open(f, encoding="utf-8").read())), "site/" + b)
    for b, ps in pages.items(): add({w for q, t in ps.values() if q >= 3 for w in WORD.findall(t)}, b)
    print(len(owner), "words known", flush=True)
    out = {}
    for b in set(index) | set(pages):
        ps = pages.get(b, {}); lv = collections.Counter(q for q, _ in ps.values()); words = [w for q, t in ps.values() if q for w in WORD.findall(t)]
        txt = " ".join(t for q, t in ps.values() if q); new = sum(owner.get(w, b) == b for w in words); mid = sorted(ps)[len(ps) // 2] if ps else None
        out[b] = dict(index.get(b, {}), pages=len(ps), levels=dict(lv), words=len(words), unknown=round(100 * new / max(1, len(words)), 1), works=sorted(used.get(b, [])),
                      broken=round(10000 * len(re.findall(r"(?<![\u0B80-\u0BFF])[\u0BBE-\u0BCD]|[\u0BBE-\u0BCC]{2,}|[A-Za-z]", txt)) / max(1, len(txt)), 1),
                      sample=re.sub(r"\s+", " ", ps[mid][1])[:500] if mid else "")
    return out


def gutenberg():
    rows = csv.DictReader(io.TextIOWrapper(get("https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"), "utf-8"))
    return [r for r in rows if "ta" in re.split(r"[;\s]+", r["Language"])]


def archive():
    out = []
    for lic in ("creativecommons", "publicdomain"):
        q = f"mediatype:texts AND (language:tam OR language:Tamil) AND licenseurl:*{lic}*"
        for page in range(1, 6):
            d = json.load(get("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([("q", q), ("rows", 1000), ("page", page), ("output", "json")] + [("fl[]", x) for x in ("identifier", "title", "creator", "licenseurl", "date", "uploader", "collection", "downloads")])))["response"]
            out += d["docs"]; print("archive", lic, d["numFound"], flush=True)
            if page * 1000 >= d["numFound"]: break
    return list({x["identifier"]: x for x in out}.values())


def storyweaver():
    d = json.load(get("https://storyweaver.org.in/api/v1/books-search?" + urllib.parse.urlencode([("page", 1), ("per_page", 24), ("languages[]", "Tamil"), ("sort", "Most Read")])))
    return {"meta": d.get("metadata"), "first": d.get("data", [])[:24]}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("gutenberg", gutenberg), ("archive", archive), ("storyweaver", storyweaver), ("madurai", None), ("wikisource", wikisource)):
        if len(sys.argv) > 1 and name not in sys.argv[1:]: continue
        try:
            if fn is None: open(f"{OUT}/madurai.html", "wb").write(get("https://www.projectmadurai.org/pmworks.html").read()); print("madurai ok", flush=True); continue
            o = fn(); json.dump(o, open(f"{OUT}/{name}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True); print(name, len(o), flush=True)
        except Exception as e: print(name, "FAILED:", type(e).__name__, e, flush=True)
