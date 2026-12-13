# mkvol_chrono.py IN.pdf OUT.pdf PLAN.json : running heads and page numbers for the chronological volume
# (build_chrono.js). Each part title carries a hidden "PT<n>" mark, each passage heading "BK<k>" and each chapter
# its number. The head names the book and chapters on the page: "GENESIS 50 – JOB 1–3". A page that opens a part
# has no head, only its number. Adapted from print-tools/mkvol2.py.
import sys, json, re, subprocess, html, io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
IN, OUT, PLAN = sys.argv[1], sys.argv[2], sys.argv[3]
pdfmetrics.registerFont(TTFont('HF', '/root/.fonts/gelasio-static/Gelasio-Regular.ttf')); face = pdfmetrics.getFont('HF').face
TW = (7 - 0.875 - 0.5) * 72; SIZE = 7.5
plan = json.load(open(PLAN))
books = [ps['book'] for part in plan['parts'] for ps in part['passages']]
firstch = [ps['chapters'][0]['c'] for part in plan['parts'] for ps in part['passages']]
D = json.load(open('/home/user/fireside-bible/fsb-content.json'))
ONECH = {b['name'] for t in D['testaments'] for b in t['books'] if len(b['chapters']) == 1}
x = subprocess.run(['pdftotext', '-bbox', IN, '-'], capture_output=True, text=True).stdout
pages = []
for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', x, re.S):
    W = float(pm.group(1)); words = []
    for w in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', pm.group(3)):
        a, b_, c, d = map(float, w.groups()[:4]); words.append((a, b_, c, d, html.unescape(w.group(5))))
    pages.append((W, words))
bk = None; ch = None; info = []
for W, words in pages:
    mark = [w for w in words if w[4] == 'HEADMARK']
    hb = (mark[0][3] if mark else 35) + 4
    body = [w for w in words if w[1] >= hb and w[1] < 640]
    mid = (mark[0][0] + TW / 2) if mark else W / 2
    order = sorted(body, key=lambda w: (w[0] >= mid - 5, w[1], w[0]))
    # a part title spans both columns at the top of its page: read it first
    pt = [w for w in body if w[3] - w[1] < 2.5 and re.fullmatch(r'PT\d+', w[4])]
    if pt: order = pt + [w for w in order if w not in pt]
    segs = [[bk, ch, ch]] if bk and ch else []; first = None
    for w in order:
        tiny = w[3] - w[1] < 2.5
        if tiny and re.fullmatch(r'PT\d+', w[4]):
            if first is None: first = 'part'
        elif tiny and re.fullmatch(r'BK\d+', w[4]):
            k = int(w[4][2:]); bk = books[k]; ch = firstch[k]   # the chapter mark that follows can fall out of the text layer
            if first is None: first = 'text'; segs = []
            segs.append([bk, ch, ch])
        elif tiny and w[4].isdigit():
            ch = int(w[4])
            if segs: segs[-1][2] = ch
        elif not tiny and first is None: first = 'text'
    segs = [s for s in segs if s[0] and s[1] is not None]
    # the same book twice in a row on one page (Genesis 1-11, then later chapters) reads as one run
    merged = []
    for s in segs:
        if merged and merged[-1][0] == s[0] and merged[-1][2] <= s[1] <= merged[-1][2] + 1: merged[-1][2] = max(merged[-1][2], s[2])
        else: merged.append(list(s))
    info.append((mark[0] if mark else None, first, merged))
def lab(s):
    b, a, z = s
    if b in ONECH: return b.upper()
    if b == 'Psalms' and a == z: b = 'Psalm'
    return b.upper() + ' ' + (str(a) if a == z else f'{a}–{z}')
wtr = PdfWriter(clone_from=IN); heads = []
for i, (pg, (mk, first, segs)) in enumerate(zip(wtr.pages, info)):
    n = i + 1
    if not mk: continue
    H = float(pg.mediabox.height); W = float(pg.mediabox.width)
    base = H - (mk[1] + face.ascent / 1000 * SIZE); left = mk[0]; right = left + TW
    parts_ = []
    for s in segs:   # the Gospels trade places often: name each book and chapter once
        if lab(s) not in parts_: parts_.append(lab(s))
    # a page with many short psalms: keep the first and last so the head fits the line
    while len(parts_) > 2 and pdfmetrics.stringWidth(' – '.join(parts_), 'HF', SIZE) + 0.8 * len(' – '.join(parts_)) > TW - 60:
        parts_ = parts_[:1] + parts_[2:]
    label = '' if first == 'part' else ' – '.join(parts_)
    heads.append((n, label))
    b2 = io.BytesIO(); cv = canvas.Canvas(b2, pagesize=(W, H), initialFontName='HF', initialFontSize=SIZE)
    def put(t, xx, align, color, cs=0):
        cv.setFillColorRGB(*[int(color[k:k + 2], 16) / 255 for k in (0, 2, 4)])
        to = cv.beginText(); to.setFont('HF', SIZE); to.setCharSpace(cs)
        wdt = pdfmetrics.stringWidth(t, 'HF', SIZE) + cs * (len(t) - 1)
        to.setTextOrigin(xx - wdt if align == 'r' else xx, base); to.textOut(t); to.setCharSpace(0); cv.drawText(to)
    if n % 2 == 0: put(str(n), left, 'l', '2C1A0E'); label and put(label, right, 'r', '5C3A1E', 0.8)
    else: label and put(label, left, 'l', '5C3A1E', 0.8); put(str(n), right, 'r', '2C1A0E')
    cv.save(); b2.seek(0); pg.merge_page(PdfReader(b2).pages[0])
wtr.write(OUT)
json.dump(heads, open(OUT + '.heads.json', 'w'), ensure_ascii=False)
print('pages', len(pages), 'heads', sum(1 for h in heads if h[1]), 'part pages', sum(1 for h in heads if not h[1]))
