"""Which models do the free services list right now? Reads their public lists only: no key, no question asked, nothing saved."""
import json, re, urllib.request
def get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read().decode(errors="replace")
    except Exception as e: return f"!! {e!r}"
t = get("https://integrate.api.nvidia.com/v1/models")
print("RESULT NVIDIA", t[:200] if t.startswith("!!") else sorted(m["id"] for m in json.loads(t)["data"]))
t = get("https://openrouter.ai/api/v1/models")
print("RESULT OPENROUTER", t[:200] if t.startswith("!!") else [(m["id"], m.get("context_length")) for m in json.loads(t)["data"] if m["id"].endswith(":free")])
for u in ("https://build.nvidia.com/google/gemma-4-31b-it", "https://docs.api.nvidia.com/nim/docs/product", "https://console.groq.com/docs/rate-limits", "https://docs.z.ai/guides/overview/pricing",
          "https://ollama.com/pricing", "https://developers.cloudflare.com/workers-ai/platform/pricing/", "https://docs.mistral.ai/admin/billing-usage/usage-limits", "https://inference-docs.cerebras.ai/support/rate-limits",
          "https://docs.sambanova.ai/docs/en/models/rate-limits", "https://docs.cohere.com/docs/rate-limits", "https://lightning.ai/pricing", "https://ai.google.dev/gemini-api/docs/rate-limits"):
    h = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", get(u))))
    hits = [h[max(0, m.start() - 130):m.end() + 200] for m in re.finditer(r"(?i)\bfree\b|per day|gemma-4|\bRPD\b|\bTPD\b|phone|evaluation", h)]
    out, last = [], -1
    for x in hits:
        if len(" ".join(out)) < 2600 and not any(x[100:180] in o for o in out): out.append(x)
    print("RESULT PAGE", u, len(h), " ¦ ".join(out) or h[:300])
