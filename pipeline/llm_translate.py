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
ap.add_argument("--chapter", type=int, required=True)
ap.add_argument("--repo", default="", help="GGUF repo on Hugging Face (empty = search for a Sarvam-Translate GGUF)")
ap.add_argument("--file", default="", help="GGUF file name (empty = pick a Q4_K_M / Q5_K_M file)")
ap.add_argument("--limit", type=int, default=0, help="only the first N paragraphs (test)")
ap.add_argument("--threads", type=int, default=os.cpu_count() or 4)
a = ap.parse_args()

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

B = f"books/{a.slug}"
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


def translate(text):
    r = llm.create_chat_completion(
        messages=[{"role": "system", "content": "Translate the text below to Tamil."},
                  {"role": "user", "content": text}],
        temperature=0.01, max_tokens=min(3000, 40 + len(text) * 2))
    t = r["choices"][0]["message"]["content"].strip()
    for k, v in replace:
        t = t.replace(k, v)
    return t, r["usage"]["completion_tokens"]


print(f"chapter {a.chapter}: {len(paras_en)} paragraphs, {len(out['paras'])} already done", flush=True)
toks = 0
for i, p in enumerate(paras_en, 1):
    if str(i) in out["paras"]:
        continue
    t1 = time.time()
    ta, n = translate(p)
    toks += n
    if re.search(r"[A-Za-z]{4,}", ta):
        print(f"  para {i}: English letters left in output", flush=True)
    out["paras"][str(i)] = ta
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"  para {i}/{len(paras_en)}: {len(p.split())} words -> {n} tokens in {time.time()-t1:.0f}s "
          f"({n/max(time.time()-t1, 1e-6):.1f} tok/s), total {(time.time()-t0)/60:.1f} min", flush=True)
out["complete"] = not a.limit and len(out["paras"]) == len(work["paras"])
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print(f"done chapter {a.chapter}: {len(out['paras'])} paragraphs, complete={out['complete']}, "
      f"{(time.time()-t0)/60:.1f} min", flush=True)
