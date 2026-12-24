"""Give a book a real public-domain painting instead of its drawn cover.
  python pipeline/use_painting.py <slug> <picture.jpg> "<painting, artist, source>" ["50% 30%"]
Then: node pipeline/make_cover.js <slug>"""
import json, os, re, sys
from PIL import Image
slug, pic, credit = sys.argv[1:4]; pos = sys.argv[4] if len(sys.argv) > 4 else ""
im = Image.open(pic).convert("RGB")
k = 800 / min(im.size)
if k < 1: im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
im.save(f"books/{slug}/art.jpg", quality=84, optimize=True)
for f in (f"books/{slug}/art.svg", f"art/{slug}.svg"):
    if os.path.exists(f): os.remove(f)
f = "pipeline/draw_art.py"; t = open(f).read()          # or draw_art.py would draw it again
t2 = re.sub(rf'(?m)^{re.escape(slug)}=[^"\n]*\n', "", t)
t2 = re.sub(rf'"""{re.escape(slug)}=[^"\n]*\n', '"""', t2)
if t2 != t: open(f, "w").write(t2)
f = f"books/{slug}/book.json"; raw = open(f).read(); b = json.loads(raw)
b["cover_art"] = credit
if pos: b["cover_pos"] = pos
m = re.search(r"\n( +)\"", raw)
open(f, "w").write(json.dumps(b, ensure_ascii=False, indent=len(m[1]) if m else None) + ("\n" if raw.endswith("\n") else ""))
