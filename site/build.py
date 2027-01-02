"""Build the Shared Chapter static site into _site/ from books/*/book.json and books/*/ta/chapter-NN.md."""
import glob, html, json, os, re, shutil, datetime
import hashlib as _hl
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extras import SW
from shelf import epub_tag
import exams
_ad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
ASSET_V = _hl.md5(b"".join(open(os.path.join(_ad, f), "rb").read() for f in ("style.css", "app.js", "t.js", "me.js", "en.js", "en.json"))).hexdigest()[:8]   # new value whenever CSS/JS change, so phones don't keep an old copy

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
            if f"chapter-{int(meta.get('chapter', 0)):02d}.md" != os.path.basename(p):
                raise SystemExit(f"chapter number inside {p} does not match its file name")   # wrong numbers would overwrite other chapters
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


def put_cover(src, dst):
    """Web copy of a cover: at most 600 px, to save room (GitHub Pages holds 1 GB). The full picture stays in books/ and in the EPUB."""
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image and src.endswith(".jpg"):
        im = Image.open(src).convert("RGB"); im.thumbnail((600, 600), Image.LANCZOS)
        im.save(dst, "JPEG", quality=72, optimize=True, progressive=True)
        if os.path.getsize(dst) < os.path.getsize(src): return
    shutil.copy(src, dst)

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
    if body_class.startswith("reader"):   # chapter pages: a short head (assets/t.js adds dark mode, fonts and icons), as there are 17,000 of them
        return f"""<!doctype html><html lang="ta"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>{e(title)}</title>
<meta name="description" content="{e(desc)}"><link rel="canonical" href="{canon}"><meta name="theme-color" content="#ffffff">{extra_head}
<script src="{BASE}/assets/t.js?v={ASSET_V}"></script><link rel="stylesheet" href="{BASE}/assets/style.css?v={ASSET_V}"></head><body class="{body_class}" data-base="{BASE}" data-api="{API}">
{body}
<script src="{BASE}/assets/app.js?v={ASSET_V}" defer></script></body></html>"""
    return f"""<!doctype html>
<html lang="ta"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="book"><meta property="og:url" content="{canon}"><meta property="og:locale" content="ta_IN">
<meta name="theme-color" content="#ffffff"><script>try{{if(JSON.parse(localStorage.getItem('sc-theme'))==='dark'){{document.documentElement.classList.add('dark');document.querySelector('meta[name=theme-color]').content='#0f0f0f'}}}}catch(e){{}}try{{if(JSON.parse(localStorage.getItem('sc-lang'))==='en'){{var r=document.documentElement;r.classList.add('en');r.lang='en'}}}}catch(e){{}}</script>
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
 "who": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="9.7" r="3.2"/><path d="M5.8 19.400c1.200-2.900 3.500-4.300 6.200-4.300s5 1.400 6.200 4.300"/></svg>',
 "comm": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M3 4h13v9H9l-4 3.5V13H3z"/><path d="M19 9h2v8h-2v3l-4-3h-4"/></svg>',
 "down": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m-5-5 5 5 5-5M4 20h16"/></svg>',
 "epub": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 6c-2.6-1.8-5.6-2.3-9-2v14c3.4-.3 6.400.2 9 2 2.600-1.800 5.600-2.300 9-2V4c-3.4-.3-6.400.2-9 2zM12 6v14"/></svg>',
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

# reading categories: address, name, tile colour, and the book genres that belong to it
CATS = [
    ("novels", "புதினங்கள்", "#7a2e3a", ("புதினம்", "புனைவு", "காதல்")),
    ("short-stories", "சிறுகதைகள்", "#1f5c57", ("சிறுகதைகள்", "கதைகள்")),
    ("children", "சிறுவர் கதைகள்", "#d98324", ("சிறுவர் கதைகள்",)),
    ("mystery", "மர்மம்", "#23304d", ("மர்மம்",)),
    ("adventure", "சாகசம்", "#8a5a1c", ("சாகசம்",)),
    ("historical-novels", "வரலாற்றுப் புதினங்கள்", "#6b3f1d", ("வரலாற்றுப் புதினம்",)),
    ("self-help", "சுய முன்னேற்றம்", "#2f6b3a", ("சுய முன்னேற்றம்",)),
    ("horror", "திகில்", "#3b1f4a", ("திகில்",)),
    ("science-fiction", "அறிவியல் புனைவு", "#1d5673", ("அறிவியல் புனைவு", "கற்பனை")),
    ("biography", "வாழ்க்கை வரலாறு", "#5a5346", ("வாழ்க்கை வரலாறு", "தன் வரலாறு", "நினைவுக் குறிப்புகள்")),
    ("history", "வரலாறு", "#8c3b22", ("வரலாறு",)),
    ("philosophy", "தத்துவமும் ஆன்மிகமும்", "#4a4a7d", ("தத்துவம்", "ஆன்மிகம்", "பக்தி")),
    ("poetry", "கவிதை", "#97406b", ("கவிதை",)),
    ("literature", "இலக்கியம்", "#3d5a2a", ("இலக்கியம்", "காப்பியம்", "அற நூல்")),
    ("essays", "கட்டுரைகள்", "#50606e", ("கட்டுரைகள்",)),
    ("drama-humour", "நாடகமும் நகைச்சுவையும்", "#a34a4a", ("நாடகம்", "நகைச்சுவை", "நையாண்டி")),
    ("travel-science", "பயணமும் அறிவியலும்", "#27706b", ("பயணம்", "அறிவியல்")),
]
CAT_OF = {g: c for c in CATS for g in c[3]}

def shell(main, active="home"):
    def tab(key, href, icon, label, extra=""):
        return f'<a class="tab{" on" if active == key else ""}" href="{href}"{extra}>{ICONS[icon]}<span>{label}</span></a>'
    return f"""<header class="hd"><div class="hdin top">
<a class="logo" href="{BASE}/" aria-label="Shared Chapter முகப்பு"><svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--accent)"/><path d="M16 10.5c-2.4-1.7-5.4-2.3-8.5-2v14c3.1-.3 6.1.3 8.5 2 2.4-1.7 5.4-2.3 8.5-2v-14c-3.1-.3-6.1.3-8.5 2zM16 10.5v14" fill="none" stroke="var(--bg)" stroke-width="1.8" stroke-linejoin="round"/></svg><span><b>Shared Chapter</b><small>இலவச தமிழ் புத்தகங்கள்</small></span></a>
<nav class="tabs" aria-label="பட்டி">
{tab("home", BASE + "/", "home", "முகப்பு")}{tab("lib", BASE + "/library/", "lib", "என் நூலகம்")}{tab("comm", BASE + "/community/", "comm", "சமூகம்")}{tab("search", BASE + "/search/", "search", "தேடல்", " data-srch")}{tab("yt", "https://www.youtube.com/@sharedchapter", "yt", "YouTube", ' rel="noopener" data-yt')}
</nav>
<button class="ib lang" id="lang" aria-label="தளத்தின் மொழி: தமிழ் / English" title="தமிழ் / English"><span>அ<i>A</i></span></button>
<a class="ib who{' on' if active in ("me", "ta", "en") else ''}" id="who" href="{BASE}/me/" aria-label="என் கணக்கும் அமைப்புகளும்">{ICONS['who']}</a>
</div></header>
<main class="main">{main}</main>
<footer class="foot"><nav><a href="{BASE}/books/">எல்லா நூல்களும்</a><a href="https://www.youtube.com/@sharedchapter" rel="noopener">YouTube</a><a href="{REPO}">GitHub</a><a href="{BASE}/privacy/">தனியுரிமை</a><a href="{BASE}/terms/">விதிமுறைகள்</a></nav><p>© Shared Chapter · மூல நூல்கள் அனைத்தும் பொது உரிமை / நாட்டுடைமை</p></footer>"""

def et(s):
    """Text between tags: quotes need no escape."""
    return html.escape(s or "", quote=False)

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

AUTH_ROM = {"ஆ. கார்மேகக் கோனார்": "A. Karmega Konar", "இராபர்ட்டு கால்டுவெல்": "Robert Caldwell", "எம். எஸ். நடேச அய்யர்": "M. S. Natesa Iyer", "ஏ. வி. பி. ஆசைத்தம்பி": "A. V. P. Asaithambi", "க. வெள்ளைவாரணனார்": "K. Vellaivarananar", "திருக்குறளார் வீ. முனுசாமி": "V. Munusamy", "ந. சஞ்சீவி": "N. Sanjeevi", "பாரதி அ. சீனிவாசன்": "Bharathi A. Srinivasan", "பாலாசாஹேப் பந்த் பிரதிநிதி": "Balasaheb Pant Pratinidhi", "பி. டி. சீனிவாச அய்யங்கார்": "P. T. Srinivasa Iyengar", "புலியூர்க் கேசிகன்": "Puliyur Kesikan", "மறைமலையடிகள்": "Maraimalai Adigal", "மாக்சிம் கார்க்கி": "Maxim Gorky", "மு. இராகவையங்கார்": "M. Raghava Iyengar", "லியோ டால்ஸ்டாய்": "Leo Tolstoy", "வயலூர் சண்முகம்": "Vayalur Shanmugam",
            "கல்கி": "Kalki", "பாரதிதாசன்": "Bharathidasan", "சுப்பிரமணிய பாரதியார்": "Bharathiyar",
            "கம்பர்": "Kambar", "இளங்கோவடிகள்": "Ilango Adigal", "திருவள்ளுவர்": "Thiruvalluvar",
            "மாயூரம் வேதநாயகம் பிள்ளை": "Vedanayagam Pillai",
            "அ. க. நவநீதகிருட்டிணன்": "A. K. Navaneethakrishnan", "அ. கி. மூர்த்தி": "A. K. Moorthy", "அ. ச. ஞானசம்பந்தன்": "A. S. Gnanasambandan",
            "அ. திருமலைமுத்துசாமி": "A. Thirumalaimuthusamy", "அ. மு. பரமசிவானந்தம்": "A. M. Paramasivanandam", "அபிராமி பட்டர்": "Abirami Pattar",
            "அழ. வள்ளியப்பா": "Azha. Valliappa", "அவ்வை தி. க. சண்முகம்": "Avvai T. K. Shanmugam", "இரா. நெடுஞ்செழியன்": "R. Nedunchezhiyan",
            "உ. வே. சாமிநாதையர்": "U. V. Swaminatha Iyer", "என். வி. கலைமணி": "N. V. Kalaimani", "எஸ். எம். கமால்": "S. M. Kamal",
            "எஸ். எஸ். தென்னரசு": "S. S. Thennarasu", "எஸ். நவராஜ் செல்லையா": "S. Navaraj Chelliah", "ஏ. கே. வேலன்": "A. K. Velan",
            "ஔவை சு. துரைசாமிப் பிள்ளை": "Avvai S. Duraisamy Pillai", "ஔவை. சு. துரைசாமிப் பிள்ளை": "Avvai S. Duraisamy Pillai", "க. நா. சுப்ரமண்யம்": "Ka. Naa. Subramanyam",
            "கருணானந்தம்": "Karunanandam", "கவிமணி தேசிக விநாயகம் பிள்ளை": "Kavimani Desigavinayagam Pillai", "கா. அப்பாத்துரை": "K. Appadurai",
            "கா. கோவிந்தன்": "K. Govindan", "கா. ந. அண்ணாதுரை": "C. N. Annadurai", "கா. ம. வேங்கடராமையா": "K. M. Venkataramaiah",
            "கி. ஆ. பெ. விசுவநாதம்": "K. A. P. Viswanatham", "கி. வா. ஜகந்நாதன்": "Ki. Va. Jagannathan", "கு. சா. கிருஷ்ணமூர்த்தி": "K. S. Krishnamurthy",
            "குன்றக்குடி அடிகளார்": "Kundrakudi Adigalar", "கே. பி. நீலமணி": "K. P. Neelamani", "சக்திதாசன் சுப்பிரமணியன்": "Sakthidasan Subramanian",
            "சரோஜா ராமமூர்த்தி": "Saroja Ramamurthy", "சாமி. சிதம்பரனார்": "Sami. Chidambaranar", "சாவி": "Saavi",
            "சி. பாலசுப்பிரமணியன்": "C. Balasubramanian", "சி. பி. சிற்றரசு": "C. P. Chitrarasu", "சின்ன அண்ணாமலை": "Chinna Annamalai",
            "சு. சமுத்திரம்": "Su. Samuthiram", "சுந்தர சண்முகனார்": "Sundara Shanmuganar", "சுரதா": "Suratha",
            "செ. இராசு": "S. Rasu", "த. கோவேந்தன்": "T. Kovendhan", "தி. வை. சதாசிவ பண்டாரத்தார்": "T. V. Sadasiva Pandarathar",
            "திரு. வி. கலியாணசுந்தரனார்": "Thiru. V. Kalyanasundaram", "தெ. பொ. மீனாட்சிசுந்தரனார்": "T. P. Meenakshisundaram", "தொ. பரமசிவன்": "Tho. Paramasivan",
            "தொ. மு. சி. ரகுநாதன்": "T. M. C. Raghunathan", "தொ. மு. பாஸ்கரத் தொண்டைமான்": "T. M. Bhaskara Thondaiman", "ந. சுப்புரெட்டியார்": "N. Subbu Reddiar",
            "நா. பார்த்தசாரதி": "Na. Parthasarathy", "நா. வானமாமலை": "N. Vanamamalai", "நாமக்கல் கவிஞர் வெ. இராமலிங்கம் பிள்ளை": "Namakkal Kavignar V. Ramalingam Pillai",
            "நாரா. நாச்சியப்பன்": "Nara. Nachiappan", "நெ. து. சுந்தரவடிவேலு": "N. D. Sundaravadivelu", "ப. ஜீவானந்தம்": "P. Jeevanandham",
            "ப. ராமசாமி": "P. Ramasamy", "பம்மல் சம்பந்த முதலியார்": "Pammal Sambandha Mudaliar", "பாரதியார்": "Bharathiyar",
            "பாலூர் கண்ணப்ப முதலியார்": "Balur Kannappa Mudaliar", "புகழேந்திப் புலவர்": "Pugazhendhi Pulavar", "புதுமைப்பித்தன்": "Pudhumaipithan",
            "பூவை எஸ். ஆறுமுகம்": "Poovai S. Arumugam", "பூவை. எஸ். ஆறுமுகம்": "Poovai S. Arumugam", "பெ. தூரன்": "P. Thooran",
            "பெரியசாமித் தூரன்": "Periyasamy Thooran", "பெருஞ்சித்திரனார்": "Perunchithiranar", "பொ. திருகூடசுந்தரம்": "P. Thirukooda Sundaram",
            "மணவை முஸ்தபா": "Manavai Mustafa", "மயிலை சீனி. வேங்கடசாமி": "Mayilai Seeni. Venkatasamy", "மா. இராசமாணிக்கனார்": "M. Rajamanickam",
            "மாக்சிம் கார்க்கி (தமிழில்: தொ. மு. சி. ரகுநாதன்)": "Maxim Gorky (Tamil: T. M. C. Raghunathan)", "மீரா": "Meera", "மு. கருணாநிதி": "M. Karunanidhi",
            "மு. வரதராசனார்": "M. Varadarajan", "முடியரசன்": "Mudiyarasan", "முருகு சுந்தரம்": "Murugu Sundaram",
            "முல்லை முத்தையா": "Mullai Muthiah", "மேலாண்மை பொன்னுச்சாமி": "Melanmai Ponnusamy", "ரா. சீனிவாசன்": "R. Srinivasan",
            "ரா. பி. சேதுப்பிள்ளை": "R. P. Sethu Pillai", "ராஜம் கிருஷ்ணன்": "Rajam Krishnan", "லா. ச. ராமாமிர்தம்": "La. Sa. Ramamirtham",
            "வ. உ. சிதம்பரம் பிள்ளை": "V. O. Chidambaram Pillai", "வடுவூர் கே. துரைசாமி ஐயங்கார்": "Vaduvur K. Duraisamy Iyengar", "வல்லிக்கண்ணன்": "Vallikannan",
            "விந்தன்": "Vindhan", "வீராசாமி செட்டியார்": "Veerasamy Chettiar", "வெ. சாமிநாத சர்மா": "V. Swaminatha Sarma",
            "வெள்ளியங்காட்டான்": "Velliyangattan", "வை. மு. கோதைநாயகி அம்மாள்": "Vai. Mu. Kothainayaki Ammal"}
KIND_ROM = {"புதினம்": "Tamil novel", "வரலாற்றுப் புதினம்": "Tamil historical novel", "கவிதை": "Tamil poems",
            "காப்பியம்": "Tamil epic", "அற நூல்": "Tamil classic"}

def rom(b):
    """English-letter name, author and kind for a Tamil original (used in titles and search data only)."""
    if not b.get("original_ta"): return None
    name = " ".join(w.capitalize() for w in b["slug"].split("-"))
    return name, AUTH_ROM.get(b.get("author_ta", ""), ""), KIND_ROM.get(b.get("genre", ""), "Tamil book")

KURAL_ROM = json.load(open(os.path.join(ROOT, "books", "thirukkural", "rom.json"), encoding="utf-8"))   # chapter names in English letters, for search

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
    from collections import Counter
    from urllib.parse import quote
    books = load_books()
    by_author = Counter(b["author_ta"] for b in books)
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
<div id="res" class="res"></div><a class="allb" id="allb" href="""+chr(34)+BASE+"/books/"+chr(34)+""">"""+ICONS["books"]+"""<span><b>எல்லா நூல்களும்</b><small>முழுப் பட்டியல்</small></span><i>›</i></a><noscript><p class="lead">தேட JavaScript தேவை.</p></noscript>"""
    open(os.path.join(OUT, "search", "index.html"), "w", encoding="utf-8").write(page("தேடல் – Shared Chapter", "Shared Chapter நூல்களையும் அத்தியாயங்களையும் தேடுங்கள்.", "/search/", shell(sbody, "search")))

    # home
    ogb = next((b for b in books if os.path.exists(os.path.join(ROOT, "books", b["slug"], "cover.jpg"))), None)
    home_og = f'<meta property="og:image" content="{SITE_URL}/books/{ogb["slug"]}/cover.jpg">' if ogb else ""
    PREF = ["ponniyin-selvan", "sivagamiyin-sabatham", "thirukkural", "pudhumaipithan-kathaigal", "parthiban-kanavu", "study-in-scarlet", "art-of-war", "as-a-man-thinketh", "dracula", "en-sarithiram", "jekyll-and-hyde", "kalvanin-kadhali",
            "alai-osai", "thiyaga-bhoomi", "meditations", "adventures-of-sherlock-holmes", "treasure-island", "frankenstein", "pride-and-prejudice", "time-machine", "alices-adventures-in-wonderland", "jungle-book"]
    cats = {c[0]: [] for c in CATS}
    for i, b in enumerate(books):
        g = b.get("genre", "")
        if g not in CAT_OF: print(f"NOTE: {b['slug']}: genre {g!r} has no category in CATS, shown under essays")
        cats[CAT_OF.get(g, CATS[14])[0]].append((i, b))
    for v in cats.values(): v.sort(key=lambda x: PREF.index(x[1]["slug"]) if x[1]["slug"] in PREF else len(PREF))   # stable: well-known books first
    def cat_strip(cats, base): return '<nav class="cats" aria-label="வகைகள்">' + "".join(
        f'<a class="cat" href="{BASE}/{base}/{s}/"><span class="cs" style="background:{col}">' + "".join(f'<span class="cv">{cover_svg(b, i)}</span>' for i, b in cats[s][:3])
        + f'</span><b>{e(n)}</b></a>' for s, n, col, _ in CATS if cats[s]) + "</nav>"
    def row(title, cards, rid="", more=""):
        return (f'<section class="row sec"{f" id={chr(34)}{rid}{chr(34)}" if rid else ""}><div class="shh"><h2>{e(title)}</h2>'
                + (f'<a class="more" href="{more}" aria-label="{e(title)}: எல்லாம்">எல்லாம் ›</a>' if more else "") + f'</div><div class="shelf">{cards}</div></section>')
    def cat_rows(cats, base): return "".join(row(n, "".join(book_card(b, i) for i, b in cats[s][:12]), more=f"{BASE}/{base}/{s}/") for s, n, _, _ in CATS if cats[s])
    strip, shelves = cat_strip(cats, "category"), cat_rows(cats, "category")
    sbox = f'<a class="sbox slink" href="{BASE}/search/">{ICONS["search"]}<span>நூல் அல்லது ஆசிரியர்</span></a>'
    feat = next((b for b in books if b.get("featured")), books[0] if books else None)
    fi = books.index(feat) if feat else 0
    kcard = ""
    if feat and feat["chapters"]:
        kcard = (f'<section id="feat" class="kcard" data-slug="{feat["slug"]}"><a class="fcv cv kcv" href="{BASE}/books/{feat["slug"]}/">{cover_svg(feat, fi)}</a>'
                 f'<div class="ktx"><p class="kick">அதிகம் படிக்கப்படுவது</p><b class="ft"><a href="{BASE}/books/{feat["slug"]}/">{e(feat["title_ta"])}</a></b>'
                 f'<span class="fa">{e(feat["author_ta"])}</span><span class="fn">{len(feat["chapters"])} அத்தியாயங்கள்</span>'
                 f'<a class="btn" href="{BASE}/books/{feat["slug"]}/{feat["chapters"][0]["n"]}/">படிக்கத் தொடங்கு</a></div></section>')
    pop = [b for s_ in PREF for b in books if b["slug"] == s_]
    pop += [b for b in books if b not in pop][:max(0, 12 - len(pop))]
    popular = row("பிரபலமான நூல்கள்", "".join(book_card(b, books.index(b)) for b in pop[:12]), more=BASE + "/books/")
    yts = [b for b in books if yt_id(b)]
    listen = ""
    if yts:
        listen = '<section class="row sec"><div class="shh"><h2>YouTube-ல் கேளுங்கள்</h2><a class="more" href="https://www.youtube.com/@sharedchapter" rel="noopener">சேனல் ›</a></div><div class="shelf vids">' + "".join(
            f'<a class="vid" href="{e(b["youtube"])}" rel="noopener"><span class="th"><img src="https://i.ytimg.com/vi/{yt_id(b)}/mqdefault.jpg" alt="" loading="lazy"><i>{ICONS["yt"]}</i></span><b>{e(b["title_ta"])}</b><span>தமிழ் ஒலிப்புத்தகம்</span></a>' for b in yts) + '</div></section>'
    nch = sum(len(b["chapters"]) for b in books)
    nta = sum(bool(b.get("original_ta")) for b in books)
    main = f"""<h1 class="vh">இலவச தமிழ் புத்தகங்கள்</h1>
{sbox}
<div id="cont"></div>{kcard}
{strip}
<div class="langs"><a class="mrow" href="{BASE}/tnpsc/"><i class="mi ta">✓</i><span><b>TNPSC குரூப் 4 பொதுத்தமிழ்</b><small>இலவசப் பாடமும் பயிற்சிக் கேள்விகளும்</small></span><em>›</em></a></div>
{popular}{shelves}{listen}
<div class="langs"><a class="mrow" href="{BASE}/tamil/"><i class="mi ta">அ</i><span><b>தமிழ் நூல்கள்</b><small>{nta} நூல்கள்</small></span><em>›</em></a><a class="mrow" href="{BASE}/english/"><i class="mi en">A</i><span><b>ஆங்கில நூல்கள்</b><small>தமிழில் மொழிபெயர்த்தவை · {len(books) - nta} நூல்கள்</small></span><em>›</em></a></div>
<p class="tagline">{len(books)} நூல்கள் · {nch} அத்தியாயங்கள் · முழுவதும் இலவசம் · விளம்பரம் இல்லை</p>"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page(
        "Free Tamil Books Online – இலவச தமிழ் புத்தகங்கள் படிக்க | Shared Chapter",
        "Read free Tamil books online: Ponniyin Selvan, Sivagamiyin Sabatham, Thirukkural, Bharathiyar poems and world classics in Tamil. இலவச தமிழ் நாவல்கள், கவிதைகள் – " + ", ".join(b["title_ta"] for b in books[:5]) + ". EPUB download, no ads, no sign-up.",
        "/", shell(main), home_og + '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": "Shared Chapter", "alternateName": "Free Tamil Books", "url": SITE_URL + "/", "inLanguage": "ta",
            "potentialAction": {"@type": "SearchAction", "target": SITE_URL + "/search/?q={q}", "query-input": "required name=q"}}, ensure_ascii=False) + "</script>"))
    urls.append("/")

    # exam practice
    ehtml, el, en_ = exams.render("exams/tnpsc-g4-tamil.txt", REPO + "/issues/new")
    os.makedirs(os.path.join(OUT, "tnpsc"), exist_ok=True)
    open(os.path.join(OUT, "tnpsc", "index.html"), "w", encoding="utf-8").write(page("TNPSC குரூப் 4 பொதுத்தமிழ்: இலவசப் பாடமும் பயிற்சிக் கேள்விகளும் | Shared Chapter",
        f"TNPSC Group 4 General Tamil free practice: {el} பாடங்கள், {en_} கேள்விகள் விடை விளக்கத்துடன். எழுத்து, சந்திப்பிழை, வேர்ச்சொல், எதிர்ச்சொல், திருக்குறள், தமிழ் அறிஞர்கள்.", "/tnpsc/", shell(ehtml, "")))
    urls.append("/tnpsc/")

    # all books
    allb = '<h1>எல்லா நூல்களும்</h1>' + sbox + strip + '<div class="grid">' + "".join(book_card(b, i) for i, b in enumerate(books)) + "</div>"
    os.makedirs(os.path.join(OUT, "books"), exist_ok=True)
    open(os.path.join(OUT, "books", "index.html"), "w", encoding="utf-8").write(page("All Free Tamil Books – எல்லா தமிழ் நூல்களும் | Shared Chapter", "All free Tamil books on Shared Chapter: Kalki novels, Thirukkural, Silappathikaram, Kambaramayanam, Bharathiyar and world classics in Tamil. தமிழில் படிக்கக் கிடைக்கும் அனைத்து நூல்களும்.", "/books/", shell(allb, "books")))
    urls.append("/books/")

    for s, n, _, _ in CATS:
        if not cats[s]: continue
        os.makedirs(os.path.join(OUT, "category", s), exist_ok=True)
        gbody = f'<h1>{e(n)}</h1><p class="lead">{len(cats[s])} நூல்கள்</p><div class="grid">' + "".join(book_card(b, i) for i, b in cats[s]) + "</div>"
        open(os.path.join(OUT, "category", s, "index.html"), "w", encoding="utf-8").write(page(f"{n} – இலவச தமிழ் நூல்கள் (Free Tamil {s.replace('-', ' ')}) | Shared Chapter", f"{n}: {len(cats[s])} தமிழ் நூல்கள் இலவசமாகப் படிக்க. " + ", ".join(b["title_ta"] for _, b in cats[s][:6]) + ".", f"/category/{s}/", shell(gbody, "books")))
        urls.append(f"/category/{s}/")

    # books written in Tamil, and English books in translation: each laid out like the home page, topic by topic
    for lg, h, sub, ttl, own in (("tamil", "தமிழ் நூல்கள்", "தமிழிலேயே எழுதப்பட்ட நூல்கள்", "Original Tamil Books – தமிழ் நூல்கள்", True), ("english", "ஆங்கில நூல்கள்", "தமிழில் மொழிபெயர்த்த ஆங்கில நூல்கள்", "English Classics in Tamil – ஆங்கில நூல்கள் தமிழில்", False)):
        lc = {s: [x for x in v if bool(x[1].get("original_ta")) == own] for s, v in cats.items()}
        lb = [(i, b) for i, b in enumerate(books) if bool(b.get("original_ta")) == own]
        lp = sorted(lb, key=lambda x: PREF.index(x[1]["slug"]) if x[1]["slug"] in PREF else len(PREF))[:12]
        act = "ta" if own else "en"
        os.makedirs(os.path.join(OUT, lg, "all"), exist_ok=True)
        open(os.path.join(OUT, lg, "index.html"), "w", encoding="utf-8").write(page(f"{ttl} | Shared Chapter", f"{sub}: {len(lb)} நூல்கள், முழுவதும் இலவசம். " + ", ".join(b["title_ta"] for _, b in lp[:6]) + ".", f"/{lg}/",
            shell(f'<h1 class="ph">{h}</h1><p class="lead">{sub} · {len(lb)}</p>{sbox}{cat_strip(lc, lg)}' + row("பிரபலமான நூல்கள்", "".join(book_card(b, i) for i, b in lp), more=f"{BASE}/{lg}/all/") + cat_rows(lc, lg), act)))
        urls.append(f"/{lg}/")
        for s, n, lst in [("all", "எல்லாம்", lb)] + [(s, n, lc[s]) for s, n, _, _ in CATS if lc[s]]:
            os.makedirs(os.path.join(OUT, lg, s), exist_ok=True)
            open(os.path.join(OUT, lg, s, "index.html"), "w", encoding="utf-8").write(page(f"{n} – {h} | Shared Chapter", f"{sub}, {n}: {len(lst)} நூல்கள்.", f"/{lg}/{s}/",
                shell(f'<h1>{h if s == "all" else e(n)}</h1><p class="lead">{"" if s == "all" else h + " · "}{len(lst)}</p><div class="grid">' + "".join(book_card(b, i) for i, b in lst) + "</div>", act)))
            urls.append(f"/{lg}/{s}/")

    for i, b in enumerate(books):
        bdir = os.path.join(OUT, "books", b["slug"]); os.makedirs(bdir, exist_ok=True)
        og = ""
        ogf = next((f for f in ("cover.png", "cover.jpg") if os.path.exists(os.path.join(ROOT, "books", b["slug"], f))), None)
        if ogf:
            og = f'<meta property="og:image" content="{SITE_URL}/books/{b["slug"]}/{ogf}"><meta name="twitter:card" content="summary_large_image">'
        for f in ("cover.svg", "cover.png", "cover.jpg"):
            src = os.path.join(ROOT, "books", b["slug"], f)
            if os.path.exists(src): put_cover(src, os.path.join(bdir, f))
        bpath = f"/books/{b['slug']}/"
        chl = "".join(f'<li><a href="{BASE}{bpath}{c["n"]}/" data-ch="{b["slug"]}/{c["n"]}"><span class="no">{c["n"]}</span><span class="ct">{e(c["title"])}<small>{e(c["title_en"])}</small></span><span class="mins">{max(1, round(c["words"]/120))} நிமி.</span></a></li>' for c in b["chapters"])
        yt = f'<a class="btn ghost" href="{e(b["youtube"])}" rel="noopener">{ICONS["yt"]} ஒலிப்புத்தகமாகக் கேளுங்கள்</a>' if b.get("youtube") else ""
        first = f'<a class="btn" href="{BASE}{bpath}{b["chapters"][0]["n"]}/">படிக்க</a>' if b["chapters"] else '<span class="btn off">விரைவில்</span>'
        ld = {"@context": "https://schema.org", "@type": "Book", "name": b["title_ta"], "alternateName": b["title_en"], "inLanguage": "ta",
              "author": {"@type": "Person", "name": b["author_en"]}, "translationOfWork": {"@type": "Book", "name": b["title_en"], "inLanguage": "en"},
              "isAccessibleForFree": True, "url": SITE_URL + bpath, "numberOfPages": len(b["chapters"])}
        r = rom(b)
        if r:
            ld.pop("translationOfWork"); ld["alternateName"] = r[0]; ld["author"] = {"@type": "Person", "name": b["author_ta"], "alternateName": r[1]}; ld["genre"] = r[2]
        if og: ld["image"] = f'{SITE_URL}/books/{b["slug"]}/{ogf}'
        mins = sum(max(1, round(c["words"]/120)) for c in b["chapters"])
        rtime = f"{mins} நிமி." if mins < 60 else f"{round(mins/60)} மணி நேரம்"
        gc = CAT_OF.get(b.get("genre", ""))
        chips = (f"<a href='{BASE}/category/{gc[0]}/'>{e(b['genre'])}</a>" if gc else "") + "".join(f"<span>{e(x)}</span>" for x in (str(b.get("year") or ""), "தமிழ் மூல நூல்" if b.get("original_ta") else "தமிழில் மொழிபெயர்ப்பு") if x)
        cvf = cover_file(b); nby = by_author[b["author_ta"]]
        talk = '' if not API else f"""<a class='bkau bkcm' href='{BASE}/community/?slug={b['slug']}'>{ICONS['comm']}<span><b>இந்த நூல் பற்றிப் பேசுங்கள்</b><small>பிடித்த வரி, கருத்து, கேள்வி</small></span><em>சமூகம் ›</em></a>"""
        body = f"""<section class="bk"><div class="bkbg"{f' style="--cv:url({BASE}{bpath}{cvf})"' if cvf else ""}></div>
<div class="bkcard"><div class="bktop"><span class="cv">{cover_svg(b,i)}</span><div><h1>{e(b['title_ta'])}</h1>{f"<p class='bken'>{e(b['title_en'])}</p>" if b['title_en'] else ""}<div class="chips">{chips}</div></div></div>
<p class="about">{e(b.get('about',''))}</p>
<div class="bkst"><a href="#reviews" id="rating"><b>☆</b><small>மதிப்பிடுங்கள்</small></a><div><b>{rtime}</b><small>வாசிக்கும் நேரம்</small></div><div><b>{len(b['chapters'])}</b><small>அத்தியாயங்கள்</small></div></div>
<div class="bkact"><button data-save="{b['slug']}">{ICONS['lib']}<span>நூலகம்</span></button><button data-offline="{e(json.dumps([BASE + bpath] + [BASE + bpath + str(c['n']) + '/' for c in b['chapters']]))}" title="இணையம் இல்லாமல் படிக்கச் சேமி">{ICONS['down']}<span>பதிவிறக்கு</span></button><a href="{REPO}/releases/download/{epub_tag(b['slug'])}/{b['slug']}.epub" rel="nofollow" title="Kindle / Play Books-க்கான EPUB">{ICONS['epub']}<span>EPUB</span></a>{share(SITE_URL + bpath, b['title_ta'] + ' – தமிழில் இலவசமாகப் படியுங்கள்:').replace('class="btn ghost wa"', '').replace(' பகிருங்கள்', '<span>பகிர்</span>')}</div>
<div class="bkgo" data-go="{b['slug']}">{first}</div></div>
<a class="bkau" href="{BASE}/search/?q={quote(b['author_ta'])}"><i>{e(b['author_ta'][:1])}</i><span><b>{e(b['author_ta'])}</b><small>{f"இந்தத் தளத்தில் {nby} நூல்கள்" if nby > 1 else "ஆசிரியர்"}</small></span>{'<em>மற்ற நூல்கள் ›</em>' if nby > 1 else ""}</a>
{f'<div class="btns bkyt">{yt}</div>' if yt else ""}</section>
{talk}
<h2>அத்தியாயங்கள்</h2><ol class="chs">{chl}</ol>
{'' if not API else f'''<section class="rv" id="reviews" data-slug="{b['slug']}"><h2>வாசகர் மதிப்புரைகள்</h2><div class="rvsum"></div><div class="rvform"></div><div class="rvlist"></div></section>'''}
<p class="note">{"தமிழ் மூல நூல், பொது உரிமை / நாட்டுடைமை. எழுத்துரு மூலம்" if b.get('original_ta') else "இந்த மொழிபெயர்ப்பு AI உதவியுடன் செய்யப்பட்டு, படிப்படியாகத் திருத்தப்படுகிறது. மூலம்"}: <a href="{e(b.get('source',''))}">{source_name(b)}</a>{(" – இலவசப் பகிர்வு அனுமதியுடன், நன்றி" if "Madurai" in source_name(b) else " (CC BY-SA)") if b.get('original_ta') else " (பொது உரிமை)"}.</p>"""
        ten = f" ({b['title_en']})" if b["title_en"] else ""
        if r:
            btitle = f"{b['title_ta']} ({r[0]}) – {b['author_ta']} | Free {r[2]} online | Shared Chapter"
            bdesc = f"{r[0]} by {r[1]} – read the full {r[2]} free online. {b['title_ta']} – {b['author_ta']}, முழுவதும் இலவசமாகப் படியுங்கள், EPUB பதிவிறக்கம். " + b.get("about", "")[:80]
            if b["slug"] == "thirukkural":
                btitle = "திருக்குறள் பொருளுடன் – Thirukkural with meaning in Tamil | 1330 குறள்கள்"
                bdesc = "Thirukkural with meaning in Tamil – all 1330 kurals in 133 adhikarams, free to read online. திருக்குறள் – திருவள்ளுவர், 1330 குறள்களும் எளிய தமிழில் பொருளுடன், இலவசமாக. EPUB பதிவிறக்கம்."
        else:
            en = b["title_en"] or b["title_ta"]   # people search "metamorphosis in tamil", so the English name leads
            if len(en) > 45: en = re.split(r"[;:,]", en)[0]
            btitle = f"{en} in Tamil – {b['title_ta']} ({b['author_ta']}) | Read free online"
            bdesc = f"{en} by {b['author_en']} in Tamil – read the full book free online, no sign-up, free EPUB download. {b['title_ta']} – {b['author_ta']}, தமிழில் முழுவதும் இலவசமாக. " + b.get("about", "")[:80]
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
            yr = f" ({b['year']})" if b.get('year') else ""
            chnote = f"""<p class="note">{e(b['author_ta'])}, <i>{e(b['title_ta'])}</i>{yr} · தமிழ் மூல நூல், பொது உரிமை. எழுத்துரு: <a href="../">{source_name(b)}</a> (CC BY-SA).</p>""" if b.get('original_ta') else f"""<p class="note" data-ai>மூலம்: {e(b['author_en'])}, <i>{e(b['title_en'])}</i>{yr}, பொது உரிமை.</p>"""
            text = "".join(f'<p class="ph"><b>{et(p[2:])}</b>' if p.startswith("§§") else f'<p class="verse kr"><small>{et(p.split(chr(10))[0])}</small>{"<br>".join(et(x) for x in p.split(chr(10))[1:])}' if re.match(r"குறள் \d+\n", p) else f'<p class="por{"" if p.startswith("பொருள்") else " sm"}"><b>{et(p.split(": ", 1)[0])}:</b> {et(p.split(": ", 1)[1])}' if re.match("(பொருள்|சொற்பொருள்|குறிப்பு|உரை): ", p) and b["slug"] == "thirukkural" else f"<p>{et(p)}" if "\n" not in p else f'<p class="verse">{et(p).replace(chr(10), "<br>")}' for p in c["paras"])   # </p> may be left out in HTML
            yt = b.get("youtube")
            # assets/app.js adds the buttons, the share link, the AI note and the comments box
            body = f"""<header class="rbar"><a class="back" href="{BASE}{bpath}" aria-label="நூல் பக்கம்">‹</a><div class="rt"><b>{e(b['title_ta'])}</b><span>அத்தியாயம் {c['n']}<em id="left"></em></span></div>{f'<a class="ytb" href="{e(yt)}" rel="noopener" aria-label="YouTube-ல் கேளுங்கள்">{ICONS["yt"]}</a>' if yt else ""}</header><div class="prog"><i id="pbar"></i></div>
<article class="text" id="text" data-key="{b['slug']}/{c['n']}"><p class="ch">{e(b['title_ta'])} · அத்தியாயம் {c['n']}</p><h1>{e(c['title'])}</h1>{text}
<div class="endbox">{f'<a class="btn ghost" href="{e(yt)}" rel="noopener">{ICONS["yt"]} இந்த நூலை YouTube-ல் கேளுங்கள்</a>' if yt else ""}</div><nav class="pager">{nav}</nav>{chnote}</article>"""
            ctitle = f"{c['title']} – {b['title_ta']} அத்தியாயம் {c['n']} | Shared Chapter"
            cdesc = f"{b['title_ta']} ({b['title_en'] or rom(b)[0]}) அத்தியாயம் {c['n']}: {c['title']}. " + (c["paras"][0].lstrip("§")[:120] if c["paras"] else "")
            if b["slug"] == "thirukkural":   # people search "vaan sirappu thirukkural with meaning"
                ctitle = f"{c['title']} ({KURAL_ROM[str(c['n'])]}) – திருக்குறள் அதிகாரம் {c['n']} பொருளுடன் | Thirukkural with meaning"
                cdesc = f"{KURAL_ROM[str(c['n'])]} – Thirukkural adhikaram {c['n']}, all 10 kurals with meaning in Tamil. {c['title']}: குறள் {c['n'] * 10 - 9}–{c['n'] * 10}, எளிய தமிழில் பொருளுடன். " + c["paras"][0].split(chr(10), 1)[-1].replace(chr(10), " ")
            open(os.path.join(cdir, "index.html"), "w", encoding="utf-8").write(page(
                ctitle, cdesc,
                cpath, body, og, body_class="reader paper"))
            urls.append(cpath)

    # my library: filled in by the script from what this browser has read or saved
    os.makedirs(os.path.join(OUT, "library"), exist_ok=True)
    lbody = ('<h1>என் நூலகம்</h1>'
             '<div id="mylib" class="mylib"></div>')
    open(os.path.join(OUT, "library", "index.html"), "w", encoding="utf-8").write(page("என் நூலகம் – Shared Chapter", "நீங்கள் படிக்கும் நூல்கள்.", "/library/", shell(lbody, "lib")))
    # installable app + offline reading (EPUBs: site/epubs.py puts them in the "epubs" release)
    json.dump({"name": "Shared Chapter – தமிழ் நூல்கள்", "short_name": "Shared Chapter", "lang": "ta", "start_url": BASE + "/", "scope": BASE + "/",
               "display": "fullscreen", "display_override": ["fullscreen", "standalone"], "background_color": "#05080f", "theme_color": "#0a0f1c",
               "icons": [{"src": BASE + "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                         {"src": BASE + "/assets/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]},
              open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False)
    open(os.path.join(OUT, "sw.js"), "w").write(SW.replace("__V__", ASSET_V))

    # account and settings
    os.makedirs(os.path.join(OUT, "me"), exist_ok=True)
    def link(href, mark, b, small="", ext=False): return f'<a class="mrow" href="{href}"{" rel=noopener" if ext else ""}>{mark}<span><b>{b}</b>{f"<small>{small}</small>" if small else ""}</span><em>›</em></a>'
    def sw(i, b, small): return f'<button class="mrow" id="{i}" type="button" role="switch" aria-checked="false"><span><b>{b}</b><small>{small}</small></span><u></u></button>'
    def seg(k, b, opts): return f'<div class="mset"><b>{b}</b><div class="seg" data-k="{k}">' + "".join(f'<button type="button" data-v="{v}">{n}</button>' for v, n in opts) + "</div></div>"
    mbody = ('<div class="me"><h1 class="vh">என் கணக்கு</h1><div id="meac" class="mbox"></div>'
        '<section class="mbox"><h2>தோற்றம்</h2>' + sw("theme", "இரவு நிறம்", "இருட்டில் கண்ணுக்கு இதமான கருப்புப் பின்னணி") + seg("sc-lang", "தளத்தின் மொழி", (("ta", "தமிழ்"), ("en", "English"))) + '</section>'
        '<section class="mbox"><h2>அறிவிப்புகள்</h2>' + sw("nbooks", "புதிய நூல்கள்", "புதிய நூல்கள் வந்ததும் போனில் தெரிவி") + sw("nreplies", "என் பதிவுக்குக் கருத்து", "சமூகத்தில் யாராவது கருத்து எழுதினால் தெரிவி") + '<p class="mnote" id="nnote" role="status" hidden></p></section>'
        '<section class="mbox"><h2>வாசிப்பு</h2><p class="msample" id="msample">அகர முதல எழுத்தெல்லாம் ஆதி பகவன் முதற்றே உலகு.</p>'
        '<div class="mset"><b>எழுத்து அளவு</b><div class="seg"><button type="button" data-z="-1" aria-label="எழுத்து சிறியது">அ−</button><span id="mfs"></span><button type="button" data-z="1" aria-label="எழுத்து பெரியது">அ+</button></div></div>'
        + seg("sc-mode", "பின்னணி", (("paper", "காகிதம்"), ("sepia", "செபியா"), ("night", "இரவு"))) + seg("sc-ff", "எழுத்து வகை", (("serif", "அச்சு"), ("sans", "எளிய"))) + seg("sc-lh", "வரி இடைவெளி", (("1.5", "நெருக்கம்"), ("1.75", "இயல்பு"), ("2.1", "விசாலம்"))) + seg("sc-flow", "படிக்கும் முறை", (("page", "பக்கம் பக்கமாக"), ("scroll", "கீழே உருட்டு"))) + '</section>'
        '<section class="mbox"><h2>ஆப்பும் பதிவிறக்கமும்</h2><button class="mrow" id="minst" type="button"><span><b>ஆப் போல நிறுவு</b><small>முகப்புத் திரையில் Shared Chapter ஐகான் வரும்</small></span><em>›</em></button>'
        '<button class="mrow" id="moff" type="button" hidden><span><b>பதிவிறக்கிய நூல்களை நீக்கு</b><small></small></span><em>›</em></button>'
        '<button class="mrow" id="mhist" type="button"><span><b>படித்த வரலாற்றை அழி</b><small>படித்த இடங்கள் எல்லாம் நீங்கும். நூலகத்தில் சேர்த்த நூல்கள் இருக்கும்.</small></span><em>›</em></button></section>'
        '<section class="mbox"><h2>உதவி</h2>' + link(REPO + "/issues/new", "", "பிழை அல்லது கருத்தைச் சொல்லுங்கள்", "", True) + link("https://www.youtube.com/@sharedchapter", "", "YouTube சேனல்", "", True) + link(BASE + "/privacy/", "", "தனியுரிமைக் கொள்கை") + link(BASE + "/terms/", "", "பயன்பாட்டு விதிமுறைகள்") + '</section>'
        '<section class="mbox" id="madm" hidden></section></div>'
        f'<script src="{BASE}/assets/me.js?v={ASSET_V}" defer></script>')
    open(os.path.join(OUT, "me", "index.html"), "w", encoding="utf-8").write(page("என் கணக்கு – Shared Chapter", "கணக்கு, வாசிப்பு அமைப்புகள், அறிவிப்புகள்.", "/me/", shell(mbody, "me")))
    # the site in English: assets/en.js holds the words; it is loaded only by readers who choose English
    ad = os.path.join(ROOT, "site", "assets")
    D = json.load(open(os.path.join(ad, "en.json"), encoding="utf-8"))
    D["s"].update({n: D["cats"][s] for s, n, _, _ in CATS}); del D["cats"]
    D["t"] = {}
    for b in books:   # Tamil books get their names in English letters
        r = rom(b)
        if r: D["t"].update({b["title_ta"]: r[0], b["author_ta"]: r[1]})
        else: D["t"].update({b["title_ta"]: b["title_en"], b["author_ta"]: b["author_en"]})
    D["t"] = {k: v for k, v in D["t"].items() if v}
    open(os.path.join(OUT, "assets", "en.js"), "w", encoding="utf-8").write(open(os.path.join(ad, "en.js"), encoding="utf-8").read().replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":"))))
    if os.path.exists(os.path.join(OUT, "assets", "en.json")): os.remove(os.path.join(OUT, "assets", "en.json"))

    # privacy policy (needed for Google sign-in)
    os.makedirs(os.path.join(OUT, "privacy"), exist_ok=True)
    pbody = """<h1>தனியுரிமைக் கொள்கை</h1>
<div class="prose l-ta">
<p>Shared Chapter (sharedchapter.org) என்பது பொது உரிமை (Public Domain) நூல்களின் தமிழ் மொழிபெயர்ப்புகளை இலவசமாக வழங்கும் வலைத்தளம். விளம்பரங்கள் இல்லை; உங்கள் தகவலை யாருக்கும் விற்பதில்லை.</p>
<h2>பதிவு இல்லாமல் படிக்கும்போது</h2>
<p>நீங்கள் படித்த இடம், நூலகம், எழுத்து அளவு போன்ற அமைப்புகள் உங்கள் சாதனத்தின் உலாவியில் (localStorage) மட்டுமே சேமிக்கப்படும். அவை எங்களுக்கு அனுப்பப்படுவதில்லை.</p>
<h2>"அதிகம் படிக்கப்படுவது" எண்ணிக்கை</h2>
<p>ஒரு நூலின் அத்தியாயத்தைத் திறக்கும்போது, அந்த நூலுக்கு நாளுக்கு ஒரு எண்ணிக்கை மட்டும் சேர்க்கிறோம் (நூலின் பெயரும் தேதியும் மட்டும்). யார் படித்தார் என்பதோ, IP முகவரியோ சேமிக்கப்படுவதில்லை.</p>
<h2>Google மூலம் உள்நுழையும்போது</h2>
<p>Google எங்களுக்கு உங்கள் பெயர், சுயவிவரப் படம், ஒரு கணக்கு அடையாள எண் ஆகியவற்றை மட்டும் தருகிறது. உங்கள் மின்னஞ்சல் முகவரியை நாங்கள் சேமிப்பதில்லை. நாங்கள் சேமிப்பவை: உங்கள் பெயர் மற்றும் படம் (மதிப்புரை, கருத்துகளுக்கு அருகில் காட்ட), நீங்கள் படித்த இடம், நூலகம், வாசிப்பு அமைப்புகள் (எந்தச் சாதனத்திலும் தொடர), நீங்கள் எழுதும் மதிப்புரைகள், கருத்துகள்.</p>
<p>இவை Cloudflare சேவையகத்தில் சேமிக்கப்படுகின்றன. மதிப்புரைகளும் கருத்துகளும் சமூகப் பதிவுகளும் விருப்பங்களும் எங்களிடம் சேமிக்கப்படுகின்றன; மதிப்புரை, கருத்து, சமூகப் பதிவு ஆகியவை உங்கள் பெயர், படத்துடன் அனைவருக்கும் தெரியும்.</p>
<h2>அறிவிப்புகள்</h2>
<p>அமைப்புகளில் நீங்களே இயக்கினால் மட்டுமே அறிவிப்புகள் வரும். அதற்காக உங்கள் உலாவி தரும் ஓர் அறிவிப்பு முகவரியைச் சேமிக்கிறோம். நீங்கள் அணைத்ததும் அது நீக்கப்படும்.</p>
<h2>நீக்குதல்</h2>
<p>உங்கள் மதிப்புரை அல்லது கருத்தை அதன் கீழுள்ள "நீக்கு" மூலம் எப்போது வேண்டுமானாலும் நீக்கலாம். உங்கள் கணக்கையும் எல்லாத் தகவல்களையும் முழுமையாக நீக்க, <a href="https://github.com/Viswa8699/Sharedchapter/issues">GitHub</a> வழியாக அல்லது எங்கள் YouTube சேனல் மூலம் கேளுங்கள்.</p>
<h2>குக்கீகள், கண்காணிப்பு</h2>
<p>விளம்பர அல்லது கண்காணிப்பு குக்கீகள் இல்லை. Google உள்நுழைவு பொத்தான் Google-இன் சொந்தக் கொள்கையின்படி இயங்குகிறது.</p>
<p><small>கடைசியாகப் புதுப்பிக்கப்பட்டது: டிசம்பர் 2026</small></p>
</div>
<div class="prose l-en">
<p>Shared Chapter (sharedchapter.org) offers free Tamil books: Tamil originals and Tamil translations of public domain books. There are no ads, and we never sell your information.</p>
<h2>Reading without an account</h2>
<p>Your reading position, library and settings are kept only in this browser (localStorage). They are not sent to us.</p>
<h2>The "most read" count</h2>
<p>When you open a book, we add one to that book's count for the day (only the book and the date). We do not store who read it or any IP address.</p>
<h2>When you sign in with Google</h2>
<p>Google gives us only your name, profile picture and an account number. We do not store your email address. We store your name and picture (shown beside what you post), your reading position, library and reading settings (so that you can continue on any device), and the reviews, comments, community posts and likes you add. Reviews, comments and community posts are visible to everyone with your name and picture. All of this is kept on Cloudflare.</p>
<h2>Notifications</h2>
<p>You get notifications only if you turn them on in the settings. For that we store a notification address that your browser gives us. It is removed when you turn them off.</p>
<h2>Deleting</h2>
<p>You can delete your own reviews, comments and posts at any time. To delete your account and everything in it, ask us through <a href="https://github.com/Viswa8699/Sharedchapter/issues">GitHub</a> or our YouTube channel.</p>
<h2>Cookies and tracking</h2>
<p>There are no advertising or tracking cookies. The Google sign-in button works under Google's own policy.</p>
<p><small>Last updated: December 2026</small></p>
</div>"""
    open(os.path.join(OUT, "privacy", "index.html"), "w", encoding="utf-8").write(page("தனியுரிமைக் கொள்கை – Shared Chapter", "Shared Chapter தனியுரிமைக் கொள்கை.", "/privacy/", shell(pbody, "lib")))

    os.makedirs(os.path.join(OUT, "community"), exist_ok=True)
    cbody = """<div class="fd" id="feed"><h1>சமூகம்</h1><p class="lead">படித்த நூல்களில் பிடித்த வரிகளையும் கருத்துகளையும் பகிருங்கள்.</p><div id="fdnew"></div><div id="fdf"></div><div id="fdl"></div><noscript><p class="lead">இந்தப் பக்கத்துக்கு JavaScript தேவை.</p></noscript></div>"""
    open(os.path.join(OUT, "community", "index.html"), "w", encoding="utf-8").write(page("வாசகர் சமூகம் – தமிழ் நூல்கள் பற்றிய கருத்துகள் | Shared Chapter", "தமிழ் வாசகர்கள் படித்த நூல்களில் பிடித்த வரிகளையும் கருத்துகளையும் பகிரும் இடம்.", "/community/", shell(cbody, "comm")))
    urls.append("/community/")

    os.makedirs(os.path.join(OUT, "terms"), exist_ok=True)
    tbody = """<h1>பயன்பாட்டு விதிமுறைகள்</h1>
<div class="prose l-ta">
<p>Shared Chapter (sharedchapter.org) இலவச வாசிப்புத் தளம். இதைப் பயன்படுத்துவதன் மூலம் கீழ்க்கண்டவற்றை ஏற்கிறீர்கள்.</p>
<h2>நூல்கள்</h2>
<p>இங்குள்ள மூல நூல்கள் அனைத்தும் பொது உரிமை (Public Domain). தமிழ் மொழிபெயர்ப்புகள் AI உதவியுடன் செய்யப்பட்டு படிப்படியாகத் திருத்தப்படுகின்றன; பிழைகள் இருக்கலாம். தனிப்பட்ட வாசிப்புக்கும் பகிர்வுக்கும் இலவசமாகப் பயன்படுத்தலாம்.</p>
<h2>கணக்கு</h2>
<p>Google மூலம் உள்நுழைவது விருப்பம் மட்டுமே. உங்கள் கணக்கை நீங்களே பாதுகாக்க வேண்டும். தகவல்களை எப்படிக் கையாள்கிறோம் என்பது <a href="/privacy/">தனியுரிமைக் கொள்கையில்</a> உள்ளது.</p>
<h2>மதிப்புரைகள், கருத்துகள், சமூகப் பதிவுகள்</h2>
<p>மரியாதையாக எழுதுங்கள். திட்டுதல், வெறுப்புப் பேச்சு, விளம்பரம், ஸ்பேம், பிறர் தனிப்பட்ட தகவல், சட்டவிரோத உள்ளடக்கம் கூடாது. இவற்றை முன்னறிவிப்பின்றி நீக்கவும், மீண்டும் மீறும் கணக்குகளைத் தடுக்கவும் எங்களுக்கு உரிமை உண்டு. நீங்கள் எழுதுவதற்கு நீங்களே பொறுப்பு.</p>
<h2>உத்தரவாதம் இல்லை</h2>
<p>இந்தச் சேவை "உள்ளபடியே" இலவசமாக வழங்கப்படுகிறது. எப்போதும் இயங்கும் என்றோ பிழையற்றது என்றோ உத்தரவாதம் இல்லை. இந்த விதிமுறைகளை அவ்வப்போது புதுப்பிக்கலாம்.</p>
<p><small>கடைசியாகப் புதுப்பிக்கப்பட்டது: டிசம்பர் 2026</small></p>
</div>
<div class="prose l-en">
<p>Shared Chapter (sharedchapter.org) is a free reading site. By using it, you accept the following.</p>
<h2>Books</h2>
<p>The original works here are in the public domain or nationalised. The Tamil translations of English books are made with the help of AI and corrected step by step, so there may be mistakes. They are free for personal reading and sharing.</p>
<h2>Account</h2>
<p>Signing in with Google is optional. Please keep your own account safe. How we handle information is explained in the <a href="/privacy/">privacy policy</a>.</p>
<h2>Reviews, comments and community posts</h2>
<p>Please be respectful. Abuse, hate speech, advertising, spam, other people's private information and illegal content are not allowed. We may remove such posts without notice and block accounts that keep breaking the rules. You are responsible for what you write.</p>
<h2>No guarantee</h2>
<p>This service is offered free of charge, as it is. We cannot guarantee that it will always work or be free of errors. These terms may be updated from time to time.</p>
<p><small>Last updated: December 2026</small></p>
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
