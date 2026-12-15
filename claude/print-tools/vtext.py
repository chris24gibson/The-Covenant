import json,sys
d=json.load(open('/home/claude/the-covenant/fsb-content.json'))
bk=[b for t in d['testaments'] for b in t['books'] if b['name']==sys.argv[1]][0]
V={}
for ch in bk['chapters']:
    P=ch['paragraphs'];M=ch['verses']
    for i,(pi,off,v) in enumerate(M):
        if i+1<len(M) and M[i+1][0]==pi: end=M[i+1][1]; t=P[pi][off:end]
        else:
            t=P[pi][off:]
            j=pi+1; stop=M[i+1][0] if i+1<len(M) else len(P)
            while j<stop:
                if ch['kinds'][j]!='heading': t+=' / '+P[j]
                j+=1
            if i+1<len(M):
                t+=' / '+P[M[i+1][0]][:M[i+1][1]] if M[i+1][1]>0 else ''
        V[f"{ch['number']}:{v}"]=t.strip()
json.dump(V,open(f'/home/claude/print/{sys.argv[1]}.vt.json','w'),ensure_ascii=False)
