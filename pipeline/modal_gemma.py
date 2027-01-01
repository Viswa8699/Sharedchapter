"""New English books -> Tamil with Gemma 4 31B on one Modal GPU: name lists, titles, whole passages, checks, retries.

Reads books/<slug>/work, writes retranslate/<slug>/ (the same files as gemma_translate.py, so the same tools check and
publish them) and books/<slug>/meta_ta.json. Every finished batch is kept in a Modal volume and here, so nothing is lost
when the time or the credit ends.   modal run pipeline/modal_gemma.py --run new1 --hours 2 [--limit 3]
"""
import json, os, re, sys, time
import modal

REPO, HELPER, GPU = "RedHatAI/gemma-4-31B-it-FP8-block", "google/gemma-4-31B-it-assistant", os.environ.get("SC_GPU", "H200")   # the 48 GB of an L40S are too few
SIZE, BATCH = 3300, 400   # English characters in a passage, passages in a batch
TAMIL_ONLY = "(\\[\\[[0-9]+\\]\\] [ -)+-;=?@\u2010-\u2026\u20B9\u00B0\u00BC-\u00BE\u0B80-\u0BFF]+\n*)+\\[END\\]"
app = modal.App("sharedchapter-new-books")
image = (modal.Image.debian_slim(python_version="3.12").pip_install("vllm==0.36.0")
         .env({"HF_HOME": "/cache/hf", "PYTHONUNBUFFERED": "1", "VLLM_WORKER_MULTIPROC_METHOD": "spawn"})
         .add_local_dir("pipeline", "/root/pipeline"))
cache = modal.Volume.from_name("sharedchapter-hf-cache", create_if_missing=True)
secrets = [modal.Secret.from_dict({"HF_TOKEN": os.environ.get("HF_TOKEN", "")})]


@app.function(image=image, volumes={"/cache": cache}, secrets=secrets, timeout=1500, cpu=2)
def fetch():
    from huggingface_hub import snapshot_download
    for r in (REPO, HELPER): print(snapshot_download(r), flush=True)
    cache.commit()


@app.function(image=image, gpu=GPU, volumes={"/cache": cache}, secrets=secrets, timeout=9000)
def work(run: str, books: list, hours: float, repair: bool = False, ready: dict = None, metas: list = ()):
    """books: [{slug, title, author, about, titles, chapters: {n: [paragraph, ...]}}] in order of importance. Yields finished pieces.
    repair: b["only"] = {n: [paragraph number, ...]} are the ones to do, one by one, and only Tamil letters can be written."""
    t0 = time.time(); os.chdir("/root"); sys.path.insert(0, "/root/pipeline")
    import gemma_translate as G
    keep = f"/cache/new-books/{run}.jsonl"; os.makedirs(os.path.dirname(keep), exist_ok=True)
    old = [json.loads(x) for x in open(keep, encoding="utf-8")] if os.path.exists(keep) else []   # an earlier try of the same run
    yield from old
    have = {(o["slug"], o["n"], i) for o in old if o["kind"] == "paras" for i in o["paras"]}
    names = {**(ready or {}), **{o["slug"]: o["names"] for o in old if o["kind"] == "names"}}; metas = set(metas) | {o["slug"] for o in old if o["kind"] == "meta"}

    def out(items):
        with open(keep, "a", encoding="utf-8") as f: f.writelines(json.dumps(o, ensure_ascii=False) + "\n" for o in items)
        cache.commit(); return items
    from vllm import LLM, SamplingParams
    llm = LLM(model=REPO, max_model_len=8192, gpu_memory_utilization=0.94, limit_mm_per_prompt={"image": 0}, trust_remote_code=True,
              **({} if repair else {"speculative_config": {"model": HELPER, "num_speculative_tokens": 4}}))
    allowed = None
    if repair:   # only Tamil letters, digits and signs can be written: no other alphabet can slip in
        from vllm.sampling_params import StructuredOutputsParams
        # the model's own stop sign is not among the allowed letters, so the pattern must end the answer itself: [END]
        allowed = StructuredOutputsParams(regex=TAMIL_ONLY)
    print(f"model ready in {time.time() - t0:.0f}s", flush=True)

    def ask(users, temp, system=G.RULES, most=3400, only=None):
        t = time.time()
        r = llm.chat([[{"role": "system", "content": system}, {"role": "user", "content": u}] for u in users],
                     [SamplingParams(temperature=temp, top_p=0.9, max_tokens=min(most, 300 + len(u.split("PASSAGE:")[-1])) if only else most, structured_outputs=only) for u in users], use_tqdm=False, chat_template_kwargs={"enable_thinking": False})
        n = sum(len(o.outputs[0].token_ids) for o in r)
        print(f"{len(users)} asked, {n} tokens, {time.time() - t:.0f}s, {n / (time.time() - t):.0f} tok/s, {(time.time() - t0) / 60:.1f} min in all", flush=True)
        return [o.outputs[0].text.split("[END]")[0] for o in r]

    todo = [b for b in books if b["slug"] not in names]
    if todo:
        for b, a in zip(todo, ask([G.names_question(b["slug"], b["chapters"], b)[0] for b in todo], 0.1, G.NAMER, 3000)): names[b["slug"]] = G.names_answer(a)
        yield from out([{"kind": "names", "slug": b["slug"], "names": names[b["slug"]]} for b in todo])
    todo = [b for b in books if b["slug"] not in metas]
    if todo:
        qs = [f"Book: {b['title']} by {b['author']}.\nAbout it: {b['about'][:1500]}\nIt begins: {' '.join(next(iter(b['chapters'].values())))[:1200]}\nNames: {'; '.join(names[b['slug']][:25])}\n\n"
              "Chapter titles:\n" + "\n".join(f"{n}. {t}" for n, t in enumerate(b["titles"], 1)) + "\n\nAnswer in Tamil script only, no English letters, in exactly this form:\n"
              "TITLE: the book's title as a Tamil publisher would print it (translate it; keep a person's name)\nAUTHOR: the author's name in Tamil letters\n"
              "ABOUT: three or four simple, inviting sentences for readers who do not know the book, without giving away the ending\n1. first chapter title in Tamil\n2. second, and so on, one line for every chapter title above" for b in todo]
        yield from out([{"kind": "meta", "slug": b["slug"], "text": a} for b, a in zip(todo, ask(qs, 0.3, "You write clear, modern, correct Tamil for a book website.", 3000))])

    def question(b, n, ids, ps, hint="", ctx=True):
        near = [l for l in names[b["slug"]] if any(w in " ".join(ps[i - 1] for i in ids) for w in l.split(" = ")[0].replace(".", "").split() if len(w) > 2)][:60]
        before = " ".join(ps[max(0, ids[0] - 5):ids[0] - 1])[-1000:]
        return (f"BOOK: {b['title']} by {b['author']}\n\n"
                + ("NAMES (the word in brackets only tells which pronoun and verb ending to use; never write it after the name): " + "; ".join(near) + "\n\n" if near else "")
                + (f"JUST BEFORE (context only, do not translate): {before}\n\n" if before else "") + hint + "PASSAGE:\n" + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in ids)
                + ("\n\n(Write [END] directly after the last paragraph of your translation.)" if repair else ""))
    jobs = []
    for b in books:
        for n, ps in b["chapters"].items():
            run_, size = [], 0
            for i in [i for i in range(1, len(ps) + 1) if ps[i - 1] and (b["slug"], n, str(i)) not in have and ("only" not in b or i in b["only"].get(n, []))] + [None]:
                if run_ and (i is None or "only" in b or i != run_[-1] + 1 or size + len(ps[i - 1]) > SIZE): jobs.append((b, n, run_, ps)); run_, size = [], 0
                if i: run_.append(i); size += len(ps[i - 1])
    print(len(jobs), "passages to do", flush=True)
    for s in range(0, len(jobs), BATCH):
        if time.time() - t0 > hours * 3600: print("time is up", flush=True); break
        part, best, bad = jobs[s:s + BATCH], {}, []
        for turn in range(4 if repair else 2):   # what is still wrong after one more try goes to the free Google bot
            asks = [(j, j[2], "") for j in part] if not turn else bad
            for (j, ids, _), a in zip(asks, ask([question(j[0], j[1], ids, j[3], h) for j, ids, h in asks], 0.3 + 0.1 * turn, only=allowed)):
                got = G.split(a)
                for i in ids:
                    k, t = (j[0]["slug"], j[1], i), got.get(i, "")
                    if t and (k not in best or not G.problem(j[3][i - 1], t)): best[k] = t
            bad = []
            for j in part:
                ids = [i for i in j[2] if G.problem(j[3][i - 1], best.get((j[0]["slug"], j[1], i), ""))]
                if ids:
                    h = "\n".join(f"[[{i}]] had this mistake: {G.problem(j[3][i - 1], best.get((j[0]['slug'], j[1], i), ''))}" for i in ids)
                    bad.append((j, ids, f"An earlier translation was refused. Do not repeat its mistakes:\n{h}\n\n"))
            print(f"batch {s // BATCH + 1}, turn {turn + 1}: {sum(len(x[1]) for x in bad)} paragraphs to ask again", flush=True)
            if not bad: break
            if repair and not s and not turn and sum(len(x[1]) for x in bad) > 0.5 * sum(len(j[2]) for j in part):   # something is wrong: do not burn the credit
                for x in bad[:6]: print("REFUSED", x[2][-200:], best.get((x[0][0]["slug"], x[0][1], x[1][0]), "")[-200:], flush=True)
                print("most of the first batch was refused: stopped", flush=True); return
        res = {}
        for j in part:
            for i in j[2]:
                t = best.get((j[0]["slug"], j[1], i))
                if not t: continue
                o = res.setdefault((j[0]["slug"], j[1]), {"kind": "paras", "slug": j[0]["slug"], "n": j[1], "paras": {}, "flags": {}}); o["paras"][str(i)] = t
                if w := G.problem(j[3][i - 1], t): o["flags"][str(i)] = w
        yield from out(list(res.values()))


@app.local_entrypoint()
def main(run: str, hours: float = 2.0, limit: int = 0, chapters: int = 0, repair: bool = False):
    sys.path.insert(0, "pipeline")
    from gemma_translate import clean, problem
    books = []
    for slug in [x for x in open("queue/new-english.txt").read().split("\n") if x and x[0] != "#"][:limit or None]:
        fs = sorted((f for f in os.listdir(f"books/{slug}/work") if re.fullmatch(r"chapter-\d+\.json", f)), key=lambda f: int(f[8:-5]))[:chapters or None]
        W, b = [json.load(open(f"books/{slug}/work/{f}", encoding="utf-8")) for f in fs], json.load(open(f"books/{slug}/book.json", encoding="utf-8"))
        books.append({"slug": slug, "title": b["title_en"], "author": b["author_en"], "about": b.get("about_en", ""), "titles": [w["title_en"] for w in W],
                      "chapters": {str(n): [clean(" ".join(s["en"] for s in p)) for p in w["paras"]] for n, w in enumerate(W, 1)}})
    ready, metas = {}, []
    if repair:   # only what is missing or flagged
        for b in books:
            d = f"retranslate/{b['slug']}"
            if not os.path.exists(f"{d}/meta.txt"): continue
            ready[b["slug"]] = json.load(open(f"{d}/names.json", encoding="utf-8")); metas.append(b["slug"]); b["only"] = {}
            for n, ps in b["chapters"].items():
                f = f"{d}/chapter-{int(n):02d}.json"; got = json.load(open(f, encoding="utf-8"))["paras"] if os.path.exists(f) else {}
                if ids := [i for i, p in enumerate(ps, 1) if p and problem(p, clean(got.get(str(i), "")))]: b["only"][n] = ids
        print("to repair:", sum(len(x) for b in books for x in b.get("only", {}).values()), flush=True)
    print(len(books), "books,", sum(len(p) for b in books for ps in b["chapters"].values() for p in ps), "English characters", flush=True)
    fetch.remote()
    total = {(b["slug"], n): len(ps) for b in books for n, ps in b["chapters"].items()}
    for o in work.remote_gen(run, books, hours, repair, ready, metas):
        d = f"retranslate/{o['slug']}"; os.makedirs(d, exist_ok=True)
        if o["kind"] == "names": json.dump(o["names"], open(f"{d}/names.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); continue
        if o["kind"] == "meta": open(f"{d}/meta.txt", "w", encoding="utf-8").write(o["text"].strip() + "\n"); continue
        f = f"{d}/chapter-{int(o['n']):02d}.json"
        st = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"model": "gemma-4-31b-it", "total": total[(o["slug"], o["n"])], "paras": {}, "flags": {}}
        en = next(b for b in books if b["slug"] == o["slug"])["chapters"][o["n"]]
        for i, t in o["paras"].items():
            if i in o["flags"] and st["paras"].get(i) and not problem(en[int(i) - 1], clean(st["paras"][i])): continue
            st["paras"][i] = t; st["flags"].pop(i, None)
            if i in o["flags"]: st["flags"][i] = o["flags"][i]
        json.dump(st, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for b in books:
        got = [json.load(open(f"retranslate/{b['slug']}/{f}", encoding="utf-8")) for f in os.listdir(f"retranslate/{b['slug']}") if f.startswith("chapter")] if os.path.isdir(f"retranslate/{b['slug']}") else []
        print("RESULT", b["slug"], sum(len(g["paras"]) for g in got), "of", sum(1 for ps in b["chapters"].values() for p in ps if p), "flagged", sum(len(g["flags"]) for g in got), flush=True)
