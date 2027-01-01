# A day's batch of Tamil books
1. Choose about 50 from `queue/tamil-next.txt` (scans that split well; `python pipeline/scan_book.py --list <file>` shows the chapters). No dictionaries, duplicates of books on the site, or books without a clear right (author or translator dead by 1965 and US public domain, nationalised, or an open licence).
2. Scans: branch `scans`, folder `scans/`. Write `queue/batches/<date>.txt`, then `python pipeline/scan_book.py --make queue/batches/<date>.txt --scans <folder>`. Leave out a book with LOST PAGES in its text; read how each one ends and cut adverts with `end=`.
3. `python pipeline/tamil_check.py` (drop capitals), then `python pipeline/tamil_repair.py --words <file>` once and `--words <file> --write <slugs>`.
4. Check each introduction against the text. Covers: `pipeline/find_art.py`.
5. `python pipeline/tamil_check.py --publish <slug,slug>` with this batch's slugs only, `python site/build.py`, one push, look at the live pages. Take the books out of `queue/tamil-next.txt`.
