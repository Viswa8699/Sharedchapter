import sys,json,glob,os
sys.path.insert(0,'pipeline'); os.environ.setdefault('GEMINI_API_KEY','x'); sys.argv,A=sys.argv[:1],sys.argv
from gemma_translate import doubles,slipped
from multiprocessing import Pool
def one(s):
    o=[]
    for f in sorted(glob.glob(f'books/{s}/work/chapter-*.json')):
        n=f.split('/')[-1]
        if not os.path.exists(f'retranslate/{s}/{n}'): continue
        D=json.load(open(f'retranslate/{s}/{n}')); T={int(k):v for k,v in D['paras'].items() if v}
        E={i:' '.join(x['en'] for x in p).strip() for i,p in enumerate(json.load(open(f))['paras'],1)}
        d=slipped(E,{i:v for i,v in T.items() if i in E})
        if d: o.append((s,n,len(E),D.get('model'),d))
    return o
with Pool(4) as p:
    for r in p.imap_unordered(one,open(A[1]).read().split()):
        for s,n,k,m,d in r: print(s,n,k,m,len(d),d[:9])
