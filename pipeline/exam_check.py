"""Check the exam questions in exams/*.txt before they go on the site.

A question line: question|right answer|wrong|wrong|wrong|why.   Other lines are lesson text (@ * = - ~).
1. Rules (always): five fields, four different options, no doubled question, quoted kurals match the book, counted facts are
   counted again (mathirai, kural numbers and chapters).
2. --ai: Google's free models solve every question several times WITHOUT seeing the answer, options in another order each time,
   and then look for a second right option or a wrong reason. Any question with one different answer is listed for a person.
  python pipeline/exam_check.py [--ai rounds] exams/file.txt    -> exams/file.check.json
"""
import glob, json, os, random, re, sys, unicodedata
KURIL, NEDIL = set("அஇஉஎஒ"), set("ஆஈஊஏஐஓஔ")
LONG = set("\u0bbe\u0bc0\u0bc2\u0bc7\u0bc8\u0bcb\u0bcc"); PULLI = "\u0bcd"


def mathirai(w):
    """Length of a word: short 1, long 2, consonant or aytham half (no shortening rules)."""
    w, n, i = unicodedata.normalize("NFC", w), 0.0, 0
    while i < len(w):
        c, nx = w[i], w[i + 1] if i + 1 < len(w) else ""
        if c == "ஃ": n += .5
        elif c in KURIL: n += 1
        elif c in NEDIL: n += 2
        elif nx == PULLI: n += .5; i += 1
        elif nx in LONG: n += 2; i += 1
        elif "\u0bbe" <= nx <= "\u0bcc": n += 1; i += 1
        else: n += 1
        i += 1
    return n


def kurals():
    t = {}
    for f in glob.glob("books/thirukkural/ta/*.md"):
        x = open(f, encoding="utf-8").read(); a = re.search('title_ta: "(.*)"', x)[1]
        for m in re.finditer(r"குறள் (\d+)\n(.+)\n(.+)\n", x): t[int(m[1])] = (a, m[2] + " " + m[3])
    return t


def read(path):
    return [(i, l.rstrip("\n").split("|")) for i, l in enumerate(open(path, encoding="utf-8"), 1) if l.strip() and l[0] not in "@*=-~"]


flat = lambda s: re.sub(r"[^\u0B80-\u0BFF]", "", s)


def rules(path):
    bad, seen, K = [], {}, kurals() if os.path.isdir("books/thirukkural/ta") else {}
    num = lambda s: float(s.replace("½", ".5").replace("¼", ".25")) if re.fullmatch(r"[\d½¼]+", s) else None
    for i, p in read(path):
        if len(p) != 6: bad.append((i, "fields")); continue
        q, opts, why = p[0], p[1:5], p[5]
        if len({flat(o) + re.sub(r"[^\d½¼]", "", o) for o in opts}) < 4: bad.append((i, "options alike"))
        k = (q, tuple(sorted(opts)))
        if k in seen: bad.append((i, f"same as line {seen[k]}"))
        seen[k] = i
        m = re.search(r"'(\S+)' என்ற சொல்லின் மாத்திரை", q)
        if m and mathirai(m[1]) != num(opts[0]): bad.append((i, f"mathirai of {m[1]} is {mathirai(m[1])}"))
        m = re.search(r"குறள் (\d+)", why)
        if m and K:
            a, t = K[int(m[1])]; t = flat(t)
            for s in re.findall(r'"([^"]+)"', q):
                s = s.replace("____", opts[0] if "____" in s else "")
                if flat(s) not in t: bad.append((i, f"kural {m[1]} does not read: {s}"))
            if "அதிகாரத்தில்" in q and flat(a)[:3] != flat(opts[0])[:3]: bad.append((i, f"kural {m[1]} is in {a}"))
    for i, l in enumerate(open(path, encoding="utf-8"), 1):
        if re.search(r"[\u0900-\u0B7F\u0C00-\u0DFF]|\u0bcd[\u0bbe-\u0bcc]|[\u0bbe-\u0bcc]{2}", unicodedata.normalize("NFC", l)): bad.append((i, "broken or foreign letter"))
    return bad


def ai(path, rounds):
    import threading, time
    from concurrent.futures import ThreadPoolExecutor
    import gemma_translate as G
    G.END = time.time() + 60 * 40
    Q = read(path); votes = {i: [] for i, _ in Q}; notes = {i: [] for i, _ in Q}
    SYS = "You are a careful Tamil grammar and literature teacher who knows the Tamil Nadu school textbooks (classes 6 to 10)."
    def js(t): return json.loads(re.search(r"\[.*\]", t, re.S)[0])
    def solve(job):
        r, part, model = job; rnd = random.Random(f"{r}{part[0][0]}"); txt, key = [], {}
        for i, p in part:
            o = p[1:5]; rnd.shuffle(o); key[i] = o; txt.append(f"Q{i}: {p[0]}\n" + "\n".join(f"{n}) {x}" for n, x in enumerate(o, 1)))
        u = ("Solve these multiple-choice questions. Work each one out from the rule, not by guessing. If no option or more than one option is right, give 0.\n"
             'Answer only with a JSON list: [{"q": 12, "a": 3, "second": 0}] where "second" is another option that could also be defended as right (0 if none).\n\n' + "\n\n".join(txt))
        for _ in range(3):
            try:
                for x in js(G.ask(u, system=SYS, temp=0.4, out=8000, level="high", model=model)):
                    i = int(str(x["q"]).strip("Q"));
                    if i not in key: continue
                    a, s = int(x["a"]), int(x.get("second") or 0)
                    votes[i].append((model, key[i][a - 1] if 0 < a < 5 else "none"))
                    if 0 < s < 5 and s != a: notes[i].append(f"{model}: also {key[i][s - 1]}")
                return
            except G.Stop: return
            except (ValueError, TypeError, KeyError, AttributeError) as e: print("again", r, e, flush=True)
    def audit(part):
        u = ("Each line is an exam question with its marked answer and the reason shown to students. Find mistakes of fact or grammar: a wrong answer, a second option that is equally right, a wrong or misleading reason, a misspelling. "
             'Be strict but do not invent problems. Answer only with a JSON list of the faulty ones: [{"q": 12, "problem": "short, in English"}] or [].\n\n'
             + "\n\n".join(f"Q{i}: {p[0]}\noptions: {' / '.join(p[1:5])}\nmarked answer: {p[1]}\nreason: {p[5]}" for i, p in part))
        try:
            for x in js(G.ask(u, system=SYS, temp=0.2, out=8000, level="high")): notes.setdefault(int(str(x["q"]).strip("Q")), []).append("audit: " + x["problem"])
        except (G.Stop, ValueError, TypeError, KeyError) as e: print("audit", e, flush=True)
    def lesson(block):
        u = ("This is a short Tamil grammar/literature lesson for the TNPSC Group 4 exam. List every wrong or misleading statement or example. Be strict but do not invent problems. "
             'Answer only with a JSON list: [{"line": "the Tamil words", "problem": "short, in English"}] or [].\n\n' + block)
        try: return js(G.ask(u, system=SYS, temp=0.2, out=8000, level="high"))
        except (G.Stop, ValueError, TypeError) as e: return [str(e)]
    parts = [Q[a:a + 10] for a in range(0, len(Q), 10)]
    jobs = [(r, p, G.MODEL) for r in range(rounds) for p in parts]
    blocks = re.split(r"(?m)^(?=@)", "".join(l for l in open(path, encoding="utf-8") if l[0] in "@*=-"))[1:]
    with ThreadPoolExecutor(8) as ex: list(ex.map(solve, jobs)); list(ex.map(audit, parts)); L = list(ex.map(lesson, blocks))
    out = []
    for i, p in Q:
        wrong = [v for v in votes[i] if v[1] != p[1]]
        out.append({"line": i, "q": p[0], "answer": p[1], "votes": len(votes[i]), "agree": len(votes[i]) - len(wrong), "other": [w[1] for w in wrong], "notes": notes[i]})
    return {"model": G.MODEL, "questions": out, "lessons": L}


if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--ai") + 1]) if "--ai" in sys.argv else 0; path = sys.argv[-1]
    bad = rules(path); print("rules:", bad or "all right", f"({len(read(path))} questions)")
    if n:
        sys.path.insert(0, "pipeline"); r = ai(path, n); r["rules"] = bad
        json.dump(r, open(path.replace(".txt", ".check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        for x in r["questions"]:
            if x["votes"] < n or x["agree"] < x["votes"] or x["notes"]: print(json.dumps(x, ensure_ascii=False))
        for x in r["lessons"]: print("LESSON", json.dumps(x, ensure_ascii=False))
        print("all agree:", sum(x["votes"] >= n and x["agree"] == x["votes"] for x in r["questions"]), "of", len(r["questions"]))
    sys.exit(bool(bad))
