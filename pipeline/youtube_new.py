"""List Shared Chapter channel videos whose book is not on the website yet -> status/youtube-new.md.

Reads the channel's public RSS feed (latest 15 videos). Videos already linked from a book (book.json "youtube")
or listed in queue/youtube-skip.txt (summaries of copyrighted books, Shorts, etc.) are left out.
"""
import glob, json, re, urllib.request

CHANNEL = "UCNrzty-H5uQoEsdlTvvJ6MA"
xml = urllib.request.urlopen(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}", timeout=60).read().decode("utf-8")
known = set()
for bj in glob.glob("books/*/book.json"):
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", json.load(open(bj, encoding="utf-8")).get("youtube", ""))
    if m:
        known.add(m.group(1))
try:
    skip = {l.split()[0] for l in open("queue/youtube-skip.txt", encoding="utf-8") if l.strip() and not l.startswith("#")}
except FileNotFoundError:
    skip = set()
try:
    queued = open("queue/youtube.txt", encoding="utf-8").read()
except FileNotFoundError:
    queued = ""
rows = []
for vid, title, date in re.findall(r"<yt:videoId>([\w-]{11})</yt:videoId>.*?<title>(.*?)</title>.*?<published>(\d{4}-\d\d-\d\d)", xml, re.S):
    if vid in known or vid in skip or vid in queued:
        continue
    rows.append(f"- {date} [{title}](https://www.youtube.com/watch?v={vid}) `{vid}`")
out = ["# YouTube-ல் வந்து website-ல் இன்னும் இல்லாத வீடியோக்கள்", "",
       "இந்த வீடியோவின் புத்தகம் public domain என்றால் queue/youtube.txt-ல் சேர்க்கவும் (youtube=<link> உடன்);",
       "இல்லையெனில் queue/youtube-skip.txt-ல் video id-ஐ போடவும்.", ""] + (rows or ["எதுவும் இல்லை ✅"])
open("status/youtube-new.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(rows) or "no new videos")
