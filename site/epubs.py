"""Builds the EPUB of every published book and keeps them as files of GitHub releases (tags: site/shelf.py),
so they take no room on GitHub Pages (1 GB limit). Only new or changed books are uploaded.
Run by deploy.yml. `python site/epubs.py --dry` only builds and prints what would change. (GitHub allows 1000 files a release.)"""
import hashlib, json, os, re, subprocess, sys, time, zipfile
from build import ROOT, SITE_URL, load_books
from extras import make_epub
from shelf import EPUB_TAGS, epub_tag

REPO = os.environ.get("GITHUB_REPOSITORY", "Viswa8699/Sharedchapter")
OUT = os.path.join(ROOT, "_epub")


def gh(*a, ok404=False):
    for wait in (5, 30, 60, 120, 0):
        r = subprocess.run(["gh", "api", *a], capture_output=True, text=True)
        if r.returncode == 0: return json.loads(r.stdout) if r.stdout.strip() else None
        if "HTTP 404" in r.stderr and ok404: return None
        print("retry:", r.stderr.strip()[:200], flush=True); time.sleep(wait)
    sys.exit(f"gh api failed: {r.stderr[:300]}")


def fingerprint(path):
    """Hash of the book's contents, leaving out the build time."""
    h, z = hashlib.sha256(), zipfile.ZipFile(path)
    for n in z.namelist():
        h.update(n.encode() + re.sub(rb'<meta property="dcterms:modified">[^<]*</meta>', b"", z.read(n)))
    return h.hexdigest()[:16]


def main(dry):
    os.makedirs(OUT, exist_ok=True)
    want = {t: {} for t in EPUB_TAGS}
    for b in load_books():
        p = os.path.join(OUT, b["slug"] + ".epub"); make_epub(b, p, ROOT, SITE_URL)
        want[epub_tag(b["slug"])][b["slug"] + ".epub"] = (p, f"{b['slug']} {fingerprint(p)}")
    left = 100   # at most 100 files a run: GitHub allows 1000 API calls an hour. The rest go with the next deploys
    for tag in reversed(EPUB_TAGS):   # the new books' release first
        left -= one_release(tag, want[tag], left, dry)


def one_release(tag, want, left, dry):
    if len(want) > 990: print(f"::warning::release {tag} is nearly full ({len(want)} of 1000 files): add a new one in site/shelf.py")
    rel = gh(f"repos/{REPO}/releases/tags/{tag}", ok404=True)
    if not rel and want and not dry:
        rel = gh(f"repos/{REPO}/releases", "-f", f"tag_name={tag}", "-f", "name=Shared Chapter EPUB" + tag[5:].replace("-", " "),
                 "-f", "body=sharedchapter.org தளத்தில் உள்ள நூல்களின் EPUB கோப்புகள் (Kindle, Play Books, Apple Books).")
    have, page = {}, 1
    while rel:
        got = gh(f"repos/{REPO}/releases/{rel['id']}/assets?per_page=100&page={page}"); page += 1
        have.update({a["name"]: a for a in got})
        if len(got) < 100: break
    change = [n for n, (p, label) in want.items() if n not in have or have[n]["label"] != label or have[n]["state"] != "uploaded"]
    # New books first (all of them, or their download link would not work), then those whose size changed most
    change.sort(key=lambda n: (n in have, -abs(have[n]["size"] - os.path.getsize(want[n][0])) if n in have else 0))
    room = max(left, sum(n not in have for n in change))
    waiting, change = change[room:], change[:room]
    gone = [n for n in have if n not in want]
    print(f"{tag}: {len(want)} books, {len(have)} files in the release, {len(change)} to upload, {len(waiting)} wait for the next run, {len(gone)} to remove", flush=True)
    if dry: return len(change)
    for n in gone: gh("-X", "DELETE", f"repos/{REPO}/releases/assets/{have[n]['id']}", ok404=True)
    for n in change:
        p, label = want[n]
        # upload under a temporary name first, so the old file stays downloadable until the new one is ready
        new = gh("-X", "POST", f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets?name=new-{n}",
                 "-H", "Content-Type: application/epub+zip", "--input", p)
        if n in have: gh("-X", "DELETE", f"repos/{REPO}/releases/assets/{have[n]['id']}", ok404=True)   # 404: an earlier try did delete it, only its answer was lost
        gh("-X", "PATCH", f"repos/{REPO}/releases/assets/{new['id']}", "-f", f"name={n}", "-f", f"label={label}")
        time.sleep(1)
    print(tag, "done")
    return len(change)


if __name__ == "__main__":
    main("--dry" in sys.argv)
