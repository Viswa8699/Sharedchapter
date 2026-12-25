"""Tidy and check the hidden Tamil books from Wikisource: chapter titles and stray marks. --publish shows them on the site.
  python pipeline/tamil_check.py [--publish slug,slug]"""
import argparse, glob, json, os, re
ap = argparse.ArgumentParser(); ap.add_argument("--publish", default=""); a = ap.parse_args()
DROP = {"diwan-lodabada-singh-bahadur": [1, 2, 3, 4], "kollimalai-kullan": [1], "aval-oru-mohanam": [1], "thaai-gorky": [1, 2, 3], "samuthira-kathaigal": [14, 15], "tamil-thatha-uvesa": [65],
    "chera-mannar-varalaru": [2, 3, 4], "maaveerar-marudhupandiyar": [15, 18, 19], "aagayamum-boomiyumaai": [16], "eechampaai": [1], "oru-kottukku-veliye": [2], "oru-sathiyathin-azhugai": [13], "kaagidha-uravu": [12], "kutram-paarkkil": [18],
    "neruppu-thadayangal": [1], "paalaippura": [1, 2], "moottam": [12], "achame-naragam": [17], "thungabathirai": [18], "needhidevan-mayakkam": [1], "komalathin-kobam": [1, 9], "pullin-idhazhgal": [1],
    "romapuri-pandian": [3, 4, 5], "andaman-kaidhi": [1, 2], "nizhal-mugangal": [38, 39], "othai-veedu": [1, 36, 37], "sethupathi-mannar-varalaru": [45], "sivagangai-seemai": [1, 16], "maanaavaaripoo": [35], "navakaali-yaathirai": [1], "enadhu-naadaga-vaazhkai": [1],
    "dan-breen-thodarum-payanam": [28, 29, 30], "kumari-selvaa": [5], "pavazha-paspam": [7], "enadhu-kathaigalin-kathaigal": [1], "sanga-kaala-vallalgal": [10]}   # essays by other hands, blurbs, imprint pages
pub = {x for x in a.publish.split(",") if x}
ZW = re.compile("[\ufeff\u2060\u200b\u200e\u200f\u00ad]")
word = "அத்தியாயம்"
def tidy(t, n):
    t = ZW.sub("", t).replace("{", "").replace("}", "")
    if "/" in t and not re.search(r"/\s*\d", t): t = t.split("/", 1)[1]
    if re.search(r"[^\d\s→./-]", t) and "→" in t: t = t.replace("→", "")
    t = re.sub(r'^\s*"\s+', "", t)
    t = re.sub(r"^\s*\d+\s*\.\s*", "", t).strip() or t.strip()
    if re.fullmatch(r"[\d.\s]+", t): t = f"{word} {int(re.search(r'[0-9]+', t).group())}"
    return re.sub(r"\s+", " ", t)
# a drop capital leaves "சு யம்பு": join a one-letter first word to the next, unless it can be a word by itself
CL = "[\u0b85-\u0bb9][\u0bbe-\u0bcd\u0bd7]*"
ALONE = {"மே", "நீ", "பூ", "கை", "தீ", "ஈ", "ஓ", "ஆ", "ஏ", "வா", "போ", "மா", "தா", "பை", "மை", "தை", "நா", "ஐ", "கோ", "சீ", "சே", "பா", "வை", "ஊ", "ஹா", "ஹூ"}
def dropcap(p):
    m = re.match(rf"([‘“'\"(]*)({CL}) (?=[\u0b95-\u0bb9])((?:{CL})+)", p)
    if m and (m.group(2) not in ALONE or re.match("[டணனழளறலரங]|[\u0b95-\u0bb9]\u0bcd", m.group(3))) and not m.group(2).endswith("\u0bcd"):
        return m.group(1) + m.group(2) + p[m.end(2) + 1:]
    return p
def heading(p): return not p.startswith("'") and not p.endswith("_") and (len(p) < 60 and "\n" not in p and not p.rstrip().endswith((".", "?", "”", '"', ",", ";", ":")) or re.match(r"\d+\. ", p) and len(p) < 60)
def renumber(d, T, drop):
    keep = [n for n in sorted(map(int, T)) if n not in drop]
    for i, n in enumerate(keep, 1):
        s = open(f"{d}/ta/chapter-{n:02d}.md", encoding="utf-8").read()
        open(f"{d}/ta/chapter-{i:02d}.md", "w", encoding="utf-8").write(re.sub(r"(?m)^chapter: \d+$", f"chapter: {i}", s, count=1))
    for n in range(len(keep) + 1, max(map(int, T)) + 1): os.remove(f"{d}/ta/chapter-{n:02d}.md")
    return {str(i): T[str(n)] for i, n in enumerate(keep, 1)}
for f in sorted(glob.glob("books/*/book.json")):
    b = json.load(open(f, encoding="utf-8"))
    if not (b.get("original_ta") and b.get("hidden")): continue
    d = os.path.dirname(f); T = json.load(open(d + "/titles.json", encoding="utf-8")); warn = []; tot = 0; word = "பகுதி" if any(re.match(r"பகுதி \d", x) for x in T.values()) else "அத்தியாயம்"
    if b["slug"] in DROP and not b.get("tidied"): T = renumber(d, T, DROP[b["slug"]])
    b["tidied"] = 1; joins = []; w0 = word
    for p in sorted(glob.glob(d + "/ta/chapter-*.md")):
        s = open(p, encoding="utf-8").read(); n = str(int(re.search(r"(\d+)\.md", p).group(1)))
        new = tidy(T[n], n)
        head, body = re.match(r"(---\n.*?\n---\n\n)# [^\n]*\n\n?(.*)", s, re.S).groups()
        ps = [x.strip() for x in ZW.sub("", body).split("\n\n") if x.strip()]
        if "→" in new or re.search(r"/\d+", new) or re.fullmatch(r"[\d\-]+", new):   # no real title on the contents page: the text may start with it
            new = f"{word} {int(n)}"
            while ps and (re.sub(r"\s+", " ", ps[0]).strip(" .") in (b["title_ta"], "Subisena") or ps[0].startswith("ரூ. 5,000")): ps.pop(0)
            mark = bool(re.match(r"அத்தியாயம்\s*—", ps[0])) and bool(ps.pop(0))
            if (mark or not ps[0].startswith(("“", '"', "‘"))) and (mark or heading(ps[0])): new = tidy(ps.pop(0).strip("‘’"), n)
        for i in range(min(4, len(ps))):
            q = dropcap(ps[i])
            if q != ps[i]: joins.append(ps[i][:14]); ps[i] = q
        body = "\n\n".join(ps) + "\n"
        body = re.sub(r"(?m)^\s*(?:\d+\s*[.]?\s*)?" + re.escape(new) + r"\s*$\n*", "", body, count=1) if len(body.split("\n\n")[0]) < 90 else body
        head = re.sub(r"(?m)^title_ta: .*$", lambda m: "title_ta: " + json.dumps(new, ensure_ascii=False), head)
        T[n] = new; open(p, "w", encoding="utf-8").write(head + f"# {new}\n\n{body}"); tot += len(body)
        lat = len(re.findall(r"[A-Za-z]{3,}", body)); mk = re.findall(r"\{\{|\}\}|\[\[|<[a-z/]|&[a-z]+;|�|https?:", body)
        if mk or lat > 60 and lat * 30 > len(body) / 10: warn.append(f"{n}:{len(mk)}marks/{lat}latin")
        if len(body) < 400: warn.append(f"{n}:short{len(body)}")
    json.dump(T, open(d + "/titles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if b["slug"] in pub: b["hidden"] = False; b.pop("hidden")
    json.dump(b, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    t = list(T.values()); dup = len(t) - len(set(t))
    print(f"{b['slug']}: {len(t)} ch, {tot//1000}k chars, dup {dup}, cover {os.path.exists(d+'/cover.jpg')}, {warn[:6]} joins {len(joins)} {joins[:5]} | {t[0][:25]} / {t[1][:30] if len(t)>1 else ''} / {t[-1][:30]}")
    if "→" in str(t) or re.search(r"/\d", str(t)): print("   BAD TITLES", t[:5])
