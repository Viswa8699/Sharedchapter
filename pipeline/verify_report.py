"""Turn books/<slug>/verify/*.json into readable reports.

  status/verify.md          one line per book: how many paragraphs were checked, repaired, still suspect
  status/verify/<slug>.md   names to look over (title, author, chapter titles with their back-translation)
                            and every still-suspect paragraph: English / Tamil / what the Tamil says in English

python pipeline/verify_report.py
"""
import glob, json, os

os.makedirs("status/verify", exist_ok=True)
WHY = {"meaning": "பொருள் மாறியிருக்கலாம்", "too-short": "சில வரிகள் விடுபட்டிருக்கலாம்",
       "too-long": "தேவையில்லாத வரிகள் / திரும்பத் திரும்ப", "letters": "தவறான எழுத்துகள்", "missing": "மொழிபெயர்ப்பே இல்லை"}
rows = []
for bj in sorted(glob.glob("books/*/book.json")):
    B = os.path.dirname(bj); slug = os.path.basename(B)
    files = sorted(glob.glob(f"{B}/verify/chapter-*.json"))
    if not files:
        continue
    book = json.load(open(bj, encoding="utf-8"))
    tot = dict(paras=0, before=0, fixed=0, after=0); sims = []
    lines = [f"# சோதனை அறிக்கை: {book.get('title_ta')} ({book.get('title_en')})", ""]
    mp = f"{B}/verify/meta.json"
    if os.path.exists(mp):
        lines += ["## பெயர்கள் (ஒரு நிமிடம் பார்த்து சரியா என்று சொல்லுங்கள்)", "",
                  "| எது | ஆங்கிலம் | தமிழ் | தமிழ் திரும்ப ஆங்கிலத்தில் | ஒற்றுமை |", "|---|---|---|---|---|"]
        for m in json.load(open(mp, encoding="utf-8")):
            flag = " ⚠️" if m["sim"] < 0.5 or m["letters"] else ""
            lines.append(f"| {m['what']} | {m['en']} | {m['ta']} | {m['back']} | {m['sim']:.2f}{flag} |")
        lines.append("")
    sus = []
    for f in files:
        v = json.load(open(f, encoding="utf-8"))
        tot["paras"] += v["paras"]; tot["before"] += v["suspect_before"]; tot["fixed"] += v["fixed"]; tot["after"] += v["suspect_after"]
        work = json.load(open(f"{B}/work/chapter-{v['chapter']:02d}.json", encoding="utf-8"))
        llm = json.load(open(f"{B}/llm/chapter-{v['chapter']:02d}.json", encoding="utf-8"))
        for k, d in v["paras_detail"].items():
            sims.append(d["sim"])
            if d["why"]:
                en = " ".join(s["en"] for s in work["paras"][int(k) - 1])
                sus.append((v["chapter"], k, d, en, llm["paras"].get(k, "")))
    lines += [f"## சந்தேகமான பத்திகள்: {len(sus)}", "",
              f"சோதித்த பத்திகள் {tot['paras']}, சந்தேகம் {tot['before']}, bot தானே சரிசெய்தது {tot['fixed']}, இன்னும் சந்தேகம் {tot['after']}.", ""]
    for ch, k, d, en, ta in sus:
        lines += [f"### அத்தியாயம் {ch}, பத்தி {k} — {', '.join(WHY.get(w, w) for w in d['why'])} (ஒற்றுமை {d['sim']:.2f})", "",
                  f"**English:** {en}", "", f"**தமிழ்:** {ta}", "", f"**தமிழ் சொல்வது (back-translation):** {d['back']}", ""]
    open(f"status/verify/{slug}.md", "w", encoding="utf-8").write("\n".join(lines))
    mean = sum(sims) / len(sims) if sims else 0
    rows.append((slug, book.get("title_ta", ""), tot, mean))

out = ["# மொழிபெயர்ப்பு சோதனை (verification bot)", "",
       "ஒவ்வொரு தமிழ்ப் பத்தியும் IndicTrans2 மூலம் திரும்ப ஆங்கிலத்துக்கு மாற்றப்பட்டு மூல ஆங்கிலத்துடன் ஒப்பிடப்பட்டது.", "",
       "| புத்தகம் | பத்திகள் | சந்தேகம் | தானே சரிசெய்தது | இன்னும் சந்தேகம் | சராசரி ஒற்றுமை |", "|---|---|---|---|---|---|"]
for slug, t, tot, mean in rows:
    out.append(f"| [{t}](verify/{slug}.md) | {tot['paras']} | {tot['before']} | {tot['fixed']} | {tot['after']} | {mean:.2f} |")
T = {k: sum(r[2][k] for r in rows) for k in ("paras", "before", "fixed", "after")}
out.append(f"| **மொத்தம்** | {T['paras']} | {T['before']} | {T['fixed']} | {T['after']} | |")
open("status/verify.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
