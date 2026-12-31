"""Does the question for a book's list of names give a full list? Asks the model named on the command line; nothing is saved."""
import concurrent.futures as cf, json, os, sys, time
sys.path.insert(0, "pipeline")
import gemma_translate as g
g.QUICK = sys.argv[1]; g.END = time.time() + 400


def one(s):
    ch = {n: [g.clean(" ".join(x["en"] for x in p)) for p in json.load(open(f"books/{s}/work/{f}", encoding="utf-8"))["paras"]]
          for n, f in enumerate(sorted(os.listdir(f"books/{s}/work"))) if f.startswith("chapter")}
    return g.names(s, ch)


with cf.ThreadPoolExecutor(6) as ex: print([len(x) for x in ex.map(one, os.listdir("books"))])
