"""Import a Tamil book from Project Madurai (projectmadurai.org) — Unicode HTML texts, no translation needed.

  python pipeline/pm_book.py --list "pmuni0454.html;pmuni0503_01.html,pmuni0503_02.html"   # check the layout
  python pipeline/pm_book.py --files pmuni0454.html --slug kapadapuram --title "கபாடபுரம்" \
         --author "நா. பார்த்தசாரதி" --genre "வரலாற்றுப் புதினம்"

A book is one or more files (comma list, in order; each file is a part). Inside a file, Project Madurai puts
its header first ("You are welcome to freely distribute this file, provided this header page is kept
intact."), then the book's own title page and contents, then the chapters separated by lines of dashes.
Only books whose authors' works are public domain or nationalised (நாட்டுடைமை) should be imported.
"""
import argparse, html, json, os, re, time, urllib.request

BASE = "https://www.projectmadurai.org/pm_etexts/utf8/"
UA = "SharedChapterBot/1.0 (https://sharedchapter.org; free Tamil reading)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEP = re.compile(r"^\s*([-_*=~]\s*){3,}$")


def fetch(name):
    for i in range(5):
        try:
            time.sleep(1.0)
            raw = urllib.request.urlopen(urllib.request.Request(BASE + name, headers={"User-Agent": UA}), timeout=90).read()
            return raw.decode("utf-8", "replace").lstrip("\ufeff")
        except Exception as e:
            print("retry", name, e); time.sleep(10 * (i + 1))
    raise SystemExit("could not fetch " + name)


def lines(doc):
    doc = re.sub(r"(?is)<(script|style|head).*?</\1>", "", doc)
    doc = re.sub(r"(?i)<(br|p|tr|li|h\d|div|hr|table|center|blockquote)\b[^>]*>", "\n", doc)
    doc = re.sub(r"(?i)</(p|h\d|div|li|tr|center|blockquote)>", "\n", doc)
    doc = re.sub(r"(?i)<hr[^>]*>", "\n-----\n", doc)
    doc = html.unescape(re.sub(r"<[^>]+>", "", doc)).replace("\u00a0", " ")
    doc = re.sub(r"[\u200b\u200d\ufeff]", "", doc)
    return [" ".join(l.split()) for l in doc.split("\n")]


def is_title(l):
    return 0 < len(l) <= 90 and not l.endswith((".\"", "?\"", "!\"")) and len(l.split()) <= 12


NUMH = re.compile(r"^\s*[\d௦-௯]+(\s*[.,]\s*[\d௦-௯]+)?\s*[.:)\-–—]?\s*(\S.*)?$")


def clean_title(l):
    o = l
    l = re.sub(r"^.{2,60}?\s:\s*(?=.{2,40}$)", "", l)          # "Book name : அத்தியாயம் 1" / "Book name : முன்னுரை"
    m = re.match(r"^\s*(அத்தியாயம்|அதிகாரம்|பகுதி)\s*[-:.]?\s*([\d௦-௯]+)\s*[:.\-–—]?\s*(.*)$", l)
    if m:
        return m.group(3).strip(" .:-–—") or f"அத்தியாயம் {m.group(2)}"
    m = NUMH.match(l)
    if m and re.match(r"^\s*[\d௦-௯]", l):
        return (m.group(2) or "").strip(" .:-–—") or "அத்தியாயம் " + re.match(r"\s*([\d௦-௯]+)", l).group(1)
    return l.strip(" .:-–—") or o


def is_num(l):
    return bool(re.match(r"^\s*[\d௦-௯]+(\s*[.,]\s*[\d௦-௯]+)?\s*[.:)\-–—]?(\s|$)", l)) and len(l) <= 90


def raw(name):
    L = lines(fetch(name)); blk = 0; show = 0
    for l in L:
        if SEP.match(l): blk += 1; show = 0; print(f"--- block {blk}"); continue
        if l and show < 4: print("   ", repr(l[:90])); show += 1


def chapters(name):
    """[(title, [paragraphs])] for one Project Madurai file."""
    L = lines(fetch(name))
    start = next((i for i, l in enumerate(L) if "header page is kept intact" in l), -1) + 1
    end = next((i for i, l in enumerate(L) if l.startswith("This file was last updated")), len(L))
    L = L[start:end]
    blocks, cur = [], []
    for l in L:
        if SEP.match(l):
            blocks.append(cur); cur = []
        elif l:
            cur.append(l)
    blocks.append(cur)
    out = []
    for bi, b in enumerate(blocks):
        b = [l for l in b if l not in ("முற்றும்", "முற்றும்.", "* * *", "***")]
        if not b: continue
        # "Book name" then "14" (or "2,1. Chapter name") on the next line: the second line is the heading
        k = next((i for i in range(0, min(len(b) - 2, 400)) if is_title(b[i]) and is_num(b[i + 1]) and not is_num(b[i])
                  and (re.fullmatch(r"\s*[\d௦-௯]+\s*\.?\s*", b[i + 1]) or len(b[i + 2]) > 150) and (i == 0 or bi == 0)), None)
        if k is not None and (bi == 0 or k == 0):
            b = b[k + 1:]
        elif bi == 0 or not is_title(b[0]) or (sum(1 for l in b[:6] if is_title(l)) >= 4 and not is_num(b[0]) and not b[0].startswith(("அத்தியாயம்", "அதிகாரம்")) and " : " not in b[0]):
            # the title page / contents block: the story starts at the first short line followed by real prose,
            # after the contents list if there is one
            toc = next((i for i, l in enumerate(b) if re.search(r"உள்ளடக்கம்|பொருளடக்கம்|அட்டவணை", l) and len(l) < 60), -1)
            k = next((i for i in range(toc + 1, len(b) - 1) if is_title(b[i]) and len(b[i + 1]) > 150), None)
            if k is None: continue
            b = b[k:]
        title, paras = clean_title(b[0]), b[1:]
        if sum(len(p) for p in paras) < 300:
            continue
        out.append((title, paras))
    return out


def book(files):
    parts = []
    for f in files:
        chs = chapters(f)
        parts.append((f, chs))
    return parts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list"); ap.add_argument("--files"); ap.add_argument("--slug")
    ap.add_argument("--title", default=""); ap.add_argument("--author", default=""); ap.add_argument("--genre", default="")
    ap.add_argument("--year", default=""); ap.add_argument("--about", default=""); ap.add_argument("--motif", default="moon")
    ap.add_argument("--parts", default="", help="part names, ; separated, one per file (optional)")
    ap.add_argument("--skip", default="", help="regex: leave out chapters whose title matches")
    ap.add_argument("--raw", default="")
    ap.add_argument("--keep", default="", help="regex: only titles that match start a chapter; others join the one before")
    ap.add_argument("--merge", default="", help="regex: titles that match join the chapter before")
    a = ap.parse_args()
    if a.raw:
        for f in a.raw.split(","): print("=====", f); raw(f.strip())
        return
    if a.list:
        for one in [x.strip() for x in a.list.split(";") if x.strip()]:
            files = [f.strip() for f in one.split(",") if f.strip()]
            total = 0
            for f, chs in book(files):
                print(f"== {f}: {len(chs)} chapters")
                for t, p in chs:
                    print(f"   {t[:60]}  ({len(p)} paras, {sum(len(x) for x in p)} chars)  | {p[0][:50] if p else ''}")
                total += len(chs)
            print(f"TOTAL {one}: {total}\n")
        return
    files = [f.strip() for f in a.files.split(",") if f.strip()]
    pnames = [p.strip() for p in a.parts.split(";")] if a.parts else []
    rx = re.compile(a.skip) if a.skip else None
    bdir = os.path.join(ROOT, "books", a.slug); os.makedirs(os.path.join(bdir, "ta"), exist_ok=True)
    titles, n = {}, 0
    keep, mrg = (re.compile(x) if x else None for x in (a.keep, a.merge))
    for fi, (f, chs) in enumerate(book(files)):
        if keep or mrg:
            new = []
            for t, p in chs:
                if (keep and not keep.search(t)) or (mrg and mrg.search(t)):
                    if new: new[-1][1].extend([t] + p)
                    else: print("left out:", t)
                else: new.append((t, list(p)))
            chs = new
        part = pnames[fi] if fi < len(pnames) else (f"பாகம் {fi + 1}" if len(files) > 1 else "")
        for title, paras in chs:
            if rx and rx.search(title):
                print("left out:", title); continue
            n += 1
            titles[str(n)] = title
            fm = {"book": a.slug, "chapter": n, "title_en": "", "title_ta": title, "source_page": f, "part": part}
            with open(os.path.join(bdir, "ta", f"chapter-{n:02d}.md"), "w", encoding="utf-8") as fh:
                fh.write("---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in fm.items()) + f"---\n\n# {title}\n\n" + "\n\n".join(paras) + "\n")
            print(f"{n:3d}  [{part}] {title}  ({len(paras)} paragraphs)")
    if not n:
        raise SystemExit("no chapters found")
    json.dump(titles, open(os.path.join(bdir, "titles.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    first = " ".join(open(os.path.join(bdir, "ta", "chapter-01.md"), encoding="utf-8").read().split("\n\n")[2:4])[:400]
    bk = {"slug": a.slug, "title_ta": a.title, "author_ta": a.author, "title_en": "", "author_en": "",
          "original_ta": True, "about": a.about or first, "genre": a.genre, "year": a.year,
          "source": BASE + files[0], "source_name": "Project Madurai", "colors": ["#2a1a10", "#e2b05a"], "motif": a.motif, "youtube": ""}
    bj = os.path.join(bdir, "book.json")
    if os.path.exists(bj):
        old = json.load(open(bj, encoding="utf-8")); old.update({k: v for k, v in bk.items() if k not in ("about", "youtube", "featured") or not old.get(k)}); bk = old
    json.dump(bk, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"done: {n} chapters -> books/{a.slug}")


if __name__ == "__main__":
    main()
