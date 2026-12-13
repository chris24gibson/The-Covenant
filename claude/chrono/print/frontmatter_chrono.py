# frontmatter_chrono.py BODY.pdf OUT.pdf PLAN.json
# The KDP front matter for the chronological edition, put ahead of the finished body PDF (the output of
# mkvol_chrono.py). Adapted from print-tools/frontmatter.py: the contents list the parts, and a finding list
# gives the pages where each book's passages begin. The body keeps its own page numbers (1, 2, 3 ...); the front matter
# is numbered in roman (i, ii ...) and always has an even page count, so page 1 stays on a right-hand page.
# The contents page reads each book's first page from the hidden "BK<n>" title marks in the body.
# Wording that only Pop can supply is set in FM below; bracketed text there is a placeholder.
import sys, re, json, subprocess, io, html
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import ContentStream
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import Paragraph, Frame
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT

BODY, OUT, PLANF = sys.argv[1], sys.argv[2], sys.argv[3]
VOL = 'C'
REPO = '/home/user/fireside-bible'
PLAN = json.load(open(PLANF))
FD = '/root/.fonts/gelasio-static/'
for n, f in (('G', 'Regular'), ('GB', 'Bold'), ('GI', 'Italic')):
    pdfmetrics.registerFont(TTFont(n, FD + f'Gelasio-{f}.ttf'))
addMapping('G', 0, 0, 'G'); addMapping('G', 1, 0, 'GB'); addMapping('G', 0, 1, 'GI'); addMapping('G', 1, 1, 'GB')

GOLD, BROWN, DARK, BODYC = '9B7B52', '5C3A1E', '2C1A0E', '1A1A1A'
W, H = 7 * inch, 10 * inch
# KDP wants an inside margin of at least 0.875" for 701-828 pages. The body is laid out at 0.875" inside, 0.5" outside,
# and justified lines can poke about 0.01" into that, which KDP rejected (Dec 5). So every page is moved 0.1" toward
# the outside edge: 0.975" inside, 0.4" outside (KDP minimum 0.25"). The text block keeps its width, so nothing reflows.
GUTTER_EXTRA = 0.1 * inch
MI, MO, MT, MB = 0.875 * inch + GUTTER_EXTRA, 0.5 * inch - GUTTER_EXTRA, 0.75 * inch, 0.75 * inch
TW = W - MI - MO
rgb = lambda c: tuple(int(c[k:k + 2], 16) / 255 for k in (0, 2, 4))

# ---- wording ---------------------------------------------------------------------------------
TAGLINE = 'The Bible in Narrative Present Tense'   # the title's subtitle (Pop, Dec 12: "The Covenant: The Bible in Narrative Present Tense")
FM = {'volume': 'The Chronological Edition', 'sub': ['The Old and New Testaments', 'in the Order of Events'],
      'isbn': 'ISBN [to come: Chronological Edition]', 'apocrypha_para': False, 'abbrev': False}
ABOUT = [
    'This edition sets the whole of *The Covenant* in the order its events happened. The psalms stand beside '
    'the stories they grew out of, and the prophets beside the kings they spoke to. The four Gospels are woven into '
    'one account, with each Gospel’s telling of an event set together, and Paul’s letters stand where the book of '
    'Acts shows him writing them.',
    'Nothing has been added and nothing left out. Every verse of the sixty-six books appears once, in the words of '
    '*The Covenant*, and each passage opens with a heading that names its book and chapter. The running head at '
    'the top of each page names the books and chapters on that page, and the list that follows the contents gives '
    'the pages where each book’s passages begin.',
    'Where the order of events is uncertain, the arrangement follows one reasonable view among several. It is a way '
    'of reading the Bible straight through as one story, not a claim to settle every date.',
]
COPYRIGHT = [
    'Copyright © 2026 Christopher Gibson. All rights reserved.',
    '',
    '*The Covenant* is a paraphrase built on the World English Bible, which is in the public domain.',
    '',
    FM['isbn'],
]
ABBREV = [
    ('KJV', 'King James Version (1611)'),
    ('LXX', 'the Septuagint, the ancient Greek translation of the Old Testament'),
    ('NA28', 'Nestle–Aland, <i>Novum Testamentum Graece</i>, 28th edition'),
    ('P46, P66 …', 'early papyrus copies of the New Testament, by their standard numbers'),
    ('RSV', 'Revised Standard Version'),
    ('WEB', 'World English Bible'),
    ('YHWH', 'the divine name'),
    ('v., vv.', 'verse, verses'),
]
NOTES_HOWTO = ('The notes stand at the foot of the page. Each note opens with the chapter and verse it belongs to; '
               'there are no marks in the text itself, so the page reads clean.')

# ---- part and passage start pages from the body ----------------------------------------------
D = json.load(open(f'{REPO}/fsb-content.json'))
TEST = {b['name']: t['name'] for t in D['testaments'] for b in t['books']}
CANON = [b['name'] for t in D['testaments'] if t['name'] != 'Apocrypha' for b in t['books']]
passages = [ps for part in PLAN['parts'] for ps in part['passages']]
x = subprocess.run(['pdftotext', '-bbox', BODY, '-'], capture_output=True, text=True).stdout
pstart, qstart = {}, {}
for n, pm in enumerate(re.finditer(r'<page width="[\d.]+" height="[\d.]+">(.*?)</page>', x, re.S), 1):
    for w in re.finditer(r'>(PT|BK)(\d+)</word>', pm.group(1)):
        (pstart if w.group(1) == 'PT' else qstart).setdefault(int(w.group(2)), n)
assert len(pstart) == len(PLAN['parts']) and len(qstart) == len(passages), 'a part or passage has no start page'
finds = {}   # book -> the pages where its passages begin, in page order
for k, ps in enumerate(passages):
    finds.setdefault(ps['book'], [])
    if qstart[k] not in finds[ps['book']]: finds[ps['book']].append(qstart[k])

# ---- the note on the translation, from the repo README ---------------------------------------
md = open(f'{REPO}/README.md', encoding='utf-8').read().strip().split('\n')
title = md[0].lstrip('# ').strip()
paras = [p.strip() for p in '\n'.join(md[1:]).split('\n\n') if p.strip()]
if not FM['apocrypha_para']:
    paras = [p for p in paras if not p.startswith('Between the Testaments stands')]
def mdi(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    return re.sub(r'\*(.+?)\*', r'<i>\1</i>', s)

# ---- drawing helpers -------------------------------------------------------------------------
buf = io.BytesIO(); cv = canvas.Canvas(buf, pagesize=(W, H), initialFontName='G', initialFontSize=10); cv.setTitle('The Covenant: The Bible in Narrative Present Tense')
pageno = [0]
def roman(n):
    out = ''
    for v, s in ((10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i')):
        while n >= v: out += s; n -= v
    return out
def left():  # left edge of the text block on this page (mirrored margins)
    return MI if (pageno[0] + 1) % 2 == 1 else MO
def text(t, y, font='G', size=10, color=DARK, align='c', cs=0):
    cv.setFillColorRGB(*rgb(color)); w = pdfmetrics.stringWidth(t, font, size) + cs * (len(t) - 1)
    x0 = left() + (TW - w) / 2 if align == 'c' else left()
    to = cv.beginText(); to.setFont(font, size); to.setCharSpace(cs); to.setTextOrigin(x0, y); to.textOut(t); to.setCharSpace(0); cv.drawText(to)  # reset Tc, which persists
def rule(y, w=1.2 * inch, color=GOLD, lw=0.75):
    cv.setStrokeColorRGB(*rgb(color)); cv.setLineWidth(lw); cx = left() + TW / 2; cv.line(cx - w / 2, y, cx + w / 2, y)
def endpage(number=True):
    pageno[0] += 1
    if number:
        n = roman(pageno[0]); cv.setFillColorRGB(*rgb(DARK)); cv.setFont('G', 7.5)
        cx = (MI if pageno[0] % 2 == 1 else MO) + TW / 2
        cv.drawCentredString(cx, MB - 22, n)
    cv.showPage()
def heading(t, y):
    text(t.upper(), y, 'GB', 13, DARK, cs=1.2); rule(y - 12)
def flow(ps, y_top, y_bot=None):
    """Lay out paragraphs in the text block from y_top down; returns what did not fit."""
    fr = Frame(left(), y_bot if y_bot is not None else MB, TW, y_top - (y_bot if y_bot is not None else MB), 0, 0, 0, 0, showBoundary=0)
    rest = list(ps); fr.addFromList(rest, cv); return rest

# ---- i: half title ---------------------------------------------------------------------------
text('THE COVENANT', H - 3.2 * inch, 'GB', 15, DARK, cs=2)
endpage(False)
endpage(False)  # ii: blank
# ---- iii: title page -------------------------------------------------------------------------
y = H - 2.6 * inch
text('THE', y + 34, 'G', 13, BROWN, cs=3)
text('COVENANT', y, 'GB', 28, DARK, cs=2.5)
rule(y - 22, 1.6 * inch)
text(TAGLINE, y - 48, 'G', 12, DARK, cs=0.3)
text(FM['volume'], y - 92, 'GI', 15, BROWN)  # the chronological edition
for i, s in enumerate(FM['sub']):
    text(s, y - 132 - i * 20, 'G', 12, DARK)
endpage(False)
# ---- iv: copyright ---------------------------------------------------------------------------
cst = ParagraphStyle('c', fontName='G', fontSize=8, leading=11, textColor='#' + BODYC, alignment=TA_LEFT)
cps = [Paragraph('<i>The Covenant: ' + TAGLINE + '</i>, ' + FM['volume'] + ': ' + ' '.join(FM['sub']), cst), Paragraph('&nbsp;', cst)]
cps += [Paragraph(mdi(l) if l else '&nbsp;', cst) for l in COPYRIGHT]
hgt = sum(p.wrap(TW, H)[1] for p in cps)
flow(cps, MB + hgt + 4, MB)
endpage(False)
# ---- contents: the parts, under the testament each opens in -------------------------------------
ORD = ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen',
       'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen', 'Twenty', 'Twenty-One', 'Twenty-Two',
       'Twenty-Three', 'Twenty-Four', 'Twenty-Five', 'Twenty-Six']
heading('Contents', H - MT - 14)
groups = []
for pi, part in enumerate(PLAN['parts']):
    t = TEST[part['passages'][0]['book']]
    if not groups or groups[-1][0] != t: groups.append((t, []))
    groups[-1][1].append(pi)
colw = TW * 0.72; x0 = left() + (TW - colw) / 2; LEAD = 13.2; SZ = 9.2; yy = H - MT - 52
def dots(a, z, y_):
    cv.setFillColorRGB(*rgb(GOLD)); d = a + (4 - a % 4)
    while d < z: cv.circle(d, y_ + 1.6, 0.35, stroke=0, fill=1); d += 4
for t, pis in groups:
    cv.setFillColorRGB(*rgb(BROWN))
    to = cv.beginText(); to.setFont('GB', 7.5); to.setCharSpace(0.8); to.setTextOrigin(x0, yy); to.textOut(t.upper()); to.setCharSpace(0); cv.drawText(to)
    yy -= LEAD * 1.4
    for pi in pis:
        num = f'{pi + 1}.'; ttl = PLAN['parts'][pi]['title']
        cv.setFillColorRGB(*rgb(GOLD)); cv.setFont('GB', SZ); cv.drawRightString(x0 + 14, yy, num)
        cv.setFillColorRGB(*rgb(BODYC)); cv.setFont('G', SZ); cv.drawString(x0 + 20, yy, ttl)
        pn = str(pstart[pi]); cv.setFillColorRGB(*rgb(DARK)); cv.drawRightString(x0 + colw, yy, pn)
        dots(x0 + 20 + pdfmetrics.stringWidth(ttl, 'G', SZ) + 4, x0 + colw - pdfmetrics.stringWidth(pn, 'G', SZ) - 4, yy)
        yy -= LEAD
    yy -= LEAD * 0.9
assert yy > MB, 'contents overflow'
endpage()
# ---- finding a book: where each book's passages begin ----------------------------------------
if pageno[0] % 2 == 1: endpage(False)
heading('Finding a Book', H - MT - 14)
fst = ParagraphStyle('f', fontName='G', fontSize=8, leading=10, textColor='#' + BODYC, alignment=TA_LEFT,
                     leftIndent=10, firstLineIndent=-10, spaceAfter=1.4)
fhd = ParagraphStyle('fh', parent=fst, fontName='GB', fontSize=7, textColor='#' + BROWN, leftIndent=0, firstLineIndent=0,
                     spaceBefore=4, spaceAfter=3)
intro = ParagraphStyle('fi', fontName='G', fontSize=8.6, leading=11.6, textColor='#' + BODYC, alignment=TA_JUSTIFY)
items = []
cur = None
for b in CANON:
    if TEST[b] != cur:
        cur = TEST[b]; items.append(Paragraph(cur.upper(), fhd))
    items.append(Paragraph(f'<b>{html.escape(b)}</b>&nbsp;&nbsp;' + ', '.join(str(p) for p in finds[b]), fst))
ip = Paragraph('The pages where each book’s passages begin. A book read in one passage has one page; the psalms, '
               'the prophets and the Gospels are read in many.', intro)
_, ih = ip.wrap(TW, H); ip.drawOn(cv, left(), H - MT - 40 - ih)
gap = 16; cw = (TW - gap) / 2; top = H - MT - 40 - ih - 12
rest = items
while rest:
    for c in range(2):
        fr = Frame(left() + c * (cw + gap), MB, cw, top - MB, 0, 0, 0, 0, showBoundary=0)
        fr.addFromList(rest, cv)
        if not rest: break
    endpage()
    top = H - MT
if pageno[0] % 2 == 1: endpage(False)
# ---- about this edition ------------------------------------------------------------------------
pst0 = ParagraphStyle('p0', fontName='G', fontSize=9.5, leading=13.4, textColor='#' + BODYC, alignment=TA_JUSTIFY, firstLineIndent=14)
heading('About This Edition', H - MT - 14)
flow([Paragraph(mdi(t), ParagraphStyle('a0', parent=pst0, firstLineIndent=0) if i == 0 else pst0) for i, t in enumerate(ABOUT)], H - MT - 40)
endpage()
if pageno[0] % 2 == 1: endpage(False)  # keep the note on a right-hand page
# ---- a note on this translation --------------------------------------------------------------
pst = ParagraphStyle('p', fontName='G', fontSize=9.5, leading=13.4, textColor='#' + BODYC, alignment=TA_JUSTIFY, firstLineIndent=14)
pfirst = ParagraphStyle('pf', parent=pst, firstLineIndent=0)
ps = [Paragraph(mdi(p), pfirst if i == 0 else pst) for i, p in enumerate(paras)]
for p in ps: p.spaceAfter = 0
heading(title, H - MT - 14)
rest = flow(ps, H - MT - 40)
while rest:
    endpage(); rest = flow(rest, H - MT)
endpage()
# ---- abbreviations and how the notes work (Vol. 1) -------------------------------------------
if FM['abbrev']:
    if pageno[0] % 2 == 1: endpage(False)
    heading('About the Notes', H - MT - 14)
    ast = ParagraphStyle('a', fontName='G', fontSize=9.5, leading=13.4, textColor='#' + BODYC, alignment=TA_JUSTIFY)
    items = [Paragraph(NOTES_HOWTO, ast), Paragraph('&nbsp;', ast),
             Paragraph(f'<font color="#{BROWN}"><b>ABBREVIATIONS</b></font>', ParagraphStyle('ah', parent=ast, fontSize=7.5))]
    flow(items, H - MT - 40)
    # aligned two-part rows, drawn by hand so the meanings line up
    yy = H - MT - 40 - sum(p.wrap(TW, H)[1] for p in items) - 12
    for k, v in ABBREV:
        cv.setFillColorRGB(*rgb(DARK)); cv.setFont('GB', 8.6); cv.drawString(left(), yy, k)
        p = Paragraph(v, ParagraphStyle('v', fontName='G', fontSize=8.6, leading=11.6, textColor='#' + BODYC))
        _, ph = p.wrap(TW - 72, H); p.drawOn(cv, left() + 72, yy - ph + 8.6); yy -= max(ph, 11.6) + 3
    endpage()
if pageno[0] % 2 == 1: endpage(False)  # page 1 of the Bible must fall on a right-hand page
cv.save(); buf.seek(0)

STRIPPED = [0, 0]
def strip(w, pg):
    fonts = pg['/Resources']['/Font']
    cs = ContentStream(pg.get_contents(), w)
    font = size = None; rgb = None; keep = []
    for args, op in cs.operations:
        if op == b'Tf': font, size = str(fonts[args[0]].get_object()['/BaseFont']), float(args[1])
        elif op == b'rg': rgb = tuple(round(float(v), 2) for v in args)
        elif op in (b'Tj', b'TJ', b"'", b'"'):
            if size is not None and size < 4 and 'Italic' in font: STRIPPED[0] += 1; continue
            if rgb == (1.0, 1.0, 1.0): STRIPPED[1] += 1; continue
        keep.append((args, op))
    cs.operations = keep
    pg.replace_contents(cs)

# ---- join ------------------------------------------------------------------------------------
wtr = PdfWriter()
for pg in PdfReader(buf).pages: wtr.add_page(pg)
nfm = len(wtr.pages)
body = PdfReader(BODY)
for pg in body.pages: wtr.add_page(pg)
for i in range(nfm, len(wtr.pages)):
    pg = wtr.pages[i]
    # strip the note links LibreOffice adds: KDP removes them as non-printing markup and asks for a review
    for k in ('/Annots', '/Tabs'):
        if k in pg: del pg[k]
    # drop the tiny italic note letters (in the text and at the head of each note; Pop, Dec 5: the note's own verse
    # reference is enough) and the hidden white marks the build uses for running heads (KDP flags text that blends in)
    strip(wtr, pg)
    # odd physical page = right-hand page: gutter on the left, so move right; even = left-hand page, move left
    pg.add_transformation(Transformation().translate(tx=GUTTER_EXTRA if (i + 1) % 2 == 1 else -GUTTER_EXTRA, ty=0))
try:
    from pypdf.constants import PageLabelStyle
    wtr.set_page_label(0, nfm - 1, style=PageLabelStyle.LOWERCASE_ROMAN)
    wtr.set_page_label(nfm, len(wtr.pages) - 1, style=PageLabelStyle.DECIMAL, start=1)
except Exception as e:
    print('page labels skipped:', e)
wtr.add_metadata({'/Title': f'The Covenant: {TAGLINE}, {FM["volume"]}'})
wtr.write(OUT)
# check every page against KDP's margins (inside 0.875", others 0.25") and that no annotations are left
x = subprocess.run(['pdftotext', '-bbox', OUT, '-'], capture_output=True, text=True).stdout
worst = [9e9] * 4; bad = []
for n, pm in enumerate(re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', x, re.S), 1):
    PW, PH = float(pm.group(1)), float(pm.group(2))
    bx = [tuple(map(float, b)) for b in re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"', pm.group(3))]
    if not bx: continue
    l, r = min(b[0] for b in bx), PW - max(b[2] for b in bx); t, b_ = min(b[1] for b in bx), PH - max(b[3] for b in bx)
    ins, outs = (l, r) if n % 2 == 1 else (r, l)
    for k, v in enumerate((ins, outs, t, b_)): worst[k] = min(worst[k], v)
    if ins < 0.875 * 72 or min(outs, t, b_) < 0.25 * 72: bad.append(n)
print(f'removed {STRIPPED[0]} note letters and {STRIPPED[1]} hidden marks')
nann = sum(1 for pg in PdfReader(OUT).pages if '/Annots' in pg)
print('smallest margins (in): inside %.3f, outside %.3f, top %.3f, bottom %.3f; pages under KDP minimum: %s; pages with annotations: %d'
      % (*(v / 72 for v in worst), bad[:20] or 'none', nann))
assert not bad and not nann
print(f'Chronological edition: front matter {nfm} pages + body {len(body.pages)} = {len(wtr.pages)} pages ({828 - len(wtr.pages)} under 828)')
