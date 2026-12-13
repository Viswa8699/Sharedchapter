"""Build the Shared Chapter static site into _site/ from books/*/book.json and books/*/ta/chapter-NN.md."""
import glob, html, json, os, re, shutil, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
SITE_URL = os.environ.get("SITE_URL", "https://viswa8699.github.io/Sharedchapter").rstrip("/")
BASE = os.environ.get("BASE_PATH", "/Sharedchapter").rstrip("/")
REPO = "https://github.com/Viswa8699/Sharedchapter"
e = html.escape

def read_chapter(path):
    s = open(path, encoding="utf-8").read()
    meta = {}
    if s.startswith("---"):
        _, fm, s = s.split("---", 2)
        for line in fm.strip().splitlines():
            k, v = line.split(":", 1)
            meta[k.strip()] = json.loads(v.strip())
    s = s.strip()
    s = re.sub(r"^# .*\n+", "", s)
    paras = [p.strip() for p in s.split("\n\n") if p.strip()]
    return meta, paras

def load_books():
    books = []
    for bj in sorted(glob.glob(os.path.join(ROOT, "books", "*", "book.json"))):
        b = json.load(open(bj, encoding="utf-8"))
        chs = []
        tp = os.path.join(os.path.dirname(bj), "titles.json")
        titles = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else {}
        for p in sorted(glob.glob(os.path.join(os.path.dirname(bj), "ta", "chapter-*.md"))):
            meta, paras = read_chapter(p)
            if meta.get("test"):
                continue
            chs.append({"n": int(meta.get("chapter", 0)), "title": titles.get(str(meta.get("chapter", 0))) or meta.get("title_ta", ""), "title_en": meta.get("title_en", ""),
                        "paras": paras, "words": sum(len(x.split()) for x in paras)})
        b["chapters"] = sorted(chs, key=lambda c: c["n"])
        if not b.get("title_ta") or not b["chapters"]:
            continue   # still being prepared
        b.setdefault("author_ta", b.get("author_en", ""))
        books.append(b)
    return books

def cover_file(b):
    """The book's own cover picture, if it has one: cover.svg (hand-drawn) or cover.jpg (painting + Tamil title)."""
    return next((f for f in ("cover.svg", "cover.jpg") if os.path.exists(os.path.join(ROOT, "books", b["slug"], f))), None)


def cover_svg(b, k=0):
    if cover_file(b):
        return f'<img src="{BASE}/books/{b["slug"]}/{cover_file(b)}" alt="{e(b["title_ta"])} அட்டைப்படம்" loading="lazy">'
    a, c = b.get("colors", ["#1c2638", "#4c8dff"])
    m = b.get("motif", "moon"); seed = [k * 977 + 13]
    def r():
        seed[0] = seed[0] * 16807 % 2147483647; return seed[0] / 2147483647
    g = ""
    if m == "moon":
        g = f'<circle cx="70" cy="30" r="16" fill="{c}"/><circle cx="76" cy="26" r="14" fill="{a}"/>' + "".join(
            f'<circle cx="{r()*100:.1f}" cy="{r()*55:.1f}" r="{.4+r()*.8:.2f}" fill="{c}" opacity=".7"/>' for _ in range(14)) + \
            '<path d="M0 78 Q25 66 50 74 T100 70 V100 H0z" fill="#000" opacity=".35"/>'
    elif m == "bat":
        g = f'<circle cx="50" cy="34" r="20" fill="{c}" opacity=".9"/><path d="M30 36 q8-8 14 0 q3-5 6-6 q3 1 6 6 q6-8 14 0 q-8 0-12 6 q-4-3-8 0 q-4-3-8 0 q-4-6-12-6z" fill="{a}"/><path d="M0 80 L15 62 L22 70 L35 50 L48 68 L60 55 L75 72 L88 60 L100 74 V100 H0z" fill="#000" opacity=".5"/>'
    else:
        g = "".join(f'<circle cx="{r()*100:.1f}" cy="{r()*70:.1f}" r="{6+r()*18:.1f}" fill="{c}" opacity="{.25+r()*.5:.2f}"/>' for _ in range(7))
    return f'<svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="100" height="100" fill="{a}"/>{g}</svg>'

def page(title, desc, path, body, extra_head="", body_class=""):
    canon = SITE_URL + path
    return f"""<!doctype html>
<html lang="ta"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="book"><meta property="og:url" content="{canon}"><meta property="og:locale" content="ta_IN">
<meta name="theme-color" content="#0a0f1c">
<link rel="icon" href="{BASE}/assets/icon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;700;800&family=Noto+Sans+Tamil:wght@400;500;700;800&family=Noto+Serif+Tamil:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}/assets/style.css">
{extra_head}
</head><body class="{body_class}" data-base="{BASE}">
{body}
<script src="{BASE}/assets/app.js" defer></script>
</body></html>"""

ICONS = {
 "home": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3 2 11h3v9h5v-6h4v6h5v-9h3z"/></svg>',
 "books": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
 "yt": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M22 8.2a3 3 0 0 0-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 0 0 2 8.2 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.8a3 3 0 0 0 2.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 0 0 2.1-2.1c.3-1.2.4-2.5.4-3.8s-.1-2.6-.4-3.8zM10 15V9l5.2 3z"/></svg>',
}

def shell(main, active="home"):
    return f"""<div class="app">
<aside class="side"><nav class="box nav">
<a class="ib{' on' if active=='home' else ''}" href="{BASE}/" aria-label="முகப்பு">{ICONS['home']}</a>
<a class="ib{' on' if active=='books' else ''}" href="{BASE}/books/" aria-label="எல்லா நூல்களும்">{ICONS['books']}</a>
<a class="ib" href="https://www.youtube.com/@sharedchapter" aria-label="YouTube ஒலிப்புத்தகங்கள்" rel="noopener">{ICONS['yt']}</a>
</nav><div class="box lib" id="lib"></div></aside>
<main class="main">{main}
<footer class="foot">© Shared Chapter · மூல நூல்கள் அனைத்தும் பொது உரிமை (Public Domain) · <a href="{REPO}">GitHub</a></footer>
</main></div>"""

def book_card(b, k):
    url = f"{BASE}/books/{b['slug']}/"
    return f"""<a class="sq" href="{url}"><span class="cv">{cover_svg(b,k)}{"" if cover_file(b) else "<em>" + e(b['title_ta']) + "</em>"}</span>
<b>{e(b['title_ta'])}</b><span>{e(b['author_ta'])}</span></a>"""

def build():
    books = load_books()
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(ROOT, "site", "assets"), os.path.join(OUT, "assets"))
    urls = []
    data = {b["slug"]: {"t": b["title_ta"], "c": cover_svg(b, i), "n": len(b["chapters"])} for i, b in enumerate(books)}
    open(os.path.join(OUT, "assets", "books.json"), "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False))

    # home
    genres = {}
    for i, b in enumerate(books): genres.setdefault(b.get("genre", "நூல்கள்"), []).append((i, b))
    shelves = "".join(f'<h2>{e(g)}</h2><div class="shelf">' + "".join(book_card(b, i) for i, b in lst) + "</div>" for g, lst in genres.items())
    feat = books[0] if books else None
    hero = ""
    if feat and feat["chapters"]:
        tiles = "".join(f'<a class="tile" href="{BASE}/books/{feat["slug"]}/{c["n"]}/"><span class="cv">{cover_svg(feat,0)}</span><b>{e(c["title"])}</b><small>அத். {c["n"]}</small></a>' for c in feat["chapters"][:6])
        hero = f'<h2 class="sub">இப்போது படிக்க: {e(feat["title_ta"])}</h2><div class="tiles">{tiles}</div>'
    main = f"""<div class="top"><span class="brand">Shared Chapter</span></div>
<h1 id="hello">வணக்கம்</h1>
<p class="lead">உலகின் சிறந்த நூல்கள், தமிழில், இலவசமாக. விளம்பரம் இல்லை, பதிவு தேவையில்லை.</p>
<div id="cont"></div>{hero}{shelves}"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page(
        "Shared Chapter – உலக நூல்கள் தமிழில் இலவசமாக படிக்க", "காப்புரிமை முடிந்த உலகப் புகழ்பெற்ற ஆங்கில நூல்களை தமிழில் இலவசமாகப் படியுங்கள். முப்பத்தொன்பது படிகள் மற்றும் பல.",
        "/", shell(main)))
    urls.append("/")

    # all books
    allb = '<div class="top"><span class="brand">Shared Chapter</span></div><h1>எல்லா நூல்களும்</h1><div class="grid">' + "".join(book_card(b, i) for i, b in enumerate(books)) + "</div>"
    os.makedirs(os.path.join(OUT, "books"), exist_ok=True)
    open(os.path.join(OUT, "books", "index.html"), "w", encoding="utf-8").write(page("எல்லா நூல்களும் – Shared Chapter", "Shared Chapter தளத்தில் தமிழில் படிக்கக் கிடைக்கும் அனைத்து நூல்களும்.", "/books/", shell(allb, "books")))
    urls.append("/books/")

    for i, b in enumerate(books):
        bdir = os.path.join(OUT, "books", b["slug"]); os.makedirs(bdir, exist_ok=True)
        og = ""
        ogf = next((f for f in ("cover.png", "cover.jpg") if os.path.exists(os.path.join(ROOT, "books", b["slug"], f))), None)
        if ogf:
            og = f'<meta property="og:image" content="{SITE_URL}/books/{b["slug"]}/{ogf}"><meta name="twitter:card" content="summary_large_image">'
        for f in ("cover.svg", "cover.png", "cover.jpg"):
            src = os.path.join(ROOT, "books", b["slug"], f)
            if os.path.exists(src): shutil.copy(src, bdir)
        bpath = f"/books/{b['slug']}/"
        chl = "".join(f'<li><a href="{BASE}{bpath}{c["n"]}/" data-ch="{b["slug"]}/{c["n"]}"><span class="no">{c["n"]}</span><span class="ct">{e(c["title"])}<small>{e(c["title_en"])}</small></span><span class="mins">{max(1, round(c["words"]/120))} நிமி.</span></a></li>' for c in b["chapters"])
        yt = f'<a class="btn ghost" href="{e(b["youtube"])}" rel="noopener">{ICONS["yt"]} ஒலிப்புத்தகமாகக் கேளுங்கள்</a>' if b.get("youtube") else ""
        first = f'<a class="btn" href="{BASE}{bpath}{b["chapters"][0]["n"]}/">படிக்கத் தொடங்கு</a>' if b["chapters"] else '<span class="btn off">விரைவில்</span>'
        ld = {"@context": "https://schema.org", "@type": "Book", "name": b["title_ta"], "alternateName": b["title_en"], "inLanguage": "ta",
              "author": {"@type": "Person", "name": b["author_en"]}, "translationOfWork": {"@type": "Book", "name": b["title_en"], "inLanguage": "en"},
              "isAccessibleForFree": True, "url": SITE_URL + bpath, "numberOfPages": len(b["chapters"])}
        if og: ld["image"] = f'{SITE_URL}/books/{b["slug"]}/{ogf}'
        body = f"""<div class="bookhead"><span class="cv big">{cover_svg(b,i)}</span><div>
<p class="kicker">{e(b.get('genre',''))} · {b.get('year','')}</p>
<h1>{e(b['title_ta'])}</h1><p class="by">{e(b['author_ta'])} · <i>{e(b['title_en'])}</i></p>
<p class="about">{e(b.get('about',''))}</p><div class="btns">{first}{yt}</div></div></div>
<h2>அத்தியாயங்கள்</h2><ol class="chs">{chl}</ol>
<p class="note">இந்த மொழிபெயர்ப்பு AI உதவியுடன் செய்யப்பட்டு, படிப்படியாகத் திருத்தப்படுகிறது. மூலம்: <a href="{e(b.get('source',''))}">{"Project Gutenberg" if "gutenberg" in b.get('source','') else "Standard Ebooks"}</a> (பொது உரிமை).</p>"""
        open(os.path.join(bdir, "index.html"), "w", encoding="utf-8").write(page(
            f"{b['title_ta']} ({b['title_en']}) தமிழில் – {b['author_ta']} | Shared Chapter",
            f"{b['title_en']} – {b['author_en']} எழுதிய நாவல் தமிழில் இலவசமாக, அத்தியாயம் அத்தியாயமாக. " + b.get("about", "")[:110],
            bpath, shell(body, "books"), f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' + og))
        urls.append(bpath)

        for j, c in enumerate(b["chapters"]):
            cdir = os.path.join(bdir, str(c["n"])); os.makedirs(cdir, exist_ok=True)
            cpath = f"{bpath}{c['n']}/"
            prev = b["chapters"][j-1] if j > 0 else None
            nxt = b["chapters"][j+1] if j + 1 < len(b["chapters"]) else None
            nav = (f'<a class="pn" href="{BASE}{bpath}{prev["n"]}/">‹ {e(prev["title"])}</a>' if prev else f'<a class="pn" href="{BASE}{bpath}">‹ நூல் பக்கம்</a>') + \
                  (f'<a class="pn nx" href="{BASE}{bpath}{nxt["n"]}/">{e(nxt["title"])} ›</a>' if nxt else f'<a class="pn nx" href="{BASE}{bpath}">நூல் முடிந்தது ✓</a>')
            report = f'{REPO}/issues/new?title=' + html.escape(f"பிழை: {b['slug']} அத். {c['n']}") + '&body=' + html.escape("எந்த வரி / என்ன தவறு / சரியான சொல்:\n\n")
            text = "".join(f"<p>{e(p)}</p>" for p in c["paras"])
            body = f"""<header class="rbar"><a class="back" href="{BASE}{bpath}" aria-label="நூல் பக்கம்">‹</a>
<div class="rt"><b>{e(b['title_ta'])}</b><span>அத்தியாயம் {c['n']}</span></div>
<div class="seg" id="mode"><button data-m="paper">காகிதம்</button><button data-m="sepia">செபியா</button><button data-m="night">இரவு</button></div>
<div class="seg"><button data-z="-1" aria-label="எழுத்து சிறியது">அ−</button><button data-z="1" aria-label="எழுத்து பெரியது">அ+</button></div></header>
<div class="prog"><i id="pbar"></i></div>
<article class="text" id="text" data-key="{b['slug']}/{c['n']}" data-book="{b['slug']}" data-title="{e(c['title'])}">
<p class="ch">{e(b['title_ta'])} · அத்தியாயம் {c['n']}</p><h1>{e(c['title'])}</h1>{text}
<nav class="pager">{nav}</nav>
<p class="note">AI உதவியுடன் மொழிபெயர்க்கப்பட்டது. பிழை கண்டால் <a href="{report}" rel="noopener">இங்கே சொல்லுங்கள்</a> — திருத்துகிறோம். மூலம்: {e(b['author_en'])}, <i>{e(b['title_en'])}</i> ({b.get('year','')}), பொது உரிமை.</p>
</article>"""
            open(os.path.join(cdir, "index.html"), "w", encoding="utf-8").write(page(
                f"{c['title']} – {b['title_ta']} அத்தியாயம் {c['n']} | Shared Chapter",
                f"{b['title_ta']} ({b['title_en']}) அத்தியாயம் {c['n']}: {c['title']}. " + (c["paras"][0][:120] if c["paras"] else ""),
                cpath, body, og, body_class="reader paper"))
            urls.append(cpath)

    # 404, sitemap, robots
    open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(page("பக்கம் கிடைக்கவில்லை – Shared Chapter", "", "/404.html", shell('<h1>பக்கம் கிடைக்கவில்லை</h1><p class="lead"><a href="' + BASE + '/">முகப்புக்குச் செல்லுங்கள்</a></p>')))
    today = datetime.date.today().isoformat()
    open(os.path.join(OUT, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    open(os.path.join(OUT, ".nojekyll"), "w").write("")
    print(f"built {len(urls)} pages for {len(books)} book(s) -> {OUT}")

if __name__ == "__main__":
    build()
