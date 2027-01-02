"""English -> Tamil with Gemma 4 31B through Google's free API: whole passages, one name list per book, checks, retries.

Reads books/<slug>/work/chapter-NN.json, writes retranslate/<slug>/chapter-NN.json (+ names.json). The live books are not
touched. Finished paragraphs are kept, so a run that stops continues where it was.
  GEMINI_API_KEY=... python pipeline/gemma_translate.py --books metamorphosis,silas-marner --minutes 30 --workers 6
"""
import argparse, collections, concurrent.futures as cf, json, os, random, re, threading, time, urllib.error, urllib.request

KEY = re.sub(r"\s", "", os.environ.get("GEMINI_API_KEY", ""))
MODEL = os.environ.get("MODEL") or "gemma-4-31b-it"
QUICK = "gemini-3.1-flash-lite"   # quick and clean; also makes the name lists for Gemma
LITE = "lite" in MODEL
SIZE = 20000 if LITE else 2400   # English characters in one request; the quick model has 500 requests a day, so fill each one
LEVEL = os.environ.get("LEVEL") or "minimal"
URL = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"
RULES = re.search(r'RULES = """(.*?)"""', open("pipeline/modal_compare.py", encoding="utf-8").read(), re.S).group(1) + """
- A child speaking to parents says அப்பா, அம்மா. When a pronoun could mean two people, write whose sister, father or mother it is."""
ODD = re.compile(r"[A-Za-zÀ-ɏ]|//|\[\[|\]\]|[\u0400-\u052F\u0590-\u0B7F\u0C00-\u0DFF\u0E00-\u1FFF\u3040-\uD7AF\u4E00-\u9FFF]|\u0BCD[\u0BBE-\u0BCC\u0BD7]")
HOURS = "one two three four five six seven eight nine ten eleven twelve".split()
STEM = ["ஒன்ற", "ஒன்றே|ஒன்னே", "இரண்ட", "மூன்ற", "நான்க", "ஐந்த", "ஆற", "ஏழ", "எட்ட", "ஒன்பத", "பத்த", "பதினொன்ற|பதினொர", "பன்னிரண்ட"]
stat = collections.Counter(); lock = threading.Lock(); END = 0.0; pause = 0.0; slot = 0.0


class Stop(Exception): pass


def clean(t):
    """Take out printed page numbers [32] and note numbers stuck to the end of a sentence (ability.15)."""
    t = re.sub(r"\s*\[(?:Pg |பக்கம் |பக். )?\d{1,3}\]", "", t)
    t = re.sub(r"(?<=[A-Za-zÀ-ÿ\u0B80-\u0BFF]{3}[.,;:!?])([”’\"']?)\d{1,3}(?=\s|$)", r"\1", t)
    return re.sub(r"(?<=[A-Za-zÀ-ÿ\u0B80-\u0BFF]{3}[.,;:!?][”’\"'])\d{1,3}(?=\s|$)", "", t).strip()


def ask(user, system=RULES, temp=0.3, out=16000, level=None, model=None):
    """One request. Waits and tries again when Google is busy (503) or a limit is reached (429)."""
    global pause, slot
    model, n = model or MODEL, 0
    while True:
        wait = pause - time.time()
        if time.time() + max(wait, 0) > END: raise Stop
        if wait > 0: time.sleep(wait)
        if "lite" in model:   # 15 requests a minute are allowed
            with lock: slot = max(slot + 4.6, time.time()); at = slot
            time.sleep(max(0, at - time.time()))
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": temp, "maxOutputTokens": out, "topP": 0.85, "thinkingConfig": {"thinkingLevel": level or LEVEL}}}
        q = urllib.request.Request(URL % model, data=json.dumps(body).encode(), headers={"x-goog-api-key": KEY, "content-type": "application/json"})
        t = time.time()
        try:
            r = json.load(urllib.request.urlopen(q, timeout=240))
            u = r.get("usageMetadata", {})
            with lock:
                stat["ok"] += 1; stat["in"] += u.get("promptTokenCount", 0); stat["out"] += u.get("candidatesTokenCount", 0)
                stat["think"] += u.get("thoughtsTokenCount", 0); stat["secs"] += time.time() - t
            parts = (r.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            with lock:
                stat[f"http{e.code}"] += 1
                if stat[f"http{e.code}"] <= 2: print("HTTP", e.code, msg[:900], flush=True)
            if e.code in (400, 401, 403, 404): raise SystemExit(f"stopped: HTTP {e.code}")
            if e.code == 429:
                m = re.search(r'"retryDelay": "(\d+)', msg)
                if "PerDay" in msg: print("daily limit reached", flush=True); raise Stop
                pause = max(pause, time.time() + (int(m.group(1)) if m else 30) + 1)
        except Exception as e:   # time-out, dropped connection
            with lock: stat[type(e).__name__] += 1
        n += 1; time.sleep(min(60, 3 * 1.6 ** min(n, 7)) * random.uniform(0.6, 1.2))


def problem(en, ta):
    """Why a Tamil paragraph cannot be right, or '' when nothing is seen."""
    if not ta: return "empty"
    m = ODD.search(ta)
    if m: return "odd letters " + m.group()
    r = len(ta) / max(len(en), 1)
    if len(en) > 60 and not 0.6 <= r <= 2.6: return f"length {r:.1f}"
    if len(en) > 150 and not 0.7 <= r <= 2.1: return f"length {r:.1f}"
    if re.search(r"(\S{2,})(\s+\1){3,}", ta): return "loop"
    num = lambda s: collections.Counter(x for x in re.findall(r"\d+", re.sub(r"(?<=\d)[, ](?=\d{3}\b|\d\d,\d{3}\b)", "", s)) if len(x) > 1 or "(" + x + ")" in s)
    lost = num(en) - num(ta)
    if lost and num(ta) - num(en): return "numbers differ: " + " ".join(lost)
    for word, h in re.findall(r"\b(quarter to|half[- ]past)\s+(" + "|".join(HOURS) + r")\b", en, re.I):
        k = HOURS.index(h.lower()) + 1
        if word.lower() == "quarter to": k = (k - 2) % 12 + 1; tail = r"\S*\s*முக்கால"
        else: tail = r"(\S*\s*அரை|\S*ரை)"
        if k > 2 and not re.search(f"({STEM[k]}){tail}", ta): return f"clock {word} {h}: must be {STEM[k].split('|')[0]}… {'முக்கால்' if tail.endswith('முக்கால') else 'அரை'}"
    return ""


def doubles(en, ta):
    """Pairs of near paragraphs with the same Tamil but different English: {number: text} twice. A few are only alike;
    three or more at the same distance mean the model slipped and filed its text under the wrong numbers."""
    g = lambda s: {s[i:i + 4] for i in range(len(s) - 3)}
    near = lambda a, b: len(a & b) / max(1, min(len(a), len(b)))
    X = [(i, g(ta[i]), g(en[i]), len(ta[i])) for i in sorted(ta) if len(ta[i]) > 50]; out = []
    for k, x in enumerate(X):
        for y in X[k + 1:k + 9]:
            if y[0] - x[0] < 9 and max(x[3], y[3]) < 2.2 * min(x[3], y[3]) and near(x[1], y[1]) > .5 and near(x[2], y[2]) < .4: out.append((x[0], y[0]))
    return out


def slipped(en, ta):
    d = doubles(en, ta); c = collections.Counter(b - a for a, b in d)
    return d if c and max(c.values()) >= 3 else []


def split(t):
    p = re.split(r"\[\[(\d+)\]\]", t)
    gloss = lambda s: re.sub(r"\s*\((?:[A-Za-z][^()\u0B80-\u0BFF]*|[\u4E00-\u9FFF]+)\)", "", s)   # English or Chinese word added in brackets
    return {int(p[i]): gloss(p[i + 1]).strip() for i in range(1, len(p) - 1, 2)}


NAMER = "You know English classics and how Tamil publishers write their names."


def names_question(slug, chapters, book=None):
    text = " ".join(p for ps in chapters.values() for p in ps)
    c = collections.Counter(re.findall(r"(?<=[a-z,;] )(?:(?:Mr|Mrs|Miss|Dr|Sir|Lady|Lord|Captain|St)\.? )?[A-Z][a-z]+(?: [A-Z][a-z]+)?", text))
    top = [w for w, n in c.most_common(70) if n > 2]
    d = collections.Counter(re.findall(r"\b(?:the|The|his|her) ([a-z]+ [a-z]+)\b", text))
    roles = [w for w, n in d.most_common(60) if n > 5 and not re.search(r"\b(of|and|in|was|to|had|is|that|with|on|for|at|from|as|own|other|same|first|last|very|were|which|who|he|she)\b", w)][:25]
    book = {"title_en": book["title"], "author_en": book["author"]} if book else json.load(open(f"books/{slug}/book.json", encoding="utf-8"))
    return (f"Book: {book['title_en']} by {book['author_en']}. Words found with a capital letter in the book:\n" + "\n".join(top) + "\n\nCommon phrases of the book:\n" + "\n".join(roles)
              + "\n\nFor every one that names a character or place, write one line of its own, first the name exactly as it stands above in English letters, then =, then the Tamil, like\nGregor = கிரிகோர் (அவன்)\nLondon = லண்டன்\nGo through the whole list, usually 10 to 60 lines, with the pronoun a Tamil author would use for this character "
              "through the whole book in brackets: அவன், அவள், அவர், அது; none for a place. Spell real names (Hans = ஹான்ஸ்) the usual Tamil way, but TRANSLATE every name that is an ordinary word "
              "or a title, never write English words in Tamil letters: Swallow = தூக்கணாங்குருவி, Happy Prince = மகிழ்ச்சியான இளவரசன், King = அரசர், Town Councillors = நகர சபை உறுப்பினர்கள். From the common phrases take only those that name a person by office or work (chief clerk = தலைமை எழுத்தர் (அவர்)). Leave out all other words. Only the lines."), top


def names_answer(got):
    return [f"{a.strip()} = {b.strip()}" for a, b in re.findall(r"^[\s*•|\d.-]*([A-Za-z][\w .'’-]{0,50}?)[*\s]*[=:|–][*\s]*([\u0B80-\u0BFF][\u0B80-\u0BFF\u200c .,()\'’-]{1,60})[ *|]*$", got, re.M)]   # Tamil letters only: a stray foreign letter drops the line


def names(slug, chapters, turn=0):
    f = f"retranslate/{slug}/names.json"
    if os.path.exists(f) and (L := json.load(open(f, encoding="utf-8"))): return L
    q, top = names_question(slug, chapters)
    got = ask(q, NAMER, 0.1, 3000, model=QUICK)
    L = names_answer(got)
    if not L and top:   # never go on without a list: names would be spelled differently from page to page
        print(slug, "no usable name list, answer was:", got[:600], flush=True)
        if turn < 1: return names(slug, chapters, turn + 1)
    os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(L, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(slug, "names:", "; ".join(L)[:1500], flush=True)
    return L


def joined(slug, items, chapters, L, stores):
    """One request over several short chapters: number the paragraphs through, then file each under its own chapter."""
    ps = [chapters[n][i - 1] for n, i in items]
    tmp = {"paras": {}, "flags": {}}
    passage(slug, None, list(range(1, len(ps) + 1)), ps, L, tmp, (lambda n, i: " ".join(chapters[n][max(0, i - 5):i - 1])[-1000:])(*items[0]))
    with lock:
        for k, (n, i) in enumerate(items, 1):
            st, k, i = stores[n], str(k), str(i)
            if k in tmp["paras"]: st["paras"][i] = tmp["paras"][k]
            if k in tmp["flags"]: st["flags"][i] = tmp["flags"][k]; st.setdefault("tries", {})[i] = st.get("tries", {}).get(i, 0) + 1
            else: st["flags"].pop(i, None)
        for n in {n for n, _ in items}: save(slug, n, stores[n])


def save(slug, n, store):
    json.dump(store, open(f"retranslate/{slug}/chapter-{n:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def passage(slug, n, ids, ps, L, store, before=None):
    near = [l for l in L if any(w in " ".join(ps[i - 1] for i in ids) for w in l.split(" = ")[0].replace(".", "").split() if len(w) > 2)]
    head = ("NAMES (the word in brackets only tells which pronoun and verb ending to use; never write it after the name): " + "; ".join(near) + "\n\n") if near else ""
    if before is None: before = " ".join(ps[max(0, ids[0] - 5):ids[0] - 1])[-1000:]
    ctx = f"JUST BEFORE (context only, do not translate): {before}\n\n" if before else ""
    best, todo = {}, list(ids)
    for turn in range(2 if LITE else 4):   # a second try costs one of the day's requests
        hint = "\n".join(f"[[{i}]] had this mistake: {problem(ps[i - 1], best.get(i, ''))}" for i in todo) if turn else ""
        got = split(ask(head + ctx + (f"An earlier translation was refused. Do not repeat its mistakes:\n{hint}\n\n" if hint else "")
                        + "PASSAGE:\n" + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in todo), temp=0.3 + 0.08 * turn))
        if slipped({i: ps[i - 1] for i in todo}, {i: got[i] for i in todo if got.get(i)}):   # text under the wrong numbers: throw the answer away, ask again in two halves
            with lock: stat["slipped"] += 1
            if len(todo) > 3:
                h = len(todo) // 2
                for part in (todo[:h], todo[h:]): got.update({i: "" for i in part}); got.update(split(ask(head + "PASSAGE:\n" + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in part), temp=0.3)))
        for i in todo:
            t = got.get(i, "")
            if t and (i not in best or not problem(ps[i - 1], t)): best[i] = t
        todo = [i for i in todo if problem(ps[i - 1], best.get(i, ""))]
        if not todo: break
        with lock: stat["again"] += len(todo)
    with lock:
        for i, t in best.items(): store["paras"][str(i)] = t
        for i in ids:
            why = problem(ps[i - 1], best.get(i, ""))
            if why:
                store["flags"][str(i)] = why
                tr = store.setdefault("tries", {}); tr[str(i)] = tr.get(str(i), 0) + 1
            else: store["flags"].pop(str(i), None)
        if n is not None: save(slug, n, store)


def order():
    """The quick model takes the well-known books, then the longest; Gemma takes the short ones: never the same book at once."""
    first, rest = (x.split() for x in open("retranslate/queue.txt").read().split("---"))
    return first + rest[::-1] if "lite" in MODEL else rest


def main():
    global END
    a = argparse.ArgumentParser(); a.add_argument("--books", required=True); a.add_argument("--minutes", type=float, default=30)
    a.add_argument("--workers", type=int, default=6); a = a.parse_args()
    assert KEY, "GEMINI_API_KEY secret is missing or empty"
    live = set(open("retranslate-fixes/live.txt").read().split())
    t0 = time.time(); END = t0 + a.minutes * 60; chars = 0
    try:
        with cf.ThreadPoolExecutor(a.workers) as ex:
            for slug in (order() if a.books == "all" else a.books.split(",")):
                fs = sorted((f for f in os.listdir(f"books/{slug}/work") if re.fullmatch(r"chapter-\d+\.json", f)), key=lambda f: int(f[8:-5]))
                if slug in live: continue
                ch = {int(f[8:-5]): [clean(" ".join(s["en"] for s in p)) for p in json.load(open(f"books/{slug}/work/{f}", encoding="utf-8"))["paras"]] for f in fs}
                def full(n, ps):
                    f = f"retranslate/{slug}/chapter-{n:02d}.json"
                    d = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"paras": {}, "flags": {}}
                    return all(not p or str(i) in d["paras"] and (str(i) not in d["flags"] or d.get("tries", {}).get(str(i), 0) >= 1)
                               for i, p in enumerate(ps, 1))
                if all(full(n, ps) for n, ps in ch.items()): continue   # this book is finished
                L, jobs, stores, items, big = names(slug, ch), [], {}, [], 0
                for n, ps in ch.items():
                    f = f"retranslate/{slug}/chapter-{n:02d}.json"
                    st = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"model": MODEL, "total": len(ps), "paras": {}, "flags": {}}
                    left, run, size = [i for i in range(1, len(ps) + 1) if ps[i - 1] and (str(i) not in st["paras"]
                            or str(i) in st["flags"] and st.setdefault("tries", {}).get(str(i), 0) < 1)], [], 0
                    if LITE:
                        stores[n] = st
                        for i in left:
                            if items and big + len(ps[i - 1]) > SIZE: jobs.append(ex.submit(joined, slug, items, ch, L, stores)); items, big = [], 0
                            items.append((n, i)); big += len(ps[i - 1]); chars += len(ps[i - 1])
                        continue
                    for i in left + [None]:
                        if run and (i is None or i != run[-1] + 1 or size + len(ps[i - 1]) > SIZE):
                            jobs.append(ex.submit(passage, slug, n, run, ps, L, st)); run, size = [], 0
                        if i: run.append(i); size += len(ps[i - 1]); chars += len(ps[i - 1])
                if items: jobs.append(ex.submit(joined, slug, items, ch, L, stores))
                stop = 0
                for j in jobs:
                    try: j.result()
                    except Stop: stop = 1
                done = [json.load(open(f"retranslate/{slug}/{f}", encoding="utf-8")) for f in os.listdir(f"retranslate/{slug}") if f.startswith("chapter")]
                print(f"{slug}: {sum(len(d['paras']) for d in done)}/{sum(map(len, ch.values()))} paragraphs, flagged",
                      [(k, v) for d in done for k, v in d["flags"].items()][:30], f"{(time.time() - t0) / 60:.1f} min", flush=True)
                if stop: break
    except Stop: pass
    m = (time.time() - t0) / 60
    if os.environ.get("GITHUB_OUTPUT"):   # go on with a new run only when this one worked well and time ran out
        print(f"more={int(time.time() > END - 300 and stat['ok'] > 20)}", file=open(os.environ["GITHUB_OUTPUT"], "a"))
    print(f"{m:.1f} min, {chars} English characters asked, {stat['out'] / m:.0f} tokens/min", dict(stat), flush=True)


if __name__ == "__main__": main()
