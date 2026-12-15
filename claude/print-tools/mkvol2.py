# mkvol2.py IN.pdf OUT.pdf [books.json] : running heads and page numbers for a run-on volume built as one PDF
# (build.js VOL). Each book's title carries a hidden "BK<n>" mark and each chapter a hidden chapter number.
# A page where two books meet gets both: "RUTH 4 – OBADIAH". No head on a page whose first text is a book title.
import sys,json,re,subprocess,html,io
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
IN,OUT=sys.argv[1],sys.argv[2]; BL=sys.argv[3] if len(sys.argv)>3 else 'books.json'
pdfmetrics.registerFont(TTFont('HF','/root/.fonts/gelasio-static/Gelasio-Regular.ttf')); face=pdfmetrics.getFont('HF').face
TW=(7-0.875-0.5)*72; SIZE=7.5
books=json.load(open(BL))
D=json.load(open('/home/user/the-covenant/fsb-content.json'))
ONECH={b['name'] for t in D['testaments'] for b in t['books'] if len(b['chapters'])==1}
x=subprocess.run(['pdftotext','-bbox',IN,'-'],capture_output=True,text=True).stdout
pages=[]
for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>',x,re.S):
    W=float(pm.group(1)); words=[]
    for w in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',pm.group(3)):
        a,b_,c,d=map(float,w.groups()[:4]); words.append((a,b_,c,d,html.unescape(w.group(5))))
    pages.append((W,words))
bk=None; ch=None; info=[]
for W,words in pages:
    mark=[w for w in words if w[4]=='HEADMARK']
    hb=(mark[0][3] if mark else 35)+4
    body=[w for w in words if w[1]>=hb and w[1]<640]
    mid=(mark[0][0]+TW/2) if mark else W/2
    order=sorted(body,key=lambda w:(w[0]>=mid-5,w[1],w[0]))
    segs=[[bk,ch,ch]] if bk else []; first=None
    for w in order:
        tiny=w[3]-w[1]<2.5
        if tiny and re.fullmatch(r'BK\d+',w[4]):
            bk=books[int(w[4][2:])]; ch=None
            if first is None: first='title'; segs=[]
            segs.append([bk,None,None])
        elif tiny and w[4].isdigit():
            ch=int(w[4])
            if segs: 
                if segs[-1][1] is None or first is None: segs[-1][1]=ch if segs[-1][1] is None or first is None else segs[-1][1]
                segs[-1][2]=ch
        elif not tiny and first is None: first='text'
    segs=[s for s in segs if s[0]]
    info.append((mark[0] if mark else None,first,segs))
def lab(s):
    b,a,z=s
    if b in ONECH or a is None: return b.upper()
    return b.upper()+' '+(str(a) if a==z else f'{a}–{z}')
wtr=PdfWriter(clone_from=IN); heads=[]
for i,(pg,(mk,first,segs)) in enumerate(zip(wtr.pages,info)):
    n=i+1
    if not mk or first=='title' or not segs: heads.append((n,'')); 
    if not mk: continue
    H=float(pg.mediabox.height); W=float(pg.mediabox.width)
    base=H-(mk[1]+face.ascent/1000*SIZE); left=mk[0]; right=left+TW
    label='' if (first=='title' or not segs) else ' – '.join(lab(s) for s in segs)
    if label: heads.append((n,label))
    b2=io.BytesIO(); cv=canvas.Canvas(b2,pagesize=(W,H),initialFontName='HF',initialFontSize=SIZE)
    def put(t,xx,align,color,cs=0):
        cv.setFillColorRGB(*[int(color[k:k+2],16)/255 for k in (0,2,4)])
        to=cv.beginText(); to.setFont('HF',SIZE); to.setCharSpace(cs)
        wdt=pdfmetrics.stringWidth(t,'HF',SIZE)+cs*(len(t)-1)
        to.setTextOrigin(xx-wdt if align=='r' else xx,base); to.textOut(t); cv.drawText(to)
    if n%2==0: put(str(n),left,'l','2C1A0E'); label and put(label,right,'r','5C3A1E',0.8)
    else: label and put(label,left,'l','5C3A1E',0.8); put(str(n),right,'r','2C1A0E')
    cv.save(); b2.seek(0); pg.merge_page(PdfReader(b2).pages[0])
wtr.write(OUT)
json.dump([h for h in heads if h[1]],open('heads2.json','w'))
print('pages',len(pages),'heads',sum(1 for h in heads if h[1]))
