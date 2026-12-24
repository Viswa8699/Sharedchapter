"""Build the Tamil chapter files from the sentence-level work files, applying the fix lists.

  books/<slug>/work/chapter-NN.json  sentence store written by translate.py (EN, TA, back-translation, score)
  books/<slug>/titles.json           {"1": "தமிழ் தலைப்பு", ...}      hand-checked chapter titles
  books/<slug>/fixes.json            {"1": {"3.2": "திருத்திய வாக்கியம்"}}  sentence overrides (chapter -> para.sentence)
  books/<slug>/replace.txt           "தவறு=சரி" lines, applied to every sentence (names, repeated slips)

Writes books/<slug>/ta/chapter-NN.md and status/review-<slug>.md (sentences the checker flagged and nobody fixed yet).

python pipeline/assemble.py [--slug 39-steps]
"""
import argparse, glob, json, os, re

LATIN = re.compile(r"[A-Za-z]{2,}")
TRANSLIT = re.compile(r"(^|\s)(தி|ஆஃப்|அண்ட்|மிஸ்டர்)(\s|$)")


def load_json(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def load_replace(path):
    out = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.rstrip("\n")
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                out.append((k, v))
    return out


ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
LABELS = {"chapter": "அத்தியாயம்", "letter": "கடிதம்", "part": "பகுதி", "book": "புத்தகம்", "volume": "தொகுதி",
          "preface": "முன்னுரை", "prologue": "முன்கதை", "epilogue": "பின்கதை", "conclusion": "முடிவுரை"}


def label_ta(t):
    """'Chapter XII' -> 'அத்தியாயம் 12', 'Preface' -> 'முன்னுரை'; None for real titles."""
    m = re.fullmatch(r"(?:(Chapter|Letter|Part|Book|Volume)\s+)?([IVXLC]+|\d+)\.?", t.strip(), re.I)
    if m:
        r = m.group(2).upper()
        if r.isdigit():
            v = int(r)
        else:
            v = sum(-ROMAN[c] if ROMAN[c] < ROMAN.get(r[i + 1:i + 2], 0) else ROMAN[c] for i, c in enumerate(r))
        return f"{LABELS[(m.group(1) or 'chapter').lower()]} {v}"
    return LABELS.get(t.strip().lower())


def flags_for(s):
    """Reasons a sentence looks wrong. Empty list = looks fine."""
    f, ta, en = [], s.get("ta", ""), s.get("en", "")
    if s.get("score") is not None and s["score"] < 40:
        f.append(f"back-translation differs (chrF {s['score']:.0f})")
    if LATIN.search(ta):
        f.append("English letters left in Tamil")
    if TRANSLIT.search(ta):
        f.append("English words only transliterated")
    if en and not (0.6 <= len(ta) / max(len(en), 1) <= 2.6):
        f.append("length looks wrong (missing or extra text)")
    if re.search(r"(\S+)(\s+\1){2,}", ta):
        f.append("word repeated (model loop)")
    return f


def build(slug, n, review):
    work = load_json(f"books/{slug}/work/chapter-{n:02d}.json", None)
    if work is None or not work.get("complete", True):
        return False   # unfinished run: keep the chapter file we already have
    titles = load_json(f"books/{slug}/titles.json", {})
    fixes = load_json(f"books/{slug}/fixes.json", {}).get(str(n), {})
    polish = load_json(f"books/{slug}/polish.json", {}).get(str(n), {})   # LLM-polished (pipeline/polish.py)
    llm_all = load_json(f"books/{slug}/llm/chapter-{n:02d}.json", {})
    llm = llm_all.get("paras", {}) if llm_all.get("complete") else {}   # paragraph-level LLM (llm_translate.py)
    rep = load_replace(f"books/{slug}/replace.txt")

    def tidy(t):
        for k, v in rep:
            t = t.replace(k, v)
        return t

    title = titles.get(str(n)) or label_ta(work["title_en"]) or tidy(work.get("title_ta") or llm_all.get("title") or "") \
        or f"அத்தியாயம் {n}"
    if not llm and not any(s.get("ta") for p in work["paras"] for s in p):
        return False   # nothing translated yet
    paras = []
    for pi, para in enumerate(work["paras"], 1):
        hand = any(f"{pi}.{si}" in fixes for si in range(1, len(para) + 1))
        if not hand and str(pi) in llm:
            paras.append(tidy(llm[str(pi)])); continue
        out = []
        for si, s in enumerate(para, 1):
            key = f"{pi}.{si}"
            if key in fixes:
                out.append(fixes[key]); continue
            if key in polish:
                out.append(tidy(polish[key])); continue
            if not s.get("ta") and str(pi) in llm:   # hand-fixed paragraph of an LLM-only book
                out = [llm[str(pi)]]; break
            ta = tidy(s["ta"])
            out.append(ta)
            fl = flags_for(dict(s, ta=ta))
            if fl:
                review.append((n, key, s["en"], ta, s.get("back", ""), fl))
        paras.append(" ".join(out))

    paras = [re.sub(r"(?:[.…] ?){7,}", "…", p) for p in paras]   # rows of dots
    meta = {"book": slug, "chapter": n, "title_en": work["title_en"], "title_ta": title,
            "model": work.get("model", ""), "test": work.get("test", False),
            "fixed": len(fixes)}
    os.makedirs(f"books/{slug}/ta", exist_ok=True)
    with open(f"books/{slug}/ta/chapter-{n:02d}.md", "w", encoding="utf-8") as f:
        f.write("---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()) + "\n---\n\n")
        f.write(f"# {title}\n\n" + "\n\n".join(paras) + "\n")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", default="")
    a = ap.parse_args()
    slugs = [a.slug] if a.slug else sorted({p.split(os.sep)[1] for p in glob.glob("books/*/work/chapter-*.json")})
    os.makedirs("status", exist_ok=True)
    for slug in slugs:
        review, done = [], 0
        for p in sorted(glob.glob(f"books/{slug}/work/chapter-*.json")):
            n = int(re.search(r"chapter-(\d+)", p).group(1))
            done += build(slug, n, review)
        with open(f"status/review-{slug}.md", "w", encoding="utf-8") as f:
            f.write(f"# Review list: {slug}\n\n{len(review)} sentences flagged in {done} chapters. "
                    f"Fix one by adding it to books/{slug}/fixes.json as \"chapter\": {{\"para.sentence\": \"தமிழ்\"}}.\n")
            for n, key, en, ta, back, fl in review:
                f.write(f"\n## ch{n} {key}: {'; '.join(fl)}\n- EN: {en}\n- TA: {ta}\n" + (f"- BACK: {back}\n" if back else ""))
        print(f"{slug}: {done} chapters assembled, {len(review)} sentences flagged")


if __name__ == "__main__":
    main()
