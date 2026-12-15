# mkvol.py SRCDIR OUT.pdf : join the book PDFs into one volume with running heads and continuous page numbers.
# Each book was laid out with its own p.1 as a right-hand page; where a book now starts on a left-hand page,
# its pages are shifted sideways so the mirrored margins still fall on the right side.
import sys,json,re,subprocess,html,io
from pypdf import PdfReader,PdfWriter,Transformation
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
SRC,OUT=sys.argv[1],sys.argv[2]
MI,MO=1260/20,720/20; SHIFT=MI-MO          # inside minus outside margin, in pt
pdfmetrics.registerFont(TTFont('HF','/root/.fonts/gelasio-static/Gelasio-Regular.ttf')); face=pdfmetrics.getFont('HF').face
TW=(7-0.875-0.5)*72; SIZE=7.5
books=json.load(open('books.json'))
D=json.load(open('/home/user/the-covenant/fsb-content.json'))
ONECH={b['name'] for t in D['testaments'] for b in t['books'] if len(b['chapters'])==1}
tmp=PdfWriter(); owner=[]
for b in books:
    r=PdfReader(f'{SRC}/{b}_test.pdf'); start=len(tmp.pages)
    for j,p in enumerate(r.pages):
        tmp.add_page(p); g=len(tmp.pages)          # global page number
        if (g%2)!=((j+1)%2):                       # parity flipped: odd local laid out as right page
            tmp.pages[-1].add_transformation(Transformation().translate(tx=-SHIFT if (j+1)%2 else SHIFT,ty=0))
        owner.append((b,j))
buf=io.BytesIO(); tmp.write(buf); buf.seek(0); open('/tmp/vol_raw.pdf','wb').write(buf.getvalue())
x=subprocess.run(['pdftotext','-bbox','/tmp/vol_raw.pdf','-'],capture_output=True,text=True).stdout
pages=[]
for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>',x,re.S):
    W=float(pm.group(1)); words=[]
    for w in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',pm.group(3)):
        a,b_,c,d=map(float,w.groups()[:4]); words.append((a,b_,c,d,html.unescape(w.group(5))))
    pages.append((W,words))
assert len(pages)==len(owner)
cur=None; info=[]
for (W,words),(bk,j) in zip(pages,owner):
    if j==0: cur=None
    mark=[w for w in words if w[4]=='HEADMARK']
    hb=(mark[0][3] if mark else 35)+4
    body=[w for w in words if w[1]>=hb]
    mid=(mark[0][0]+TW/2) if mark else W/2
    marks=sorted([w for w in body if w[3]-w[1]<2.5 and w[4].isdigit()],key=lambda w:(w[0]>=mid,w[1]))
    text=sorted([w for w in body if not (w[3]-w[1]<2.5)],key=lambda w:(w[0]>=mid,w[1]))
    top=cur
    if marks and text and (marks[0][0]>=mid)==(text[0][0]>=mid) and marks[0][1]<=text[0][1]: top=int(marks[0][4])
    if marks: cur=int(marks[-1][4])
    info.append((mark[0] if mark else None,top,cur))
wtr=PdfWriter(clone_from='/tmp/vol_raw.pdf'); heads=[]
for i,(pg,(mk,top,bot),(bk,j)) in enumerate(zip(wtr.pages,info,owner)):
    n=i+1
    if mk and j>0:
        H=float(pg.mediabox.height); W=float(pg.mediabox.width)
        base=H-(mk[1]+face.ascent/1000*SIZE)
        left=mk[0]; right=left+TW
        label=bk.upper()+' '+(str(top) if top==bot or top is None else f'{top}–{bot}')
        if bk in ONECH: label=bk.upper()
        heads.append((n,label))
        b2=io.BytesIO(); cv=canvas.Canvas(b2,pagesize=(W,H),initialFontName='HF',initialFontSize=SIZE)
        def put(t,xx,align,color,cs=0):
            cv.setFillColorRGB(*[int(color[k:k+2],16)/255 for k in (0,2,4)])
            to=cv.beginText(); to.setFont('HF',SIZE); to.setCharSpace(cs)
            wdt=pdfmetrics.stringWidth(t,'HF',SIZE)+cs*(len(t)-1)
            to.setTextOrigin(xx-wdt if align=='r' else xx,base); to.textOut(t); cv.drawText(to)
        if n%2==0: put(str(n),left,'l','2C1A0E'); put(label,right,'r','5C3A1E',0.8)
        else: put(label,left,'l','5C3A1E',0.8); put(str(n),right,'r','2C1A0E')
        cv.save(); b2.seek(0); pg.merge_page(PdfReader(b2).pages[0])
wtr.write(OUT)
json.dump(heads,open('heads.json','w'))
print('pages',len(owner),'heads',len(heads))
