"""Import a public-domain Tamil book from Tamil Wikisource (ta.wikisource.org) — no translation needed.

  python pipeline/tamil_book.py --list "பொன்னியின் செல்வன்"            # show how the book is laid out
  python pipeline/tamil_book.py --page "பார்த்திபன் கனவு" --slug parthiban-kanavu \
         --title "பார்த்திபன் கனவு" --author "கல்கி" --genre "வரலாற்றுப் புதினம்" --year 1942

Chapters are the book page's sub-pages, in the order the book page links them. A sub-page that is itself a
list of chapters (a "part") is opened and its chapters taken in turn. Wikisource asks bots to go slowly and
to say who they are, so every request waits a second and carries a User-Agent with the site address.
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request
from bs4 import BeautifulSoup

API = "https://ta.wikisource.org/w/api.php"
UA = "SharedChapterBot/1.0 (https://sharedchapter.org; imports public-domain Tamil books for free reading)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DROP = ["ws-noexport", "wst-header", "header_template", "ws-header", "navbox", "reference", "references", "mw-editsection",
        "noprint", "licenseContainer", "mw-heading", "ws-pagenum", "pagenum", "mw-references-wrap", "catlinks", "ws-summary"]


def api(**p):
    p.update(format="json", formatversion=2, maxlag=5)
    url = API + "?" + urllib.parse.urlencode(p)
    for i in range(8):
        try:
            time.sleep(1.0)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                j = json.load(r)
            if j.get("error", {}).get("code") == "maxlag":
                time.sleep(5 * (i + 1)); continue
            return j
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(int(e.headers.get("retry-after") or 10) + 5 * i); continue
            raise
    raise SystemExit("Wikisource kept refusing: " + url)


def parse(title):
    j = api(action="parse", page=title, prop="text|displaytitle", redirects=1)
    if "error" in j:
        raise SystemExit(f"{title}: {j['error'].get('info')}")
    return j["parse"]["title"], BeautifulSoup(j["parse"]["text"], "html.parser")


def sublinks(title, soup):
    """Links to this page's own sub-pages, in page order."""
    out, seen = [], set()
    for a in soup.select("a[href^='/wiki/']"):
        t = urllib.parse.unquote(a["href"][6:].split("#")[0]).replace("_", " ")
        if t.startswith(title + "/") and t not in seen and ":" not in t.split("/")[0]:
            seen.add(t); out.append((t, a.get_text(" ", strip=True)))
    return out


def keep_heads(soup):
    """Turn section headings into short paragraphs marked §§ (poem numbers, poets, situations)."""
    for el in soup.select(".toc,#toc,.mw-editsection"):
        el.decompose()
    for h in soup.find_all(["h2", "h3", "h4", "h5"]):
        t = re.sub(r"\s+", " ", h.get_text(" ", strip=True))
        box = h.find_parent(class_="mw-heading") or h
        q = soup.new_tag("p"); q.string = "§§" + t
        box.replace_with(q)


def paragraphs(soup):
    for el in soup.select(",".join("." + c for c in DROP) + ",table,style,script,sup.reference,.mw-empty-elt"):
        el.decompose()
    els = []
    for el in soup.find_all(["p", "div", "dd", "li"]):
        if el.name == "div" and "poem" not in (el.get("class") or []):
            continue
        if el.find_parent(["p"]) or (el.name != "div" and el.find_parent(class_="poem")):
            continue
        els.append(el)
    paras = []
    for el in reversed(els):   # innermost first, and taken out, so nested lines are not read twice
        t = el.get_text("\n" if el.name == "div" else " ", strip=False)
        el.extract()
        t = re.sub(r"[ \t\u00a0]+", " ", t)
        t = "\n".join(x.strip() for x in t.split("\n") if x.strip())
        t = re.sub(r"\[\d+\]", "", t).strip()
        if len(t) > 1 and not re.fullmatch(r"[\W\d_]+", t):
            paras.append(t)
    return paras[::-1]


def outline(title, depth=0, seen=None):
    """[(page, label, part_label)] chapters, opening part pages that are mostly links."""
    seen = seen or set()
    t, soup = parse(title)
    links = sublinks(t, soup)
    paras = paragraphs(BeautifulSoup(str(soup), "html.parser"))
    if depth > 0 and (not links or len(" ".join(paras)) > 1500):
        return None   # a real chapter
    chs = []
    for page, label in links:
        if page in seen: continue
        seen.add(page)
        sub = outline(page, depth + 1, seen) if depth < 2 else None
        if sub:
            chs += [(p, l, label if depth == 0 else part) for p, l, part in sub]
        else:
            chs.append((page, label, ""))
    return chs


def by_scan(page):
    got, cont = {}, {}
    while True:
        j = api(action="query", generator="allpages", gapprefix=page + "/", gaplimit=50, prop="revisions", rvprop="content", rvslots="main", **cont)
        for p in (j.get("query") or {}).get("pages", []):
            txt = p["revisions"][0]["slots"]["main"]["content"] if p.get("revisions") else ""
            m = re.search(r'\bfrom\s*=\s*"?(\d+)', txt)
            if m and (int(m[1]) not in got or len(p["title"]) > len(got[int(m[1])])): got[int(m[1])] = p["title"]
        cont = {k: v for k, v in (j.get("continue") or {}).items()}
        if not cont: break
        time.sleep(1)
    return [(got[k], got[k].split("/", 1)[1], "") for k in sorted(got)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list"); ap.add_argument("--page"); ap.add_argument("--slug")
    ap.add_argument("--title", default=""); ap.add_argument("--author", default=""); ap.add_argument("--genre", default="")
    ap.add_argument("--year", default=""); ap.add_argument("--about", default=""); ap.add_argument("--only_part", default="")
    ap.add_argument("--motif", default="moon")
    ap.add_argument("--skip", default="", help="regex: leave out chapters whose label matches (e.g. a modern editor's notes)")
    ap.add_argument("--extra", default="", help="sub-pages the contents page forgot to link, comma separated; all are then sorted by name")
    a = ap.parse_args()
    if a.list and a.list.startswith("all:"):   # every sub-page there is with its size, linked from the contents or not
        for book in a.list[4:].split(";"):
            j = api(action="query", generator="allpages", gapprefix=book.strip() + "/", gaplimit=300, prop="info")
            print("ALL", book.strip(), " ; ".join(f"{p['title'].split('/', 1)[1]}={p.get('length')}{'R' if p.get('redirect') else ''}" for p in sorted(j["query"]["pages"], key=lambda p: p["title"])))
        return
    if a.list and ";" in a.list:   # quick check of several books: chapter count and parts
        for page in [x.strip() for x in a.list.split(";") if x.strip()]:
            try:
                chs = outline(page)
                parts = list(dict.fromkeys(c[2] for c in chs if c[2]))
                print(f"OK  {page}: {len(chs)} chapters" + (f"; parts: {' | '.join(parts)}" if parts else ""))
            except SystemExit as e:
                print(f"--  {page}: {e}")
        return
    if a.list:
        chs = outline(a.list)
        print(f"{a.list}: {len(chs)} chapters")
        for i, (p, l, part) in enumerate(chs, 1):
            print(f"{i:4d}  [{part}]  {l}  ->  {p}")
        return
    if a.extra == "*":   # no usable contents page: every sub-page, in the order of the scanned pages it shows
        chs = by_scan(a.page)
    else:
        chs = outline(a.page)
    if a.extra and a.extra != "*":
        have = {c[0] for c in chs}
        chs = sorted(chs + [(f"{a.page}/{x}", f"{a.page}/{x}", "") for x in a.extra.split(",") if f"{a.page}/{x}" not in have],
                     key=lambda c: [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", c[0]) if x])   # 2 before 10
    if a.only_part:
        chs = [c for c in chs if c[2] == a.only_part]
    if a.skip:
        rx = re.compile(a.skip)
        for c in chs:
            if rx.search(c[1].replace("\u200c", "")): print("left out:", c[1])
        chs = [c for c in chs if not rx.search(c[1].replace("\u200c", ""))]
    if not chs:
        raise SystemExit("no chapters found")
    bdir = os.path.join(ROOT, "books", a.slug); os.makedirs(os.path.join(bdir, "ta"), exist_ok=True)
    titles, n = {}, 0
    hf = os.path.join(ROOT, "queue", "heads.txt")   # books whose section headings matter (old poems)
    heads = set(open(hf, encoding="utf-8").read().split()) if os.path.exists(hf) else set()
    for page, label, part in chs:
        _, soup = parse(page)
        if a.slug in heads: keep_heads(soup)
        paras = paragraphs(soup)
        if sum(len(p) for p in paras) < 200:
            print("skip (too short):", page); continue
        n += 1
        name = re.sub(r"^\s*(அத்தியாயம்|அதிகாரம்)\s*[\d௦-௯]+\s*[:.\-–—]?\s*", "", label).strip() or page.split("/")[-1]
        if paras and paras[0].strip() in (label, page.split("/")[-1], name):
            paras = paras[1:]
        titles[str(n)] = name
        body = "\n\n".join(paras)
        segs = page.split("/")
        if not part and len(segs) >= 3:   # "Book/Part/Chapter": take the part from the page path
            part = segs[1]
        fm = {"book": a.slug, "chapter": n, "title_en": "", "title_ta": name, "source_page": page, "part": part}
        with open(os.path.join(bdir, "ta", f"chapter-{n:02d}.md"), "w", encoding="utf-8") as f:
            f.write("---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in fm.items()) + f"---\n\n# {name}\n\n{body}\n")
        print(f"{n:3d}  {name}  ({len(paras)} paragraphs)")
    json.dump(titles, open(os.path.join(bdir, "titles.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    first = " ".join(open(os.path.join(bdir, "ta", "chapter-01.md"), encoding="utf-8").read().split("\n\n")[2:4])[:400]
    book = {"slug": a.slug, "title_ta": a.title or a.page, "author_ta": a.author, "title_en": "", "author_en": "",
            "original_ta": True, "about": a.about or first, "genre": a.genre, "year": a.year,
            "source": "https://ta.wikisource.org/wiki/" + urllib.parse.quote(a.page.replace(" ", "_")),
            "source_name": "தமிழ் விக்கிமூலம்", "colors": ["#2a1a10", "#e2b05a"], "motif": a.motif, "youtube": ""}
    bj = os.path.join(bdir, "book.json")
    if os.path.exists(bj):
        old = json.load(open(bj, encoding="utf-8")); old.update({k: v for k, v in book.items() if k not in ("about", "youtube", "featured") or not old.get(k)}); book = old
    json.dump(book, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        open(out, "a").write(f"slug={a.slug}\nchapters={n}\n")
    print(f"done: {n} chapters -> books/{a.slug}")


if __name__ == "__main__":
    main()
