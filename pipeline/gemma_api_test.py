"""Is GitHub Models (free, with this workflow's own token) still there, and which limits does it name? One small question; nothing is saved."""
import json, os, urllib.error, urllib.request
for m in ("openai/gpt-4.1", "openai/gpt-4.1-mini"):
    q = urllib.request.Request("https://models.github.ai/inference/chat/completions", headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "content-type": "application/json"},
        data=json.dumps({"model": m, "messages": [{"role": "user", "content": "Translate into natural Tamil: The rain stopped, and the old man walked slowly home."}]}).encode())
    try:
        with urllib.request.urlopen(q, timeout=40) as r: print("RESULT", m, r.status, json.load(r)["choices"][0]["message"]["content"], {k: v for k, v in r.headers.items() if "limit" in k.lower()})
    except urllib.error.HTTPError as e: print("RESULT", m, e.code, e.read()[:400])
    except Exception as e: print("RESULT", m, repr(e))
