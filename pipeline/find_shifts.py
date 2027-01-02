# lengths fit the paragraph before or after better than their own: a shifted stretch
import json,glob,sys,math,statistics as st
W=7
for s in open(sys.argv[1]).read().split():
    for f in sorted(glob.glob(f'books/{s}/work/chapter-*.json')):
        n=f.split('/')[-1]
        try: D=json.load(open(f'retranslate/{s}/{n}'))
        except FileNotFoundError: continue
        T=D['paras']; E=[' '.join(x['en'] for x in p).strip() for p in json.load(open(f))['paras']]
        e=[math.log(len(x)+8) for x in E]; t=[math.log(len(T.get(str(i+1),''))+8) for i in range(len(E))]; N=len(e); hit=set()
        for a in range(N-W+1):
            def r(o):
                P=[(e[i+o],t[i]) for i in range(a,a+W) if 0<=i+o<N]
                if len(P)<W-1: return 9
                d=[y-x for x,y in P]; m=.12; return sum(abs(v-m) for v in d)/len(d)
            z=r(0)
            if z>.38 and min(r(o) for o in(-3,-2,-1,1,2,3))<z*.5: hit|=set(range(a+1,a+W+1))
        if hit: print(len(hit),s,int(n[8:-5]),f'of {N}',D.get('model'),sorted(hit)[0],'-',sorted(hit)[-1])
