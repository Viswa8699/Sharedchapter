"""Where each book lives. One free home is not big enough for more than about 1000 books, so there are shelves:
  first shelf : the books named in site/first-shelf.txt -> pages on GitHub Pages (1 GB limit), EPUB in the release "epubs" (1000 files limit)
  next shelf  : every other book -> pages on Cloudflare (Worker "sharedchapter-books", 20,000 files limit, no size limit), EPUB in the release "epubs-2"
Addresses are the same for both: the Worker answers sharedchapter.org/books/<slug>/ for its books and passes every other request on to GitHub Pages.
site/shelf.json: {"cloudflare": false} keeps all pages on GitHub Pages (the Worker needs the domain to go through Cloudflare first).

python site/shelf.py on      prints true/false: is the Cloudflare shelf in use?
python site/shelf.py split   after build.py: moves the Cloudflare books out of _site/ into _cf/"""
import json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FIRST = set(open(os.path.join(HERE, "first-shelf.txt"), encoding="utf-8").read().split())
ON = json.load(open(os.path.join(HERE, "shelf.json")))["cloudflare"]
EPUB_TAGS = ("epubs", "epubs-2")


def epub_tag(slug): return EPUB_TAGS[0] if slug in FIRST else EPUB_TAGS[1]


def split(site=os.path.join(ROOT, "_site"), cf=os.path.join(ROOT, "_cf")):
    shutil.rmtree(cf, ignore_errors=True); os.makedirs(os.path.join(cf, "books"))
    open(os.path.join(cf, "_headers"), "w").write("/books/*/cover.jpg\n  Cache-Control: public, max-age=86400\n")
    moved = 0
    if ON:
        for s in sorted(os.listdir(os.path.join(site, "books"))):
            if s not in FIRST and os.path.isdir(os.path.join(site, "books", s)):
                shutil.move(os.path.join(site, "books", s), os.path.join(cf, "books", s)); moved += 1
    n = sum(len(f) for _, _, f in os.walk(cf)); mb = sum(os.path.getsize(os.path.join(p, x)) for p, _, f in os.walk(site) for x in f) / 1e6
    print(f"{moved} books ({n} files of at most 20000) for Cloudflare; {mb:.0f} MB of at most 1000 stay on GitHub Pages")
    if n > 19500: raise SystemExit("The Cloudflare shelf is full: add a second Worker")
    if mb > 1000: raise SystemExit("GitHub Pages is full: move more books to the Cloudflare shelf")


if __name__ == "__main__":
    if sys.argv[1:] == ["on"]: print("true" if ON else "false")
    elif sys.argv[1:] == ["split"]: split()
    else: sys.exit(__doc__)
