"""Compare quick answers with thought-out ones: the same passages, both ways, at the same time."""
import concurrent.futures as cf, json, sys, time
sys.path.insert(0, "pipeline")
import gemma_translate as g
g.END = time.time() + 1500
JOBS = [("metamorphosis", 3, range(17, 22), "NAMES: Gregor = கிரிகோர் (அவன்); Grete = கிரேட் (அவள்)"),
        ("alices-adventures-in-wonderland", 4, range(12, 17), "NAMES: Alice = ஆலிஸ் (அவள்); Rabbit = முயல் (அது); Mary Ann = மேரி ஆன் (அவள்)")]


def one(j):
    level, (slug, n, ids, names) = j
    ps = [g.clean(" ".join(s["en"] for s in p)) for p in json.load(open(f"books/{slug}/work/chapter-{n:02d}.json", encoding="utf-8"))["paras"]]
    t = time.time(); body = names + "\n\nPASSAGE:\n" + "\n\n".join(f"[[{i}]] {ps[i - 1]}" for i in ids)
    try: out = g.ask(body, level=level)
    except g.Stop: out = "no answer in time"
    return level, slug, time.time() - t, out


with cf.ThreadPoolExecutor(4) as ex:
    for level, slug, sec, out in ex.map(one, [(l, j) for j in JOBS for l in ("minimal", "high")]):
        print(f"\n===== {slug} {level} {sec:.0f}s\n{out}", flush=True)
print(dict(g.stat))
