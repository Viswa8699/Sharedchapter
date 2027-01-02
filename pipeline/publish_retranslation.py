"""Put a finished retranslation (retranslate/<slug>/) into the live book, keeping the paragraphs that were written by hand.

A book goes in only when every paragraph is there and nothing is flagged. The old sentence fixes and word replacements
were made for the old text, so they are set aside (…-old). Chapter titles stay. Then run assemble.py.
  python pipeline/publish_retranslation.py [--check] slug [slug ...]
"""
import json, os, re, subprocess, sys
sys.path.insert(0, "pipeline")
from gemma_translate import clean, problem, slipped

HAND = {"metamorphosis": {1: range(1, 7)}, "alices-adventures-in-wonderland": {1: range(1, 999)}, "pride-and-prejudice": {1: range(1, 999)},
        "science-of-getting-rich": {1: range(1, 999)}, "adventures-of-sherlock-holmes": {1: range(1, 28)}, "the-great-gatsby": {1: range(1, 8)},
        "dracula": {1: range(2, 8)}, "meditations": {1: range(1, 9), 2: range(1, 9)}, "white-nights": {1: [1, 2, 3, *range(5, 11)]}}
WHOLE = {"self-mastery-coue", "as-a-man-thinketh", "the-prophet"}   # written by hand in full: never replaced
FIX = "retranslate-fixes"   # <slug>.json: {"all": [[regex, new], ...], "paras": {"3.6": [[old, new], ...]}, "ok": ["3.6"]} (ok: flagged, read and right); live.txt: books already in place
load = lambda f: json.load(open(f, encoding="utf-8"))


def save(f, o): json.dump(o, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


check = "--check" in sys.argv
for slug in [a for a in sys.argv[1:] if not a.startswith("--")]:
    if slug in WHOLE: print(slug, "written by hand, left alone"); continue
    B, R, new, bad = f"books/{slug}", f"retranslate/{slug}", {}, []
    fx = load(f"{FIX}/{slug}.json") if os.path.exists(f"{FIX}/{slug}.json") else {"all": [], "paras": {}}
    def mend(n, i, t):
        for a, b in fx["paras"].get(f"{n}.{i}", []):
            if a not in t: print(f"  {slug} {n}.{i}: fix not found: {a}")
            t = t.replace(a, b)
        for a, b in fx["all"]: t = re.sub(a, b, t)
        t = re.sub(r"([கசடதபறலனரஸ])்\1்(?![\u0B80-\u0BFF])|([கசடதப])்\2்(?=\2)", lambda m: (m[1] or m[2]) + "்", t)   # a doubled letter at the end of a word
        if not re.search(r"\((?:he|she|it|they|him|her|his)\)", en[i - 1]): t = re.sub(r" ?\((?:அவர்|அவன்|அவள்|அது|அவர்கள்|அவை)\)", "", t)   # notes of the name list
        return clean(t)
    for f in sorted(x for x in os.listdir(f"{B}/work") if re.fullmatch(r"chapter-\d+\.json", x)):
        n, en = int(f[8:-5]), [clean(" ".join(s["en"] for s in p)) for p in load(f"{B}/work/{f}")["paras"]]
        got = load(f"{R}/{f}")["paras"] if os.path.exists(f"{R}/{f}") else {}
        old = load(f"{B}/llm/{f}") if os.path.exists(f"{B}/llm/{f}") else {"paras": {}}; hand = HAND.get(slug, {}).get(n, ())
        out = {str(i): old["paras"][str(i)] if i in hand else mend(n, i, got.get(str(i), "")) if en[i - 1] else "" for i in range(1, len(en) + 1)}
        bad += [(n, i, w) for i, e in enumerate(en, 1) if e and i not in hand and (w := problem(e, out[str(i)])) and (w == "empty" or f"{n}.{i}" not in fx.get("ok", []))]
        d = [] if f"{n}" in fx.get("ok", []) else slipped({i: e for i, e in enumerate(en, 1) if e and i not in hand}, {int(i): t for i, t in out.items() if t and int(i) not in hand})
        if d: bad.append((n, d[0][0], f"text under the wrong paragraph, {len(d)} doubles"))   # ok: the chapter number alone, when it was read and is right
        new[f] = dict(old, model=load(f"{R}/{f}").get("model", "gemma-4-31b-it"), complete=True, paras=out)
    miss = sum(w == "empty" for *_, w in bad)
    print(f"{slug}: {sum(len(o['paras']) for o in new.values())} paragraphs, {miss} not translated yet, to look at: {[b for b in bad if b[2] != 'empty']}")
    if check or bad: continue
    os.makedirs(f"{B}/llm", exist_ok=True)
    for f, o in new.items(): save(f"{B}/llm/{f}", o)
    for f in ("fixes.json", "replace.txt", "polish.json"):
        if os.path.exists(f"{B}/{f}"): os.replace(f"{B}/{f}", f"{B}/{f.replace('.', '-old.')}")
    subprocess.run([sys.executable, "pipeline/assemble.py", "--slug", slug], check=True); print(slug, "in place")
    if slug not in open(f"{FIX}/live.txt").read().split(): open(f"{FIX}/live.txt", "a").write(slug + "\n")
