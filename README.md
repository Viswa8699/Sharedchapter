# Shared Chapter

உலகின் பொது உரிமை (public domain) ஆங்கில நூல்களை தமிழில் இலவசமாகப் படிக்க.

- `pipeline/translate.py` — IndicTrans2 (AI4Bharat) மூலம் ஆங்கிலத்திலிருந்து தமிழ் மொழிபெயர்ப்பு, இலவசமாக GitHub Actions-ல் ஓடும்.
- `queue/current.json` — எந்தப் புத்தகம், எந்த அத்தியாயங்கள். இதை மாற்றி push செய்தால் மொழிபெயர்ப்பு தொடங்கும்.
- `books/<slug>/ta/` — தமிழ் அத்தியாயங்கள். `status/last-run.md` — கடைசி ஓட்டத்தின் நிலை.

மூல நூல்கள்: [Standard Ebooks](https://standardebooks.org) (CC0 / public domain).
