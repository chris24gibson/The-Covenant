# cutfirst.py: collect each book's cut-first refs from the notes docs, check them against the print-note lists,
# and write cutfirst.json {book_file_key: [ref,...]} for mkhand.py's CUT mode.
import json,re,glob,os
R='/home/user/the-covenant/claude/'
cut={}
for f in sorted(glob.glob(R+'notes-vol1-*.md')):
    key=os.path.basename(f)[11:-3]; s=open(f).read()
    m=re.search(r'Cut-first set:\s*(?:\d+\*\*\s*\(([^)]*)\)|([^*]*)\*\*)',s)
    if not m: continue
    refs=(m.group(1) or m.group(2) or '').strip().rstrip('.')
    if refs.lower().startswith('none'): continue
    cut[key]=[r.strip() for r in refs.split(',') if r.strip()]
# early docs live only in the claude.ai project
cut['joshua']=['3:10','17:15','22:22','23:14','24:29']
cut['judges']=['6:24','9:45','13:2','17:1','20:28']
cut['ruth']=['2:20']
json.dump(cut,open('cutfirst.json','w'),indent=0,ensure_ascii=False)
print(sum(len(v) for v in cut.values()),'cut-first refs in',len(cut),'docs')
for k,v in cut.items(): print(k,v)
