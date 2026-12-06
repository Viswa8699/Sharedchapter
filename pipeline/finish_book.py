"""Fill a new book's Tamil metadata (books/<slug>/meta_ta.json from the LLM) into book.json, keeping hand edits."""
import json, os, sys

slug = sys.argv[1]
bj, mj = f"books/{slug}/book.json", f"books/{slug}/meta_ta.json"
book = json.load(open(bj, encoding="utf-8"))
meta = json.load(open(mj, encoding="utf-8")) if os.path.exists(mj) else {}
for k in ("title_ta", "author_ta", "about"):
    if not book.get(k):
        book[k] = meta.get(k) or {"title_ta": book.get("title_en", ""), "author_ta": book.get("author_en", "")}.get(k, "")
json.dump(book, open(bj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{slug}: {book['title_ta']} / {book['author_ta']}")
