"""Check one translated chapter with a second, independent model, and optionally repair the bad paragraphs.

How the check works (no human needed):
  1. Every Tamil paragraph (books/<slug>/llm/chapter-NN.json) is translated BACK into English with
     IndicTrans2 (ai4bharat/indictrans2-indic-en-1B), a different model from the one that wrote the Tamil.
  2. The back-translation is compared with the original English paragraph:
       - meaning:  sentence-embedding similarity (all-MiniLM-L6-v2), 0..1
       - chrF:     character overlap score, 0..100 (a second opinion)
       - length:   Tamil length / English length, compared with the rest of the book (dropped text shows up here)
       - letters:  Latin words, Kannada/Hindi letters or impossible Tamil letter pairs
  3. Paragraphs that look wrong are flagged. With --fix, each flagged paragraph is translated again by
     Sarvam-Translate (a warmer pass, and sentence by sentence) and the candidate whose back-translation is
     closest to the English is kept, but only if it is clearly better than what was there.

Writes books/<slug>/verify/chapter-NN.json. --meta checks the title, author and chapter titles instead.

python pipeline/verify.py --slug meditations --chapter 2 [--fix]
python pipeline/verify.py --slug meditations --meta
"""
import argparse, json, os, re, statistics, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--slug", required=True)
ap.add_argument("--chapter", type=int, default=0)
ap.add_argument("--meta", action="store_true")
ap.add_argument("--fix", action="store_true", help="re-translate flagged paragraphs with Sarvam-Translate")
ap.add_argument("--limit", type=int, default=0, help="only the first N paragraphs (test)")
ap.add_argument("--back", default="ai4bharat/indictrans2-indic-en-1B")
ap.add_argument("--force-flag", default="", help="test: treat these paragraph numbers as suspect (comma-separated)")
a = ap.parse_args()
B = f"books/{a.slug}"
t0 = time.time()

# Thresholds. A paragraph is "suspect" if any of these hold; tuned on the first full run (see status/verify.md).
SIM_BAD = 0.55        # meaning similarity below this
SIM_SHORT_OK = 0.40   # very short paragraphs (headings, one-liners) only need this
RATIO_LOW = 0.45      # Tamil much shorter than usual for this book -> text dropped
RATIO_HIGH = 2.3      # Tamil much longer than usual -> repetition / made-up text
FIX_MARGIN = 0.05     # a repair must beat the old similarity by this much to be kept

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
try:
    from IndicTransToolkit.processor import IndicProcessor
except ImportError:
    from IndicTransToolkit import IndicProcessor
from sacrebleu.metrics import CHRF
from sentence_transformers import SentenceTransformer, util

torch.set_num_threads(os.cpu_count() or 4)
ip = IndicProcessor(inference=True)
chrf = CHRF()
tok = AutoTokenizer.from_pretrained(a.back, trust_remote_code=True)
mdl = AutoModelForSeq2SeqLM.from_pretrained(a.back, trust_remote_code=True).eval()
emb = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
print(f"checker models loaded in {time.time()-t0:.0f}s", flush=True)

SENT = re.compile(r"(?<=[.!?।])\s+|\n+")


def sents_of(t):
    return [s.strip() for s in SENT.split(t) if s.strip()]


def to_english(texts, bs=16):
    """Back-translate Tamil texts (each may hold several sentences) into English, sentence by sentence."""
    flat, owner = [], []
    for k, t in enumerate(texts):
        ss = sents_of(t) or [t or "."]
        flat += ss; owner += [k] * len(ss)
    # sort by length so each batch has little padding, then put the results back in order
    order = sorted(range(len(flat)), key=lambda j: len(flat[j]))
    srt = [flat[j] for j in order]
    out_s = []
    for i in range(0, len(srt), bs):
        chunk = srt[i:i + bs]
        batch = ip.preprocess_batch(chunk, src_lang="tam_Taml", tgt_lang="eng_Latn")
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True)
        with torch.no_grad():
            gen = mdl.generate(**enc, use_cache=True, min_length=0, max_length=256, num_beams=1)
        raw = tok.batch_decode(gen, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out_s += ip.postprocess_batch(raw, lang="eng_Latn")
    out = [None] * len(flat)
    for j, o in zip(order, out_s):
        out[j] = o
    res = [[] for _ in texts]
    for k, s in zip(owner, out):
        res[k].append(s)
    return [" ".join(r) for r in res]


def letters_bad(t):
    return bool(re.search(r"\b(?![IVXLC]+\b)[A-Za-z]{3,}", t) or re.search(r"[ऀ-୿ఀ-෿]", t)
                or re.search(r"்[ா-ௌௗ]", t))


def score(en_list, back_list):
    e1 = emb.encode(en_list, convert_to_tensor=True, batch_size=32)
    e2 = emb.encode(back_list, convert_to_tensor=True, batch_size=32)
    sims = util.cos_sim(e1, e2).diagonal().tolist()
    return [(round(s, 3), round(chrf.sentence_score(b, [e]).score, 1)) for s, e, b in zip(sims, en_list, back_list)]


def is_loop(t):
    """The model got stuck and wrote the same words again and again."""
    return any(len(m[0]) >= 36 for m in re.finditer(r"([^\n]{2,60}?)\1{4,}", t))


def judge(en, ta, sim, ratio, med):
    why = []
    short = len(en.split()) < 8
    if sim < (SIM_SHORT_OK if short else SIM_BAD):
        why.append("meaning")
    if not short and med and ratio < RATIO_LOW * med:
        why.append("too-short")
    if not short and med and ratio > RATIO_HIGH * med:
        why.append("too-long")
    if letters_bad(ta):
        why.append("letters")
    if is_loop(ta) and not is_loop(en):
        why.append("loop")
    return why


if a.meta:
    book = json.load(open(f"{B}/book.json", encoding="utf-8"))
    titles = json.load(open(f"{B}/titles.json", encoding="utf-8")) if os.path.exists(f"{B}/titles.json") else {}
    import glob
    items = [("book title", book.get("title_en", ""), book.get("title_ta", "")),
             ("author", book.get("author_en", ""), book.get("author_ta", ""))]
    for f in sorted(glob.glob(f"{B}/work/chapter-*.json")):
        n = int(f[-7:-5])
        w = json.load(open(f, encoding="utf-8"))
        lj = f"{B}/llm/chapter-{n:02d}.json"
        ta = titles.get(str(n)) or (json.load(open(lj, encoding="utf-8")).get("title", "") if os.path.exists(lj) else "")
        items.append((f"chapter {n}", w.get("title_en", ""), ta))
    backs = to_english([i[2] for i in items])
    sc = score([i[1] or "." for i in items], backs)
    out = [{"what": w, "en": e, "ta": t, "back": b, "sim": s, "letters": letters_bad(t)}
           for (w, e, t), b, (s, _) in zip(items, backs, sc)]
    os.makedirs(f"{B}/verify", exist_ok=True)
    json.dump(out, open(f"{B}/verify/meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for o in out:
        print(f"{o['what']}: {o['en']!r} -> {o['ta']!r} -> {o['back']!r} ({o['sim']})", flush=True)
    sys.exit(0)

work = json.load(open(f"{B}/work/chapter-{a.chapter:02d}.json", encoding="utf-8"))
lj = f"{B}/llm/chapter-{a.chapter:02d}.json"
llm = json.load(open(lj, encoding="utf-8"))
en = [" ".join(s["en"] for s in p) for p in work["paras"]]
keys = [str(i) for i in range(1, len(en) + 1)]
if a.limit:
    keys = keys[:a.limit]
ta = [llm["paras"].get(k, "") for k in keys]
en = en[:len(keys)]

backs = to_english(ta)
sc = score(en, backs)
ratios = [len(t) / max(len(e), 1) for e, t in zip(en, ta)]
long_ratios = [r for r, e in zip(ratios, en) if len(e.split()) >= 8]
# the book's usual Tamil/English length ratio (Tamil script is longer); fall back to a typical value
med = statistics.median(long_ratios) if len(long_ratios) >= 5 else 1.25
print(f"chapter {a.chapter}: {len(keys)} paragraphs back-translated in {time.time()-t0:.0f}s, length ratio median {med:.2f}", flush=True)

res = {}
for k, e, t, b, (s, c), r in zip(keys, en, ta, backs, sc, ratios):
    res[k] = {"sim": s, "chrf": c, "ratio": round(r, 2), "why": [] if not t else judge(e, t, s, r, med), "back": b}
    if not t:
        res[k]["why"] = ["missing"]

# paragraphs a person (or Claude, by hand) has already checked and corrected: never flag or replace them
reviewed = json.load(open(f"{B}/reviewed.json", encoding="utf-8")).get(str(a.chapter), []) if os.path.exists(f"{B}/reviewed.json") else []
for k in map(str, reviewed):
    if k in res:
        res[k]["why"] = []; res[k]["reviewed"] = True
for k in filter(None, a.force_flag.split(",")):
    if k in res and not res[k]["why"]:
        res[k]["why"] = ["test"]
fixed = []
bad = [k for k in keys if res[k]["why"]]
print(f"suspect paragraphs: {len(bad)}/{len(keys)}", flush=True)

if a.fix and bad:
    from huggingface_hub import hf_hub_download
    from llama_cpp import Llama, LogitsProcessorList
    import numpy as np
    path = hf_hub_download("mradermacher/sarvam-translate-GGUF", "sarvam-translate.Q8_0.gguf")
    llmm = Llama(model_path=path, n_ctx=4096, n_threads=os.cpu_count() or 4, verbose=False)
    special = {llmm.token_eos(), llmm.token_bos()}
    EMPTY = np.array([i for i in range(llmm.n_vocab()) if i not in special and llmm.detokenize([i], special=True) == b""], dtype=np.int64)
    STOP = {llmm.token_eos()} | {t for w in ("<end_of_turn>", "<eos>") for t in llmm.tokenize(w.encode(), add_bos=False, special=True)[:1]}
    PROMPT = "<start_of_turn>user\nTranslate the text below to Tamil.\n\n{text}<end_of_turn>\n<start_of_turn>model\n"

    def forbid(ids, scores):
        scores[EMPTY] = -np.inf
        return scores

    def ask(text, temp):
        try:
            return _ask(text, temp)
        except RuntimeError as err:   # paragraph too long for the CPU model's context: keep the old translation
            print(f"  skipped a too-long text ({len(text)} chars): {err}", flush=True)
            return ""

    def _ask(text, temp):
        toks = llmm.tokenize(PROMPT.format(text=text).encode("utf-8"), add_bos=True, special=True)
        out = []
        for t in llmm.generate(toks, temp=temp, top_k=40, top_p=0.95, repeat_penalty=1.0, reset=True,
                               logits_processor=LogitsProcessorList([forbid])):
            if t in STOP or len(out) >= min(3000, 40 + len(text) * 2):
                break
            out.append(t)
        return re.sub(r"<[^<>\s]{1,30}>", "", llmm.detokenize(out, special=True).decode("utf-8", "replace")).strip()

    replace = []
    if os.path.exists(f"{B}/replace.txt"):
        for line in open(f"{B}/replace.txt", encoding="utf-8"):
            if "=" in line and not line.startswith("#"):
                x, y = line.rstrip("\n").split("=", 1); replace.append((x, y))

    for k in bad:
        i = int(k) - 1
        e = en[i]
        tf = time.time()
        cands = [ask(e, 0.3)]
        ss = [s["en"] for s in work["paras"][i]]
        if len(ss) > 1:   # sentence by sentence: the model cannot skip a sentence this way
            cands.append(" ".join(ask(s, 0.01) for s in ss))
        cands = [c for c in cands if c]
        for x, y in replace:
            cands = [c.replace(x, y) for c in cands]
        if not cands:
            continue
        cb = to_english(cands)
        cs = score([e] * len(cands), cb)
        best = max(range(len(cands)), key=lambda j: (not letters_bad(cands[j]), cs[j][0]))
        old = res[k]
        new_why = judge(e, cands[best], cs[best][0], len(cands[best]) / max(len(e), 1), med)
        better = (cs[best][0] >= old["sim"] + FIX_MARGIN or (len(new_why) < len(old["why"]) and cs[best][0] >= old["sim"] - 0.02))
        print(f"  para {k}: {old['why']} sim {old['sim']} -> {cs[best][0]} {new_why} {'KEPT' if better else 'kept old'} ({time.time()-tf:.0f}s)", flush=True)
        if better and not letters_bad(cands[best]):
            res[k].update({"old_ta": llm["paras"].get(k, ""), "old_sim": old["sim"], "old_why": old["why"],
                           "sim": cs[best][0], "chrf": cs[best][1], "why": new_why, "back": cb[best], "fixed": True,
                           "ratio": round(len(cands[best]) / max(len(e), 1), 2)})
            llm["paras"][k] = cands[best]
            fixed.append(k)
    if fixed:
        json.dump(llm, open(lj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

os.makedirs(f"{B}/verify", exist_ok=True)
summary = {"chapter": a.chapter, "paras": len(keys), "suspect_before": len(bad), "fixed": len(fixed),
           "suspect_after": sum(1 for k in keys if res[k]["why"]), "median_ratio": round(med, 2),
           "mean_sim": round(statistics.mean(res[k]["sim"] for k in keys), 3) if keys else 0, "paras_detail": res}
json.dump(summary, open(f"{B}/verify/chapter-{a.chapter:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"done chapter {a.chapter}: {summary['suspect_before']} suspect, {len(fixed)} fixed, "
      f"{summary['suspect_after']} still suspect, mean similarity {summary['mean_sim']}, {(time.time()-t0)/60:.1f} min", flush=True)
