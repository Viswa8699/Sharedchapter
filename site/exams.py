"""Exam practice pages from exams/*.txt (the questions are checked with pipeline/exam_check.py first)."""
import html, json, os, random, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
e = lambda s: html.escape(str(s), quote=True)

CSS = """<style>
.ex{max-width:760px;margin:0 auto}.ex h1{font-size:clamp(26px,7vw,36px);line-height:1.3;margin:8px 0 4px}.ex .lead{margin:0 0 14px}
.exn{border-top:1px solid var(--line)}.exn button{display:flex;gap:12px;align-items:center;width:100%;min-height:54px;padding:11px 2px;border:0;border-bottom:1px solid var(--line);background:none;color:var(--ink);font:inherit;text-align:left;cursor:pointer}
.exn span{flex:1}.exn b{display:block;line-height:1.5}.exn small,.exn em{color:var(--soft);font-size:14px;font-style:normal}.exn em{flex:none}.exn [aria-current=true] b{color:var(--blue)}
.ex h2{font-size:26px;line-height:1.4;margin:36px 0 6px;scroll-margin-top:80px}.ex h3{font-size:19px;line-height:1.5;margin:26px 0 6px}.ex p{line-height:1.75}
.ex dl{margin:0;border-top:1px solid var(--line)}.ex dl div{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:14px;padding:8px 0;border-bottom:1px solid var(--line);line-height:1.65}.ex dt{font-weight:700}.ex dd{margin:0}
.ex blockquote{margin:12px 0;padding:14px 16px;background:var(--chip);border-radius:10px;line-height:1.75}.ex blockquote small{display:block;color:var(--soft)}
.exs{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:40px;border-top:2px solid var(--ink);padding-top:10px}.exs h3{margin:0}
.exs button{min-height:44px;padding:8px 14px;border:1px solid var(--line);border-radius:10px;background:none;color:var(--blue);font:inherit;cursor:pointer}
.exq{padding:18px 0;border-bottom:1px solid var(--line)}.exq>p{margin:0 0 8px;font-weight:700}
.exq button{display:block;width:100%;min-height:46px;margin:8px 0;padding:9px 14px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--ink);font:inherit;line-height:1.6;text-align:left;cursor:pointer}
.exq button:disabled{cursor:default;opacity:1}.exq .ok{background:#e2f5e8;border-color:#0c6b35;color:#0a3d20}.exq .no{background:#fdeaea;border-color:#b3201a;color:#5c120e}
html.dark .exq .ok{background:#12301d;border-color:#6fdc9a;color:#dff7e8}html.dark .exq .no{background:#3a1715;border-color:#ff9a92;color:#ffe3e0}
.exq .wy{font-weight:400;margin:10px 0 0}.exx{display:block;width:100%;margin:26px 0;padding:14px;border:0;border-radius:10px;background:var(--accent);color:var(--bg);font:inherit;font-weight:700;cursor:pointer}
.ex .nt{color:var(--soft);font-size:14px}.ex button:focus-visible{outline:3px solid var(--blue);outline-offset:2px}.ex section[hidden],.exq [hidden]{display:none}
</style>"""

JS = """<script>{
const K='sc-tnpsc-g4-tamil',$=(s,r=document)=>[...r.querySelectorAll(s)],S=$('.ex section'),N=$('.exn button');let A={};try{A=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
const save=()=>{try{localStorage.setItem(K,JSON.stringify(A))}catch(e){}};
function draw(i){let n=0,r=0;$('.exq',S[i]).forEach(q=>{const p=A[q.id],a=+q.dataset.a,d=p!==undefined;if(d){n++;if(p===a)r++}
 $('button',q).forEach((b,k)=>{b.disabled=d;b.className=d&&k===a?'ok':d&&k===p?'no':''});const w=$('.wy',q)[0];w.hidden=!d;$('b',w)[0].textContent=p===a?'சரி.':'தவறு. விடை: '+$('button',q)[a].textContent.replace(/\\.$/,'')+'.'});
 const t=S[i].dataset.t;$('.exs h3',S[i])[0].textContent=n?n+' கேள்வியில் '+r+' சரி':'பயிற்சி: '+t+' கேள்வி';$('em',N[i])[0].textContent=n?r+' / '+n+' சரி':t+' கேள்வி'}
function show(i,jump){S.forEach((s,k)=>s.hidden=k!==i);N.forEach((b,k)=>b.setAttribute('aria-current',k===i));if(jump)$('h2',S[i])[0].scrollIntoView()}
document.addEventListener('click',ev=>{const b=ev.target.closest('.ex button');if(!b)return;const q=b.closest('.exq');
 if(b.dataset.l){const i=+b.dataset.l;show(i,true);history.replaceState(null,'','#'+S[i].id)}
 else if(q){A[q.id]=$('button',q).indexOf(b);save();draw(S.indexOf(q.closest('section')))}
 else{const s=b.closest('section');$('.exq',s).forEach(x=>delete A[x.id]);save();draw(S.indexOf(s))}});
const go=()=>{const i=S.findIndex(s=>'#'+s.id===location.hash);show(i<0?0:i,i>0)};addEventListener('hashchange',go);S.forEach((_,i)=>draw(i));go();
}</script>"""


def load(path):
    from exam_check import kurals
    K, L = kurals(), []
    for l in open(path, encoding="utf-8"):
        l = l.rstrip("\n"); c = l[:1]
        if c == "@": _, n, d, u = l.split("|"); L.append({"n": n, "d": d, "u": u, "b": [], "q": []})
        elif c and c in "*=-~": L[-1]["b"].append((c, l[1:]))
        elif l: L[-1]["q"].append(l.split("|"))
    return L, K


def render(path, report):
    from exam_check import rules
    bad = rules(path)
    if bad: raise SystemExit(f"{path}: not published, {bad}")   # a broken question never goes live
    L, K = load(path); nav, secs = "", ""
    for i, x in enumerate(L):
        nav += f'<button data-l="{i}"><span><b>{i + 1}. {e(x["n"])}</b><small>{e(x["d"])}</small></span><em>{len(x["q"])} கேள்வி</em></button>'
        h, op = "", False
        for c, t in x["b"]:
            if c != "=" and op: h += "</dl>"; op = False
            if c == "*": h += f"<h3>{e(t)}</h3>"
            elif c == "-": h += f"<p>{e(t)}</p>"
            elif c == "~": a, k = K[int(t)]; w = k.split(); h += f'<blockquote>{e(" ".join(w[:4]))}<br>{e(" ".join(w[4:]))}<small>குறள் {t}, {e(a)}</small></blockquote>'
            else:
                if not op: h += "<dl>"; op = True
                a, b = t.split("|"); h += f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>"
        if op: h += "</dl>"
        h += f'<div class="exs"><h3>பயிற்சி: {len(x["q"])} கேள்வி</h3><button>மறுபடியும்</button></div>'
        for j, p in enumerate(x["q"]):
            o = p[1:5]; random.Random(p[0] + p[1]).shuffle(o); qid = "q" + format(__import__("zlib").crc32("|".join([p[0]] + sorted(p[1:5])).encode()), "x")
            h += (f'<div class="exq" id="{qid}" data-a="{o.index(p[1])}"><p>{j + 1}. {e(p[0])}</p>' + "".join(f"<button>{e(y)}</button>" for y in o)
                  + f'<p class="wy" role="status" hidden><b></b> {e(p[5])}</p></div>')
        if i + 1 < len(L): h += f'<button class="exx" data-l="{i + 1}">அடுத்த பாடம்: {e(L[i + 1]["n"])}</button>'
        secs += f'<section id="paadam-{i + 1}" data-t="{len(x["q"])}"><h2>{i + 1}. {e(x["n"])}</h2>{h}</section>'
    n = sum(len(x["q"]) for x in L)
    note = (f'<p class="nt">கேள்விகள் நாங்களே தயாரித்தவை; பழைய வினாத்தாள்களிலிருந்து எடுத்தவை அல்ல. இது TNPSC-யின் அதிகாரப்பூர்வப் பக்கம் அல்ல; முழுப் பாடத்திட்டத்தையும் இது உள்ளடக்கவில்லை. '
            f'தேர்வு விவரங்களுக்கும் பாடத்திட்டத்துக்கும் <a href="https://tnpsc.gov.in" rel="noopener">tnpsc.gov.in</a> பாருங்கள். விடையில் பிழை கண்டால் <a href="{report}" rel="noopener">இங்கே சொல்லுங்கள்</a>.</p>')
    return CSS + f'<div class="ex"><h1>TNPSC குரூப் 4 பொதுத்தமிழ்</h1><p class="lead">{len(L)} பாடம், {n} பயிற்சிக் கேள்வி. விடையைத் தொட்டால் சரியா தவறா என்று காரணத்துடன் காட்டும்.</p><nav class="exn" aria-label="பாடங்கள்">{nav}</nav>{secs}{note}</div>' + JS, len(L), n
