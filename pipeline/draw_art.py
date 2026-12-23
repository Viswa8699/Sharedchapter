"""Draw simple cover scenes (our own art) for books without a painting: art/<slug>.svg.
  python pipeline/draw_art.py            draws every book in ART whose art/<slug>.svg is missing"""
import math, os, random
SKY = {"night": ("#0b1536", "#2b4a86"), "dusk": ("#3a1c4e", "#d0654a"), "dawn": ("#28506e", "#f0b27a"), "green": ("#0d3b3a", "#5fa777"),
       "rose": ("#4a1535", "#d9708a"), "gold": ("#4a2a0c", "#e0a63e"), "sea": ("#0c3350", "#4aa3b5"), "grey": ("#20262e", "#76808c"), "wine": ("#2a0d18", "#9a3d3d"), "violet": ("#1f1746", "#7d62b8")}
D = "#0d0f18"
def hill(y, a, c, r): 
    k = r.random() * 6
    return f'<path fill="{c}" d="M0 800 ' + " ".join(f"L{x} {y + a * math.sin(x / 130 + k):.0f}" for x in range(0, 801, 20)) + ' L800 800Z"/>'
def rect(x, y, w, h, c=D, e=""): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" {e}/>'
def poly(p, c=D): return f'<polygon fill="{c}" points="{p}"/>'
def circ(x, y, q, c, e=""): return f'<circle cx="{x}" cy="{y}" r="{q}" fill="{c}" {e}/>'
def line(d, c=D, w=8): return f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
def palm(x, y, h):
    t = x + h * .15
    return line(f"M{x} {y} Q{x} {y - h * .6} {t} {y - h}", D, 11) + "".join(line(f"M{t} {y - h} q{dx * .5} {-34 + abs(dx) * .1} {dx} {dy}", D, 9) for dx, dy in ((-95, 25), (-75, 62), (95, 25), (75, 62), (-50, -28), (50, -28)))
def fort(r):
    s = rect(120, 330, 560, 300)
    s += "".join(rect(120 + i * 40, 306, 22, 30) for i in range(14))
    for x in (90, 610): s += rect(x, 240, 100, 380) + "".join(rect(x + i * 37, 215, 25, 30) for i in range(3)) + rect(x + 40, 290, 20, 40, "#f5c65b")
    return s + rect(396, 180, 6, 130) + poly("402,182 470,204 402,226", "#d8453c") + '<path fill="#f5c65b" opacity=".75" d="M355 640V430a45 45 0 0 1 90 0v210Z"/>'
def temple(r):
    s = "".join(rect(400 - w / 2, 420 - i * 44, w, 40) for i, w in enumerate((300, 256, 214, 172, 132)))
    return s + rect(250, 460, 300, 200) + '<path fill="#0d0f18" d="M345 246a55 40 0 0 1 110 0Z"/>' + rect(396, 170, 8, 40) + rect(370, 510, 60, 150, "#f5c65b")
def village(r):
    hut = lambda x, y, s: poly(f"{x - 95 * s},{y} {x},{y - 90 * s} {x + 95 * s},{y}", "#1d1410") + rect(x - 65 * s, y, 130 * s, 100 * s) + rect(x - 14 * s, y + 25 * s, 30 * s, 75 * s, "#f5c65b")
    return palm(130, 520, 300) + hut(300, 400, 1.1) + hut(540, 420, .9) + palm(690, 520, 250)
def lamp(r): return circ(400, 235, 150, "#ffd77a", 'opacity=".25"') + circ(400, 235, 80, "#ffe6a8", 'opacity=".4"') + '<path fill="#ffcf4d" d="M400 140C450 215 440 270 400 280C360 270 350 215 400 140Z"/><path fill="#b8702a" d="M250 280H550Q530 380 400 380Q270 380 250 280Z"/>' + rect(385, 375, 30, 90, "#8a4f1b") + '<ellipse cx="400" cy="470" rx="110" ry="22" fill="#8a4f1b"/>'
def book(r): return circ(400, 260, 170, "#ffe6a8", 'opacity=".25"') + '<path fill="#f4e6c6" d="M400 270Q300 215 170 250V430Q300 395 400 450Q500 395 630 430V250Q500 215 400 270Z"/>' + line("M400 270V450", "#a07840", 5) + "".join(line(f"M205 {285 + i * 32}Q300 {262 + i * 32} 372 {300 + i * 32}M595 {285 + i * 32}Q500 {262 + i * 32} 428 {300 + i * 32}", "#b89a68", 4) for i in range(4))
def scroll(r): return '<g transform="rotate(-6 400 290)">' + "".join(rect(190, 190 + i * 50, 420, 38, "#d9b778", 'rx="6"') + line(f"M225 {209 + i * 50}H575", "#7c5626", 4) for i in range(5)) + line("M260 175V445M540 175V445", "#7a2f1d", 5) + "</g>" + line("M600 440L690 200", "#e8e2d2", 9)
def city(r):
    s = ""; x = 20
    while x < 780:
        w, h = r.randint(70, 120), r.randint(170, 400); s += rect(x, 620 - h, w, h + 40)
        s += "".join(rect(x + a, 640 - h + b, 14, 20, "#f5c65b", 'opacity=".85"') for a in range(14, w - 16, 28) for b in range(10, h - 40, 42) if r.random() < .45); x += w + 6
    return s
def mill(r): return "".join(rect(x, 170, 44, 330) + "".join(circ(x + 30 + i * 32, 150 - i * 22, 20 + i * 8, "#c9c4be", 'opacity=".35"') for i in range(5)) for x in (180, 300)) + rect(120, 400, 580, 240) + "".join(poly(f"{400 + i * 100},400 {400 + i * 100},340 {500 + i * 100},400") for i in range(3)) + "".join(rect(160 + i * 90, 440, 46, 36, "#f5c65b") for i in range(6))
def flower(r, c="#e65a9c"): return line("M400 300Q390 420 400 600", "#1f4d2b", 12) + '<path fill="#2c6b3c" d="M398 440Q290 380 250 440Q320 500 398 440ZM402 480Q510 420 560 480Q480 540 402 480Z"/>' + "".join(f'<ellipse cx="400" cy="185" rx="42" ry="92" fill="{c}" opacity=".88" transform="rotate({a} 400 260)"/>' for a in range(0, 360, 45)) + circ(400, 260, 40, "#ffd35c")
def rose(r): return flower(r, "#d63247") + "".join(f'<ellipse cx="{x}" cy="{y}" rx="22" ry="12" fill="#d63247" transform="rotate({x} {x} {y})"/>' for x, y in ((180, 330), (230, 420), (590, 340), (640, 240), (560, 400), (150, 210)))
def bolt(r): return poly("430,90 300,310 390,310 340,500 520,250 420,250 500,90", "#ffe066") + "".join(line(f"M400 290L{400 + 330 * math.cos(a):.0f} {290 + 230 * math.sin(a):.0f}", "#ffe066", 2) for a in [i * .52 for i in range(12)])
def boat(r): return '<path fill="#0d0f18" d="M230 420H570Q540 490 400 490Q260 490 230 420Z"/>' + rect(396, 180, 8, 245) + poly("388,190 388,400 260,400", "#f0e3c8") + poly("412,210 412,400 530,400", "#e0c99c") + "".join(line("M0 %d " % y + "q50 -22 100 0t100 0t100 0t100 0t100 0t100 0t100 0t100 0", "#dff3f5", 4) for y in (485, 520, 560))
def island(r): return '<ellipse cx="400" cy="480" rx="300" ry="60" fill="#c79b5b"/>' + palm(330, 470, 300) + palm(470, 470, 240) + "".join(line("M0 %d " % y + "q50 -22 100 0t100 0t100 0t100 0t100 0t100 0t100 0t100 0", "#dff3f5", 4) for y in (525, 565))
def tree(r): return line("M400 560Q385 420 400 300", "#24150d", 46) + line("M400 400L300 290M400 380L500 280M400 540L290 610M400 540L510 610M400 540L400 630", "#24150d", 18) + "".join(circ(x, y, q, c) for x, y, q, c in ((400, 200, 120, "#1f5a34"), (290, 250, 90, "#2a7043"), (510, 245, 92, "#2a7043"), (400, 290, 80, "#1b4d2c"))) + "".join(circ(x, y, 17, "#f0a531") for x, y in ((330, 210), (420, 160), (490, 240), (390, 280), (275, 280), (540, 280)))
def mountain(r): return poly("-40,620 210,190 400,480 560,230 860,620", "#1a2233") + poly("210,190 160,276 200,262 226,282 262,268", "#e8edf2") + poly("560,230 516,300 556,288 586,306 612,300", "#e8edf2")
def crown(r): return poly("220,400 190,200 300,300 400,150 500,300 610,200 580,400", "#e9b53a") + rect(220, 400, 360, 46, "#c98f1f") + "".join(circ(x, y, 17, c) for x, y, c in ((190, 195, "#d8453c"), (400, 145, "#3aa0d8"), (610, 195, "#d8453c"), (300, 424, "#3aa0d8"), (400, 424, "#d8453c"), (500, 424, "#3aa0d8")))
def swords(r): return "".join(f'<g transform="rotate({a} 400 300)">' + poly("388,110 400,80 412,110 412,390 388,390", "#d6dce4") + rect(350, 390, 100, 16, "#e9b53a") + rect(390, 406, 20, 70, "#7a4a22") + "</g>" for a in (-38, 38)) + circ(400, 285, 92, "#8c2f2b") + circ(400, 285, 92, "none", 'stroke="#e9b53a" stroke-width="10"') + circ(400, 285, 24, "#e9b53a")
def house(r): return poly("200,300 400,150 600,300") + rect(235, 300, 330, 260) + "".join(rect(x, 345, 62, 70, "#f5c65b") + line(f"M{x + 31} 345v70M{x} 380h62", D, 5) for x in (275, 463)) + rect(365, 440, 70, 120, "#7a4a22")
def bungalow(r): return line("M130 560L150 260M150 340L80 270M146 380L220 290M150 260L120 190M150 260L195 190", D, 10) + house(r)
def anklet(r): return "".join(f'<ellipse cx="400" cy="285" rx="{x}" ry="{y}" fill="none" stroke="{c}" stroke-width="{w}"/>' for x, y, c, w in ((190, 125, "#b7801f", 40), (190, 125, "#f1c552", 24))) + "".join(circ(400 + 190 * math.cos(a), 285 + 125 * math.sin(a) + 26, 15, "#ffe08a") for a in [i * .3 for i in range(11)])
def veena(r): return circ(270, 340, 95, "#8a4a1c") + circ(270, 340, 70, "#b9702e") + '<path d="M300 300L640 150" stroke="#5e2f12" stroke-width="34"/>' + circ(560, 225, 46, "#b9702e") + line("M250 330L640 143M262 345L648 158", "#f3dfae", 3) + circ(655, 145, 24, "#e9b53a")
def lion(r): return "".join(poly(f"{400 + 165 * math.cos(a):.0f},{280 + 165 * math.sin(a):.0f} {400 + 110 * math.cos(a - .3):.0f},{280 + 110 * math.sin(a - .3):.0f} {400 + 110 * math.cos(a + .3):.0f},{280 + 110 * math.sin(a + .3):.0f}", "#a3541c") for a in [i * .393 for i in range(16)]) + circ(400, 280, 112, "#a3541c") + circ(400, 285, 82, "#e9a84a") + circ(368, 268, 9, D) + circ(432, 268, 9, D) + poly("385,300 415,300 400,320", D) + line("M400 320v14M400 334q-18 16 -34 4M400 334q18 16 34 4", D, 5)
def horse(r): return '<path fill="#e9b53a" d="M250 480Q240 330 330 270L345 190L385 235Q470 250 520 330L545 395Q520 430 480 400L425 370Q430 430 470 480Z"/><path fill="#a86c14" d="M345 190Q260 250 235 420L250 480Q240 330 335 262Z"/>' + circ(425, 295, 9, D)
def cat(r): return '<path fill="#0d0f18" d="M330 520V300L310 200L365 250H435L490 200L470 300V520Z"/>' + circ(370, 300, 14, "#ffe066") + circ(430, 300, 14, "#ffe066") + line("M470 510Q600 520 580 380", D, 22)
def clock(r): return circ(400, 280, 165, "#f4e6c6") + circ(400, 280, 165, "none", 'stroke="#b7801f" stroke-width="18"') + "".join(circ(400 + 130 * math.cos(i * math.pi / 6), 280 + 130 * math.sin(i * math.pi / 6), 8, D) for i in range(12)) + line("M400 280V175M400 280L475 320", D, 12) + circ(400, 280, 14, "#d8453c")
def coins(r): return "".join(f'<ellipse cx="{x}" cy="{480 - i * 26}" rx="70" ry="22" fill="{"#e9b53a" if i % 2 else "#c98f1f"}"/>' for x, n in ((240, 4), (400, 8), (560, 12)) for i in range(n))
def bridge(r): return rect(0, 400, 800, 22) + "".join(rect(x, 170, 26, 400) for x in (220, 560)) + line("M0 330Q120 330 233 175Q403 480 573 175Q690 330 800 330", D, 8) + "".join(line(f"M{x} {400 - 210 * ((x - 403) / 170) ** 2:.0f}V400" , D, 3) for x in range(260, 560, 28))
def puppet(r): return line("M330 60V250M470 60V250M400 40V150", "#e8e2d2", 3) + circ(400, 205, 60, "#e3b27a") + poly("340,170 460,170 400,80", "#d8453c") + poly("400,200 400,222 520,212", "#c98a4c") + circ(382, 192, 7, D) + rect(355, 265, 90, 120, "#3a7ca5") + line("M355 285L300 350M445 285L500 350M380 385V480M420 385V480", "#e3b27a", 16)
def lotus(r): return "".join(f'<ellipse cx="400" cy="300" rx="40" ry="125" fill="{c}" transform="rotate({a} 400 420)"/>' for a, c in ((-72, "#c65c86"), (72, "#c65c86"), (-48, "#db7a9f"), (48, "#db7a9f"), (-24, "#ee9dbb"), (24, "#ee9dbb"), (0, "#f9c4d6"))) + "".join(line(f"M80 {y}H720", "#dff3f5", 3) for y in (440, 470, 505))
def masks(r):   # a stage: curtains, one laughing and one weeping mask
    m = lambda x, c, k, a: f'<g transform="rotate({a} {x} 300)"><path fill="{c}" d="M{x - 95} 190Q{x} 150 {x + 95} 190Q{x + 100} 390 {x} 430Q{x - 100} 390 {x - 95} 190Z"/>' + "".join(f'<path fill="{D}" d="M{x + d - 26} 262Q{x + d} {232 if k > 0 else 246} {x + d + 26} 262Q{x + d} {258 if k > 0 else 282} {x + d - 26} 262Z"/>' for d in (-42, 42)) + f'<path fill="{D}" d="M{x - 50} {330 if k > 0 else 372}Q{x} {345 if k > 0 else 325} {x + 50} {330 if k > 0 else 372}Q{x} {345 + 55 * k if k > 0 else 345} {x - 50} {330 if k > 0 else 372}Z"/></g>'
    c = "".join(f'<path fill="{"#a82a2f" if i % 2 else "#7d1a22"}" d="M{x} 0h44Q{x + 50} 400 {x + 22 + s * 26} 640h-44Q{x - 6} 400 {x} 0Z"/>' for s, xs in ((-1, (0, 40, 80, 120)), (1, (636, 676, 716, 756))) for i, x in enumerate(xs))
    return c + m(490, "#d9a441", -1, 9) + m(310, "#f4e6c6", 1, -9)
def climb(r): return "".join(rect(140 + i * 90, 470 - i * 55, 92, 400, "#141a26") for i in range(6)) + circ(640, 120, 9, D) + line("M640 130V165M640 140L672 112M640 140L612 150M640 165L622 192M640 165L656 192", D, 9)
ART = {k: v.split() for k, v in (l.split("=") for l in """aadarangu=veena dusk
amutha-ilakkiya-kathaigal=scroll gold
anicha-malar=flower violet
anna-sirukathaigalil-pathu=book wine
annakkili=village night
arathin-kural=swords dusk
arivu-kathaigal=lamp violet
athiyaman-neduman-anji=mountain dawn
aval-oru-mohanam=rose violet
diwan-lodabada-singh-bahadur=crown wine
ezhu-peru-vallalgal=crown sea
hercules=lion dawn
illamthorum-idhayangal=house rose
iruladaintha-bangala=bungalow night
karikal-valavan=fort dawn
kollimalai-kullan=mountain green
minsarapoo=bolt violet
mister-vikramadithan-kathaigal=crown night
mouna-pillaiyar=temple violet
naa-parthasarathy-sirukathaigal-1=book sea
naa-parthasarathy-sirukathaigal-2=book green
needhi-kathaigal=tree dawn
nenjai-urukkum-needhi-kathaigal=lamp wine
nenjakkanal=lamp grey
nithilavalli=boat night
oormann=village dusk
panchatantra-kathaigal=lion green
panjum-pasiyum=mill dusk
pudhu-merugu=scroll sea
pudhumaipithan-varalaru=city violet
purananooru-sirukathaigal=swords gold
rani-mangammal=fort rose
roja-idhazhgal=rose green
saamiyaadigal=temple dusk
samuthira-kathaigal=city dusk
sathiyathukku-kattuppattal=climb night
sayangala-megangal=city rose
silambu-pirantha-kathai=anklet wine
suzhalil-mithakkum-deepangal=lotus night
tamil-thatha-uvesa=scroll green
thaavi-paayum-thanga-kuthirai=horse violet
thennaimara-theevinile=island sea
umar-khayyam-novel=boat dusk
uthara-kandam=house grey
vaada-malli=flower wine
vanjimanagaram=boat dawn
veril-pazhutha-pala=tree gold
vetri-muzhakkam=swords wine
kizhaviyin-thanthiram=village green
kadakkitti-mudakkitti=horse green
self-help=climb dawn
how-to-live-on-24-hours-a-day=clock sea
art-of-money-getting=coins green
andersens-fairy-tales=cat violet
the-way-of-peace=lotus dawn
sadhana=lotus violet
pinocchio=puppet sea
the-adventures-of-pinocchio=puppet sea
autobiography-of-andrew-carnegie=bridge dawn
autobiography-of-a-yogi=mountain rose
grimms-fairy-tales=house violet
the-happy-prince=crown dawn
hind-swaraj=lamp gold
my-reminiscences-tagore=book dusk
mashi-and-other-stories=village dusk
cheerfulness-as-a-life-power=flower dawn
what-men-live-by=lamp sea
tamil-ilakkiya-kathaigal=scroll wine
moovarai-vendran=swords green
romapuri-pandian=boat gold
kalinga-rani=crown rose
sevvaazhai=tree green
andaman-kaidhi=island night
uyir-nilam=village gold
maanaavaaripoo=flower gold
othai-veedu=house dusk
thaazhampoo=flower green
sathiya-aavesam=lamp wine
oorukkul-oru-puratchi=village wine
innoru-urimai=house rose
velichathai-nokki=lamp night
nizhal-mugangal=city grey
iruttu-raja=cat night
aalamarathu-painkili=tree dawn
amuthavalli=lotus rose
vindhan-kathaigal-1=city dusk
vindhan-kathaigal-2=mill night
bharathiyar-kathaigal=book gold
chandrikaiyin-kathai=lotus sea
pazhaya-kanakku=clock wine
navakaali-yaathirai=climb dusk
character-saavi=masks dusk
paarkadal=boat sea
kaattu-vazhithanile=tree dusk
iraivar-thirumagan=mountain gold
kadalveeran-columbus=boat green
appam-thindra-muyal=village dawn
paasamulla-naaikutti=house green
yettil-illaadha-mahabharatham=swords rose
sirikka-sindhikka=cat green
chozhar-varalaru=temple gold
pallavar-varalaru=temple sea
sethupathi-mannar-varalaru=fort dusk
sivagangai-seemai=fort green
silambin-kathai=anklet violet
kambaramayanam-urainadai=swords dawn
tamil-valartha-nagarangal=temple dawn
seevaka-chintamani=horse rose
thiruvilaiyadal-puranam=temple violet
naadaga-medai-ninaivugal=masks wine
enadhu-naadaga-vaazhkai=masks violet
kappalottiya-thamizhan=boat night
kovur-kizhar=scroll dusk
pandiyan-nedunchezhiyan=lion wine
adhisaya-penn=rose violet
kaviyarasar-tagore=book sea
maanavar-purananooru-kathaigal=lion dusk""".split("\n"))}
def draw(slug, scene, sky):
    r = random.Random(slug); a, b = SKY[sky]; dark = sky in ("night", "violet", "wine", "grey")
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" width="800" height="800"><defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset=".7" stop-color="{b}"/></linearGradient></defs><rect width="800" height="800" fill="url(#s)"/>'
    if dark: s += "".join(circ(r.randint(30, 770), r.randint(30, 380), r.choice((1.5, 2, 3)), "#fff", 'opacity=".7"') for _ in range(45))
    if scene in "fort temple village city mill boat island mountain house bungalow climb bridge cat tree".split():
        x = r.choice((190, 610)); s += circ(x, 150, 90, "#fff3c9", 'opacity=".18"') + circ(x, 150, 55, "#fdeebb" if dark else "#ffe2a0")
    if scene in ("fort", "temple", "village", "house", "bungalow", "mill"): s += hill(470, 34, "#182030", r)
    s += globals()[scene](r)
    if scene not in ("boat", "island", "lotus", "bolt", "crown", "swords", "lamp", "book", "scroll", "anklet", "veena", "lion", "horse", "clock", "coins", "puppet", "masks"): s += hill(585, 16, "#0a0c13", r)
    return s + "</svg>"
if __name__ == "__main__":
    for slug, (scene, sky) in ART.items():
        if not os.path.exists(f"art/{slug}.svg"): open(f"art/{slug}.svg", "w").write(draw(slug, scene, sky))
