"""Mends vowel signs that the scanner set twice on one letter (துா → தூ, றாே → றோ), with the words of the books we already have.

  python pipeline/tamil_joins.py --words words.json.xz [--write] slug …      (words.json.xz comes from tamil_repair.py)"""
import argparse, glob, json, lzma, re, unicodedata
S = "[\u0bbe-\u0bcd]"; BAD = re.compile("[\u0bbe-\u0bcd]{2}"); W = re.compile("[\u0b80-\u0bff]+")
SURE = [("\u0bbe\u0bbf", "ரி"), ("\u0bbe\u0bc0", "ரீ"), ("\u0bbe\u0bc1", "ரு"), ("ு\u0bbe", "ூ"), ("ூ\u0bbe", "ூ"), ("ர\u0bc1\u0bc7", "றோ"), ("ர\u0bc1\u0bc6", "றொ"), ("\u0bbe\u0bc7", "\u0bcb"), ("\u0bbe\u0bc6", "\u0bca"), ("\u0bc7\u0bbe", "\u0bcb"), ("\u0bc6\u0bbe", "\u0bca")]


def mend(w, V):
    for a, b in SURE: w = w.replace(a, b)
    w = re.sub(f"({S})\\1+", r"\1", w)
    for _ in range(4):
        m = BAD.search(w)
        if not m: break
        i = m.start(); a, b, x, y = w[:i], w[i + 2:], w[i], w[i + 1]; C = [a + x + b, a + y + b]
        if b: C += [a + x + b[0] + y + b[1:], a + b[0] + y + b[1:], a + y + b[0] + x + b[1:]]
        if i > 1: C += [a[:-1] + y + a[-1] + x + b, a[:-1] + x + a[-1] + y + b]
        if x == "\u0bbe" and y == "\u0bcd": C.insert(0, a + "ர்" + b)            # வழங்கியுள்ளா் → வழங்கியுள்ளார்
        if x == "\u0bbe" and y == "\u0bcd": C.insert(0, a + "\u0bbeர்" + b)
        if x == "\u0bcd": C.insert(0, a + y + b)                                   # மந்தரமல்ை → மந்தரமலை
        if a[-1:] == "ய" and x == "ு" and y == "\u0bc8": C.insert(0, a[:-1] + y + "யு" + b)   # என்பதயுைம் → என்பதையும்
        C = [c for c in C if len(BAD.findall(c)) < len(BAD.findall(w))]
        if not C: break
        w = max(C, key=lambda c: V.get(c, 0))                                       # the first one (drop the second sign) when none is known
    return w


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--words", required=True); p.add_argument("--write", action="store_true"); p.add_argument("slugs", nargs="+"); a = p.parse_args()
    V = json.load(lzma.open(a.words, "rt", encoding="utf-8")); seen = {}; n = 0
    for s in a.slugs:
        for f in glob.glob(f"books/{s}/ta/*.md"):
            t = unicodedata.normalize("NFC", open(f, encoding="utf-8").read())
            def one(m):
                global n
                if not BAD.search(m[0]): return m[0]
                n += 1; u = seen[m[0]] = mend(m[0], V); return u
            u = W.sub(one, t)
            if a.write: open(f, "w", encoding="utf-8").write(u)
    print(n, "places;", ", ".join(f"{k} → {v}{'' if V.get(v) else ' ?'}" for k, v in seen.items()))
