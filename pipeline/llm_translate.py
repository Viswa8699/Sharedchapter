"""Paragraph-level English -> Tamil with an open LLM (Sarvam-Translate, GGUF) on the GitHub runner CPU.

Free: no API, no key, no daily limit. Reads the English paragraphs from books/<slug>/work/chapter-NN.json
(written by translate.py) and writes books/<slug>/llm/chapter-NN.json:
  {"model": ..., "complete": bool, "paras": {"1": "தமிழ் பத்தி", ...}}
Progress is saved after every paragraph and resumed on the next run.

python pipeline/llm_translate.py --slug 39-steps --chapter 2 [--limit 8]
"""
import argparse, json, os, re, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--slug", required=True)
ap.add_argument("--chapter", type=int, default=0)
ap.add_argument("--meta", action="store_true", help="translate the book title, author and description into books/<slug>/meta_ta.json")
ap.add_argument("--repo", default="mradermacher/sarvam-translate-GGUF", help="GGUF repo on Hugging Face (empty = search for a Sarvam-Translate GGUF)")
ap.add_argument("--file", default="sarvam-translate.Q8_0.gguf", help="GGUF file name (empty = pick a Q4_K_M / Q5_K_M file)")
ap.add_argument("--limit", type=int, default=0, help="only the first N paragraphs (test)")
ap.add_argument("--recheck", action="store_true", help="only redo paragraphs whose output has wrong-script letters")
ap.add_argument("--threads", type=int, default=os.cpu_count() or 4)
a = ap.parse_args()
a.repo = a.repo or "mradermacher/sarvam-translate-GGUF"
a.file = a.file if a.repo != "mradermacher/sarvam-translate-GGUF" or a.file else "sarvam-translate.Q8_0.gguf"

from huggingface_hub import HfApi, hf_hub_download

api = HfApi()
repo, fname = a.repo, a.file
if not repo:
    cands = [m for m in api.list_models(search="sarvam-translate", sort="downloads", limit=50)
             if "gguf" in m.id.lower()]
    print("GGUF candidates:", [m.id for m in cands[:8]], flush=True)
    if not cands:
        sys.exit("no Sarvam-Translate GGUF found on Hugging Face; pass --repo/--file")
    repo = cands[0].id
if not fname:
    files = [f for f in api.list_repo_files(repo) if f.lower().endswith(".gguf")]
    print("files:", files, flush=True)
    for q in ("q4_k_m", "q5_k_m", "q4_0", "q8_0"):
        pick = [f for f in files if q in f.lower()]
        if pick:
            fname = pick[0]; break
    fname = fname or files[0]
t0 = time.time()
path = hf_hub_download(repo, fname)
print(f"model {repo}/{fname} ready in {time.time()-t0:.0f}s", flush=True)

from llama_cpp import Llama
llm = Llama(model_path=path, n_ctx=4096, n_threads=a.threads, verbose=False)

import numpy as np
from llama_cpp import LogitsProcessorList

# Tokens that turn into nothing when written out. The model sometimes picks one of them in the middle of a word
# ("விளக்கிக்கொண்டிருந்தார்" came out as "விளக்கிக்ார்"), so they are forbidden during generation.
_t = time.time()
_special = {llm.token_eos(), llm.token_bos()}
EMPTY = np.array([i for i in range(llm.n_vocab()) if i not in _special and llm.detokenize([i], special=True) == b""], dtype=np.int64)
print(f"{len(EMPTY)} empty tokens forbidden (scan {time.time()-_t:.0f}s)", flush=True)


def _forbid(input_ids, scores):
    if len(EMPTY):
        scores[EMPTY] = -np.inf
    return scores


PROMPT = "<start_of_turn>user\nTranslate the text below to Tamil.\n\n{text}<end_of_turn>\n<start_of_turn>model\n"
STOP = None


def ask(text, temp):
    """Generate with the Gemma chat format and detokenize with special=True.
    Some Tamil tokens (e.g. the one for "கொண்டிருந்த") are flagged as special in this GGUF, so the normal
    chat call silently drops them ("விளக்கிக்கொண்டிருந்தார்" came out as "விளக்கிக்ார்")."""
    global STOP
    if STOP is None:
        STOP = {llm.token_eos()} | {t for w in ("<end_of_turn>", "<eos>") for t in llm.tokenize(w.encode(), add_bos=False, special=True)[:1]}
    toks = llm.tokenize(PROMPT.format(text=text).encode("utf-8"), add_bos=True, special=True)
    out, limit = [], min(3000, 40 + len(text) * 2)
    for t in llm.generate(toks, temp=temp, top_k=40, top_p=0.95, repeat_penalty=1.0, reset=True,
                          logits_processor=LogitsProcessorList([_forbid])):
        if t in STOP or len(out) >= limit:
            break
        out.append(t)
    txt = llm.detokenize(out, special=True).decode("utf-8", "replace")
    txt = re.sub(r"<[^<>\s]{1,30}>", "", txt)   # any stray markup token
    return txt.strip(), len(out)


B = f"books/{a.slug}"
if a.meta:
    def _ask(text):
        return ask(text, 0.01)[0]
    book = json.load(open(f"{B}/book.json", encoding="utf-8"))
    meta = {"title_ta": _ask(book["title_en"]), "author_ta": _ask(book["author_en"]) if book.get("author_en") else ""}
    if book.get("about_en"):
        meta["about"] = _ask(book["about_en"])
    json.dump(meta, open(f"{B}/meta_ta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("meta:", meta, flush=True)
    sys.exit(0)
work = json.load(open(f"{B}/work/chapter-{a.chapter:02d}.json", encoding="utf-8"))
paras_en = [" ".join(s["en"] for s in p) for p in work["paras"]]
if a.limit:
    paras_en = paras_en[:a.limit]
out_path = f"{B}/llm/chapter-{a.chapter:02d}.json"
os.makedirs(os.path.dirname(out_path), exist_ok=True)
out = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}
if out.get("model") != f"{repo}/{fname}":
    out = {"model": f"{repo}/{fname}", "complete": False, "paras": {}}

replace = []
if os.path.exists(f"{B}/replace.txt"):
    for line in open(f"{B}/replace.txt", encoding="utf-8"):
        if "=" in line and not line.startswith("#"):
            k, v = line.rstrip("\n").split("=", 1); replace.append((k, v))


def bad(t):
    """Letters that do not belong in Tamil text: Latin words, or other Indian scripts (e.g. Kannada)."""
    return bool(re.search(r"[A-Za-z]{3,}", t) or re.search(r"[\u0900-\u0B7F\u0C00-\u0DFF]", t)
                # a pulli (்) followed by a vowel sign is impossible Tamil: the model skipped part of a word
                or re.search(r"\u0BCD[\u0BBE-\u0BCC\u0BD7]", t))


def translate(text, sents=None):
    if sents and len(sents) > 1 and len(text) > 1800:   # a page-long paragraph does not fit the context: groups of whole sentences
        groups, n = [[]], 0
        for x in sents:
            if groups[-1] and sum(map(len, groups[-1])) + len(x) > 1200: groups.append([])
            groups[-1].append(x)
        parts = []
        for g in groups:
            y, m = translate(" ".join(g), g); parts.append(y); n += m
        return " ".join(parts), n
    t, n = ask(text, 0.01)
    for temp in (0.3, 0.6):
        if not bad(t):
            break
        print("    broken letters, retrying", flush=True)
        t, m = ask(text, temp); n += m
    if bad(t) and sents and len(sents) > 1:   # last resort: sentence by sentence
        print("    still wrong, going sentence by sentence", flush=True)
        parts = []
        for x in sents:
            y, m = ask(x, 0.01); n += m
            if bad(y):
                y, m = ask(x, 0.4); n += m
            parts.append(y)
        t = " ".join(parts)
    for k, v in replace:
        t = t.replace(k, v)
    return t, n


if not out.get("title"):
    out["title"] = translate(work["title_en"])[0]
print(f"chapter {a.chapter}: {len(paras_en)} paragraphs, {len(out['paras'])} already done", flush=True)
toks = 0
for i, p in enumerate(paras_en, 1):
    if str(i) in out["paras"] and not (a.recheck and bad(out["paras"][str(i)])):
        continue
    t1 = time.time()
    ta, n = translate(p, [s_["en"] for s_ in work["paras"][i - 1]])
    toks += n
    if bad(ta):
        print(f"  para {i}: wrong-script letters still in output: {ta[:120]!r}", flush=True)
    out["paras"][str(i)] = ta
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"  para {i}/{len(paras_en)}: {len(p.split())} words -> {n} tokens in {time.time()-t1:.0f}s "
          f"({n/max(time.time()-t1, 1e-6):.1f} tok/s), total {(time.time()-t0)/60:.1f} min", flush=True)
out["complete"] = out.get("complete") or (not a.limit and len(out["paras"]) == len(work["paras"]))
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print(f"done chapter {a.chapter}: {len(out['paras'])} paragraphs, complete={out['complete']}, "
      f"{(time.time()-t0)/60:.1f} min", flush=True)
