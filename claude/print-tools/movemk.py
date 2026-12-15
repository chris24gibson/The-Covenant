import json,re,sys
F='/home/claude/the-covenant/fsb-content.json'
d=json.load(open(F))
bk=[b for t in d['testaments'] for b in t['books'] if b['name']==sys.argv[1]][0]
moves=json.load(open(sys.argv[2]))
for mv in moves:
    c,v,anc=mv[:3]; only=mv[3] if len(mv)>3 else None   # optional 4th item: paragraph index, when the anchor repeats
    ch=bk['chapters'][c-1]; P=ch['paragraphs']; M=ch['verses']
    i=[k for k,m in enumerate(M) if m[2]==v][0]
    lo=M[i-1][0]; hi=M[i+1][0] if i+1<len(M) else len(P)-1
    hits=[(pi,P[pi].find(anc)) for pi in range(lo,hi+1) if ch['kinds'][pi]!='heading' and anc in P[pi] and only in (None,pi)]
    assert len(hits)==1 and P[hits[0][0]].count(anc)==1,(c,v,anc,hits)
    pi,off=hits[0]; old=M[i][:]; M[i]=[pi,off,v]
    print(c,v,old,'->',M[i])
for ch in bk['chapters']:
    P=ch['paragraphs'];K=ch['kinds'];M=ch['verses']
    assert [m[2] for m in M]==sorted(m[2] for m in M)
    assert [(m[0],m[1]) for m in M]==sorted((m[0],m[1]) for m in M),ch['number']
    for pi,off,v in M:
        assert K[pi]!='heading'
        assert off==0 or P[pi][off-1]==' ',(ch['number'],v)
    for pi,(p,k) in enumerate(zip(P,K)):
        if k=='heading':
            m=re.search(r'·\s*(?:(\d+):)?(\d+)',p)
            if m and int(m.group(1) or ch['number'])==ch['number']:
                nxt=[x for x in M if x[0]>pi][0]
                assert nxt[2]==int(m.group(2)) and nxt[1]==0,(ch['number'],p,nxt)
open(F,'w').write(json.dumps(d,ensure_ascii=False,indent=1))
print('ok')
