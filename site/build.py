"""Build the Shared Chapter static site into _site/ from books/*/book.json and books/*/ta/chapter-NN.md."""
import glob, html, json, os, re, shutil, datetime
import hashlib as _hl
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extras import SW, make_epub
_ad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
ASSET_V = _hl.md5(b"".join(open(os.path.join(_ad, f), "rb").read() for f in ("style.css", "app.js"))).hexdigest()[:8]   # new value whenever CSS/JS change, so phones don't keep an old copy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
SITE_URL = os.environ.get("SITE_URL", "https://sharedchapter.org").rstrip("/")
BASE = os.environ.get("BASE_PATH", "").rstrip("/")
API = os.environ.get("API_URL", "https://api.sharedchapter.workers.dev").rstrip("/")  # Shared Chapter API (Cloudflare Worker); empty hides login/reviews/comments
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
        if b.get("hidden"):
            continue   # new book still waiting for the checker bot (see verify.yml)
        chs = []
        tp = os.path.join(os.path.dirname(bj), "titles.json")
        titles = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else {}
        for p in sorted(glob.glob(os.path.join(os.path.dirname(bj), "ta", "chapter-*.md"))):
            meta, paras = read_chapter(p)
            if meta.get("test"):
                continue
            chs.append({"n": int(meta.get("chapter", 0)), "title": titles.get(str(meta.get("chapter", 0))) or meta.get("title_ta", ""), "title_en": meta.get("title_en", "") or meta.get("part", ""),
                        "paras": paras, "words": sum(len(x.split()) for x in paras)})
        b["chapters"] = sorted(chs, key=lambda c: c["n"])
        if not b.get("title_ta") or not b["chapters"]:
            continue   # still being prepared
        b.setdefault("author_ta", b.get("author_en", ""))
        b.setdefault("title_en", ""); b.setdefault("author_en", "")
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
<meta name="theme-color" content="#f6f1e9"><script>try{{if(JSON.parse(localStorage.getItem('sc-theme'))==='dark'){{document.documentElement.classList.add('dark');document.querySelector('meta[name=theme-color]').content='#141714'}}}}catch(e){{}}</script>
<link rel="icon" href="{BASE}/assets/icon.svg" type="image/svg+xml"><link rel="manifest" href="{BASE}/manifest.json"><link rel="apple-touch-icon" href="{BASE}/assets/icon-192.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;700;800&family=Noto+Sans+Tamil:wght@400;500;700;800&family=Noto+Serif+Tamil:wght@400;600;700&family=Playfair+Display:ital,wght@0,600;1,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}/assets/style.css?v={ASSET_V}">
{extra_head}
</head><body class="{body_class}" data-base="{BASE}" data-api="{API}">
{body}
<script src="{BASE}/assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""

ICONS = {
 "arrow": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
 "free": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M20 12v8H4v-8M2 7h20v5H2zM12 22V7M12 7H7.5a2.5 2.5 0 1 1 0-5C11 2 12 7 12 7zm0 0h4.5a2.5 2.5 0 1 0 0-5C13 2 12 7 12 7z"/></svg>',
 "noad": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5z"/><path d="m9 12 2 2 4-4"/></svg>',
 "offline": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>',
 "audio": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M3 14v-2a9 9 0 0 1 18 0v2"/><rect x="2" y="14" width="5" height="7" rx="2"/><rect x="17" y="14" width="5" height="7" rx="2"/></svg>',
 "tamil": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M4 4.5A2.5 2.5 0 0 1 6.5 2H20v17H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 19.5V4.5M8 7h8M8 11h6"/></svg>',
 "sync": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/></svg>',
 "kindle": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M2 5h7a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H2zM22 5h-7a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h8z"/></svg>',
 "leaf": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 4 13c0-6 7-9 16-9 0 9-3 16-9 16z"/><path d="M4 21c3-6 7-9 11-11"/></svg>',
 "home": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3 2 11h3v9h5v-6h4v6h5v-9h3z"/></svg>',
 "books": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
 "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
 "wa": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.3-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.1 5.1 0 0 0 1.1 2.7 11.7 11.7 0 0 0 4.5 4c1.7.7 2.3.8 3.2.6a2.7 2.7 0 0 0 1.8-1.3 2.2 2.2 0 0 0 .2-1.3c-.1-.1-.3-.2-.5-.3z"/></svg>',
 "lib": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"><path d="M6 3h12v18l-6-4-6 4z"/></svg>',
 "yt": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M22 8.2a3 3 0 0 0-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 0 0 2 8.2 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.8a3 3 0 0 0 2.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 0 0 2.1-2.1c.3-1.2.4-2.5.4-3.8s-.1-2.6-.4-3.8zM10 15V9l5.2 3z"/></svg>',
}

def shell(main, active="home"):
    def tab(key, href, icon, label, extra=""):
        return f'<a class="tab{" on" if active == key else ""}" href="{href}"{extra}>{ICONS[icon]}<span>{label}</span></a>'
    return f"""<div class="strip"><span>{ICONS['free']} 100% இலவசம்</span><span>{ICONS['noad']} விளம்பரம் இல்லை</span><span>{ICONS['sync']} பதிவு தேவையில்லை</span></div>
<header class="hd"><div class="hdin top">
<a class="logo" href="{BASE}/" aria-label="Shared Chapter முகப்பு"><svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--accent)"/><path d="M16 10.5c-2.4-1.7-5.4-2.3-8.5-2v14c3.1-.3 6.1.3 8.5 2 2.4-1.7 5.4-2.3 8.5-2v-14c-3.1-.3-6.1.3-8.5 2zM16 10.5v14" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg><span><b>Shared Chapter</b><small>இலவச தமிழ் புத்தகங்கள்</small></span></a>
<nav class="tabs" aria-label="பட்டி">
{tab("home", BASE + "/", "home", "முகப்பு")}{tab("books", BASE + "/books/", "books", "நூல்கள்")}{tab("search", BASE + "/search/", "search", "தேடல்")}{tab("lib", BASE + "/library/", "lib", "என் நூலகம்")}{tab("yt", "https://www.youtube.com/@sharedchapter", "yt", "YouTube", ' rel="noopener"')}
</nav>
<a class="ib hsrch" href="{BASE}/search/" aria-label="தேடல்">{ICONS['search']}</a>
<button class="ib theme" id="theme" aria-label="வெள்ளை / கருப்பு நிறம் மாற்று" title="வெள்ளை / கருப்பு"><svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg><svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11z"/></svg></button>
</div></header>
<main class="main">{main}</main>
<footer class="foot"><div class="fin">
<div class="fcol fabout"><a class="logo" href="{BASE}/"><svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--accent)"/><path d="M16 10.5c-2.4-1.7-5.4-2.3-8.5-2v14c3.1-.3 6.1.3 8.5 2 2.4-1.7 5.4-2.3 8.5-2v-14c-3.1-.3-6.1.3-8.5 2zM16 10.5v14" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg><span><b>Shared Chapter</b></span></a>
<p>உலகின் சிறந்த நூல்களும் தமிழின் பொக்கிஷங்களும், ஒரே இடத்தில், முழுவதும் இலவசமாக.</p></div>
<div class="fcol"><b>நூல்கள்</b><a href="{BASE}/books/">எல்லா நூல்களும்</a><a href="{BASE}/#g-0">தமிழ் மூல நூல்கள்</a><a href="{BASE}/search/">தேடல்</a><a href="{BASE}/library/">என் நூலகம்</a></div>
<div class="fcol"><b>கேளுங்கள்</b><a href="https://www.youtube.com/@sharedchapter" rel="noopener">YouTube ஒலிப்புத்தகங்கள்</a><a href="{REPO}">GitHub</a></div>
<div class="fcol"><b>தகவல்</b><a href="{BASE}/privacy/">தனியுரிமைக் கொள்கை</a><a href="{BASE}/terms/">பயன்பாட்டு விதிமுறைகள்</a></div>
</div><p class="fbot">© Shared Chapter · மூல நூல்கள் அனைத்தும் பொது உரிமை (Public Domain) / நாட்டுடைமை</p></footer>"""

def share(url, text):
    """WhatsApp share (opens the app on phones); the script swaps in the phone's own share sheet when it has one."""
    from urllib.parse import quote
    return (f'<a class="btn ghost wa" data-share="{e(url)}" data-text="{e(text)}" href="https://wa.me/?text={quote(text + " " + url)}" rel="noopener">'
            f'{ICONS["wa"]} பகிருங்கள்</a>')



TA_CONS = {"க":"k","ங":"n","ச":"s","ஞ":"n","ட":"t","ண":"n","த":"t","ந":"n","ப":"p","ம":"m","ய":"y","ர":"r","ல":"l","வ":"v",
           "ழ":"l","ள":"l","ற":"r","ன":"n","ஜ":"s","ஷ":"s","ஸ":"s","ஃ":"p"}
def skel(t):
    """Consonant outline of Tamil text, matching how the search page outlines English letters (Tanglish search)."""
    out = []
    for w in (t or "").split():
        k = "".join(TA_CONS.get(ch, "") for ch in w)
        k = "".join(c for i, c in enumerate(k) if i == 0 or c != k[i - 1])
        if k: out.append(k)
    return " ".join(out)

AUTH_ROM = {"கல்கி": "Kalki", "பாரதிதாசன்": "Bharathidasan", "சுப்பிரமணிய பாரதியார்": "Bharathiyar",
            "கம்பர்": "Kambar", "இளங்கோவடிகள்": "Ilango Adigal", "திருவள்ளுவர்": "Thiruvalluvar",
            "மாயூரம் வேதநாயகம் பிள்ளை": "Vedanayagam Pillai"}
KIND_ROM = {"புதினம்": "Tamil novel", "வரலாற்றுப் புதினம்": "Tamil historical novel", "கவிதை": "Tamil poems",
            "காப்பியம்": "Tamil epic", "அற நூல்": "Tamil classic"}

def rom(b):
    """English-letter name, author and kind for a Tamil original (used in titles and search data only)."""
    if not b.get("original_ta"): return None
    name = " ".join(w.capitalize() for w in b["slug"].split("-"))
    return name, AUTH_ROM.get(b.get("author_ta", ""), ""), KIND_ROM.get(b.get("genre", ""), "Tamil book")

def source_name(b):
    s = b.get("source", "")
    if b.get("source_name"): return b["source_name"]
    return "Project Gutenberg" if "gutenberg" in s else "Internet Archive" if "archive.org" in s else "Standard Ebooks"


def yt_id(b):
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", b.get("youtube", ""))
    return m.group(1) if m else None


def book_card(b, k):
    url = f"{BASE}/books/{b['slug']}/"
    return f"""<a class="sq" href="{url}" data-pv="{e(b.get('about',''))}" data-t="{e(b['title_ta'])}" data-a="{e(b['author_ta'])}" data-n="{len(b['chapters'])}"><span class="cv">{cover_svg(b,k)}{"" if cover_file(b) else "<em>" + e(b['title_ta']) + "</em>"}</span>
<b>{e(b['title_ta'])}</b><span>{e(b['author_ta'])}</span><small class="nch">{len(b['chapters'])} அத்தியாயங்கள்</small></a>"""

def build():
    books = load_books()
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(ROOT, "site", "assets"), os.path.join(OUT, "assets"))
    urls = []
    data = {b["slug"]: {"t": b["title_ta"], "c": cover_svg(b, i), "n": len(b["chapters"]), "a": b["author_ta"], "f": b["chapters"][0]["n"] if b["chapters"] else 1} for i, b in enumerate(books)}
    open(os.path.join(OUT, "assets", "books.json"), "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False))
    for b in books:   # chapter list per book, for the home page's "most read" section filled in on the phone
        os.makedirs(os.path.join(OUT, "books", b["slug"]), exist_ok=True)
        open(os.path.join(OUT, "books", b["slug"], "toc.json"), "w", encoding="utf-8").write(json.dumps([[c["n"], c["title"]] for c in b["chapters"]], ensure_ascii=False))

    # search index: books and chapters
    idx = []
    for b in books:
        idx.append({"k": "b", "t": b["title_ta"], "s": f'{b["author_ta"]} · {b["title_en"]}', "x": f'{b["title_en"]} {b["author_en"]} {b.get("genre","")} {b.get("about","")}', "r": skel(b["title_ta"] + " " + b["author_ta"]), "u": f'/books/{b["slug"]}/', "c": b["slug"]})
        for c in b["chapters"]:
            idx.append({"k": "c", "r": skel(c["title"]), "t": c["title"], "s": f'{b["title_ta"]} · அத்தியாயம் {c["n"]}', "x": c["title_en"], "u": f'/books/{b["slug"]}/{c["n"]}/', "c": b["slug"]})
    open(os.path.join(OUT, "assets", "search.json"), "w", encoding="utf-8").write(json.dumps(idx, ensure_ascii=False))
    os.makedirs(os.path.join(OUT, "search"), exist_ok=True)
    sbody = """<h1>தேடல்</h1>
<div class="sbox">""" + ICONS["search"] + """<input id="q" type="search" placeholder="நூல், ஆசிரியர், அத்தியாயம்… (தமிழ் / English)" autocomplete="off" aria-label="தேடல்"></div>
<div id="res" class="res"></div><noscript><p class="lead">தேட JavaScript தேவை.</p></noscript>"""
    open(os.path.join(OUT, "search", "index.html"), "w", encoding="utf-8").write(page("தேடல் – Shared Chapter", "Shared Chapter நூல்களையும் அத்தியாயங்களையும் தேடுங்கள்.", "/search/", shell(sbody, "search")))

    # home
    ogb = next((b for b in books if os.path.exists(os.path.join(ROOT, "books", b["slug"], "cover.jpg"))), None)
    home_og = f'<meta property="og:image" content="{SITE_URL}/books/{ogb["slug"]}/cover.jpg">' if ogb else ""
    genres = {}
    FICTION = {"மர்மம்", "சாகசம்", "திகில்", "அறிவியல் புனைவு", "புனைவு", "காதல்", "கற்பனை", "மர்மமும் சாகசமும்"}
    for i, b in enumerate(books):
        g = "தமிழ் மூல நூல்கள்" if b.get("original_ta") else (b.get("genre") or "நூல்கள்")
        genres.setdefault("கதைகள்" if g in FICTION else g, []).append((i, b))
    order = ["தமிழ் மூல நூல்கள்", "சுய முன்னேற்றம்", "தத்துவம்", "கதைகள்"]
    genres = dict(sorted(genres.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else len(order)))
    glist = list(genres.items())
    shelves = "".join(f'<section class="box shelfbox" id="g-{gi}"><div class="shh"><h2>{e(g)}</h2><span class="cnt">{len(lst)} நூல்கள்</span></div><div class="shelf">' + "".join(book_card(b, i) for i, b in lst) + "</div></section>" for gi, (g, lst) in enumerate(glist))
    cats = "".join(f'<a class="cat" href="#g-{gi}"><span class="cc cv">{cover_svg(lst[0][1], lst[0][0])}</span><b>{e(g)}</b><small>{len(lst)} நூல்கள்</small></a>' for gi, (g, lst) in enumerate(glist))
    feat = next((b for b in books if b.get("featured")), books[0] if books else None)
    fi = books.index(feat) if feat else 0
    hero_card = ""
    if feat and feat["chapters"]:
        hero_card = (f'<section id="feat" class="fcard" data-slug="{feat["slug"]}"><a class="fcv cv" href="{BASE}/books/{feat["slug"]}/">{cover_svg(feat, fi)}</a>'
                     f'<p class="kick">🔥 அதிகம் படிக்கப்படுவது</p><b class="ft"><a href="{BASE}/books/{feat["slug"]}/">{e(feat["title_ta"])}</a></b>'
                     f'<span class="fa">{e(feat["author_ta"])}</span><span class="fn">{len(feat["chapters"])} அத்தியாயங்கள்</span>'
                     f'<a class="btn" href="{BASE}/books/{feat["slug"]}/{feat["chapters"][0]["n"]}/">படிக்கத் தொடங்கு</a></section>')
    tam = [b for b in books if b.get("original_ta")]
    SPN = ["ponniyin-selvan", "thirukkural", "sivagamiyin-sabatham", "alai-osai"]
    spb = [b for s_ in SPN for b in books if b["slug"] == s_] or (tam or books)[:4]
    spines = "".join(f'<a class="sp sp{k}" href="{BASE}/books/{b["slug"]}/"><span>{e(b["title_ta"])}</span><i>{e(b["author_ta"])}</i></a>' for k, b in enumerate(spb[:4]))
    PREF = ["ponniyin-selvan", "sivagamiyin-sabatham", "thirukkural", "pudhumaipithan-kathaigal", "parthiban-kanavu", "study-in-scarlet", "art-of-war", "as-a-man-thinketh", "dracula", "en-sarithiram", "jekyll-and-hyde", "kalvanin-kadhali"]
    pop = [b for s_ in PREF for b in books if b["slug"] == s_]
    pop += [b for b in books if b not in pop][:max(0, 12 - len(pop))]
    popular = '<section class="box shelfbox"><div class="shh"><h2>பிரபலமான நூல்கள்</h2><a class="more" href="' + BASE + '/books/">எல்லாம் ' + ICONS["arrow"] + '</a></div><div class="shelf">' + "".join(book_card(b, books.index(b)) for b in pop[:12]) + "</div></section>"
    yts = [b for b in books if yt_id(b)]
    listen = ""
    if yts:
        listen = '<section class="box shelfbox"><div class="shh"><h2>YouTube-ல் கேளுங்கள்</h2><a class="more" href="https://www.youtube.com/@sharedchapter" rel="noopener">சேனல் ' + ICONS["arrow"] + '</a></div><div class="shelf vids">' + "".join(
            f'<a class="vid" href="{e(b["youtube"])}" rel="noopener"><span class="th"><img src="https://i.ytimg.com/vi/{yt_id(b)}/mqdefault.jpg" alt="" loading="lazy"><i>{ICONS["yt"]}</i></span><b>{e(b["title_ta"])}</b><span>தமிழ் ஒலிப்புத்தகம்</span></a>' for b in yts) + "</div></section>"
    collage = "".join(f'<span class="pc pc{k} cv">{cover_svg(b, books.index(b))}</span>' for k, b in enumerate(pop[:3]))
    promo = f"""<section class="promo"><div class="ptx"><p class="eyebrow">{ICONS['audio']} தமிழ் ஒலிப்புத்தகங்கள்</p><h2>கேட்டுக்கொண்டே<br>படியுங்கள்!</h2><p>இந்த நூல்கள் Shared Chapter YouTube சேனலில் தமிழ் ஒலிப்புத்தகங்களாகவும் கிடைக்கின்றன.</p>
<a class="btn gold" href="https://www.youtube.com/@sharedchapter" rel="noopener">YouTube-ல் கேளுங்கள் {ICONS['arrow']}</a></div><div class="pbadge"><small>முழுவதும்</small><b>100%</b><small>இலவசம்</small></div><div class="pimg">{collage}</div></section>"""
    nch = sum(len(b["chapters"]) for b in books)
    perks = f"""<ul class="perks"><li>{ICONS['free']}<b>100% இலவசம்</b><small>பணம் தேவையில்லை</small></li><li>{ICONS['noad']}<b>விளம்பரம் இல்லை</b><small>அமைதியான வாசிப்பு</small></li><li>{ICONS['offline']}<b>இணையம் இல்லாமல்</b><small>சேமித்துப் படிக்கலாம்</small></li><li>{ICONS['audio']}<b>ஒலிப்புத்தகம்</b><small>YouTube-ல் கேளுங்கள்</small></li></ul>"""
    join = f"""<section class="join"><span class="jic">{ICONS['sync']}</span><div><b>எந்த phone-லும் தொடர்ந்து படியுங்கள்</b><p>Google கணக்கில் உள்நுழைந்தால் படித்த இடமும் உங்கள் நூலகமும் எல்லா சாதனங்களிலும் ஒன்றாக இருக்கும்.</p></div><a class="btn" href="{BASE}/library/">உள்நுழை {ICONS['arrow']}</a><span class="jleaf">{ICONS['leaf']}</span></section>"""
    facts = f"""<ul class="facts"><li>{ICONS['kindle']}<b>{len(books)} நூல்கள்</b><small>{nch} அத்தியாயங்கள்</small></li><li>{ICONS['tamil']}<b>{len(tam)} தமிழ் மூல நூல்கள்</b><small>கல்கி, பாரதி, திருக்குறள்…</small></li><li>{ICONS['books']}<b>உலக நூல்கள் தமிழில்</b><small>படிப்படியாகத் திருத்தப்படுகின்றன</small></li><li>{ICONS['offline']}<b>EPUB பதிவிறக்கம்</b><small>Kindle / Play Books</small></li><li>{ICONS['leaf']}<b>பொது உரிமை</b><small>சட்டப்படி இலவச நூல்கள்</small></li></ul>"""
    main = f"""<section class="hero"><div class="htx"><p class="eyebrow">இலவச தமிழ் புத்தகங்கள்</p>
<h1>படிக்கப் படிக்க<br><em>மனம் மலரும்.</em></h1>
<p class="lead">கல்கியின் நாவல்கள், திருக்குறள், பாரதியார், புதுமைப்பித்தன் முதல் உலகின் சிறந்த நூல்கள் வரை, தமிழில், முழுவதும் இலவசமாக.</p>
<div class="btns"><a class="btn" href="{BASE}/books/">நூல்களைப் பாருங்கள் {ICONS['arrow']}</a><a class="btn ghost" href="{BASE}/search/">{ICONS['search']} தேடுங்கள்</a></div>
<div id="cont"></div>{perks}</div>
<div class="hart"><div class="arch"></div><div class="spines">{spines}</div>
<svg class="plant" viewBox="0 0 200 300" aria-hidden="true"><g fill="none" stroke="#5f7d4e" stroke-width="3" stroke-linecap="round"><path d="M100 190 C96 140 80 100 60 60"/><path d="M100 190 C104 130 120 90 140 40"/><path d="M100 190 C100 150 100 110 98 70"/></g><g fill="#6f8f5a"><ellipse cx="60" cy="60" rx="9" ry="20" transform="rotate(-30 60 60)"/><ellipse cx="76" cy="96" rx="8" ry="18" transform="rotate(40 76 96)"/><ellipse cx="66" cy="128" rx="8" ry="17" transform="rotate(-50 66 128)"/><ellipse cx="140" cy="40" rx="9" ry="20" transform="rotate(30 140 40)"/><ellipse cx="124" cy="82" rx="8" ry="18" transform="rotate(-40 124 82)"/><ellipse cx="132" cy="120" rx="8" ry="17" transform="rotate(50 132 120)"/><ellipse cx="98" cy="70" rx="8" ry="18"/><ellipse cx="110" cy="104" rx="7" ry="15" transform="rotate(30 110 104)"/></g><path d="M62 190 Q58 230 70 290 H130 Q142 230 138 190z" fill="#e9dfcf" stroke="#cbbba3" stroke-width="2"/><path d="M60 190 h80" stroke="#cbbba3" stroke-width="4" stroke-linecap="round"/></svg>
{hero_card}</div></section>
<section class="box cats"><div class="shh"><h2>வகை வாரியாக</h2><a class="more" href="{BASE}/books/">எல்லாம் {ICONS['arrow']}</a></div><div class="catrow">{cats}</div></section>
{promo}{popular}{shelves}{listen}{join}{facts}"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page(
        "Free Tamil Books Online – இலவச தமிழ் புத்தகங்கள் படிக்க | Shared Chapter",
        "Read free Tamil books online: Ponniyin Selvan, Sivagamiyin Sabatham, Thirukkural, Bharathiyar poems and world classics in Tamil. இலவச தமிழ் நாவல்கள், கவிதைகள் – " + ", ".join(b["title_ta"] for b in books[:5]) + ". EPUB download, no ads, no sign-up.",
        "/", shell(main), home_og + '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": "Shared Chapter", "alternateName": "Free Tamil Books", "url": SITE_URL + "/", "inLanguage": "ta",
            "potentialAction": {"@type": "SearchAction", "target": SITE_URL + "/search/?q={q}", "query-input": "required name=q"}}, ensure_ascii=False) + "</script>"))
    urls.append("/")

    # all books
    allb = '<h1>எல்லா நூல்களும்</h1><div class="grid">' + "".join(book_card(b, i) for i, b in enumerate(books)) + "</div>"
    os.makedirs(os.path.join(OUT, "books"), exist_ok=True)
    open(os.path.join(OUT, "books", "index.html"), "w", encoding="utf-8").write(page("All Free Tamil Books – எல்லா தமிழ் நூல்களும் | Shared Chapter", "All free Tamil books on Shared Chapter: Kalki novels, Thirukkural, Silappathikaram, Kambaramayanam, Bharathiyar and world classics in Tamil. தமிழில் படிக்கக் கிடைக்கும் அனைத்து நூல்களும்.", "/books/", shell(allb, "books")))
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
        r = rom(b)
        if r:
            ld.pop("translationOfWork"); ld["alternateName"] = r[0]; ld["author"] = {"@type": "Person", "name": b["author_ta"], "alternateName": r[1]}; ld["genre"] = r[2]
        if og: ld["image"] = f'{SITE_URL}/books/{b["slug"]}/{ogf}'
        body = f"""<div class="bookhead"><span class="cv big">{cover_svg(b,i)}</span><div>
<p class="kicker">{e(b.get('genre',''))}{f" · {b['year']}" if b.get('year') else ""}</p>
<h1>{e(b['title_ta'])}</h1><a class="stars" id="rating" href="#reviews" hidden></a><p class="by">{e(b['author_ta'])}{f" · <i>{e(b['title_en'])}</i>" if b['title_en'] else " · தமிழ் மூல நூல்"}</p>
<p class="about">{e(b.get('about',''))}</p><div class="btns">{first}{yt}{share(SITE_URL + bpath, b['title_ta'] + ' – தமிழில் இலவசமாகப் படியுங்கள்:')}</div>
<div class="btns sm"><button class="btn ghost" data-save="{b['slug']}">{ICONS['lib']} <span>நூலகத்தில் சேர்</span></button><button class="btn ghost" data-offline="{e(json.dumps([BASE + bpath] + [BASE + bpath + str(c['n']) + '/' for c in b['chapters']]))}">⬇ <span>இணையம் இல்லாமல் படிக்கச் சேமி</span></button><a class="btn ghost" href="{BASE}{bpath}{b['slug']}.epub" download>📘 EPUB (Kindle / Play Books)</a></div></div></div>
<h2>அத்தியாயங்கள்</h2><ol class="chs">{chl}</ol>
{'' if not API else f'''<section class="rv" id="reviews" data-slug="{b['slug']}"><h2>வாசகர் மதிப்புரைகள்</h2><div class="rvsum"></div><div class="rvform"></div><div class="rvlist"></div></section>'''}
<p class="note">{"தமிழ் மூல நூல், பொது உரிமை / நாட்டுடைமை. எழுத்துரு மூலம்" if b.get('original_ta') else "இந்த மொழிபெயர்ப்பு AI உதவியுடன் செய்யப்பட்டு, படிப்படியாகத் திருத்தப்படுகிறது. மூலம்"}: <a href="{e(b.get('source',''))}">{source_name(b)}</a>{" (CC BY-SA)" if b.get('original_ta') else " (பொது உரிமை)"}.</p>"""
        ten = f" ({b['title_en']})" if b["title_en"] else ""
        if r:
            btitle = f"{b['title_ta']} ({r[0]}) – {b['author_ta']} | Free {r[2]} online | Shared Chapter"
            bdesc = f"{r[0]} by {r[1]} – read the full {r[2]} free online. {b['title_ta']} – {b['author_ta']}, முழுவதும் இலவசமாகப் படியுங்கள், EPUB பதிவிறக்கம். " + b.get("about", "")[:80]
        else:
            btitle = f"{b['title_ta']}{ten} தமிழில் – {b['author_ta']} | Shared Chapter"
            bdesc = f"{b['title_ta']} – {b['author_ta']}. தமிழில் இலவசமாக, அத்தியாயம் அத்தியாயமாகப் படியுங்கள். " + b.get("about", "")[:110]
        open(os.path.join(bdir, "index.html"), "w", encoding="utf-8").write(page(
            btitle, bdesc,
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
            yr = f" ({b['year']})" if b.get('year') else ""
            chnote = f"""<p class="note">{e(b['author_ta'])}, <i>{e(b['title_ta'])}</i>{yr} · தமிழ் மூல நூல், பொது உரிமை. எழுத்துரு: <a href="{e(b.get('source',''))}">{source_name(b)}</a> (CC BY-SA).</p>""" if b.get('original_ta') else f"""<p class="note">AI உதவியுடன் மொழிபெயர்க்கப்பட்டது. பிழை கண்டால் <a href="{report}" rel="noopener">இங்கே சொல்லுங்கள்</a> — திருத்துகிறோம். மூலம்: {e(b['author_en'])}, <i>{e(b['title_en'])}</i>{yr}, பொது உரிமை.</p>"""
            text = "".join(f"<p>{e(p)}</p>" if "\n" not in p else f'<p class="verse">{e(p).replace(chr(10), "<br>")}</p>' for p in c["paras"])
            body = f"""<header class="rbar"><a class="back" href="{BASE}{bpath}" aria-label="நூல் பக்கம்">‹</a>
<div class="rt"><b>{e(b['title_ta'])}</b><span>அத்தியாயம் {c['n']}<em id="left"></em></span></div>
{f'<a class="ytb" href="{e(b["youtube"])}" rel="noopener" aria-label="YouTube-ல் கேளுங்கள்">{ICONS["yt"]}</a>' if b.get("youtube") else ""}<button class="rbtn" id="tts" aria-label="வாசித்துக் காட்டு" title="வாசித்துக் காட்டு">🔊</button><button class="rbtn" id="aa" aria-label="வாசிப்பு அமைப்புகள்" aria-expanded="false">Aa</button>
<div class="panel" id="panel" hidden>
<p>பின்னணி</p><div class="seg" id="mode"><button data-m="paper">காகிதம்</button><button data-m="sepia">செபியா</button><button data-m="night">இரவு</button></div>
<p>எழுத்து அளவு</p><div class="seg"><button data-z="-1" aria-label="எழுத்து சிறியது">அ−</button><span id="fsv"></span><button data-z="1" aria-label="எழுத்து பெரியது">அ+</button></div>
<p>வரி இடைவெளி</p><div class="seg" id="lh"><button data-l="1.5">நெருக்கம்</button><button data-l="1.75">இயல்பு</button><button data-l="2.1">விசாலம்</button></div>
<p>படிக்கும் முறை</p><div class="seg" id="flow"><button data-w="page">பக்கம் பக்கமாக</button><button data-w="scroll">கீழே உருட்டு</button></div>
<p>எழுத்து வகை</p><div class="seg" id="ff"><button data-f="serif">அச்சு</button><button data-f="sans">எளிய</button></div>
</div></header>
<div class="prog"><i id="pbar"></i></div>
<article class="text" id="text" data-key="{b['slug']}/{c['n']}" data-book="{b['slug']}" data-title="{e(c['title'])}">
<p class="ch">{e(b['title_ta'])} · அத்தியாயம் {c['n']}</p><h1>{e(c['title'])}</h1>{text}
<div class="endbox">{f'<a class="btn ghost" href="{e(b["youtube"])}" rel="noopener">{ICONS["yt"]} இந்த நூலை YouTube-ல் கேளுங்கள்</a>' if b.get("youtube") else ""}{share(SITE_URL + cpath, c['title'] + ' – ' + b['title_ta'] + ' (தமிழில்):')}</div>
<nav class="pager">{nav}</nav>
{chnote}
</article>
{'' if not API else f'''<section class="cm" id="comments" data-slug="{b['slug']}" data-ch="{c['n']}"><h2>வாசகர் கருத்துகள்</h2><div class="cmform"></div><div class="cmlist"></div></section>'''}"""
            open(os.path.join(cdir, "index.html"), "w", encoding="utf-8").write(page(
                f"{c['title']} – {b['title_ta']} அத்தியாயம் {c['n']} | Shared Chapter",
                f"{b['title_ta']} ({b['title_en']}) அத்தியாயம் {c['n']}: {c['title']}. " + (c["paras"][0][:120] if c["paras"] else ""),
                cpath, body, og, body_class="reader paper"))
            urls.append(cpath)

    # my library: filled in by the script from what this browser has read or saved
    os.makedirs(os.path.join(OUT, "library"), exist_ok=True)
    lbody = ('<h1>என் நூலகம்</h1>'
             '<p class="lead">நீங்கள் படிக்கும் நூல்களும் சேமித்த நூல்களும். Google மூலம் உள்நுழைந்தால் எந்தப் போனிலும் கணினியிலும் இவை உங்களுடன் வரும்.</p><div id="mylib" class="mylib"></div>')
    open(os.path.join(OUT, "library", "index.html"), "w", encoding="utf-8").write(page("என் நூலகம் – Shared Chapter", "நீங்கள் படிக்கும் நூல்கள்.", "/library/", shell(lbody, "lib")))
    # installable app + offline reading + EPUB downloads
    json.dump({"name": "Shared Chapter – தமிழ் நூல்கள்", "short_name": "Shared Chapter", "lang": "ta", "start_url": BASE + "/", "scope": BASE + "/",
               "display": "fullscreen", "display_override": ["fullscreen", "standalone"], "background_color": "#05080f", "theme_color": "#0a0f1c",
               "icons": [{"src": BASE + "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                         {"src": BASE + "/assets/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]},
              open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False)
    open(os.path.join(OUT, "sw.js"), "w").write(SW.replace("__V__", ASSET_V))
    for b in books:
        make_epub(b, os.path.join(OUT, "books", b["slug"], b["slug"] + ".epub"), ROOT, SITE_URL)

    # privacy policy (needed for Google sign-in)
    os.makedirs(os.path.join(OUT, "privacy"), exist_ok=True)
    pbody = """<h1>தனியுரிமைக் கொள்கை</h1>
<div class="prose">
<p>Shared Chapter (sharedchapter.org) என்பது பொது உரிமை (Public Domain) நூல்களின் தமிழ் மொழிபெயர்ப்புகளை இலவசமாக வழங்கும் வலைத்தளம். விளம்பரங்கள் இல்லை; உங்கள் தகவலை யாருக்கும் விற்பதில்லை.</p>
<h2>பதிவு இல்லாமல் படிக்கும்போது</h2>
<p>நீங்கள் படித்த இடம், நூலகம், எழுத்து அளவு போன்ற அமைப்புகள் உங்கள் சாதனத்தின் உலாவியில் (localStorage) மட்டுமே சேமிக்கப்படும். அவை எங்களுக்கு அனுப்பப்படுவதில்லை.</p>
<h2>"அதிகம் படிக்கப்படுவது" எண்ணிக்கை</h2>
<p>ஒரு நூலின் அத்தியாயத்தைத் திறக்கும்போது, அந்த நூலுக்கு நாளுக்கு ஒரு எண்ணிக்கை மட்டும் சேர்க்கிறோம் (நூலின் பெயரும் தேதியும் மட்டும்). யார் படித்தார் என்பதோ, IP முகவரியோ சேமிக்கப்படுவதில்லை.</p>
<h2>Google மூலம் உள்நுழையும்போது</h2>
<p>Google எங்களுக்கு உங்கள் பெயர், சுயவிவரப் படம், ஒரு கணக்கு அடையாள எண் ஆகியவற்றை மட்டும் தருகிறது. உங்கள் மின்னஞ்சல் முகவரியை நாங்கள் சேமிப்பதில்லை. நாங்கள் சேமிப்பவை: உங்கள் பெயர் மற்றும் படம் (மதிப்புரை, கருத்துகளுக்கு அருகில் காட்ட), நீங்கள் படித்த இடம், நூலகம், வாசிப்பு அமைப்புகள் (எந்தச் சாதனத்திலும் தொடர), நீங்கள் எழுதும் மதிப்புரைகள், கருத்துகள்.</p>
<p>இவை Cloudflare சேவையகத்தில் சேமிக்கப்படுகின்றன. மதிப்புரைகளும் கருத்துகளும் உங்கள் பெயருடன் அனைவருக்கும் தெரியும்.</p>
<h2>நீக்குதல்</h2>
<p>உங்கள் மதிப்புரை அல்லது கருத்தை அதன் கீழுள்ள "நீக்கு" மூலம் எப்போது வேண்டுமானாலும் நீக்கலாம். உங்கள் கணக்கையும் எல்லாத் தகவல்களையும் முழுமையாக நீக்க, <a href="https://github.com/Viswa8699/Sharedchapter/issues">GitHub</a> வழியாக அல்லது எங்கள் YouTube சேனல் மூலம் கேளுங்கள்.</p>
<h2>குக்கீகள், கண்காணிப்பு</h2>
<p>விளம்பர அல்லது கண்காணிப்பு குக்கீகள் இல்லை. Google உள்நுழைவு பொத்தான் Google-இன் சொந்தக் கொள்கையின்படி இயங்குகிறது.</p>
<p><small>கடைசியாகப் புதுப்பிக்கப்பட்டது: டிசம்பர் 2026</small></p>
</div>"""
    open(os.path.join(OUT, "privacy", "index.html"), "w", encoding="utf-8").write(page("தனியுரிமைக் கொள்கை – Shared Chapter", "Shared Chapter தனியுரிமைக் கொள்கை.", "/privacy/", shell(pbody, "lib")))

    os.makedirs(os.path.join(OUT, "terms"), exist_ok=True)
    tbody = """<h1>பயன்பாட்டு விதிமுறைகள்</h1>
<div class="prose">
<p>Shared Chapter (sharedchapter.org) இலவச வாசிப்புத் தளம். இதைப் பயன்படுத்துவதன் மூலம் கீழ்க்கண்டவற்றை ஏற்கிறீர்கள்.</p>
<h2>நூல்கள்</h2>
<p>இங்குள்ள மூல நூல்கள் அனைத்தும் பொது உரிமை (Public Domain). தமிழ் மொழிபெயர்ப்புகள் AI உதவியுடன் செய்யப்பட்டு படிப்படியாகத் திருத்தப்படுகின்றன; பிழைகள் இருக்கலாம். தனிப்பட்ட வாசிப்புக்கும் பகிர்வுக்கும் இலவசமாகப் பயன்படுத்தலாம்.</p>
<h2>கணக்கு</h2>
<p>Google மூலம் உள்நுழைவது விருப்பம் மட்டுமே. உங்கள் கணக்கை நீங்களே பாதுகாக்க வேண்டும். தகவல்களை எப்படிக் கையாள்கிறோம் என்பது <a href="/privacy/">தனியுரிமைக் கொள்கையில்</a> உள்ளது.</p>
<h2>மதிப்புரைகள், கருத்துகள்</h2>
<p>மரியாதையாக எழுதுங்கள். திட்டுதல், வெறுப்புப் பேச்சு, விளம்பரம், ஸ்பேம், பிறர் தனிப்பட்ட தகவல், சட்டவிரோத உள்ளடக்கம் கூடாது. இவற்றை முன்னறிவிப்பின்றி நீக்கவும், மீண்டும் மீறும் கணக்குகளைத் தடுக்கவும் எங்களுக்கு உரிமை உண்டு. நீங்கள் எழுதுவதற்கு நீங்களே பொறுப்பு.</p>
<h2>உத்தரவாதம் இல்லை</h2>
<p>இந்தச் சேவை "உள்ளபடியே" இலவசமாக வழங்கப்படுகிறது. எப்போதும் இயங்கும் என்றோ பிழையற்றது என்றோ உத்தரவாதம் இல்லை. இந்த விதிமுறைகளை அவ்வப்போது புதுப்பிக்கலாம்.</p>
<p><small>கடைசியாகப் புதுப்பிக்கப்பட்டது: டிசம்பர் 2026</small></p>
</div>"""
    open(os.path.join(OUT, "terms", "index.html"), "w", encoding="utf-8").write(page("பயன்பாட்டு விதிமுறைகள் – Shared Chapter", "Shared Chapter பயன்பாட்டு விதிமுறைகள்.", "/terms/", shell(tbody, "lib")))

    # 404, sitemap, robots
    open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(page("பக்கம் கிடைக்கவில்லை – Shared Chapter", "", "/404.html", shell('<h1>பக்கம் கிடைக்கவில்லை</h1><p class="lead"><a href="' + BASE + '/">முகப்புக்குச் செல்லுங்கள்</a></p>')))
    today = datetime.date.today().isoformat()
    open(os.path.join(OUT, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    open(os.path.join(OUT, "CNAME"), "w").write(SITE_URL.split("//", 1)[1] + "\n")
    open(os.path.join(OUT, ".nojekyll"), "w").write("")
    print(f"built {len(urls)} pages for {len(books)} book(s) -> {OUT}")

if __name__ == "__main__":
    build()
