"""Makes books of scanned Tamil Wikisource pages that people have proofread (branch "scans", see get_scans.py).

  python pipeline/scan_book.py --look scans/*.json.xz                       one line a book: how well it splits into chapters
  python pipeline/scan_book.py --list scans/x.json.xz                       its chapter titles
  python pipeline/scan_book.py --make batch.txt --scans <dir>               books/<slug>/ (hidden) for every line
      batch.txt: <scan name without .json.xz> | slug=… | title=… | author=… | genre=… | year=… | about=… | skip=<regex> | level=<1-4> | from=<page> | to=<page>
                  | add=<page>:<title>;… (a chapter whose heading is missing) | merge=<regex of headings that start nothing> | name=<n>:<title>;…
                  | heads=<regex: every heading that matches starts a chapter> | per=<so many short scenes to a chapter> | split=<letters: cut longer chapters into parts> | drop=<regex: short lines to leave out> | end=<text: the last chapter stops before it> | start=<text: the first chapter begins after it>

Chapters start where a centred heading stands that the contents page also lists; without a usable contents page, at the headings
of the largest print that gives a sensible number of chapters. A paragraph cut by the end of a page is joined again."""
import argparse, collections, difflib, glob, json, lzma, os, re, sys, urllib.parse

SIZE = {"larger": 1, "big": 1, "x-larger": 2, "xx-larger": 3, "xxx-larger": 4, "xxxx-larger": 5}
GONE = re.compile(r"^(gap|gap2|gap\+|rule|custom rule|dhr|nop|css image crop|djvu page link.*|raw[ _]image|\*\*\*|multicol.*|dotted toc page listing|li|brace2|நாட்டுடைமைப்பொதுக்களம்|rh|எண்|page break|em|fqm|=|!|செங்குத்து.*)$", re.I)
LAST = re.compile(r"^(hwe|hyphenated word end)$", re.I); FIRST = re.compile(r"^(hws|hyphenated word start)$", re.I)
SKIP = re.compile(r"^(பொருளடக்க|உள்ளடக்க|உள்ளுறை|பதிப்புரை|அணிந்துரை|வாழ்த்துரை|பதிப்பாளர்|விலை|எழுதிய|ஆசிரியரின் (பிற|மற்ற|நூல்)|எங்கள் வெளியீ|எமது வெளியீ|பிற நூல்|விளம்பர|மதிப்புரை|நன்றியுரை|நன்றி$|காணிக்கை|சமர்ப்பண|பிழை ?திருத்த|உரிமை|அச்சிட்டோர|முதற் ?பதிப்பு|இரண்டாம் ?பதிப்பு|மேற்கோள் நூல்|துணை ?நூற்|அரும்பத|சொற்குறிப்பு|குறிப்பகராதி|முதற்குறிப்பு)")
TOC = re.compile(r"(பொருள்? ?-?அடக்க|பொருளடக்க|உள்ளடக்க|உள்ளுறை|உள்ளே|பொருட் ?குறிப்பு|கட்டுரைகள்|கதைகள்|பக்கம்|பக்க ?எண்)")
norm = lambda s: re.sub(r"[^\u0B80-\u0BFF]", "", re.sub(r"அத்தியாயம்|அதிகாரம்", "", s))


def split_args(s):
    out, depth, cur = [], 0, ""
    for c in re.findall(r"\{\{|\}\}|\[\[|\]\]|.", s, re.S):
        if c in ("{{", "[["): depth += 1
        elif c in ("}}", "]]"): depth -= 1
        if c == "|" and depth == 0: out.append(cur); cur = ""
        else: cur += c
    return out + [cur]


def template(m):
    a = split_args(m[1]); name = a[0].strip().lower().replace("–", "-").replace("_", " "); a = a[1:]
    pos = [x for x in a if not re.match(r"\s*[a-zA-Z_ -]+\s*=", x)] or [re.sub(r"^\s*\w+\s*=", "", x) for x in a if re.match(r"\s*1\s*=", x)]
    if name == "rh" and "\x01" in m[1]: return "\n\n\x03" + " ".join(a).strip() + "\x04\n\n"   # a heading set as a running head
    if GONE.match(name): return " " if name.startswith("gap") else "\n\n" if name in ("nop", "rule", "dhr", "***", "custom rule") else ""
    if FIRST.match(name): return ""
    if LAST.match(name): return pos[-1] if pos else ""
    if name == "sic": return (pos[1] if len(pos) > 1 and pos[1].strip() else pos[0]) if pos else ""
    if name in ("ts", "fs", "left margin", "pline", "letter-spacing", "block center", "center block"): t = pos[-1] if pos else ""
    elif name in ("dtpl", "tlr", "tl"): t = " ".join(pos)
    elif name == "largeinitial" : t = pos[0] if pos else ""
    else: pos = [x for x in pos if not re.fullmatch(r"\s*[\d.]+(em|px|%)\s*", x)]; t = max(pos, key=len) if pos else ""
    if name in SIZE: return f"\x01{SIZE[name]}" + t.strip() + "\x02"
    if name in ("center", "c", "centered box"): return "\n\n\x03" + t.strip() + "\x04\n\n"
    if name in ("block center", "center block"): return "\n\n\x05" + t.strip("\n") + "\x06\n\n"
    if name in ("right", "float right", "block right"): return "\n" + t.strip() + "\n"
    return t


def page(t):
    """[(kind, size, text)] of one page: kind h = heading, p = prose, v = verse."""
    t = t.replace("\ufeff", "").replace("\u200b", "").replace("\u200e", "").replace("\u00ad", "").replace("\u200d", "").replace("\u200c", "").replace("\r", "")
    t = re.sub(r"<noinclude>.*?</noinclude>|<!--.*?-->|<ref[^>/]*>.*?</ref>|<ref[^>]*/>|<references[^>]*>|</?section[^>]*>|__[A-Z]+__|\{\|.*?\|\}|\[\[(?:File|Image|படிமம்|பகுப்பு|Category):[^\]]*\]\]", "", t, flags=re.S)
    t = re.sub(r"<center>(.*?)</center>", lambda m: "\n\n{{c|" + m[1].replace("|", "|") + "}}\n\n", t, flags=re.S | re.I)
    t = re.sub(r"<big>(.*?)</big>", r"{{larger|\1}}", t, flags=re.S); t = re.sub(r"<poem[^>]*>(.*?)</poem>", "\n\n\x05\\1\x06\n\n", t, flags=re.S); t = re.sub(r"<br\s*/?>", "\n", t)
    for _ in range(9):
        n = re.sub(r"\{\{((?:(?!\{\{|\}\}).)*)\}\}", template, t, flags=re.S)
        if n == t: break
        t = n
    t = re.sub(r"^(={2,5})\s*(.*?)\s*\1\s*$", "\n\n\x03\x013\\2\x02\x04\n\n", t, flags=re.M)
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t); t = re.sub(r"</?[a-zA-Z][^>]*>|'{2,}|\{\{|\}\}|&nbsp;", " ", t).replace("&amp;", "&"); t = re.sub(r"&?[a-z]{2,6};", " ", t)
    out, verse = [], False
    for b in re.split(r"\n\s*\n", re.sub(r"(\x05|\x06)", r"\n\n\1\n\n", t)):
        if "\x05" in b: verse = True; continue
        if "\x06" in b: verse = False; continue
        size = max([int(x) for x in re.findall(r"\x01(\d)", b)] or [0]); mid = "\x03" in b or "\x04" in b
        whole = bool(re.fullmatch(r"\s*(\x03\s*)?(\x01\d[^\x02]*\x02\s*)+(\x04\s*)?", b))
        lines = [re.sub(r"[ \t\u00a0]+", " ", re.sub(r"\x01\d|[\x02-\x04]", "", x)).strip() for x in b.split("\n")]; lines = [x for x in lines if x]
        if not lines: continue
        s = " ".join(lines)
        if re.fullmatch(r"\W*\d{1,3}\W*", s) and not size:
            if out: out.append(("h", 0, s))   # the first thing on a page is its page number
            continue
        if (mid or whole) and len(s) < 110 and (size or len(s) < 45) and re.search("[\u0B80-\u0BFF]|\\d", s): out.append(("h", size, s))
        elif not re.search(r"[\u0B80-\u0BFFA-Za-z]", s): continue
        elif verse or mid and len(lines) > 1 or len(lines) > 2 and max(map(len, lines)) < 62: out.append(("v", 0, "\n".join(lines)))
        else: out.append(("p", 0, s))
    return out


def load(f): return {int(k): v for k, v in json.load(lzma.open(f, "rt", encoding="utf-8")).items()}


def parts(d, a=None, z=None):
    """The whole book as one run of (kind, size, text, page), cut paragraphs joined."""
    out = []
    for n in sorted(k for k in d if k and (not a or k >= a) and (not z or k <= z)):
        if d[n][0] == 0: continue
        for i, (k, s, t) in enumerate(page(d[n][1])):
            if i == 0 and out and k == "p" and out[-1][0] == "p" and not re.search(r"[.?!:;”\"’')—…|*]\s*$", out[-1][2]): out[-1] = (*out[-1][:2], re.sub(r"-$", "", out[-1][2]) + ("" if out[-1][2].endswith("-") else " ") + t, out[-1][3])
            else: out.append((k, s, t, n))
    return out


def contents(d):
    """Titles on the contents page(s) near the front."""
    got, last = [], 0
    for n in sorted(k for k in d if 0 < k <= 30):
        raw = d[n][1]; flat = re.sub(r"<noinclude>(.*?)</noinclude>", " ", raw, flags=re.S)
        flat = re.sub(r"dotend|&[a-z]+;|symbol\s*=\s*[^|}]*|[\d.]+(em|px|%)|\b(width|dottext|spaces|cols?)\s*=[^|}]*", " ", flat)
        rows = [re.sub(r"\[\[(?:[^\]|]*\|)?|\]\]|\{\{[^{}|]*\|?|\}\}|<[^>]+>|'{2,}|\|[-+}]?|width=\S+", " ", x) for x in re.split(r"\n|<br\s*/?>|\{\{Dtpl|\{\{[Dd]JVU page link", flat)]
        rows = [x for x in rows if re.search(r"\d\s*[\W_]*$|^\s*[\W_]*\d+\s*[.)]", x) and re.search("[\u0B80-\u0BFF]{2}", x)]
        if TOC.search(flat[:700]) and len(rows) >= 3 or got and len(rows) >= 5 and len(rows) * 130 > len(flat): got += rows; last = n
        elif got and len(rows) < 3: break
    J = r"\s\d.,;:)(|\-–—…_*'’‘=\"“”·•\[\]{}"   # not \\W: that would eat the pulli and vowel signs
    T = [re.sub(rf"^[{J}]+|[{J}]+$", "", x) for x in got]
    T = [x + ")" if x.count("(") > x.count(")") else x for x in T]
    return [x for x in T if 1 < len(norm(x)) and len(x) < 110 and not SKIP.match(x) and not re.fullmatch(r'\W*(பக்கம்|எண்|பக்க எண்)\W*', x)], last


PRESS = re.compile(r"(நிலையம்|பதிப்பகம்|வெளியீ|புத்தகாலயம்|நூலகம்,|பிரசுர|பப்ளி|அச்சக|விலை|ரூ\.|சென்னை|முதற்? ?பதிப்பு|பதிப்பு ?:|ஆசிரியர்\s*:|எம்\.ஏ|நூல்கள்?$|கழக வெளி|உரிமை)")
PART = re.compile(r"^\W*(\d+|[IVXLC]+|ஒன்று|இரண்டு|மூன்று|நான்கு|ஐந்து|ஆறு|ஏழு|எட்டு|ஒன்பது|பத்து|(அத்தியாயம்|அதிகாரம்|பகுதி|பாகம்|காட்சி|அங்கம்|இயல்|காண்டம்)\W*\S{0,8})\W*$")


def chapters(d, book="", level=None, a=None, z=None, add=(), merge=None, heads=None, drop=None):
    P = [b for b in parts(d, a, z) if not (drop and len(b[2]) < 110 and re.search(drop, b[2]))]; T, last = contents(d); nb = norm(book); how, best = "", None
    H = [(i, s, t) for i, (k, s, t, n) in enumerate(P) if k == "h"]
    size = lambda starts: [sum(len(P[j][2]) for j in range(x, y)) for x, y in zip(starts, starts[1:] + [len(P)])]
    if heads is not None: best, how = {i: re.sub(r"\s*[-–—]+\s*(?=\d)", " ", t) for i, s, t in H if heads and re.search(heads, t)}, "heads"
    if best is None and len(T) >= 3 and not level:   # walk through the contents in order; each title is looked for after the one before it
        cand = [(i, norm(re.sub(r"^\W*[\dIVX]+\W+", "", t))) for i, (k, s, t, n) in enumerate(P) if n > last and (k == "h" or len(t) < 75 and "\n" not in t)]
        at, i0, seen = {}, -1, 0
        for x in T:
            q = norm(x)
            def like(k):
                if not k: return 0
                r = difflib.SequenceMatcher(None, k, q).ratio() if abs(len(k) - len(q)) <= max(3, len(q) // 2) else 0
                if len(q) > 5 and k.endswith(q): return .95   # book title and chapter title in one block
                return max(r, .85 if min(len(k), len(q)) > 7 and (k in q or q in k) else 0)
            hit = next(((i, k) for need in (.93, .8) for i, k in cand if i > i0 and like(k) >= need), None)
            if hit and (not at or True): at[hit[0]] = x; seen += 1; i0 = hit[0]
        cover = sum(size(sorted(at))) / max(1, sum(len(x[2]) for x in P)) if at else 0
        if seen >= .8 * len(T) and cover > .7: best, how = at, f"contents {seen}/{len(T)}"
    if best is None:
        tot = sum(len(x[2]) for x in P)
        for lv in ([level] if level else (5, 4, 3, 2, 1)):
            at = {i: t for i, s, t in H if s >= lv and norm(t) != nb and P[i][3] > last}
            n = len([x for x in size(sorted(at)) if x > 400]) if at else 0
            if n >= 3 and (tot / n < 45000 or n >= 12): best, how = at, f"size {lv}"; break
    if not best and not add: return None, P, T, "no chapters"
    num = lambda s: int(m[1]) if (m := re.match(r"\W*(?:(?:அத்தியாயம்|அதிகாரம்|இயல்|காட்சி|கதிர்க்? ?கொத்து|கதை)\W*)?(\d{1,3})(?!\d)", s)) else None
    st = sorted(best)   # a number left out between two numbered headings: its heading was printed in another size
    for x, y in zip([-1] + st, st):
        m, n = num(P[x][2]) if x >= 0 else 0, num(P[y][2])
        if m is None or n is None or not m + 1 < n <= m + 12: continue
        i = x
        for k in range(m + 1, n):
            j = next((j for j in range(i + 1, y) if len(P[j][2]) < 90 and "\n" not in P[j][2] and P[j][3] > last and num(P[j][2]) == k and (P[j][0] == "h" or re.fullmatch(r"\W*\d+\W*", P[j][2]) or not re.search(r"[.,;]\s*$", P[j][2]))), None)
            if j is not None: best[j] = P[j][2]; i = j
    for n, name in add:
        j = next((j for j, b in enumerate(P) if b[3] == n and b[0] == "h" and difflib.SequenceMatcher(None, norm(b[2]), norm(name)).ratio() > .7), None)
        if j is None: j = next(j for j, b in enumerate(P) if b[3] >= n); P.insert(j, ("h", 1, name, n)); best = {i + (i >= j): v for i, v in best.items()}
        best[j] = name
    if merge: best = {i: v for i, v in best.items() if not re.search(merge, v)}
    st = sorted(best); out = []; group = ""
    for x, y in zip(st, st[1:] + [len(P)]):
        body = P[x + 1:y]; title = re.sub(r"\s+", " ", best[x]).strip(" .:-–—*")
        if out and sum(len(b[2]) for b in out[-1][1]) < 120:   # number and title on two lines; anything else that short was a title page
            p = out.pop()
            if PART.match(title) and not PART.match(p[0]): group = p[0] if norm(p[0]) != nb and not PRESS.search(p[0]) else ""   # several stories, each numbered from 1
            title = f"{p[0]}. {title}" if PART.match(p[0]) else f"{p[0]} {title}" if re.match(r"\W*\d+\W", p[0]) and not re.match(r"\W*\d", title) and not sum(len(b[2]) for b in p[1]) else title
        if any(title == n for _, n in add) and (m := re.match(r"(.*\S) 1$", title)) and norm(m[1]) != norm("அத்தியாயம்"): group = m[1]
        out.append((f"{group} {title}" if group and re.fullmatch(r"\W*\d+\W*", title) else title, body))
    while len(out) > 3 and (PRESS.search(out[0][0]) or SKIP.match(out[0][0])): out.pop(0)
    while len(out) > 3 and (PRESS.search(out[-1][0]) or SKIP.match(out[-1][0])): out.pop()
    return [c for c in out if sum(len(b[2]) for b in c[1]) >= 200], P, T, how


def group(C, per):
    """Short scenes of a play, so many to a chapter."""
    out = []
    for i in range(0, len(C), per):
        g = C[i:i + per]; a, b = ((re.findall(r"\d+", x[0]) or [""])[i] for x, i in ((g[0], 0), (g[-1], -1))); word = re.sub(r"\s*\d.*$", "", g[0][0]).rstrip(" .-–:")
        out.append((f"{word} {a}–{b}" if a and b and a != b else g[0][0], [x for t, body in g for x in [("h", 1, t, 0), *body]]))
    return out


def split(C, size):
    """A long run without headings is cut into parts of about that many letters, between two paragraphs."""
    out = []
    for t, body in C:
        tot = sum(len(b[2]) for b in body); k = round(tot / size)
        if k < 2 or tot < 1.5 * size: out.append((t, body)); continue
        parts, done = [[]], 0
        for b in body:
            if done >= tot * len(parts) / k and len(parts) < k and len(b[2]) > 30 and not (parts[-1] and parts[-1][-1][0] == "h"): parts.append([])
            parts[-1].append(b); done += len(b[2])
        out += [(f"பகுதி {i}" if len(C) == 1 else f"அத்தியாயம் {m[1]} (பகுதி {i})" if (m := re.fullmatch(r"\W*(\d+)\W*", t)) else f"{t} – {i}", x) for i, x in enumerate(parts, 1)]
    return out


def gaps(d):
    """Pages the scan lacks: where the printed page number runs ahead of the scan's page number. [(scan page, pages lost)]"""
    K = sorted(k for k in d if k); pn = {}
    for n in K:
        m = re.search(r"<noinclude>(.*?)</noinclude>", d[n][1], re.S); c = re.sub(r"<[^>]*>|\[\[[^\]]*\]\]", "", (m[1] if m else "") + d[n][1][:40])
        pn[n] = {int(q) - n for q in re.findall(r"(?<![\d=:-])(\d{1,3})(?![\d%])", c)}
    off = collections.Counter(x for v in pn.values() for x in v); real = [o for o, c in off.items() if c >= 5]; run = []
    for n in K:
        for o in pn[n]:
            if o in real and sum(o in pn.get(j, ()) for j in range(n - 8, n + 9)) >= 4 and (not run or run[-1][1] != o): run.append((n, o))
    return [(b[0], b[1] - a[1]) for a, b in zip(run, run[1:])] + [(n, "no page") for n in range(1, K[-1]) if n not in d]


def text(body):
    o = []
    for k, s, t, _ in body:
        t = re.sub(r"[ \t]+([,.;:?!])", r"\1", re.sub(r"(?m)^[ \t]*:+[ \t]*", "", t)).strip()
        if k == "h":
            if s == 0 and re.fullmatch(r"\W*\d+\W*", t): continue   # a page number
            if re.search("[\u0B80-\u0BFF]{2}", t) or re.fullmatch(r"\W*\d+\W*", t): o.append("* * *" if re.fullmatch(r"\W*\d+\W*", t) else t)
        else: o.append(t)
    while o and o[0] == "* * *": o.pop(0)
    return clean("\n\n".join(o))


def clean(t):
    t = re.sub(r"\bhw[es]\|([^|\n]*)\|(\S*)", r"\2", t); t = re.sub(r"\b(right|center|larger|smaller|gap|rule)\|", "", t)
    t = re.sub(r"(?m)^ *\d ?= ?\d+px *$|(?<=\s)\d=\d+px(?=\s|$)", "", t)
    t = re.sub(r"(?m)^[:;*#|  \t]+(?=\S)", lambda m: m[0] if "* *" in m[0] else "", t); t = re.sub(r"[{}|\\]|_{2,}", " ", t)
    return re.sub(r"[ \t]{2,}", " ", re.sub(r" +([,.;?!])", r"\1", re.sub(r"(?<=\S):{2,3}(?=\S)", " ", t))).strip()


END = re.compile(r"^\W*(-*\s*)?(முற்றும்|முற்றிற்று|முற்றுப் ?பெற்றது|சுபம்)\W*$")
ADS = re.compile(r"(பதிப்பகம்|நிலையம்|புத்தகாலயம்|அச்சக|அச்சிட்டோர்|(?<![\u0b80-\u0bff])பிரஸ்|PRINTERS|Printers|Press\b|PRESS|வெளியீடுகள்|ஆசிரியரின் (பிற|மற்ற)|(எங்கள்|எமது|பிற|வின்|ரின்) (வெளியீ|நூல்கள்)|Approved by|விலை ?(ரூ|:)|ரூ\. ?\d+|நூல்கள்\W*$)")


def trim(body):
    """Cuts advertisements and press lines off the end of the last chapter."""
    for i, b in enumerate(body):
        if i > len(body) * .6 and END.match(b[2]): return body[:i], body[i:]
    cut = next((i for i in range(max(1, len(body) - 40), len(body)) if b_short(body[i]) and ADS.search(body[i][2]) and sum(len(x[2]) for x in body[i:]) < 6000 and all(len(x[2]) < 400 for x in body[i:]) and sum(bool(re.search(r"[.?!][\"”’']?\s*$", x[2])) for x in body[i:]) <= (len(body) - i) * .5), None)
    return (body[:cut], body[cut:]) if cut else (body, [])


b_short = lambda b: len(b[2]) < 160


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("files", nargs="*"); ap.add_argument("--look", action="store_true"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--make"); ap.add_argument("--scans", default="scans"); a = ap.parse_args()
    for f in a.files:
        d, name = load(f), os.path.basename(f)[:-8]; C, P, T, how = chapters(d, re.sub(r"\.(pdf|djvu)$", "", name)); tot = sum(len(x[2]) for x in P)
        if C is None: print(f"-- | {name} | {tot} | {len(d)} | {how}, contents {len(T)}, headings {sum(x[0]=='h' for x in P)}"); continue
        L = [sum(len(b[2]) for b in c[1]) for c in C]
        print(f"{len(C)} | {name} | {tot} | {len(d)} | {how} | in chapters {100*sum(L)//max(1,tot)}% | longest {max(L)} | {C[0][0][:25]} / {C[-1][0][:25]}", flush=True)
        if a.list:
            for (t, _), n in zip(C, L): print("    ", n, t)
    if not a.make: return
    for line in open(a.make, encoding="utf-8"):
        if not line.strip() or line[0] == "#": continue
        x = [p.strip() for p in line.split(" | ")]; o = dict(p.split("=", 1) for p in x[1:]); slug = o["slug"]; dr = f"books/{slug}"; d = load(f"{a.scans}/{x[0]}.json.xz")
        C, P, T, how = chapters(d, o["title"], int(o.get("level", 0)) or None, int(o.get("from", 0)), int(o.get("to", 0)), [(int(x.split(":")[0]), x.split(":", 1)[1]) for x in o.get("add", "").split(";") if x], o.get("merge"), o.get("heads"), o.get("drop")); skip = re.compile(o["skip"]) if o.get("skip") else None
        C = [c for c in C or [] if not SKIP.match(c[0]) and not (skip and skip.search(c[0]))]
        if not C: print("NO CHAPTERS", slug); continue
        
        if o.get("start"): b0 = C[0][1]; i = next((i for i, b in enumerate(b0) if o["start"] in b[2]), None); C[0] = (C[0][0], b0[i + 1:] if i is not None else b0)
        body = C[-1][1]; i = next((i for i, b in enumerate(body) if o.get("end") and o["end"] == b[2].strip()), None) or next((i for i, b in enumerate(body) if o.get("end") and o["end"] in b[2]), None); body, off = (body[:i], body[i:]) if i else trim(body); C[-1] = (C[-1][0], body)
        if o.get("per"): C = group(C, int(o["per"]))
        if o.get("split"): C = split(C, int(o["split"]))
        os.makedirs(dr + "/ta", exist_ok=True); titles = {}; names = {int(x.split(":")[0]): x.split(":", 1)[1] for x in o.get("name", "").split(";") if x}
        for g in glob.glob(dr + "/ta/*.md"): os.remove(g)
        for n, (t, body) in enumerate(C, 1):
            if re.fullmatch(r"\W*(\S+ ?கொத்து|கதை|அத்தியாயம்|அதிகாரம்)?\W*\d*\W*", t) and body and body[0][0] == "h" and len(norm(body[0][2])) > 2: t, body = body[0][2], body[1:]   # its name stands on the next line
            t = re.sub(r"^[\s\ufeff]*(?:(அத்தியாயம்|அதிகாரம்)?\s*[\dIVXivx]+\s*[.:)\-–—]\s*(?=\S)|[\dIVX]+ (?=[\u0b80-\u0bff]{2}))", "", t).strip(" :'‘’`\ufeff") or t; num = re.fullmatch(r"\W*(\d+)\W*", t); t = names.get(n) or (f"அத்தியாயம் {num[1]}" if num else t if norm(t) else f"அத்தியாயம் {n}"); titles[str(n)] = t
            fm = {"book": slug, "chapter": n, "title_en": "", "title_ta": t, "source_page": x[0], "part": ""}
            open(f"{dr}/ta/chapter-{n:02d}.md", "w", encoding="utf-8").write("---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in fm.items()) + f"---\n\n# {t}\n\n{text(body)}\n")
        json.dump(titles, open(dr + "/titles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); f = dr + "/book.json"
        b = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"colors": ["#2a1a10", "#e2b05a"], "motif": "moon", "youtube": "", "hidden": True}
        b = dict({"slug": slug, "title_ta": "", "author_ta": "", "title_en": "", "author_en": "", "original_ta": True, "about": "", "genre": "", "year": "", "source": "", "source_name": "தமிழ் விக்கிமூலம்"}, **b)
        b.update(title_ta=o["title"], author_ta=o["author"], genre=o.get("genre", ""), year=o.get("year", ""), source="https://ta.wikisource.org/wiki/" + urllib.parse.quote("அட்டவணை:" + x[0].replace(" ", "_")))
        if o.get("about"): b["about"] = o["about"]
        json.dump(b, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(slug, len(C), "chapters", how, "| LOST PAGES" if (g := gaps(d)) else "", g or "", "| cut:", sum(len(x[2]) for x in off), " / ".join(x[2] for x in off)[:160].replace("\n", " ") if off else "", "| ends:", C[-1][1][-1][2][-110:].replace("\n", " "))


if __name__ == "__main__": main()
