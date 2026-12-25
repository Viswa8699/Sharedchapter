"""Import every book in queue/pm.txt (Project Madurai), commit each as it finishes, and empty the queue.
Used by pm.yml mode=queue; one deploy runs at the end."""
import json, os, subprocess, sys

Q = "queue/pm.txt"
def sh(cmd):
    print("+", " ".join(cmd), flush=True); return subprocess.run(cmd).returncode

lines = open(Q, encoding="utf-8").read().split("\n")
head = [l for l in lines if l.startswith("#")]
todo = [l for l in lines if l.strip() and not l.startswith("#")]
left, done = [], []
for line in todo:
    parts = [p.strip() for p in line.split("|")]
    a = {"files": parts[0]}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1); a[k.strip()] = v.strip()
    slug = a.get("slug", "")
    if not slug or os.path.exists(f"books/{slug}/book.json"):
        print("skip (already there):", slug); continue
    rc = sh([sys.executable, "pipeline/pm_book.py", "--files", a["files"], "--slug", slug, "--title", a.get("title", ""),
             "--author", a.get("author", ""), "--genre", a.get("genre", ""), "--year", a.get("year", ""),
             "--about", a.get("about", ""), "--parts", a.get("parts", ""), "--skip", a.get("skip", "").replace(";", "|"),
             "--keep", a.get("keep", "").replace(";", "|"), "--merge", a.get("merge", "").replace(";", "|")])
    if rc != 0 or not os.path.exists(f"books/{slug}/book.json"):
        print("FAILED:", slug); left.append(line); continue
    if a.get("hidden"):   # stays off the site until someone has looked at it
        p = f"books/{slug}/book.json"; b = json.load(open(p, encoding="utf-8")); b["hidden"] = True
        json.dump(b, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not os.path.exists(f"books/{slug}/cover.jpg"):
        if os.path.exists(f"art/{slug}.svg"):
            sh(["cp", f"art/{slug}.svg", f"books/{slug}/art.svg"])
        sh(["node", "pipeline/make_cover.js", slug])
    open(Q, "w", encoding="utf-8").write("\n".join(head + left + todo[todo.index(line) + 1:]) + "\n")
    sh(["git", "add", "books", Q])
    sh(["git", "commit", "-qm", f"Tamil book: {slug} (from Project Madurai)"])
    for i in range(4):
        if sh(["git", "pull", "-q", "--rebase", "-X", "theirs"]) == 0 and sh(["git", "push", "-q"]) == 0: break
    done.append(slug)
print("DONE:", " ".join(done)); print("NOT DONE:", len(left))
