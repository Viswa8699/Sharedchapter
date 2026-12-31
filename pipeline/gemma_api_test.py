"""Which of Google's models answer on the free tier of this key, how fast, and which limits do they name? One passage each."""
import concurrent.futures as cf, json, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, "pipeline")
import gemma_translate as g
B = "https://generativelanguage.googleapis.com/v1beta/models"
H = {"x-goog-api-key": g.KEY, "content-type": "application/json"}
ms = json.load(urllib.request.urlopen(urllib.request.Request(B + "?pageSize=300", headers=H), timeout=60))["models"]
names = [m["name"].split("/")[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
print("models:", names)
use = [n for n in names if re.search(r"gemini.*(flash|pro)|gemma-4", n) and not re.search(r"image|tts|audio|live|robot|computer|embed|video|research|\d{2}-20\d\d|preview-\d", n)]
ps = [g.clean(" ".join(s["en"] for s in p)) for p in json.load(open("books/metamorphosis/work/chapter-03.json", encoding="utf-8"))["paras"]]
body = {"systemInstruction": {"parts": [{"text": g.RULES}]}, "contents": [{"role": "user", "parts": [{"text":
        "NAMES: Gregor = கிரிகோர் (அவன்); Grete = கிரேட் (அவள்)\n\nPASSAGE:\n" + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in range(17, 22))}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 9000}}


def one(n):
    out = []
    for k in range(3):
        t = time.time()
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(f"{B}/{n}:generateContent", data=json.dumps(body).encode(), headers=H), timeout=150))
            text = "".join(p.get("text", "") for p in r["candidates"][0].get("content", {}).get("parts", []) if not p.get("thought"))
            return n, out + [f"OK {time.time() - t:.0f}s {r.get('usageMetadata', {}).get('totalTokenCount')} tokens"], text[:1100]
        except urllib.error.HTTPError as e:
            m = e.read().decode(errors="replace"); out.append(f"HTTP {e.code} " + " | ".join(re.findall(r"limit: \d+[^\\\n]{0,60}|\"quotaId\": \"[^\"]+\"|\"quotaValue\": \"\d+\"", m))[:500] or m[:200])
            if e.code != 503: break
        except Exception as e: out.append(type(e).__name__)
        time.sleep(8)
    return n, out, ""


with cf.ThreadPoolExecutor(6) as ex:
    for n, out, text in ex.map(one, use): print(f"\n##### {n}: {out}\n{text}", flush=True)
