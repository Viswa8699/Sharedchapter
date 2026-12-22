"""List what Tamil Wikisource and Project Madurai hold, so books can be picked for the queues (nothing is imported).
Writes catalog/wikisource.json {book: {subpages, size, cats, authors}} and catalog/pm_*.html. Used by tamil.yml mode=catalog."""
import collections, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from tamil_book import api
UA = "SharedChapterBot/1.0 (https://sharedchapter.org; free Tamil reading)"
os.makedirs("catalog", exist_ok=True)
for name in ("pmworks.html", "pm_etexts/pmworks.html", "pmworks_a.html", "index.html"):
    try:
        raw = urllib.request.urlopen(urllib.request.Request("https://www.projectmadurai.org/" + name, headers={"User-Agent": UA}), timeout=60).read()
        open("catalog/pm_" + name.replace("/", "_"), "wb").write(raw); print(name, len(raw), flush=True)
    except Exception as e: print(name, e, flush=True)
    time.sleep(1)
sub, cont = collections.Counter(), {}
pages = 0
while True:
    j = api(action="query", list="allpages", apnamespace=0, aplimit=500, apfilterredir="nonredirects", **cont)
    for p in j["query"]["allpages"]:
        pages += 1
        r, _, rest = p["title"].partition("/"); sub[r] += bool(rest)
    if "continue" not in j: break
    cont = {"apcontinue": j["continue"]["apcontinue"]}
print(pages, "pages,", len(sub), "roots", flush=True)
books = [b for b, n in sub.items() if n >= 4]
out = {b: {"subpages": sub[b], "cats": [], "authors": []} for b in books}
for i in range(0, len(books), 10):
    c2 = {}
    while True:
        j = api(action="query", titles="|".join(books[i:i + 10]), prop="categories|links|info", cllimit="max", plnamespace=102, pllimit="max", **c2)
        for p in j["query"]["pages"]:
            o = out.get(p["title"])
            if o is None: continue
            o["size"] = p.get("length", 0)
            o["cats"] += [c["title"].split(":", 1)[1] for c in p.get("categories", [])]
            o["authors"] += [l["title"].split(":", 1)[1] for l in p.get("links", [])]
        if "continue" not in j: break
        c2 = j["continue"]
json.dump(out, open("catalog/wikisource.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(out), "books")
