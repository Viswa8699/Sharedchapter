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
ap.add_argument("--glossary", default="")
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

# glossary: "English=தமிழ்" lines; names are swapped to placeholders the model copies through
gloss = {}
if a.glossary and os.path.exists(a.glossary):
    for line in open(a.glossary, encoding="utf-8"):
        if "=" in line and not line.startswith("#"):
            k, v = line.rstrip("\n").split("=", 1); gloss[k.strip()] = v.strip()

try:
    from huggingface_hub import whoami, model_info
    w = whoami(); print("HF login OK as:", w.get("name"), "| token type:", w.get("auth", {}).get("accessToken", {}).get("role"), flush=True)
    try:
        model_info(a.model); print("model access OK", flush=True)
    except Exception as e:
        print("MODEL ACCESS PROBLEM:", type(e).__name__, str(e)[:200], flush=True)
except Exception as e:
    print("HF LOGIN FAILED (token wrong/expired):", type(e).__name__, str(e)[:200], flush=True)

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
try:
    from IndicTransToolkit.processor import IndicProcessor
except ImportError:
    from IndicTransToolkit import IndicProcessor
torch.set_num_threads(os.cpu_count() or 4)
t0 = time.time()
tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
model = AutoModelForSeq2SeqLM.from_pretrained(a.model, trust_remote_code=True).eval()
ip = IndicProcessor(inference=True)
print(f"model loaded in {time.time()-t0:.0f}s", flush=True)

def translate(sents, bs=8):
    out = []
    for i in range(0, len(sents), bs):
        chunk = sents[i:i + bs]
        batch = ip.preprocess_batch(chunk, src_lang="eng_Latn", tgt_lang="tam_Taml")
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True)
        with torch.no_grad():
            try:
                gen = model.generate(**enc, use_cache=True, min_length=0, max_length=256, num_beams=4)
            except Exception as e:
                print("retry without cache:", type(e).__name__, e, flush=True)
                gen = model.generate(**enc, use_cache=False, min_length=0, max_length=256, num_beams=4)
        dec = tok.batch_decode(gen, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out += ip.postprocess_batch(dec, lang="tam_Taml")
    return out

def fix_names(t):
    for k, v in gloss.items():
        t = t.replace(k, v)
    return t

ta_title = fix_names(translate([title])[0])
ta = []
for k, p in enumerate(paras, 1):
    ta.append(fix_names(" ".join(translate(sentences(p)))))
    if k % 10 == 0 or k == len(paras):
        print(f"  {k}/{len(paras)} paragraphs, {(time.time()-t0)/60:.1f} min", flush=True)

meta = {"book": a.slug, "chapter": a.chapter, "title_en": title, "title_ta": ta_title,
        "model": a.model, "test": a.test}
with open(f"books/{a.slug}/ta/chapter-{a.chapter:02d}.md", "w", encoding="utf-8") as f:
    f.write("---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()) + "\n---\n\n")
    f.write(f"# {ta_title}\n\n" + "\n\n".join(ta) + "\n")
print(f"done chapter {a.chapter} in {(time.time()-t0)/60:.1f} min", flush=True)
