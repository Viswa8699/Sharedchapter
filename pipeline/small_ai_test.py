"""How good is the Tamil of a small open AI that fits a free GitHub machine (16 GB, no GPU), and how fast is it? One passage; nothing is saved.
  python pipeline/small_ai_test.py "<search words on Hugging Face>" <largest file in GB> [plain]"""
import json, os, re, subprocess, sys, time, urllib.request
sys.path.insert(0, "pipeline")
import gemma_translate as g
q, gb, plain = sys.argv[1], float(sys.argv[2]), len(sys.argv) > 3
get = lambda u: json.load(urllib.request.urlopen(u, timeout=60))
pick = None
for r in get("https://huggingface.co/api/models?filter=gguf&sort=downloads&direction=-1&limit=12&search=" + urllib.request.quote(q)):
    fs = [f for f in get(f"https://huggingface.co/api/models/{r['id']}/tree/main?recursive=true") if f["path"].endswith(".gguf") and not re.search(r"mmproj|mtp|draft|-of-\d|imatrix", f["path"], re.I)]
    fs = [f for f in fs if f["size"] / 1e9 <= gb]
    if fs: pick = (r["id"], max(fs, key=lambda f: f["size"])); break
print("RESULT", q, "->", pick and (pick[0], pick[1]["path"], round(pick[1]["size"] / 1e9, 1)), flush=True)
if not pick: sys.exit()
subprocess.run(["curl", "-sfL", "--retry", "3", "-o", "/tmp/m.gguf", f"https://huggingface.co/{pick[0]}/resolve/main/{pick[1]['path']}"], check=True)
srv = subprocess.Popen([os.environ["LLAMA"], "-m", "/tmp/m.gguf", "-c", "6000", "-t", "4", "-np", "1", "--port", "8099", "--jinja", "--reasoning-budget", "0"], stdout=open("/tmp/log", "w"), stderr=subprocess.STDOUT)
for _ in range(100):
    try: urllib.request.urlopen("http://127.0.0.1:8099/health", timeout=5); break
    except Exception: time.sleep(4)
    if srv.poll() is not None: print("RESULT did not start:", open("/tmp/log").read()[-900:]); sys.exit()
ps = [g.clean(" ".join(s["en"] for s in p)) for p in json.load(open("books/metamorphosis/work/chapter-03.json", encoding="utf-8"))["paras"]]
def post(path, body): return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099" + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=1300))
t = time.time()
if plain:
    text = "\n\n".join(ps[16:20])
    d = post("/completion", {"prompt": "<start_of_turn>user\nYou are a professional English (en) to Tamil (ta) translator. Your goal is to accurately convey the meaning and nuances of the original English text while adhering to Tamil grammar, vocabulary, and cultural sensitivities.\n"
        "Produce only the Tamil translation, without any additional explanations or commentary. Please translate the following English text into Tamil:\n\n\n" + text + "<end_of_turn>\n<start_of_turn>model\n", "temperature": 0.2, "n_predict": 2500, "stop": ["<end_of_turn>"]})
    out, tm = d["content"], d["timings"]
else:
    d = post("/v1/chat/completions", {"messages": [{"role": "system", "content": g.RULES}, {"role": "user", "content": "NAMES: Gregor = கிரிகோர் (அவன்); Grete = கிரேட் (அவள்)\n\nPASSAGE:\n"
        + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in range(17, 21))}], "temperature": 0.3, "top_p": 0.85, "max_tokens": 2500, "chat_template_kwargs": {"enable_thinking": False}})
    out, tm = d["choices"][0]["message"].get("content") or str(d)[:800], d.get("timings", {})
print(f"RESULT {time.time() - t:.0f}s, {tm.get('predicted_per_second', 0):.1f} tokens/s, {tm.get('predicted_n')} tokens for {sum(map(len, ps[16:20]))} English characters")
for l in out.splitlines():
    if l.strip(): print("RESULT |", l)
srv.terminate()
