"""Tidy and check the hidden Tamil books from Wikisource: chapter titles and stray marks. --publish shows them on the site.
  python pipeline/tamil_check.py [--publish slug,slug]"""
import argparse, glob, json, os, re
ap = argparse.ArgumentParser(); ap.add_argument("--publish", default=""); a = ap.parse_args()
pub = {x for x in a.publish.split(",") if x}
ZW = re.compile("[\ufeff\u200b\u200e\u200f\u00ad]")
word = "அத்தியாயம்"
def tidy(t, n):
    t = ZW.sub("", t).replace("{", "").replace("}", "")
    t = re.sub(r"^\s*\d+\s*\.\s*", "", t).strip() or t.strip()
    if re.fullmatch(r"[\d.\s]+", t): t = f"{word} {int(re.search(r'[0-9]+', t).group())}"
    return re.sub(r"\s+", " ", t)
for f in sorted(glob.glob("books/*/book.json")):
    b = json.load(open(f, encoding="utf-8"))
    if not (b.get("original_ta") and b.get("hidden")): continue
    d = os.path.dirname(f); T = json.load(open(d + "/titles.json", encoding="utf-8")); warn = []; tot = 0; word = "பகுதி" if any(re.match(r"பகுதி \d", x) for x in T.values()) else "அத்தியாயம்"
    for p in sorted(glob.glob(d + "/ta/chapter-*.md")):
        s = open(p, encoding="utf-8").read(); n = str(int(re.search(r"(\d+)\.md", p).group(1)))
        new = tidy(T[n], n)
        head, body = re.match(r"(---\n.*?\n---\n\n)# [^\n]*\n\n?(.*)", s, re.S).groups()
        body = ZW.sub("", body)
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
    print(f"{b['slug']}: {len(t)} ch, {tot//1000}k chars, dup {dup}, cover {os.path.exists(d+'/cover.jpg')}, {warn[:6]} | {t[0][:25]} / {t[1][:30] if len(t)>1 else ''} / {t[-1][:30]}")
