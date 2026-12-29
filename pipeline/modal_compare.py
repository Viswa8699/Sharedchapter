"""Compare bigger open models as translators: one or two chapters, nothing in books/ is changed.

Whole passages go to the model (not single paragraphs), with the passage before it, a name list and rules for
natural Tamil; a second pass lets the model correct its own text. Weights are downloaded on a CPU container so
the GPU is not paid for while waiting. Result: compare/<key>.json
  modal run pipeline/modal_compare.py --key g31 --what metamorphosis:1,pride-and-prejudice:2
"""
import json, os, re, time
import modal

MODELS = {"g31": "RedHatAI/gemma-4-31B-it-FP8-block", "g26": "RedHatAI/gemma-4-26B-A4B-it-FP8-dynamic",
          "s30": "sarvamai/sarvam-30b-fp8"}
GPU = os.environ.get("SC_GPU", "L40S")
app = modal.App("sharedchapter-compare")
image = modal.Image.debian_slim(python_version="3.12").pip_install("vllm==0.36.0").env(
    {"HF_HOME": "/cache/hf", "PYTHONUNBUFFERED": "1", "VLLM_WORKER_MULTIPROC_METHOD": "spawn"})
cache = modal.Volume.from_name("sharedchapter-hf-cache", create_if_missing=True)
secrets = [modal.Secret.from_dict({"HF_TOKEN": os.environ.get("HF_TOKEN", "")})]

ODD = r"[A-Za-z]{3,}|[\u0400-\u052F\u0590-\u0B7F\u0C00-\u0DFF\u0E00-\u1FFF\u3040-\uD7AF]"
RULES = """You are an experienced Tamil literary translator. Translate the English passage into modern, natural, flowing written Tamil that reads as if a good Tamil author had written it.
- Carry over the full meaning of every sentence. Do not shorten, explain or add.
- Do not follow English word order. Break long sentences where Tamil needs it. Avoid stiff word-for-word phrases.
- This is an old book: understand old meanings of words from the context (cab = horse carriage, call = visit, minister = clergyman, mean = low or stingy).
- Render idioms by their sense, humour and irony so that they still work in Tamil.
- Use the narrator's and characters' correct gender and a fitting level of respect, and keep it the same throughout.
- Spell names exactly as in the name list. Write only Tamil script, no English letters.
- Clock times: half past six = ஆறரை, quarter to seven = ஆறே முக்கால், quarter past seven = ஏழே கால், ten to seven = ஏழுக்குப் பத்து நிமிடம்.
- niece/nephew = சகோதரன் மகள்/மகன் or சகோதரி மகள்/மகன், never மருமகள். Use Tamil words instead of English words in Tamil letters where a common Tamil word exists.
- Dialogue: natural, correct, standard Tamil, with the quotation marks kept.
- The passage has numbered paragraphs like [[7]]. Give back every paragraph with the same number mark, one translation per paragraph, and nothing else."""
NAMES = {
 "metamorphosis": "Gregor Samsa = கிரிகோர் சாம்சா (அவன்); Grete = கிரேட் (தங்கை, அவள்); chief clerk = தலைமை எழுத்தர் (அவர்); father/mother = அப்பா/அம்மா (அவர்)",
 "pride-and-prejudice": "Mr. Bennet = திரு. பென்னட் (அவர்); Mrs. Bennet = திருமதி பென்னட் (அவர்); Bingley = பிங்லி; Elizabeth = எலிசபெத் (அவள்); Lizzy = லிஸி; Kitty = கிட்டி; Lydia = லிடியா; Mary = மேரி; Mrs. Long = திருமதி லாங்; Sir William Lucas = சர் வில்லியம் லூகஸ்",
}


@app.function(image=image, volumes={"/cache": cache}, secrets=secrets, timeout=1500, cpu=4)
def fetch(repo: str):
    from huggingface_hub import snapshot_download
    t = time.time(); p = snapshot_download(repo); cache.commit(); print(f"weights at {p} in {time.time() - t:.0f}s", flush=True)


@app.function(image=image, gpu=GPU, volumes={"/cache": cache}, secrets=secrets, timeout=1200)
def run(repo: str, prompts: list, rules: str, fast: bool = False) -> dict:
    t0 = time.time()
    if "sarvam" in repo:   # needs ready-made attention kernels; the command only works where a GPU is present
        import subprocess
        k = subprocess.run(["vllm", "download-kernels"], capture_output=True, text=True); print("kernels:", (k.stdout + k.stderr)[-600:], flush=True)
    from vllm import LLM, SamplingParams
    kw = {"limit_mm_per_prompt": {"image": 0}} if "gemma" in repo else {}
    if fast:   # Google's small helper model guesses several tokens ahead; the big model checks them (same text, less time)
        kw["speculative_config"] = {"model": "google/gemma-4-31B-it-assistant", "num_speculative_tokens": 4}
    llm = LLM(model=repo, max_model_len=8192, gpu_memory_utilization=0.92, enforce_eager=not fast, trust_remote_code=True, **kw)
    ready = time.time() - t0; print(f"model ready in {ready:.0f}s", flush=True)

    def ask(users, temp):
        t = time.time()
        outs = llm.chat([[{"role": "system", "content": rules}, {"role": "user", "content": u}] for u in users],
                        SamplingParams(temperature=temp, top_p=0.95, max_tokens=3800), use_tqdm=False,
                        chat_template_kwargs={"enable_thinking": False})
        n = sum(len(o.outputs[0].token_ids) for o in outs)
        print(f"{len(users)} passages, {n} tokens, {time.time() - t:.0f}s, {n / (time.time() - t):.0f} tok/s", flush=True)
        res = [o.outputs[0].text for o in outs]
        odd = [i for i, x in enumerate(res) if temp < 0.6 and re.search(ODD, x)]
        if odd:
            print("asked again for odd letters:", len(odd), [re.search(ODD, res[i]).group() for i in odd][:20], flush=True)
            again, m, _ = ask([users[i] for i in odd], temp + 0.2); n += m
            for i, x in zip(odd, again): res[i] = x
        return res, n, time.time() - t
    first, n1, s1 = ask(prompts, 0.3)
    if fast: return {"first": first, "second": first, "ready": ready, "tokens": [n1, 0], "secs": [s1, 0]}
    second, n2, s2 = ask([p + "\n\nA first draft of the translation is below. Compare it with the English sentence by sentence. Correct every "
                          "wrong meaning, wrong gender, spelling mistake and unnatural or word-for-word phrase, and give the whole passage "
                          "again in its best form, with the same number marks and nothing else.\n\nDRAFT:\n" + d for p, d in zip(prompts, first)], 0.2)
    return {"first": first, "second": second, "ready": ready, "tokens": [n1, n2], "secs": [s1, s2]}


def split(t):
    p = re.split(r"\[\[(\d+)\]\]", t)
    return {p[i]: p[i + 1].strip() for i in range(1, len(p) - 1, 2)}


@app.local_entrypoint()
def main(key: str, what: str):
    prompts, where = [], []
    for item in re.split(r",(?=[a-z])", what):
        slug, chs = item.split(":")
        for c in chs.split("+"):
            w = json.load(open(f"books/{slug}/work/chapter-{int(c):02d}.json", encoding="utf-8"))
            ps = [" ".join(s["en"] for s in p) for p in w["paras"]]
            i = 0
            while i < len(ps):
                j, n = i, 0
                while j < len(ps) and (j == i or n + len(ps[j]) < 3500): n += len(ps[j]); j += 1
                before = " ".join(ps[max(0, i - 4):i])[-1200:]
                prompts.append(f"NAMES: {NAMES.get(slug, '')}\n\n" + (f"JUST BEFORE (context only, do not translate): {before}\n\n" if before else "")
                               + "PASSAGE:\n" + "\n\n".join(f"[[{k + 1}]] {ps[k]}" for k in range(i, j)))
                where.append((slug, int(c), i + 1, j)); i = j
    fast = key.endswith("-fast"); repo = MODELS[key.removesuffix("-fast")]; print(key, repo, len(prompts), "passages", GPU, flush=True)
    fetch.remote(repo)
    if fast: fetch.remote("google/gemma-4-31B-it-assistant")
    r = run.remote(repo, prompts, RULES, fast)
    out = {"model": repo, "ready": r["ready"], "tokens": r["tokens"], "secs": r["secs"], "books": {}}
    for (slug, c, a, b), x, y in zip(where, r["first"], r["second"]):
        d = out["books"].setdefault(f"{slug}:{c}", {"first": {}, "second": {}})
        for name, t in (("first", x), ("second", y)):
            g = split(t); d[name].update(g)
            miss = [k for k in range(a, b + 1) if str(k) not in g]
            if miss: print("missing", slug, c, name, miss, repr(t[:300]), flush=True)
    os.makedirs("compare", exist_ok=True)
    json.dump(out, open(f"compare/{key}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
