# mkhand.py: turn every Vol. 1 note list into BOOK.hand.json (with the list's own ref) in /home/claude/print/
import json,re,os,sys
R='/home/user/the-covenant'
d=json.load(open(R+'/fsb-content.json'))
books=[b for t in d['testaments'] if t['name']!='Apocrypha' for b in t['books']]
def lf(name):
    k={'Song of Songs':'song'}.get(name,name.lower().replace(' ',''))
    for p in (f'{R}/claude/print-notes-{k}.json',f'/home/claude/docs/pn/{k}.json'):
        if os.path.exists(p): return p
    sys.exit('no list for '+name)
CUT=os.environ.get('CUT')=='1'
CF=json.load(open('/home/claude/print/vol/cutfirst.json')) if CUT else {}
def key(ref):
    ref=re.sub(r'^vv?\.\s*','',ref.strip())
    m=re.match(r'^(?:(\d+):)?(\d+)',ref); return (m.group(1) or '1',int(m.group(2)))
tot=0; bad=[]; ncut=0; miss=[]
for b in books:
    L=json.load(open(lf(b['name'])))
    chs={str(c['number']):{v for _,_,v in c['verses']} for c in b['chapters']}
    k0={'Song of Songs':'song'}.get(b['name'],b['name'].lower().replace(' ',''))
    cuts=[key(r) for dk,v in CF.items() if re.sub(r'-\d+-\d+$','',dk)==k0 for r in v]
    have=[key(r) for r,*_ in L]
    for c_ in cuts:
        if have.count(c_)!=1: miss.append((b['name'],c_,have.count(c_)))
    out={}
    for ref,cat,lem,txt in L:
        if key(ref) in cuts: ncut+=1; tot-=1; continue
        m=re.match(r'^(?:(\d+):)?(\d+)',ref)
        c=m.group(1) or '1'; v=int(m.group(2))
        if c not in chs or v not in chs[c]: bad.append((b['name'],ref))
        out.setdefault(c,[]).append({'v':v,'ref':ref,'orig':lem,'why':txt})
    for c in out: out[c].sort(key=lambda x:x['v'])
    json.dump(out,open(f"/home/claude/print/{b['name']}.hand{'_cf' if CUT else ''}.json",'w'),ensure_ascii=False)
    tot+=len(L)
print('books',len(books),'notes',tot,'cut',ncut,'bad refs',bad,'unmatched cut-first',miss)
json.dump([b['name'] for b in books],open('books.json','w'))
