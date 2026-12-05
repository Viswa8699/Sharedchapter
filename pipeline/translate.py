"""Translate one chapter of a Standard Ebooks book from English to Tamil with IndicTrans2 (free, CPU).

python pipeline/translate.py --repo john-buchan_the-thirty-nine-steps --slug 39-steps --chapter 1 [--test]
Writes books/<slug>/en/chapter-NN.txt and books/<slug>/ta/chapter-NN.md
"""
import argparse, html, json, os, re, sys, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--slug", required=True)
ap.add_argument("--chapter", type=int, required=True)
ap.add_argument("--model", default="ai4bharat/indictrans2-en-indic-1B")
ap.add_argument("--test", action="store_true", help="only the first 3 paragraphs")
ap.add_argument("--glossary", default="")  # kept for old queue files; use books/<slug>/replace.txt
ap.add_argument("--back", default="ai4bharat/indictrans2-indic-en-1B", help="Tamil->English model for the round-trip check (empty = skip)")
ap.add_argument("--nbest", type=int, default=4, help="candidates per sentence; the one whose back-translation best matches the English wins")
a = ap.parse_args()

BASE = f"https://raw.githubusercontent.com/standardebooks/{a.repo}/master/src/epub/text"
clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()

src = urllib.request.urlopen(f"{BASE}/chapter-{a.chapter}.xhtml", timeout=60).read().decode("utf-8")
sec = re.search(r"<section.*?</section>", src, re.S).group(0)
m = re.search(r'<p epub:type="title"[^>]*>(.*?)</p>', sec, re.S)
title = clean(m.group(1)) if m else f"Chapter {a.chapter}"
body = re.sub(r"<header.*?</header>", "", sec, flags=re.S)
paras = [p for p in (clean(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)) if p]
if paras and paras[0].strip(" .").lower() == title.strip(" .").lower():
    paras = paras[1:]   # chapter title repeated as first paragraph
if a.test:
    paras = paras[:3]
print(f"chapter {a.chapter}: {title!r}, {len(paras)} paragraphs, {sum(len(p.split()) for p in paras)} words", flush=True)

os.makedirs(f"books/{a.slug}/en", exist_ok=True)
os.makedirs(f"books/{a.slug}/ta", exist_ok=True)
open(f"books/{a.slug}/en/chapter-{a.chapter:02d}.txt", "w").write(title + "\n\n" + "\n\n".join(paras) + "\n")

ABBR = {"Mr", "Mrs", "Dr", "St", "Mt", "No", "Col", "Gen", "Capt", "Sir", "Lt", "Sgt"}
def sentences(p):
    out, start = [], 0
    for mm in re.finditer(r"[.!?][\"'’”]*(?=\s+[\"'‘“A-Z])", p):
        w = re.findall(r"(\w+)\.$", p[start:mm.start() + 1])
        if w and w[0] in ABBR:
            continue
        out.append(p[start:mm.end()].strip()); start = mm.end()
    out.append(p[start:].strip())
    return [x for x in out if x]

# idioms.txt: "English phrase=plain English" lines, applied to the English before translation,
# because the model translates idioms word for word ("got my pile" -> "என் குவியலைப் பெற்றேன்").
idioms = []
for path in ("pipeline/idioms.txt", f"books/{a.slug}/idioms.txt"):
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.rstrip("\n")
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1); idioms.append((k, v))
idioms.sort(key=lambda kv: -len(kv[0]))

def pre_edit(t):
    for k, v in idioms:
        t = re.sub(r"\b" + re.escape(k) + r"\b", v, t, flags=re.I)
    return t

try:
    from huggingface_hub import whoami, model_info
    w = whoami(); print("HF login OK as:", w.get("name"), flush=True)
    for name in filter(None, [a.model, a.back]):
        try:
            model_info(name); print("model access OK:", name, flush=True)
        except Exception as e:
            print("MODEL ACCESS PROBLEM:", name, type(e).__name__, str(e)[:200], flush=True)
except Exception as e:
    print("HF LOGIN FAILED (token wrong/expired):", type(e).__name__, str(e)[:200], flush=True)

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
try:
    from IndicTransToolkit.processor import IndicProcessor
except ImportError:
    from IndicTransToolkit import IndicProcessor
from sacrebleu.metrics import CHRF
torch.set_num_threads(os.cpu_count() or 4)
t0 = time.time()
ip = IndicProcessor(inference=True)
chrf = CHRF()

def load(name):
    t = AutoTokenizer.from_pretrained(name, trust_remote_code=True)
    m = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True).eval()
    return t, m

def run(tm, sents, src, tgt, nret=1, bs=8):
    """Translate sentences; returns nret candidates per sentence (best first)."""
    t, m = tm
    out = []
    for i in range(0, len(sents), bs):
        chunk = sents[i:i + bs]
        batch = ip.preprocess_batch(chunk, src_lang=src, tgt_lang=tgt)
        enc = t(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True)
        kw = dict(min_length=0, max_length=256, num_beams=max(4, nret + 1), num_return_sequences=nret)
        with torch.no_grad():
            try:
                gen = m.generate(**enc, use_cache=True, **kw)
            except Exception as e:
                print("retry without cache:", type(e).__name__, e, flush=True)
                gen = m.generate(**enc, use_cache=False, **kw)
        dec = ip.postprocess_batch(t.batch_decode(gen, skip_special_tokens=True, clean_up_tokenization_spaces=True), lang=tgt)
        out += [dec[k * nret:(k + 1) * nret] for k in range(len(chunk))]
    return out

fwd = load(a.model)
back = None
if a.back and a.nbest > 1:
    try:
        back = load(a.back); print("round-trip checker loaded:", a.back, flush=True)
    except Exception as e:
        print("ROUND-TRIP CHECK OFF (accept the model terms on Hugging Face?):", type(e).__name__, str(e)[:200], flush=True)
print(f"models loaded in {time.time()-t0:.0f}s", flush=True)

def translate_checked(sents):
    """Best Tamil per sentence: translate nbest ways, translate each back to English,
    keep the one whose back-translation is closest to the (pre-edited) English."""
    src = [pre_edit(x) for x in sents]
    if not back:
        return [{"en": e, "ta": c[0]} for e, c in zip(sents, run(fwd, src, "eng_Latn", "tam_Taml"))]
    cands = run(fwd, src, "eng_Latn", "tam_Taml", nret=a.nbest)
    backs = [b[0] for b in run(back, [c for cs in cands for c in cs], "tam_Taml", "eng_Latn")]
    res = []
    for k, e in enumerate(sents):
        best = max(((chrf.sentence_score(backs[k * a.nbest + j], [src[k]]).score, c, backs[k * a.nbest + j])
                    for j, c in enumerate(cands[k])), key=lambda x: x[0])
        res.append({"en": e, "ta": best[1], "back": best[2], "score": round(best[0], 1)})
    return res

work = {"title_en": title, "title_ta": translate_checked([title])[0]["ta"], "model": a.model,
        "back": a.back if back else "", "test": a.test, "paras": []}
for k, p in enumerate(paras, 1):
    work["paras"].append(translate_checked(sentences(p)))
    if k % 10 == 0 or k == len(paras):
        print(f"  {k}/{len(paras)} paragraphs, {(time.time()-t0)/60:.1f} min", flush=True)

os.makedirs(f"books/{a.slug}/work", exist_ok=True)
with open(f"books/{a.slug}/work/chapter-{a.chapter:02d}.json", "w", encoding="utf-8") as f:
    json.dump(work, f, ensure_ascii=False, indent=0)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble
review = []
assemble.build(a.slug, a.chapter, review)
print(f"done chapter {a.chapter} in {(time.time()-t0)/60:.1f} min, {len(review)} sentences flagged for review", flush=True)
