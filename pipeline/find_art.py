"""Free (CC0) museum pictures for many covers at once. Work files go to the folder in $S, never into the repo.
  python pipeline/find_art.py search b1 "indian painting|type=Painting&limit=60" "dog|limit=40"   -> $S/b1.json and numbered sheets $S/b10.png …
  python pipeline/find_art.py covers picks.txt      lines "<slug> b1:12"  -> paintings, covers and one sheet of them, $S/covers.jpg
Pictures already on a cover are left out of the search."""
import glob, hashlib, json, os, subprocess, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
S = os.environ["S"]; os.makedirs(S + "/mus", exist_ok=True)


def get(u):
    f = f"{S}/mus/{hashlib.md5(u.encode()).hexdigest()}"
    if not os.path.exists(f): subprocess.run(["curl", "-s", "-f", "-m", "40", "-A", "book-cover-script/1.0", "-o", f, u])
    return f if os.path.exists(f) else None


def search(name, queries):
    used = {json.load(open(f, encoding="utf-8")).get("cover_art") for f in glob.glob("books/*/book.json")}; L, seen = [], set()
    for a in queries:
        q, _, p = a.partition("|"); d = dict(q=q, cc0=1, has_image=1, limit=30, fields="id,title,creation_date,creators,images"); d.update(urllib.parse.parse_qsl(p))
        f = get("https://openaccess-api.clevelandart.org/api/artworks/?" + urllib.parse.urlencode(d)); r = json.load(open(f))["data"] if f else []; print(a, len(r))
        for x in r:
            i = x.get("images") or {}; c = " ".join(f"{x['title']}, {(x['creators'] or [{}])[0].get('description') or 'artist unknown'}, {x['creation_date']}, CC0, Cleveland Museum of Art".split())
            if x["id"] not in seen and c not in used and i.get("web"): seen.add(x["id"]); L.append(dict(credit=c, web=i["web"]["url"], pr=(i.get("print") or i["web"])["url"]))
    with ThreadPoolExecutor(4) as e: F = list(e.map(lambda x: get(x["web"]), L))
    L = [(x, f) for x, f in zip(L, F) if f]; json.dump([x for x, _ in L], open(f"{S}/{name}.json", "w"), ensure_ascii=False)
    for k in range(0, len(L), 50):
        im = Image.new("RGB", (1900, 1075), "white"); d = ImageDraw.Draw(im)
        for n, (x, f) in enumerate(L[k:k + 50]):
            t = Image.open(f).convert("RGB"); t.thumbnail((186, 195)); im.paste(t, (n % 10 * 190, n // 10 * 215)); d.text((n % 10 * 190 + 2, n // 10 * 215 + 198), f"{k + n} {x['credit'][:26]}".encode("latin1", "replace").decode("latin1"), fill="black")
        im.save(f"{S}/{name}{k // 50}.png"); print(f"{S}/{name}{k // 50}.png")


def covers(path):
    P = dict(l.split() for l in open(path) if l.strip()); X = {}
    for s, v in P.items(): n, i = v.split(":"); X[s] = json.load(open(f"{S}/{n}.json"))[int(i)]
    with ThreadPoolExecutor(6) as e: F = dict(zip(X, e.map(lambda x: get(x["pr"]) or get(x["web"]), X.values())))
    for s, x in X.items(): subprocess.run([sys.executable, "pipeline/use_painting.py", s, F[s], x["credit"]], check=True)
    N = list(X); [q.wait() for q in [subprocess.Popen(["node", "pipeline/make_cover.js"] + N[i::4]) for i in range(4) if N[i::4]]]
    im = Image.new("RGB", (12 * 155, (len(N) + 11) // 12 * 155), "white")
    for n, s in enumerate(N): t = Image.open(f"books/{s}/cover.jpg").convert("RGB"); t.thumbnail((152, 152)); im.paste(t, (n % 12 * 155, n // 12 * 155))
    im.save(S + "/covers.jpg")


if __name__ == "__main__": search(sys.argv[2], sys.argv[3:]) if sys.argv[1] == "search" else covers(sys.argv[2])
