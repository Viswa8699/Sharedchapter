"""Publish new (hidden) books that passed the checker bot; keep the others hidden and say why.

A book passes when at most 3% of its paragraphs are still suspect after the bot's own repairs, no chapter is
missing, and no title has Latin letters or a stray footnote number. Writes status/gate.md (newest first).

python pipeline/gate.py slug[,slug...]
"""
import datetime, glob, json, os, re, sys

MAX_SUSPECT = 0.03
slugs = [s for a in sys.argv[1:] for s in a.split(",") if s]
log = []
for slug in slugs:
    B = f"books/{slug}"
    bj = f"{B}/book.json"
    if not os.path.exists(bj):
        continue
    book = json.load(open(bj, encoding="utf-8"))
    if not book.get("hidden"):
        continue
    why = []
    chapters = sorted(glob.glob(f"{B}/work/chapter-*.json"))
    paras = suspect = 0
    for w in chapters:
        n = w[-7:-5]
        v = f"{B}/verify/chapter-{n}.json"
        if not os.path.exists(f"{B}/ta/chapter-{n}.md"):
            why.append(f"chapter {int(n)} not translated")
        if not os.path.exists(v):
            why.append(f"chapter {int(n)} not checked")
            continue
        d = json.load(open(v, encoding="utf-8"))
        paras += d["paras"]; suspect += d["suspect_after"]
    if paras and suspect / paras > MAX_SUSPECT:
        why.append(f"{suspect} of {paras} paragraphs still suspect ({100*suspect/paras:.1f}%)")
    for md in sorted(glob.glob(f"{B}/ta/chapter-*.md")):   # the model got stuck repeating itself
        for p in open(md, encoding="utf-8").read().split("\n\n"):
            if any(len(m[0]) >= 100 for m in re.finditer(r"([^\n]{2,60}?)\1{4,}", p)):
                why.append(f"chapter {int(md[-5:-3])}: words repeated: {p[:40]}…"); break
    titles = [book.get("title_ta", ""), book.get("author_ta", "")]
    for md in glob.glob(f"{B}/ta/chapter-*.md"):
        m = re.search(r'^title_ta: "(.*)"$', open(md, encoding="utf-8").read(), re.M)
        if m:
            titles.append(m.group(1))
    bad = [t for t in titles if re.search(r"\b(?![IVXLC]+\b)[A-Za-z]{2,}|[\u0B80-\u0BFF]\d{2,}$", t)]
    if bad:
        why.append("titles need a look: " + "; ".join(bad[:5]))
    if why:
        log.append(f"- ⏸️ **{book.get('title_ta') or slug}** ({slug}) held back: " + "; ".join(why))
    else:
        book.pop("hidden", None)
        json.dump(book, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log.append(f"- ✅ **{book.get('title_ta')}** ({slug}) published: {paras} paragraphs, {suspect} still suspect")
if log:
    p = "status/gate.md"
    old = open(p, encoding="utf-8").read().split("\n", 2)[2] if os.path.exists(p) else ""
    head = "# புது புத்தகங்கள்: சோதனை முடிவு\n\n"
    open(p, "w", encoding="utf-8").write(head + f"## {datetime.date.today()}\n" + "\n".join(log) + "\n\n" + old)
    print("\n".join(log))
