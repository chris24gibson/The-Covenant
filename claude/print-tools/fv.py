import json,sys
d=json.load(open('/home/claude/the-covenant/fsb-content.json'))
B={b['name']:b for t in d['testaments'] for b in t['books']}
def verse(bk,c,v):
    ch=bk['chapters'][c-1]; P=ch['paragraphs']; M=ch['verses']
    i=[k for k,m in enumerate(M) if m[2]==v]
    if not i: return None
    i=i[0]; pi,off,_=M[i]
    if i+1<len(M) and M[i+1][0]==pi: return P[pi][off:M[i+1][1]].strip()
    t=P[pi][off:]; j=pi+1; stop=M[i+1][0] if i+1<len(M) else len(P)
    while j<stop:
        if ch['kinds'][j]!='heading': t+=' / '+P[j]
        j+=1
    if i+1<len(M) and M[i+1][1]>0: t+=' / '+P[M[i+1][0]][:M[i+1][1]]
    return t.strip()
for a in sys.argv[1:]:
    bn,cv=a.rsplit(' ',1); c,v=map(int,cv.split(':'))
    print(f'{a}: {verse(B[bn],c,v)}')
