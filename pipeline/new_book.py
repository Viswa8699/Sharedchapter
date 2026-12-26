"""Set up a new book from a Standard Ebooks repository: metadata, chapter list and English text.

python pipeline/new_book.py --repo mary-shelley_frankenstein [--slug frankenstein]

Writes books/<slug>/book.json (English metadata; Tamil fields are filled after translation),
books/<slug>/en/chapter-NN.txt and books/<slug>/work/chapter-NN.json (English sentences, no Tamil yet).
Prints the chapter numbers as JSON on the last line, and writes them to $GITHUB_OUTPUT when set.
"""
import argparse, hashlib, html, json, os, re, time, urllib.error, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True, help="Standard Ebooks repo name, e.g. mary-shelley_frankenstein")
ap.add_argument("--slug", default="")
ap.add_argument("--author", default="", help="override the author name (e.g. a pen name)")
ap.add_argument("--only", default="", help="comma-separated parts of file names to keep, e.g. on-the-shortness-of-life")
ap.add_argument("--title", default="", help="override the English book title")
ap.add_argument("--chapter-re", default="", help="for a plain-text source: regex for a chapter heading line (group 'title' = its title)")
ap.add_argument("--drop-re", default="", help="for a plain-text source: regex for lines to drop (running heads etc.)")
ap.add_argument("--source-url", default="", help="for a plain-text source: where the text came from")
ap.add_argument("--titles", default="", help="chapter titles in order, separated by |, to replace the ones found")
ap.add_argument("--genre", default="", help="English genre for Gutenberg books, e.g. Self-Help")
a = ap.parse_args()
repo = a.repo.strip().rstrip("/").split("/")[-1]
RAW = f"https://raw.githubusercontent.com/standardebooks/{repo}/master/src/epub"
# A Project Gutenberg book: "gutenberg:1570", "1570" or a gutenberg.org link
gm = re.fullmatch(r"(?:gutenberg:|pg)?(\d+)", repo) or re.search(r"gutenberg\.org/(?:ebooks|cache/epub|files)/(\d+)", a.repo)
GUT = gm.group(1) if gm else None
TXT = a.repo.strip()[5:] if a.repo.strip().startswith("file:") else None   # e.g. file:sources/book.txt (OCR text)


def get(url):
    for k in range(6):                       # both sites answer 503 now and then
        try:
            return urllib.request.urlopen(url, timeout=60).read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == 5: raise
        except urllib.error.URLError:
            if k == 5: raise
        time.sleep(10 * (k + 1))


clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()
if TXT:
    opf = (f'<dc:title id="title">{html.escape(a.title)}</dc:title><dc:creator id="author">{html.escape(a.author)}</dc:creator>'
           + (f'<meta property="schema:genre">{a.genre}</meta>' if a.genre else ""))
    repo = "text-" + os.path.splitext(os.path.basename(TXT))[0]
elif GUT:
    ghtml = get(f"https://www.gutenberg.org/cache/epub/{GUT}/pg{GUT}-images.html")
    gmeta = lambda n: (re.findall(r'<meta name="%s" content="([^"]*)"' % n, ghtml, re.I) or [""])[0]
    gtitle = html.unescape(gmeta("dc.title")) or clean(re.search(r"<title>(.*?)</title>", ghtml, re.S).group(1)).split("|")[0]
    gauthor = a.author or html.unescape(gmeta("dc.creator"))
    gauthor = re.sub(r",\s*\d{4}.*$", "", gauthor)
    if "," in gauthor and not a.author:
        last, first = [x.strip() for x in gauthor.split(",", 1)]; gauthor = f"{first} {last}"
    gsub = html.unescape(gmeta("dcterms.subject") or gmeta("dc.subject"))
    opf = (f'<dc:title id="title">{html.escape(gtitle)}</dc:title><dc:creator id="author">{html.escape(gauthor)}</dc:creator>'
           f'<meta property="se:long-description">{html.escape(gsub)}</meta>'
           + (f'<meta property="schema:genre">{a.genre}</meta>' if a.genre else ""))
    repo = f"gutenberg-{GUT}"
else:
    opf = get(f"{RAW}/content.opf")
meta = lambda pat: [clean(m) for m in re.findall(pat, opf, re.S)]
title = (meta(r'<dc:title id="title">(.*?)</dc:title>') or meta(r"<dc:title[^>]*>(.*?)</dc:title>"))[0]
author = (meta(r'<dc:creator id="author">(.*?)</dc:creator>') or meta(r"<dc:creator[^>]*>(.*?)</dc:creator>") or [""])[0]
desc = (meta(r'<meta id="long-description" property="se:long-description"[^>]*>(.*?)</meta>')
        or meta(r'property="se:long-description"[^>]*>(.*?)</meta>') or meta(r"<dc:description[^>]*>(.*?)</dc:description>") or [""])[0]
desc = clean(html.unescape(desc))
genres = meta(r'<meta property="schema:genre">(.*?)</meta>')
slug = a.slug or re.sub(r"[^a-z0-9]+", "-", repo.split("_", 1)[-1].lower()).strip("-")

GENRE_TA = {"Mystery": "மர்மம்", "Adventure": "சாகசம்", "Horror": "திகில்", "Science Fiction": "அறிவியல் புனைவு",
            "Romance": "காதல்", "Fantasy": "கற்பனை", "Satire": "நையாண்டி", "Philosophy": "தத்துவம்",
            "Children’s": "சிறுவர் கதைகள்", "Children's": "சிறுவர் கதைகள்", "Shorts": "சிறுகதைகள்",
            "Spirituality": "ஆன்மிகம்", "Humor": "நகைச்சுவை", "Drama": "நாடகம்", "Poetry": "கவிதை",
            "Memoir": "நினைவுக் குறிப்புகள்", "Self-Help": "சுய முன்னேற்றம்", "Travel": "பயணம்", "Fiction": "புனைவு"}
genre_ta = next((GENRE_TA[g] for g in genres if g in GENRE_TA and g != "Fiction"), GENRE_TA.get(genres[0] if genres else "", "புனைவு"))
MOTIF = {"Horror": "bat", "Mystery": "moon", "Adventure": "moon"}
motif = next((MOTIF[g] for g in genres if g in MOTIF), "circles")
PALETTES = [["#1b2a4a", "#e2b05a"], ["#2a1b3d", "#c86b85"], ["#13322b", "#7fd1a8"], ["#3a1f1a", "#f0a35e"],
            ["#1d2b3a", "#6fb3e0"], ["#2d2a1b", "#e0cf6f"], ["#2a1420", "#e06f8b"], ["#16262e", "#9ad0c2"]]
colors = PALETTES[int(hashlib.md5(slug.encode()).hexdigest(), 16) % len(PALETTES)]

SKIP = {"titlepage", "imprint", "colophon", "uncopyright", "halftitlepage", "dedication", "epigraph", "endnotes",
        "toc", "loi", "lot", "glossary", "acknowledgments", "copyright", "frontispiece", "introduction", "foreword",
        "translators-preface", "editors-preface", "dramatis-personae", "bibliography", "index", "afterword"}
manifest = dict(re.findall(r'<item href="([^"]+)" id="([^"]+)"', opf))
manifest = {v: k for k, v in manifest.items()}
spine = [manifest[i] for i in re.findall(r'<itemref idref="([^"]+)"', opf) if i in manifest]
files = [h for h in spine if h.startswith("text/") and os.path.splitext(os.path.basename(h))[0] not in SKIP]
if a.only:
    files = [h for h in files if any(k.strip() and k.strip() in h for k in a.only.split(","))]
if a.title:
    title = a.title
if a.author:
    author = a.author

ABBR = {"Mr", "Mrs", "Dr", "St", "Mt", "No", "Col", "Gen", "Capt", "Sir", "Lt", "Sgt", "Messrs", "Rev", "Prof"}


def sentences(p):
    out, start = [], 0
    for mm in re.finditer(r"[.!?][\"'’”]*(?=\s+[\"'‘“A-Z])", p):
        w = re.findall(r"(\w+)\.$", p[start:mm.start() + 1])
        if w and w[0] in ABBR:
            continue
        out.append(p[start:mm.end()].strip()); start = mm.end()
    out.append(p[start:].strip())
    return [x for x in out if x]


def gutenberg_parts():
    """Split a Gutenberg HTML book into (title, body-html) pieces at its chapter headings."""
    b = re.search(r"<body[^>]*>(.*)</body>", ghtml, re.S).group(1)
    b = re.sub(r'<section[^>]*id="pg-(?:header|footer)".*?</section>', "", b, flags=re.S)
    b = re.sub(r'<div[^>]*id="pg-(?:header|footer)".*?</div>', "", b, flags=re.S)
    st = re.search(r"\*\*\* ?START OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", b, re.S)
    if st: b = b[st.end():]
    en = re.search(r"\*\*\* ?END OF (?:THE|THIS) PROJECT GUTENBERG", b)
    if en: b = b[:en.start()]
    # printed page numbers, footnote numbers and illustration notes are not part of the text
    b = re.sub(r'<(span|a|div)\b[^>]*class="[^"]*(?:pagenum|pageno|pagebreak|page-?number)[^"]*"[^>]*>.*?</\1>', "", b, flags=re.S | re.I)
    b = re.sub(r"\[(?:Pg|Page|p\.) ?[0-9ivxlc]+\]", "", b, flags=re.I)
    def parts_at(lvl):
        cuts = list(re.finditer(rf"<h{lvl}[^>]*>(.*?)</h{lvl}>", b, re.S))
        out = []
        for i, m in enumerate(cuts):
            end = cuts[i + 1].start() if i + 1 < len(cuts) else len(b)
            t = clean(re.sub(r"<br\s*/?>|</span>", " ", m.group(1)))
            t = re.sub(r"^p\. ?[0-9ivxlc]+\s*(?=[A-Z])", "", t)
            t = re.sub(r"(?i)^chapter\s+[0-9ivxlc]+\b\s*[.:—–-]*\s*(?=\S)", "", t).strip(); t = re.sub(r"\s+([.,])", r"\1", t).rstrip(".")      # "CHAPTER I. START IN LIFE" -> "START IN LIFE"
            t = re.sub(r"\s*ToC$", "", t)
            rest = b[m.end():end]
            sec = re.match(r"(?i)(section \d+)\.\s+(?=\S.{40})", t)          # the heading holds the first sentence too
            if sec:
                first, t = html.escape(t[sec.end():]), sec[1]
                p1 = re.match(r"\s*(?:</?div[^>]*>\s*)*<p[^>]*>\s*(?=[a-z])", rest)          # printed as a heading, but the sentence runs on
                rest = f"<p>{first} " + rest[p1.end():] if p1 else f"<p>{first}.</p>" + rest
            if re.fullmatch(r"(?i)(chapter\s+)?[0-9ivxlc]+", t):      # a bare number: the real title is the next small heading
                n2 = re.match(r'(?:\s|<br\s*/?>|</?div[^>]*>|<a [^>]*>\s*</a>)*<(h[2-6]|p)\b([^>]*)>(.*?)</\1>', rest, re.S)
                if n2 and (n2.group(1) != "p" or "center" in n2.group(2)) and 0 < len(clean(n2.group(3))) < 120:
                    t, rest = clean(re.sub(r"<br\s*/?>", " ", n2.group(3))).rstrip("."), rest[n2.end():]
            if re.fullmatch(r"(?i)(contents|table of contents|index|footnotes|bibliography|preface|(editor.s |translator.s )?preface|introduction|introductory note|introduction and analysis|persons of the dialogue|notes and references|publisher.s note|list of illustrations|foreword|transcriber.s notes?:?|pronunciation|table of reference|abbreviations in .*|glossary of .*|remarks on the illustrations.*|partial list of contributors|by [a-z. ]+)\.?", t):
                continue
            out.append((t, rest))
        return out

    def words(h):
        return len(re.sub(r"<[^>]+>", " ", h).split())

    # Books put their chapter headings at different levels (h1 in some, h3 in others), and front matter
    # often uses the other levels. Use the level that yields the most real chapters (>= 300 words each).
    best, best_score = [], 0
    # --chapter-re h2 forces a level (stories in h2 whose numbered parts are in h3).
    forced = re.fullmatch(r"h([1-4])", a.chapter_re or "")
    for lvl in ((forced[1],) if forced else ("1", "2", "3", "4")):
        parts = parts_at(lvl)
        score = sum(words(h) >= 300 for _, h in parts)
        if score > best_score:
            best, best_score = parts, score
    # Drop tiny pieces (title pages, epigraphs) when there are real chapters.
    big = [(t, h) for t, h in best if words(h) >= (15 if re.match(r"(?i)section \d", t) else 100)]
    return big or best


def text_parts():
    """Split a plain (OCR) text into chapters: drop running heads and page numbers, mend hyphenation and page breaks."""
    chre, drop = re.compile(a.chapter_re), re.compile(a.drop_re) if a.drop_re else None
    lines = [re.sub(r"\s+", " ", x).strip() for x in open(TXT, encoding="utf-8", errors="replace").read().splitlines()]
    out, cur, block = [], None, []

    def flush():
        if block and cur is not None:
            t = ""
            for x in block:
                t = t[:-1] + x if t.endswith("-") and x[:1].islower() else (t + " " + x if t else x)
            t = re.sub(r"\s+([,.;:!?])", r"\1", t).strip()
            paras = cur[1]
            if paras and not re.search(r"[.!?:\"”’')—]$", paras[-1]) and t[:1].islower():
                paras[-1] = paras[-1][:-1] + t if paras[-1].endswith("-") else paras[-1] + " " + t   # cut by a page break
            elif t:
                paras.append(t)
        block.clear()

    for x in lines:
        m = chre.fullmatch(x)
        if m:
            flush()
            t = (m.groupdict().get("title") or x).strip(" .")
            if cur and cur[0] == t and not cur[1]:
                continue                       # the same heading printed twice
            cur = [t, []]; out.append(cur); continue
        if not x or (drop and drop.fullmatch(x)) or re.fullmatch(r"[—\-–•·* ]*[0-9ivxlcIVXLC]{1,5}[—\-–• ]*", x):
            if not x: flush()
            continue
        block.append(x)
    flush()
    return [(t, "".join(f"<p>{html.escape(p_)}</p>" for p_ in ps)) for t, ps in out]


def under_100(items):
    """File names have two digits: in a book of very many short chapters join neighbours, the second title kept inside the text."""
    size = lambda h: len(re.sub(r"<[^>]+>", " ", h).split())
    items = [(t, h, 1) for t, h in items]
    while len(items) > 99:
        i = min((i for i in range(len(items) - 1) if items[i][2] + items[i + 1][2] == 2), key=lambda i: size(items[i][1]) + size(items[i + 1][1]))
        (t, h, _), (t2, h2, _) = items[i:i + 2]
        items[i:i + 2] = [(t, h + f"<p>{html.escape(t2)}</p>" + h2, 2)]
    return [(t, h) for t, h, _ in items]


os.makedirs(f"books/{slug}/en", exist_ok=True)
os.makedirs(f"books/{slug}/work", exist_ok=True)
chapters = []
items = text_parts() if TXT else under_100(gutenberg_parts()) if GUT else files
for f in items:
    if TXT or GUT:
        ch_title, body = f
        f = f"{TXT or 'gutenberg ' + GUT}: {ch_title}"
    else:
        src = get(f"{RAW}/{f}")
        body = re.search(r"<body[^>]*>(.*)</body>", src, re.S).group(1)
        t = re.search(r'<(p|h\d|span)\b[^>]*epub:type="(?:[^"]*\s)?title(?:\s[^"]*)?"[^>]*>(.*?)</\1>', body, re.S)
        head_title = clean(re.search(r"<title>(.*?)</title>", src, re.S).group(1))
        ch_title = clean(t.group(2)) if t else head_title
    body = re.sub(r'<a[^>]*epub:type="noteref"[^>]*>.*?</a>', "", body, flags=re.S)   # footnote numbers
    ch_title = re.sub(r"(?<=[A-Za-z])\d+$", "", ch_title)
    body = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", "", body, flags=re.S)
    body = re.sub(r"<hgroup[^>]*>.*?</hgroup>", "", body, flags=re.S)
    body = re.sub(r'<p\b[^>]*epub:type="(?:[^"]*\s)?(?:title|subtitle|z3998:subtitle|ordinal|z3998:ordinal)(?:\s[^"]*)?"[^>]*>.*?</p>', "", body, flags=re.S)
    paras = [p for p in (clean(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)) if p]
    if GUT:
        paras = [p for p in (re.sub(r"\s*(?:\[(?:\d+[a-z]?|[A-Z*†])\]|\{\d+\})|(?<=[a-z][.,;:!?])\d+(?=\s|$)", "", p).strip() for p in paras if not re.match(r"Note -->|\d+ \(return\)|\d+ \(|\{\d+\}|\[(?:\d+[a-z]?|[A-Z*†])\]|Footnote|\[Illustration", p)) if p]
        if not chapters and any(re.match(r"By\b|CONTENTS$", p) for p in [ch_title] + paras[:10]):   # title page / contents before the first chapter
            k = next((i for i, p in enumerate(paras) if len(p.split()) > 25), 0)
            paras = paras[k:]
    if len(paras) < 3 and sum(len(p.split()) for p in paras) < (30 if TXT or GUT else 45):          # part title pages and the like
        continue
    n = len(chapters) + 1
    chapters.append(n)
    if a.titles and n <= len(a.titles.split("|")):
        ch_title = a.titles.split("|")[n - 1].strip()
    open(f"books/{slug}/en/chapter-{n:02d}.txt", "w", encoding="utf-8").write(ch_title + "\n\n" + "\n\n".join(paras) + "\n")
    work = {"title_en": ch_title, "title_ta": "", "model": "", "source": f, "complete": True,
            "paras": [[{"en": s, "ta": ""} for s in sentences(p)] for p in paras]}
    json.dump(work, open(f"books/{slug}/work/chapter-{n:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"chapter {n}: {f} '{ch_title}' {len(paras)} paragraphs, {sum(len(p.split()) for p in paras)} words")

bj = f"books/{slug}/book.json"
book = json.load(open(bj, encoding="utf-8")) if os.path.exists(bj) else {}
book.update({k: v for k, v in {
    "slug": slug, "title_en": title, "author_en": author, "about_en": desc, "genres_en": genres,
    "source": a.source_url if TXT else f"https://www.gutenberg.org/ebooks/{GUT}" if GUT else f"https://github.com/standardebooks/{repo}", "repo": repo}.items()})
for k, v in {"title_ta": "", "author_ta": "", "about": "", "genre": genre_ta, "year": "", "colors": colors,
             "motif": motif, "youtube": ""}.items():
    book.setdefault(k, v)
json.dump(book, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{slug}: '{title}' by {author}, {len(chapters)} chapters, genres {genres}")
print(json.dumps(chapters))
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        out.write(f"slug={slug}\nchapters={json.dumps(chapters)}\n")
