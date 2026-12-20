"""English -> Tamil for a whole book on a Modal GPU (Sarvam-Translate, full model, vLLM).

Same input and output as llm_translate.py (books/<slug>/work/chapter-NN.json -> books/<slug>/llm/chapter-NN.json,
plus books/<slug>/meta_ta.json), but every paragraph of the book goes to one GPU in one batch, so a book takes
minutes instead of hours. Modal bills only the seconds the GPU runs; the model weights are kept in a Modal volume
so they are downloaded once.

Run from GitHub Actions (needs MODAL_TOKEN_ID / MODAL_TOKEN_SECRET):
  modal run pipeline/modal_translate.py --slug 39-steps [--chapters 1,2] [--limit 5]
"""
import json, os, re, time

import modal

MODEL = "sarvamai/sarvam-translate"
GPU = os.environ.get("SC_GPU", "A10G")
app = modal.App("sharedchapter-translate")
image = modal.Image.debian_slim(python_version="3.11").pip_install("vllm==0.9.2", "huggingface_hub[hf_transfer]==0.33.4").env(
    {"HF_HUB_ENABLE_HF_TRANSFER": "0", "HF_HOME": "/cache/hf", "PYTHONUNBUFFERED": "1"})
cache = modal.Volume.from_name("sharedchapter-hf-cache", create_if_missing=True)
secrets = [modal.Secret.from_dict({"HF_TOKEN": os.environ.get("HF_TOKEN", "")})]


def bad(t):
    """Letters that do not belong in Tamil text: Latin words, other Indian scripts, or a pulli followed by a vowel sign."""
    return bool(re.search(r"[A-Za-z]{3,}", t) or re.search(r"[\u0900-\u0B7F\u0C00-\u0DFF]", t)
                or re.search(r"\u0BCD[\u0BBE-\u0BCC\u0BD7]", t))


@app.function(image=image, gpu=GPU, volumes={"/cache": cache}, secrets=secrets,
              timeout=int(os.environ.get("SC_TIMEOUT", 3 * 3600)))
def translate_all(texts: list, sents: list) -> list:
    import subprocess
    t0 = time.time()
    print("container started:", subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                               capture_output=True, text=True).stdout.strip(), flush=True)
    from huggingface_hub import snapshot_download
    path = snapshot_download(MODEL, allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt", "*.jinja"])
    cache.commit()
    print(f"weights ready in {time.time() - t0:.0f}s at {path}", flush=True)
    from vllm import LLM, SamplingParams
    llm = LLM(model=path, max_model_len=4096, dtype="bfloat16", gpu_memory_utilization=0.9, enforce_eager=True)
    print(f"model ready in {time.time() - t0:.0f}s; {len(texts)} texts", flush=True)

    def run(batch, temp):
        msgs = [[{"role": "system", "content": "Translate the text below to Tamil."}, {"role": "user", "content": x}] for x in batch]
        sp = [SamplingParams(temperature=temp, top_p=0.95, max_tokens=min(3000, 40 + len(x) * 2)) for x in batch]
        outs = llm.chat(msgs, sp, use_tqdm=False)
        return [re.sub(r"<[^<>\s]{1,30}>", "", o.outputs[0].text).strip() for o in outs]

    out = run(texts, 0.01)
    print(f"first pass {time.time() - t0:.0f}s", flush=True)
    for temp in (0.3, 0.6):
        redo = [i for i, t in enumerate(out) if bad(t)]
        if not redo: break
        print(f"retry {len(redo)} with temp {temp}", flush=True)
        for i, t in zip(redo, run([texts[i] for i in redo], temp)):
            if not bad(t) or bad(out[i]): out[i] = t
    redo = [i for i, t in enumerate(out) if bad(t) and sents[i] and len(sents[i]) > 1]
    if redo:   # last resort: sentence by sentence
        print(f"sentence by sentence for {len(redo)}", flush=True)
        flat = [s for i in redo for s in sents[i]]
        res = iter(run(flat, 0.01))
        for i in redo:
            out[i] = " ".join(next(res) for _ in sents[i])
    print(f"all done in {time.time() - t0:.0f}s", flush=True)
    return out


@app.local_entrypoint()
def main(slug: str, chapters: str = "", limit: int = 0, meta: bool = True):
    B = f"books/{slug}"
    nums = sorted(int(f[8:10]) for f in os.listdir(f"{B}/work") if re.fullmatch(r"chapter-\d\d\.json", f))
    if chapters:
        nums = [n for n in nums if n in {int(x) for x in chapters.split(",")}]
    replace = []
    if os.path.exists(f"{B}/replace.txt"):
        for line in open(f"{B}/replace.txt", encoding="utf-8"):
            if "=" in line and not line.startswith("#"):
                k, v = line.rstrip("\n").split("=", 1); replace.append((k, v))
    texts, sents, where = [], [], []
    works = {}
    for n in nums:
        w = json.load(open(f"{B}/work/chapter-{n:02d}.json", encoding="utf-8")); works[n] = w
        texts.append(w["title_en"]); sents.append(None); where.append((n, "title"))
        ps = w["paras"][:limit] if limit else w["paras"]
        for i, p in enumerate(ps, 1):
            texts.append(" ".join(s["en"] for s in p)); sents.append([s["en"] for s in p]); where.append((n, str(i)))
    book = json.load(open(f"{B}/book.json", encoding="utf-8"))
    if meta:
        for k in ("title_en", "author_en", "about_en"):
            if book.get(k):
                texts.append(book[k]); sents.append(None); where.append(("meta", k))
    print(f"{slug}: {len(nums)} chapters, {len(texts)} texts, {sum(len(t) for t in texts)} characters -> Modal {GPU}", flush=True)
    t0 = time.time()
    res = translate_all.remote(texts, sents)
    print(f"back from Modal in {(time.time() - t0) / 60:.1f} min", flush=True)
    outs, m = {}, {}
    for (n, k), t in zip(where, res):
        for a, b in replace:
            t = t.replace(a, b)
        if n == "meta":
            m[{"title_en": "title_ta", "author_en": "author_ta", "about_en": "about"}[k]] = t
        else:
            o = outs.setdefault(n, {"model": MODEL, "complete": False, "paras": {}})
            if k == "title": o["title"] = t
            else: o["paras"][k] = t
    os.makedirs(f"{B}/llm", exist_ok=True)
    nbad = 0
    for n, o in outs.items():
        o["complete"] = not limit and len(o["paras"]) == len(works[n]["paras"])
        nbad += sum(1 for t in o["paras"].values() if bad(t))
        json.dump(o, open(f"{B}/llm/chapter-{n:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"done chapter {n}: {len(o['paras'])} paragraphs, complete={o['complete']}", flush=True)
    if m:
        m.setdefault("author_ta", "")
        json.dump(m, open(f"{B}/meta_ta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("meta:", m, flush=True)
    print(f"wrong-script paragraphs left: {nbad}", flush=True)
