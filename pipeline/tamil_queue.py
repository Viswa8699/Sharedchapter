"""Import every book in queue/tamil.txt one after another (gently, one Wikisource request a second),
commit each as it finishes, and empty the queue. Used by tamil.yml mode=queue; one deploy runs at the end."""
import json, os, subprocess, sys

Q = "queue/tamil.txt"
def sh(cmd, **kw):
    print("+", " ".join(cmd), flush=True); return subprocess.run(cmd, **kw).returncode

lines = open(Q, encoding="utf-8").read().split("\n")
head = [l for l in lines if l.startswith("#")]
todo = [l for l in lines if l.strip() and not l.startswith("#")]
left, done = [], []
for line in todo:
    parts = [p.strip() for p in line.split("|")]
    a = {"page": parts[0]}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1); a[k.strip()] = v.strip()
    slug = a.get("slug", "")
    if not slug or os.path.exists(f"books/{slug}/book.json"):
        print("skip (already there):", slug); done.append(slug); continue
    rc = sh([sys.executable, "pipeline/tamil_book.py", "--page", a["page"], "--slug", slug,
             "--title", a.get("title", ""), "--author", a.get("author", ""), "--genre", a.get("genre", ""),
             "--year", a.get("year", ""), "--only_part", a.get("part", ""), "--about", a.get("about", ""), "--extra", a.get("extra", ""), "--skip", a.get("skip", "").replace(";", "|")])
    if rc != 0 or not os.path.exists(f"books/{slug}/book.json"):
        print("FAILED:", slug); left.append(line); continue
    if a.get("hidden"):   # stays off the site until someone has looked at it
        p = f"books/{slug}/book.json"; b = json.load(open(p, encoding="utf-8")); b["hidden"] = True
        json.dump(b, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not os.path.exists(f"books/{slug}/cover.jpg"):
        sh(["node", "pipeline/make_cover.js", slug])
    open(Q, "w", encoding="utf-8").write("\n".join(head + left + todo[todo.index(line) + 1:]) + "\n")
    sh(["git", "add", "books", Q])
    sh(["git", "commit", "-qm", f"Tamil book: {slug} (from Tamil Wikisource)"])
    for i in range(4):
        if sh(["git", "pull", "-q", "--rebase", "-X", "theirs"]) == 0 and sh(["git", "push", "-q"]) == 0: break
    done.append(slug)
print("DONE:", " ".join(done)); print("NOT DONE:", len(left))
