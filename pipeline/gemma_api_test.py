"""How many requests a day and a minute does each quick free model allow? The refusal names the limit, so ask until refused
(tiny questions, at most 25 a model), and translate one longer piece with each to judge the Tamil."""
import concurrent.futures as cf, json, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, "pipeline")
import gemma_translate as g
B = "https://generativelanguage.googleapis.com/v1beta/models"
H = {"x-goog-api-key": g.KEY, "content-type": "application/json"}
USE = sys.argv[1].split(",")
ps = [g.clean(" ".join(s["en"] for s in p)) for p in json.load(open("books/alices-adventures-in-wonderland/work/chapter-04.json", encoding="utf-8"))["paras"]]


def post(n, body):
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"{B}/{n}:generateContent", data=json.dumps(body).encode(), headers=H), timeout=120))
        return 200, "".join(p.get("text", "") for p in r["candidates"][0].get("content", {}).get("parts", []) if not p.get("thought"))
    except urllib.error.HTTPError as e: return e.code, e.read().decode(errors="replace")
    except Exception as e: return 0, type(e).__name__


def one(n):
    t = time.time(); body = {"systemInstruction": {"parts": [{"text": g.RULES}]}, "contents": [{"role": "user", "parts": [{"text": "NAMES: Alice = ஆலிஸ் (அவள்); Rabbit = முயல் (அது); Bill = பில் (அவன், பல்லி)\n\nPASSAGE:\n"
         + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in range(1, 31))}]}], "generationConfig": {"temperature": 0.3, "maxOutputTokens": 16000, "thinkingConfig": {"thinkingLevel": "minimal"}}}
    for _ in range(3):
        code, text = post(n, body)
        if code in (200, 400, 404, 429): break
        time.sleep(8)
    sec = time.time() - t; got = g.split(text) if code == 200 else {}
    bad = [(i, g.problem(ps[i - 1], got.get(i, ""))) for i in range(1, 31) if g.problem(ps[i - 1], got.get(i, ""))]
    codes, lim = {}, ""
    tiny = {"contents": [{"parts": [{"text": "Say ok"}]}], "generationConfig": {"maxOutputTokens": 5, "thinkingConfig": {"thinkingLevel": "minimal"}}}
    with cf.ThreadPoolExecutor(10) as ex:
        for c, m in ex.map(lambda _: post(n, tiny), range(25)):
            codes[c] = codes.get(c, 0) + 1
            if c == 429: lim = " | ".join(sorted(set(re.findall(r"metric: \S+, limit: \d+|\"quotaId\": \"[^\"]+\"|\"quotaValue\": \"\d+\"", m))))
    return f"\n##### {n}: passage {code} {sec:.0f}s bad {bad}\n25 tiny: {codes} {lim}\n" + ("\n".join(f"[[{i}]] {got.get(i, '')}" for i in (1, 8, 13, 15, 19, 26)) if got else text[:300])


with cf.ThreadPoolExecutor(8) as ex:
    for r in ex.map(one, USE): print(r, flush=True)
