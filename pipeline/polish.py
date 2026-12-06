"""Polish the machine Tamil with a free GitHub Models LLM (runs in GitHub Actions with GITHUB_TOKEN, models: read).

For every sentence of a finished chapter (books/<slug>/work/chapter-NN.json) the model gets the English,
the IndicTrans2 draft, a style guide, a names list and hand-edited examples, and returns natural Tamil.
Results go to books/<slug>/polish.json  {"chapter": {"para.sentence": "தமிழ்"}}.
Hand fixes in fixes.json always win over this file (see assemble.py).

Progress is saved after every batch. When the daily free quota runs out the script stops cleanly;
the next run continues where it stopped.

python pipeline/polish.py --slug 39-steps [--chapters 1,3] [--model openai/gpt-4.1-mini]
"""
import argparse, glob, json, os, re, sys, time, urllib.request, urllib.error

ap = argparse.ArgumentParser()
ap.add_argument("--slug", required=True)
ap.add_argument("--chapters", default="", help="comma list; default = every finished chapter")
ap.add_argument("--model", default="openai/gpt-4.1-mini")
ap.add_argument("--batch", type=int, default=20, help="sentences per request")
ap.add_argument("--max-requests", type=int, default=140, help="stay under the free daily limit")
a = ap.parse_args()

TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
URL = "https://models.github.ai/inference/chat/completions"
B = f"books/{a.slug}"


def jload(p, d):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d


examples = jload("pipeline/polish_examples.json", [])
names = open(f"{B}/names.txt", encoding="utf-8").read() if os.path.exists(f"{B}/names.txt") else ""
book = jload(f"{B}/book.json", {})
polish_path = f"{B}/polish.json"
polish = jload(polish_path, {})
fixes = jload(f"{B}/fixes.json", {})

SYSTEM = f"""You are an expert literary translator from English to Tamil, preparing a free Tamil edition of
"{book.get('title_en', '')}" by {book.get('author_en', '')} ({book.get('year', '')}) for ordinary Tamil readers.
You get English sentences with a rough machine draft. Write the Tamil a good Tamil novelist would write.

Rules:
- Translate the MEANING, not word for word. English idioms and slang become natural Tamil expressions
  ("pull myself together" -> "சுதாரித்துக்கொண்டேன்", "my number was up" -> "என் கதை முடிந்துவிட்டது").
- Simple, flowing written Tamil (எழுத்துத் தமிழ்) for narration. Dialogue may be lightly spoken-style
  and must sound like a real person talking; dialect/slang speakers get colloquial Tamil.
- The narrator speaks in first person, past tense. Use அவன்/அவள் for ordinary characters, அவர் for
  respected or older people, consistently.
- Keep every fact: numbers, times, places, who did what. Do not add, drop or explain anything.
- Never leave English words in Latin letters. Do not just transliterate English common nouns
  (rig -> உடுப்பு, sovereign -> தங்கக் காசு); keep transliteration only for names and things with no Tamil word.
- Use the names list exactly as given.
- Keep the quotation marks of the original.
- Each sentence stays a separate item; you may restructure inside a sentence but never merge or split items.

Names list:
{names}

Return only JSON: {{"<id>": "<Tamil>", ...}} with exactly the ids you were given."""


def example_block():
    lines = ["Examples of the expected quality (English | draft | good Tamil):"]
    for ex in examples:
        lines.append(f"EN: {ex['en']}\nDRAFT: {ex['draft']}\nGOOD: {ex['good']}")
    return "\n\n".join(lines)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        print(f"  redirect {code} -> {newurl} (not followed: it would turn the POST into a GET)", flush=True)
        return None


NOREDIRECT = urllib.request.build_opener(_NoRedirect)


class QuotaDone(Exception):
    pass


def call(items, context):
    user = (example_block() + "\n\n---\nContext (previous sentences, already done):\n" + context +
            "\n\n---\nTranslate these items:\n" +
            "\n".join(f'{k}\nEN: {en}\nDRAFT: {dr}' for k, en, dr in items))
    body = json.dumps({"model": a.model, "temperature": 0.3, "max_tokens": 4000, "response_format": {"type": "json_object"},
                       "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}).encode()
    for attempt in range(6):
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json",
            "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "shared-chapter-polish"})
        try:
            with NOREDIRECT.open(req, timeout=180) as r:
                raw = r.read().decode("utf-8", "replace")
                if not raw.lstrip().startswith("{"):
                    print(f"  unexpected reply: HTTP {r.status} {r.headers.get('content-type')} url={r.geturl()} body={raw[:200]!r}", flush=True)
                    return {}
            resp = json.loads(raw)
            ch = resp["choices"][0]
            out = ch["message"].get("content") or ""
            m = re.search(r"\{.*\}", out, re.S)   # tolerate ```json fences or text around the object
            if not m:
                print(f"  no JSON in reply (finish_reason={ch.get('finish_reason')}): {out[:300]!r} | raw: {raw[:300]!r}", flush=True)
                return {}
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError as e:
                print(f"  bad JSON ({e}; finish_reason={ch.get('finish_reason')}): {out[:200]!r} ... {out[-200:]!r}", flush=True)
                return {}
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:400]
            if e.code == 429:
                wait = int(e.headers.get("retry-after") or 60)
                print(f"  rate limited ({wait}s): {msg}", flush=True)
                if wait > 600 or "per day" in msg.lower() or "daily" in msg.lower():
                    raise QuotaDone(msg)
                time.sleep(wait + 1); continue
            if e.code in (401, 403):
                raise SystemExit(f"GitHub Models refused the token ({e.code}): {msg}")
            print(f"  HTTP {e.code}: {msg}", flush=True)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as e:
            print(f"  error: {type(e).__name__} {e} | raw: {locals().get('raw', '')[:300]!r}", flush=True)
        time.sleep(10 * (attempt + 1))
    return {}


def save():
    with open(polish_path, "w", encoding="utf-8") as f:
        json.dump(polish, f, ensure_ascii=False, indent=1)


chapters = [int(x) for x in a.chapters.split(",") if x.strip()] or sorted(
    int(re.search(r"(\d+)", os.path.basename(p)).group(1)) for p in glob.glob(f"{B}/work/chapter-*.json"))
requests = 0
try:
    for n in chapters:
        work = jload(f"{B}/work/chapter-{n:02d}.json", None)
        if not work or not work.get("complete", True):
            print(f"chapter {n}: no finished draft yet, skipped"); continue
        done = polish.setdefault(str(n), {})
        hand = fixes.get(str(n), {})
        todo, prev = [], []
        for pi, para in enumerate(work["paras"], 1):
            for si, s in enumerate(para, 1):
                k = f"{pi}.{si}"
                if k not in done and k not in hand:
                    todo.append((k, s["en"], s["ta"]))
        print(f"chapter {n}: {len(todo)} sentences to polish", flush=True)
        keys = [f"{pi}.{si}" for pi, para in enumerate(work["paras"], 1) for si in range(1, len(para) + 1)]
        for i in range(0, len(todo), a.batch):
            if requests >= a.max_requests:
                raise QuotaDone(f"stopped at {requests} requests to stay inside the free daily limit")
            items = todo[i:i + a.batch]
            first = keys.index(items[0][0])
            ctx = " ".join(hand.get(k) or done.get(k) or "" for k in keys[max(0, first - 4):first]).strip()
            res = call(items, ctx or "(start of chapter)")
            requests += 1
            got = 0
            for k, en, dr in items:
                t = res.get(k)
                if isinstance(t, str) and t.strip() and not re.search(r"[A-Za-z]{3,}", t):
                    done[k] = t.strip(); got += 1
            save()
            print(f"  ch{n} batch {i // a.batch + 1}: {got}/{len(items)} sentences, {requests} requests so far", flush=True)
except QuotaDone as e:
    print("PAUSED until the next run:", e, flush=True)
save()
left = sum(1 for n in chapters for p in [jload(f"{B}/work/chapter-{n:02d}.json", None)] if p
           for pi, para in enumerate(p["paras"], 1) for si in range(1, len(para) + 1)
           if f"{pi}.{si}" not in polish.get(str(n), {}) and f"{pi}.{si}" not in fixes.get(str(n), {}))
print(f"polish: {requests} requests used, {left} sentences still waiting", flush=True)
