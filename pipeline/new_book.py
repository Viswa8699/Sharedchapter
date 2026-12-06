"""Set up a new book from a Standard Ebooks repository: metadata, chapter list and English text.

python pipeline/new_book.py --repo mary-shelley_frankenstein [--slug frankenstein]

Writes books/<slug>/book.json (English metadata; Tamil fields are filled after translation),
books/<slug>/en/chapter-NN.txt and books/<slug>/work/chapter-NN.json (English sentences, no Tamil yet).
Prints the chapter numbers as JSON on the last line, and writes them to $GITHUB_OUTPUT when set.
"""
import argparse, hashlib, html, json, os, re, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True, help="Standard Ebooks repo name, e.g. mary-shelley_frankenstein")
ap.add_argument("--slug", default="")
a = ap.parse_args()
repo = a.repo.strip().rstrip("/").split("/")[-1]
RAW = f"https://raw.githubusercontent.com/standardebooks/{repo}/master/src/epub"


def get(url):
    return urllib.request.urlopen(url, timeout=60).read().decode("utf-8")


clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()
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
            "Memoir": "நினைவுக் குறிப்புகள்", "Travel": "பயணம்", "Fiction": "புனைவு"}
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


os.makedirs(f"books/{slug}/en", exist_ok=True)
os.makedirs(f"books/{slug}/work", exist_ok=True)
chapters = []
for f in files:
    src = get(f"{RAW}/{f}")
    body = re.search(r"<body[^>]*>(.*)</body>", src, re.S).group(1)
    t = re.search(r'<(p|h\d|span)\b[^>]*epub:type="(?:[^"]*\s)?title(?:\s[^"]*)?"[^>]*>(.*?)</\1>', body, re.S)
    head_title = clean(re.search(r"<title>(.*?)</title>", src, re.S).group(1))
    ch_title = clean(t.group(2)) if t else head_title
    body = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", "", body, flags=re.S)
    body = re.sub(r"<hgroup[^>]*>.*?</hgroup>", "", body, flags=re.S)
    body = re.sub(r'<p\b[^>]*epub:type="(?:[^"]*\s)?(?:title|subtitle|z3998:subtitle|ordinal|z3998:ordinal)(?:\s[^"]*)?"[^>]*>.*?</p>', "", body, flags=re.S)
    paras = [p for p in (clean(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)) if p]
    if len(paras) < 3:          # part title pages and the like
        continue
    n = len(chapters) + 1
    chapters.append(n)
    open(f"books/{slug}/en/chapter-{n:02d}.txt", "w", encoding="utf-8").write(ch_title + "\n\n" + "\n\n".join(paras) + "\n")
    work = {"title_en": ch_title, "title_ta": "", "model": "", "source": f, "complete": True,
            "paras": [[{"en": s, "ta": ""} for s in sentences(p)] for p in paras]}
    json.dump(work, open(f"books/{slug}/work/chapter-{n:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"chapter {n}: {f} '{ch_title}' {len(paras)} paragraphs, {sum(len(p.split()) for p in paras)} words")

bj = f"books/{slug}/book.json"
book = json.load(open(bj, encoding="utf-8")) if os.path.exists(bj) else {}
book.update({k: v for k, v in {
    "slug": slug, "title_en": title, "author_en": author, "about_en": desc, "genres_en": genres,
    "source": f"https://github.com/standardebooks/{repo}", "repo": repo}.items()})
for k, v in {"title_ta": "", "author_ta": "", "about": "", "genre": genre_ta, "year": "", "colors": colors,
             "motif": motif, "youtube": ""}.items():
    book.setdefault(k, v)
json.dump(book, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{slug}: '{title}' by {author}, {len(chapters)} chapters, genres {genres}")
print(json.dumps(chapters))
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        out.write(f"slug={slug}\nchapters={json.dumps(chapters)}\n")
