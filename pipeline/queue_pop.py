"""Take the first book line out of a queue file and print it (empty output = queue empty).

Queue lines:  <Standard Ebooks repo | gutenberg:N | file:sources/x.txt> [| key=value ...]
keys are add-book inputs: slug, genre, author, title, only, chapter_re, drop_re, titles, source_url
Lines starting with # and blank lines are kept and skipped. Taken lines go to queue/done.txt with the date.
"""
import datetime, sys

path = sys.argv[1]
try:
    lines = open(path, encoding="utf-8").read().split("\n")
except FileNotFoundError:
    sys.exit(0)
for i, l in enumerate(lines):
    if l.strip() and not l.lstrip().startswith("#"):
        del lines[i]
        open(path, "w", encoding="utf-8").write("\n".join(lines))
        with open("queue/done.txt", "a", encoding="utf-8") as f:
            f.write(f"{datetime.date.today()}  {l.strip()}\n")
        print(l.strip())
        break
