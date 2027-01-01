"""Mends scanning mistakes in Tamil books with the words of the books we already have. No outside service.

  python pipeline/tamil_repair.py --words words.json.xz                     counts the words of all published Tamil books
  python pipeline/tamil_repair.py --words words.json.xz [--write] slug …    lists (or makes) the repairs in hidden books

A word is changed only when it is unknown and exactly one likely misreading of it is a common word; two pieces are joined only
when they make a common word and at least one piece is no word by itself."""
import argparse, collections, glob, itertools, json, lzma, os, re, sys
from concurrent.futures import ProcessPoolExecutor

KEEP = {"அரிவால்", "உரையாடலே", "சாத்கூர்", "வாழ்நாளே"}   # right as they are
MARKS = "\u0bbe\u0bbf\u0bc0\u0bc1\u0bc2\u0bc6\u0bc7\u0bc8\u0bca\u0bcb\u0bcc\u0bcd"
W = re.compile(r"[\u0B82-\u0BD7]+")
# what the scanner reads -> what was printed (old letter shapes of றா னா ணா, and look-alikes)
SWAP = [("ரு", "றா"), ("னு", "னா"), ("ணு", "ணா"), ("ரு", "று"), ("னே", "னோ"), ("றே", "றோ"), ("ரெ", "றெ"), ("லே", "லை"), ("னே", "னை"), ("ளே", "ளை"), ("ணே", "ணை"), ("ஒ", "ஓ"), ("ி", "ீ"), ("ாா", "ார"), ("ா", "ர"), ("ன", "ண"), ("ஞ", "னா"), ("ர", "ற")]
PULLI = [(c, c + "்") for c in "மனலளகதடபணரறநசவயழ"]
# tried only in words with letters that never stand together in Tamil, which cannot be right as they are
ODD = re.compile("ாா|ா[\u0bbe-\u0bcc]|[ிீுூெேை][\u0bbe-\u0bcc]|்[\u0bbe-\u0bcd]|த்க|க்ந|க்த|ட்த|ம்க|ம்த|ந்க|ங்த|ங்ச|ன்த|ண்ன|ன்ண|ற்ர|ன்ர|ர்ர|ச்க|த்ச|^[டணனழளறங]")
LOOK = [("ங்", "ந்"), ("க", "த"), ("த", "க"), ("ச", "க"), ("க", "ந"), ("ந", "க"), ("ழ", "மு"), ("ன", "ண"), ("ண", "ன"), ("ர", "ற"), ("ே", "ோ"), ("ெ", "ொ"), ("ரு", "றா"), ("ரு", "று")]


def body(f): return open(f, encoding="utf-8").read().split("---\n", 2)[-1]
def count(fs):
    c = collections.Counter()
    for f in fs: c.update(W.findall(body(f)))
    return c


def words(path):
    fs = [f for b in glob.glob("books/*/book.json") if (j := json.load(open(b, encoding="utf-8"))).get("original_ta") and not j.get("hidden") for f in glob.glob(os.path.dirname(b) + "/ta/*.md")]
    c = collections.Counter()
    with ProcessPoolExecutor() as ex:
        for x in ex.map(count, [fs[i::16] for i in range(16)]): c.update(x)
    json.dump({w: n for w, n in c.items() if n > 1}, lzma.open(path, "wt", encoding="utf-8"), ensure_ascii=False); print(len(fs), "chapters,", len(c), "words")


def best(w, V, need=40):
    """The one common word that w is a misreading of, or None."""
    got = {}
    for a, b in SWAP + PULLI + (LOOK if ODD.search(w) else []):
        for m in re.finditer(a, w):
            if m.end() == len(w) and (a, b) not in PULLI and a not in ("லே", "னே", "ளே", "ணே", "ரு"): continue
            if (a, b) in PULLI and m.end() < len(w) and w[m.end()] in MARKS: continue
            x = w[:m.start()] + b + w[m.end():]
            if x[m.start() + len(b):][:1] in "\u0bbe\u0bbf\u0bc0\u0bc1\u0bc2\u0bc6\u0bc7\u0bc8\u0bca\u0bcb\u0bcc\u0bcd" and x[m.start() + len(b):] and b[-1] in "\u0bbe\u0bbf\u0bc0\u0bc1\u0bc2\u0bc6\u0bc7\u0bc8\u0bca\u0bcb\u0bcc\u0bcd": continue
            if V.get(x, 0) >= need: got[x] = V[x]
    r = sorted(got.items(), key=lambda y: -y[1])
    return r[0][0] if r and (len(r) == 1 or r[0][1] > 12 * r[1][1]) else None


def repair(t, V, log):
    def joined(m):
        a, b = m[1], m[2]; n = V.get(a + b, 0)
        if n >= 15 and min(V.get(a, 0), V.get(b, 0)) < 3 + n // 40 and min(V.get(a, 0), V.get(b, 0)) * 8 < n: log["join"][a + " " + b] += 1; return a + b
        return m[0]
    t = re.sub(r"(?<![\u0B82-\u0BD7])([\u0B82-\u0BD7]+) (?=[\u0B82-\u0BD7])", r"\1 ", t)
    for _ in range(2): t = re.sub(r"(?<![\u0B82-\u0BD7])([\u0B82-\u0BD7]+) ([\u0B82-\u0BD7]+)(?![\u0B82-\u0BD7])", joined, t); t = re.sub(r"(?<= )([\u0B82-\u0BD7]+) ([\u0B82-\u0BD7]+)(?![\u0B82-\u0BD7])", joined, t)
    own = collections.Counter(W.findall(t))
    def one(m):
        w = m[0]
        if len(w) < 5 or w in KEEP or V.get(w, 0) > 1 or own[w] > 3: return w
        x = best(w, V)
        if x: log["word"][w + " → " + x] += 1; return x
        return w
    return "\n\n".join(p if "\n" in p.strip() else W.sub(one, p) for p in t.split("\n\n"))   # verse keeps its own forms


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("slugs", nargs="*"); ap.add_argument("--words", required=True); ap.add_argument("--write", action="store_true"); a = ap.parse_args()
    if not a.slugs: words(a.words); sys.exit()
    V = json.load(lzma.open(a.words, "rt", encoding="utf-8"))
    for s in a.slugs:
        log = {"join": collections.Counter(), "word": collections.Counter()}; n = bad = 0
        for f in sorted(glob.glob(f"books/{s}/ta/*.md")):
            h, t = open(f, encoding="utf-8").read().split("# ", 1); ws = W.findall(t); n += len(ws); bad += sum(w not in V for w in ws); x = repair(t, V, log)
            if a.write and x != t: open(f, "w", encoding="utf-8").write(h + "# " + x)
        print(f"{s}: {n} words, {100*bad/max(1,n):.1f}% unknown | joined {sum(log['join'].values())}: {', '.join(list(log['join'])[:14])} | mended {sum(log['word'].values())}: {', '.join(list(log['word'])[:60])}")
