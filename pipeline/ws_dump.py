"""Prints the scanned pages (wikitext + proofreading level) of Tamil Wikisource books, 50 pages a request.

  python pipeline/ws_dump.py "திருக்குறள் புது உரை|திருக்குறள் உரை" "intitle:நன்னெறி"

First argument: index names without "அட்டவணை:" and ".pdf". Second: searches (page titles are printed). Output: ws/*.json
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

UA = "SharedChapterBot/1.0 (https://sharedchapter.org; imports public-domain Tamil books for free reading)"


def api(**p):
    p.update(format="json", formatversion=2, maxlag=5)
    data = urllib.parse.urlencode(p).encode()
    for i in range(8):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request("https://ta.wikisource.org/w/api.php", data, {"User-Agent": UA}), timeout=60) as r:
                j = json.load(r)
            if j.get("error", {}).get("code") != "maxlag": return j
        except urllib.error.HTTPError as ex:
            if ex.code not in (429, 503): raise
            print("   (wait)", ex, flush=True)
        time.sleep(10 * (i + 1))
    sys.exit("Wikisource kept refusing")


os.makedirs("ws", exist_ok=True)
for name in [x.strip() for x in sys.argv[1].split("|") if x.strip()]:
    first = api(action="query", list="proofreadpagesinindex", prppiititle=f"அட்டவணை:{name}.pdf", prppiiprop="ids|title")
    ids = [x["pageid"] for x in first.get("query", {}).get("proofreadpagesinindex", []) if x.get("pageid")]
    if not ids: print("##", name, "no pages", json.dumps(first, ensure_ascii=False)[:300], flush=True); continue
    out, lv = {}, {}
    for i in range(0, len(ids), 50):
        for p in api(action="query", pageids="|".join(map(str, ids[i:i + 50])), prop="revisions|proofread", rvprop="content", rvslots="main")["query"]["pages"]:
            l = p.get("proofread", {}).get("quality"); lv[l] = lv.get(l, 0) + 1
            if p.get("revisions"): out[p["title"].split("/")[-1]] = [l, p["revisions"][0]["slots"]["main"]["content"]]
    json.dump(out, open(f"ws/{name}.json", "w"), ensure_ascii=False)
    print("##", name, len(ids), "pages; proofreading levels", lv, flush=True)
for s in [x.strip() for x in (sys.argv[2] if len(sys.argv) > 2 else "").split("|") if x.strip()]:
    r = api(action="query", list="search", srsearch=s, srnamespace="0|252", srlimit=100)["query"]["search"]
    print("==", s, sorted({x["title"].split("/")[0] for x in r}), flush=True)
