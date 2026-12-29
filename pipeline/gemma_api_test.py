"""Check the free Gemma API: is the key accepted, how long does a passage take, which limits come back."""
import concurrent.futures as cf, json, os, re, time, urllib.error, urllib.request
KEY = re.sub(r"\s", "", os.environ.get("GEMINI_API_KEY", ""))
B = "https://generativelanguage.googleapis.com/v1beta/models"
RULES = re.search(r'RULES = """(.*?)"""', open("pipeline/modal_compare.py", encoding="utf-8").read(), re.S).group(1)


def call(url, body=None):
    q = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                               headers={"x-goog-api-key": KEY, "content-type": "application/json"})
    t = time.time()
    try:
        r = json.load(urllib.request.urlopen(q, timeout=300)); return 200, r, time.time() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:1500], time.time() - t


assert KEY, "GEMINI_API_KEY secret is missing or empty"
code, r, _ = call(B + "?pageSize=200")
print("list models:", code, [m["name"] for m in r["models"] if "gemma" in m["name"]] if code == 200 else r)
if code == 200:
    w = json.load(open("books/pride-and-prejudice/work/chapter-05.json", encoding="utf-8"))["paras"]
    ps = [" ".join(s["en"] for s in p) for p in w]

    def one(i):
        text = "\n\n".join(f"[[{k + 1}]] {ps[k]}" for k in range(i * 5, min(len(ps), i * 5 + 5)))
        return call(B + "/gemma-4-31b-it:generateContent", {
            "systemInstruction": {"parts": [{"text": RULES}]}, "contents": [{"role": "user", "parts": [{"text": "PASSAGE:\n" + text}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 8000}})
    with cf.ThreadPoolExecutor(4) as ex:
        for code, r, sec in ex.map(one, range(4)):
            print("\n==", code, f"{sec:.0f}s", r.get("usageMetadata") if code == 200 else r)
            if code == 200: print("".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"] if not p.get("thought"))[:900])
