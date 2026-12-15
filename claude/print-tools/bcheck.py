import json,re,sys
WEBF,BOOK=sys.argv[1],sys.argv[2]
W={}
for e in json.load(open(WEBF)):
    if 'verseNumber' in e and 'value' in e:
        k=f"{e['chapterNumber']}:{e['verseNumber']}"; W[k]=W.get(k,'')+' '+e['value']
d=json.load(open('/home/claude/the-covenant/fsb-content.json'))
bk=[b for t in d['testaments'] for b in t['books'] if b['name']==BOOK][0]
STOP=set('the and that this with from they them their your you have will shall into unto there were what when which said says because for not are his him was who all but out has had then been also upon over before those these its it’s don’t won’t can’t whom yourselves yourself himself any every one ones made make'.split())
def cw(t):
    out=set()
    for w in re.findall(r"[A-Za-z’']+",t.lower()):
        w=w.strip("’'")
        if len(w)>3 and w not in STOP: out.add(w[:5])
    return out
for ch in bk['chapters']:
    c=ch['number']; P=ch['paragraphs']; M=ch['verses']
    for i in range(len(M)-1):
        (p1,o1,v1),(p2,o2,v2)=M[i],M[i+1]
        endp,endo=(M[i+2][0],M[i+2][1]) if i+2<len(M) else (len(P)-1,len(P[-1]))
        pi,off=p1,o1; seg=''; cut=None
        while True:
            if ch['kinds'][pi]!='heading':
                stop=endo if pi==endp else len(P[pi])
                if pi==p2: cut=len(seg)+(o2-off)
                seg+=P[pi][off:stop]+' '
            if pi>=endp: break
            pi+=1; off=0
        if cut is None: continue
        a=cw(W.get(f'{c}:{v1}','')); b=cw(W.get(f'{c}:{v2}',''))
        cuts=[0]+[m.end() for m in re.finditer(r'[.;:!?,”"]\s+',seg)]
        def score(k): return len(cw(seg[:k])&a)+len(cw(seg[k:])&b)
        cur=score(cut); best=max(cuts,key=score)
        if score(best)-cur>=1 and best!=cut:
            print(f'{c}:{v2} gain {score(best)-cur}\n  NOW : …{seg[max(0,cut-60):cut]}‖{seg[cut:cut+60]}…\n  BEST: …{seg[max(0,best-60):best]}‖{seg[best:best+60]}…\n  WEB{v2}: {W.get(f"{c}:{v2}","").strip()[:90]}')
