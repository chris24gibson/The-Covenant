# build_epub.py: The Covenant as a reflowable EPUB 3 for Kindle (KDP), in any of its three editions:
#   --edition vol1    Vol. 1, the Old and New Testaments with notes (the default)
#   --edition vol2    Vol. 2, the Old and New Testaments with the Apocrypha between them, no notes
#   --edition chrono  the Chronological Edition: the 66 books in the order of events from fsb-chrono.json, in its
#                     24 parts, each passage under a heading naming its book and verses, no notes
#
#   python3 claude/epub/build_epub.py OUT.epub [--edition vol1|vol2|chrono] [--pn DIR] [--all-notes] [--readme README.md] [--cover cover.jpg]
#
# Built straight from the repo, not from the print PDF:
#   - text, headings and verse markers from fsb-content.json (the 66 canonical books, Greek additions to Esther and
#     Daniel included, as in the print Vol. 1);
#   - notes from claude/print-notes-<book>.json, [ref, category, lemma, text]. Nine lists (Genesis to Ruth, and Matthew)
#     live only in the claude.ai Bible project (claude_proj_011CYvafsVGd9mfKaNyVcTJQ); copy them into a folder as <book>.json and pass it with --pn;
#   - by default the 233 cut-first notes in claude/print-tools/cutfirst.json are left out, so the eBook carries the
#     same 1,571 notes as the print book. --all-notes keeps all 1,804;
#   - "A Note on This Translation" from README.md (or --readme).
# Notes: each note gets a small superscript letter after its verse (a, b, c ... restarting each chapter). The letter
# links to the note (epub:type noteref/footnote, so Kindle shows it as a pop-up); the notes also sit at the end of
# their chapter, and the note's reference links back to the verse.
# *...* in the text is italic (Selah, psalm titles, music notes). Poetry is indented, not italic.
import json, os, re, sys, uuid, zipfile, html, datetime, argparse

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--pn', default=None); ap.add_argument('--all-notes', action='store_true')
ap.add_argument('--readme', default=os.path.join(REPO, 'README.md'))
ap.add_argument('--cover', default=os.path.join(REPO, 'claude/epub/cover.jpg'))   # embedded cover image (KDP needs one inside the book)
ap.add_argument('--edition', choices=['vol1', 'vol2', 'chrono'], default='vol1')
A = ap.parse_args()

# Each edition's wording follows its print front matter (claude/print-tools/frontmatter.py, claude/chrono/print/frontmatter_chrono.py).
ED = {
    'vol1': {'volume': 'Volume One', 'sub': ['The Old and New Testaments', 'with Notes'], 'notes': True, 'apocrypha': False,
             'uid': 'fireside-bible/vol1/epub', 'short': 'The Covenant, Volume One'},   # id kept from before the rename, so the book stays the same book
    'vol2': {'volume': 'Volume Two', 'sub': ['The Old and New Testaments', 'with the Apocrypha'], 'notes': False, 'apocrypha': True,
             'uid': 'the-covenant/vol2/epub', 'short': 'The Covenant, Volume Two'},
    'chrono': {'volume': 'The Chronological Edition', 'sub': ['The Old and New Testaments', 'in the Order of Events'], 'notes': False,
               'apocrypha': False, 'uid': 'the-covenant/chronological/epub', 'short': 'The Covenant, The Chronological Edition'},
}[A.edition]
CHRONO = A.edition == 'chrono'

D = json.load(open(os.path.join(REPO, 'fsb-content.json'), encoding='utf-8'))
TESTS = [t for t in D['testaments'] if ED['apocrypha'] or t['name'] != 'Apocrypha']   # Vol. 2: the Apocrypha stands between the Testaments
CF = {} if A.all_notes or not ED['notes'] else json.load(open(os.path.join(REPO, 'claude/print-tools/cutfirst.json'), encoding='utf-8'))

esc = lambda s: html.escape(s, quote=False)
def slug(name): return re.sub(r'[^a-z0-9]', '', name.lower())
def listkey(name): return {'Song of Songs': 'song'}.get(name, name.lower().replace(' ', ''))
def notelist(name):
    if not ED['notes']: return []
    k = listkey(name)
    for p in (os.path.join(REPO, f'claude/print-notes-{k}.json'), os.path.join(A.pn or '/nonexistent', f'{k}.json')):
        if os.path.exists(p): return json.load(open(p, encoding='utf-8'))
    sys.exit(f'no note list for {name} (pass --pn)')
def key(ref):  # same reading of a note's ref as mkhand.py
    ref = re.sub(r'^vv?\.\s*', '', ref.strip())
    m = re.match(r'^(?:(\d+):)?(\d+)', ref); return (m.group(1) or '1', int(m.group(2)))
def ital(t, state):
    """*...* to <i>; state carries an open span across verse numbers. Returns (html, state)."""
    out = []
    for k, p in enumerate(t.split('*')):
        if k > 0: state = not state
        if p: out.append(f'<i>{esc(p)}</i>' if state else esc(p))
    return ''.join(out), state
def letters(n):
    s = ''
    n += 1
    while n: n, r = divmod(n - 1, 26); s = chr(97 + r) + s
    return s
def heading_html(h):
    # "The Creation · 1:1–2" -> "The Creation"; "Mordecai’s Dream · Greek addition" keeps its marker, set small
    parts = [p.strip() for p in h.split('·')]
    main = parts[0]; extra = [p for p in parts[1:] if not re.fullmatch(r'[\d:–\-,; ]+', p)]
    return esc(main) + ''.join(f' <span class="hx">{esc(p)}</span>' for p in extra)

XHTML = '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="UTF-8"/><title>{title}</title><link rel="stylesheet" type="text/css" href="../css/covenant.css"/></head>
<body{bodyattr}>
{body}
</body>
</html>
'''
files = []   # (id, href, title, body, bodyattr, props)
def add(fid, title, body, bodyattr=''):
    files.append((fid, f'text/{fid}.xhtml', title, body, bodyattr)); return f'{fid}.xhtml'

# ---- front matter -------------------------------------------------------------------------------
add('title', 'Title Page', '''<section epub:type="titlepage" class="titlepage">
<p class="tp-the">THE</p>
<h1 class="tp-title">COVENANT</h1>
<hr class="tp-rule"/>
<p class="tp-tag">The Bible in Narrative Present Tense</p>
<p class="tp-vol">''' + esc(ED['volume']) + '''</p>
<p class="tp-sub">''' + '<br/>'.join(esc(x) for x in ED['sub']) + '''</p>
</section>''', ' class="fm"')
add('copyright', 'Copyright', '''<section epub:type="copyright-page" class="copyright">
<p><i>The Covenant: The Bible in Narrative Present Tense</i>, ''' + esc(ED['volume'] + ': ' + ' '.join(ED['sub'])) + '''</p>
<p>Copyright © 2026 Christopher Gibson. All rights reserved.</p>
<p><i>The Covenant</i> is a paraphrase built on the World English Bible, which is in the public domain.</p>
</section>''', ' class="fm"')

md = open(A.readme, encoding='utf-8').read().strip().split('\n')
rtitle = md[0].lstrip('# ').strip()
paras = [p.strip() for p in '\n'.join(md[1:]).split('\n\n') if p.strip()]
if not ED['apocrypha']:
    paras = [p for p in paras if not p.startswith('Between the Testaments stands')]   # Vol. 1 and the chronological edition have no Apocrypha
def mdi(s):
    s = esc(s); s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s); return re.sub(r'\*(.+?)\*', r'<i>\1</i>', s)

# ---- books --------------------------------------------------------------------------------------
SPLIT = 180_000          # start a new XHTML file once a book's file passes this many characters
nav_books = []           # (group label, group href, [(book or passage, href, [(label, href)])]): a testament's books, or a part's passages
stats = {'notes': 0, 'cut': 0, 'unplaced': 0, 'markers': 0, 'files': 0}
def para_html(p, kind, segs_marks, st=False):
    """One paragraph's verse-numbered segments (no notes); returns its HTML."""
    cut = sorted(segs_marks)
    segs = []
    if not cut or cut[0][0] > 0: segs.append((None, p[:cut[0][0] if cut else len(p)].rstrip()))
    for j, (off, v) in enumerate(cut):
        segs.append((v, p[off:(cut[j + 1][0] if j + 1 < len(cut) else len(p))].rstrip()))
    assert ' '.join(s for _, s in segs) == p.rstrip()
    cls = {'poetry': 'po', 'prose': 'pr', 'label': 'lb'}[kind]
    row = [f'<p class="{cls}">']
    for i, (v, s) in enumerate(segs):
        if v is not None: row.append(f'<span class="v">{v}</span>\u00a0')
        t_html, st = ital(s, st); row.append(t_html)
        if i < len(segs) - 1: row.append(' ')
    row.append('</p>'); return ''.join(row)
for t in ([] if CHRONO else TESTS):   # the chronological edition's body is built below, by part and passage
    tid = {'Old Testament': 'ot', 'Apocrypha': 'ap', 'New Testament': 'nt'}[t['name']]
    thref = add(tid, f'The {t["name"]}', f'<section epub:type="part" class="parttitle"><h1 id="{tid}">The {esc(t["name"])}</h1></section>', ' class="fm"')
    tbooks = []
    for b in t['books']:
        name = b['name']; bs = slug(name)
        L = notelist(name)
        k0 = listkey(name)
        cuts = [key(r) for dk, v in CF.items() if re.sub(r'-\d+-\d+$', '', dk) == k0 for r in v]
        byc = {}
        for ref, cat, lem, txt in L:
            if key(ref) in cuts: stats['cut'] += 1; continue
            c, v = key(ref)
            byc.setdefault(c, []).append({'v': v, 'ref': ref, 'orig': lem, 'why': txt})
        for c in byc: byc[c].sort(key=lambda x: x['v'])   # stable, like mkhand.py
        unit = 'Psalm' if name == 'Psalms' else 'Chapter'
        parts = [[]]; size = 0; chap_href = []
        for ch in b['chapters']:
            c = str(ch['number']); cid = f'{bs}-{c}'
            marks = {}
            for pi, off, v in ch['verses']: marks.setdefault(pi, []).append((off, v))
            notes = byc.pop(c, []); byv = {}
            for i, n in enumerate(notes): n['id'] = letters(i); byv.setdefault(n['v'], []).append(n)
            placed = set()
            def mk(n):
                placed.add(n['id']); stats['markers'] += 1
                return f'<a epub:type="noteref" href="#n-{cid}-{n["id"]}" id="r-{cid}-{n["id"]}" class="nr">{n["id"]}</a>'
            h = [f'<section class="chapter" id="{cid}"><h2 class="chn">{unit} {c}</h2>']
            if ch.get('title'): h.append(f'<p class="cht">{esc(ch["title"])}</p>')
            # body: one entry per paragraph, [opening tag, token, token ..., closing tag]. A verse's notes go after the
            # verse's last piece of text, which in poetry may be several lines on.
            body = []; cur = None; last = None
            def flush():
                if cur is not None and cur in byv and last is not None:
                    bi, ti = last; body[bi][ti] += ''.join(mk(n) for n in byv.pop(cur))
            for pi, (p, kind) in enumerate(zip(ch['paragraphs'], ch['kinds'])):
                if kind == 'heading':
                    body.append([f'<h3 class="sh">{heading_html(p)}</h3>']); continue
                cut = sorted(marks.get(pi, []))
                segs = []
                if not cut or cut[0][0] > 0: segs.append((None, p[:cut[0][0] if cut else len(p)].rstrip()))
                for j, (off, v) in enumerate(cut):
                    segs.append((v, p[off:(cut[j + 1][0] if j + 1 < len(cut) else len(p))].rstrip()))
                assert ' '.join(s for _, s in segs) == p.rstrip(), (name, c, pi)
                cls = {'poetry': 'po', 'prose': 'pr', 'label': 'lb'}[kind]
                row = [f'<p class="{cls}">']; body.append(row); st = False
                for i, (v, s) in enumerate(segs):
                    if v is not None:
                        flush(); cur = v
                        row.append(f'<span class="v" id="{cid}-v{v}">{v}</span>\u00a0')
                    t_html, st = ital(s, st)   # each italic run is closed within its segment; st carries it on
                    row.append(t_html)
                    if kind != 'label' and s: last = (len(body) - 1, len(row) - 1)
                    if i < len(segs) - 1: row.append(' ')
                row.append('</p>')
            flush()
            left = [n for vv in byv.values() for n in vv]
            if left:   # a note whose verse has no marker: attach it to the chapter's last text, as the print build does
                stats['unplaced'] += len(left)
                bi, ti = last; body[bi][ti] += ''.join(mk(n) for n in left)
            body = [''.join(r) for r in body]
            h += body
            if notes:
                h.append('<div class="notes">')
                for n in notes:
                    stats['notes'] += 1
                    h.append(f'<aside epub:type="footnote" class="fn" id="n-{cid}-{n["id"]}"><p>'
                             f'<a href="#r-{cid}-{n["id"]}" class="fr">{esc(n["ref"])}</a> '
                             f'<i>{esc(n["orig"])}.</i> {esc(n["why"])}</p></aside>')
                h.append('</div>')
            h.append('</section>')
            chunk = '\n'.join(h)
            if parts[-1] and size + len(chunk) > SPLIT: parts.append([]); size = 0
            parts[-1].append((c, chunk)); size += len(chunk)
        assert not byc, (name, 'notes for missing chapters', list(byc))
        hrefs = []
        for k, part in enumerate(parts):
            fid = f'{bs}' if k == 0 else f'{bs}-{k + 1}'
            hrefs.append(f'{fid}.xhtml')
            for c, _ in part: chap_href.append((f'{"Psalm" if name == "Psalms" else name} {c}', f'{fid}.xhtml#{bs}-{c}'))
        cmap = {c: h for (lbl, h), (c, _) in zip(chap_href, [x for part in parts for x in part])}
        for k, part in enumerate(parts):
            fid = f'{bs}' if k == 0 else f'{bs}-{k + 1}'
            top = ''
            if k == 0:
                grid = ' '.join(f'<a href="{cmap[c]}">{c}</a>' for c, _ in [x for p_ in parts for x in p_]) if len(b['chapters']) > 1 else ''
                top = (f'<h1 class="bt" id="{bs}">{esc(name.upper())}</h1>\n'
                       + (f'<p class="cgrid">{grid}</p>\n' if grid else ''))
            add(fid, name, top + '\n'.join(ch for _, ch in part))
            stats['files'] += 1
        tbooks.append((name, hrefs[0], chap_href))
    nav_books.append((f'The {t["name"]}', thref, tbooks))

# ---- the chronological edition: 24 parts in the order of fsb-chrono.json, the passages in each under a heading naming
# the book and verses ("JOB", "PSALM 59", "1 KINGS 2:13–46"), as claude/chrono/print (plan.py, build_chrono.js) sets them.
ORD = ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen',
       'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen', 'Twenty', 'Twenty-One', 'Twenty-Two', 'Twenty-Three', 'Twenty-Four']
finds = {}               # book -> [(passage label, href)], for "Finding a Book"
if CHRONO:
    C = json.load(open(os.path.join(REPO, 'fsb-chrono.json'), encoding='utf-8'))
    B = {b['name']: b for t in TESTS for b in t['books']}
    CANON = [b['name'] for t in TESTS for b in t['books']]
    def span(ch):
        vs = [m[2] for m in ch.get('verses', [])]; return (min(vs), max(vs)) if vs else (1, 1)
    def plabel(ps):   # plan.py's label()
        bk = B[ps['book']]; chs = {c['number']: c for c in bk['chapters']}
        f, t = ps['from'], ps['to']; fs, ts = span(chs[f[0]]), span(chs[t[0]])
        wf, wt = f[1] <= fs[0], t[1] >= ts[1]; nums = sorted(chs); name = bk['name']
        if f[0] == nums[0] and t[0] == nums[-1] and wf and wt: return name
        if name == 'Psalms' and f[0] == t[0]: name = 'Psalm'
        if f[0] == t[0]: return f'{name} {f[0]}' + ('' if wf and wt else f':{f[1]}–{t[1]}')
        if wf and wt: return f'{name} {f[0]}–{t[0]}'
        return f'{name} {f[0]}:{f[1]}–{t[0]}:{t[1]}'
    def sections(ch):   # build_chrono.js's sections(): a new section at each heading, each with its first verse
        marks = {}
        for pi, off, v in ch['verses']: marks.setdefault(pi, []).append((off, v))
        out = []
        for pi, kind in enumerate(ch['kinds']):
            if kind == 'heading' or not out: out.append({'v': None, 'ps': []})
            sec = out[-1]; sec['ps'].append(pi)
            if sec['v'] is None and kind != 'heading' and marks.get(pi): sec['v'] = min(marks[pi])[1]
        for i in range(len(out) - 1, 0, -1):   # a section with no verse goes with the one before it
            if out[i]['v'] is None: out[i - 1]['ps'] += out[i]['ps']; del out[i]
        if len(out) > 1 and out[0]['v'] is None: out[1]['ps'][:0] = out[0]['ps']; del out[0]
        return out, marks
    used = {}; k = 0
    for pi_, part in enumerate(C['parts']):
        pid = f'part{pi_ + 1:02d}'; plab = f'Part {ORD[pi_]}: {part["title"]}'
        top = (f'<section epub:type="part" class="ptitle" id="{pid}"><p class="pt-n">PART {ORD[pi_].upper()}</p>'
               f'<h1 class="pt-t">{esc(part["title"].upper())}</h1></section>')
        files_ = [[top]]; size = len(top); items = []
        for ps in part['passages']:
            bk = B[ps['book']]; label = plabel(ps); pk = f'ps{k:03d}'; k += 1
            h = [f'<section class="passage" id="{pk}"><h2 class="ph">{esc(label.upper())}</h2>']
            pchs = [ch for ch in bk['chapters'] if ps['from'][0] <= ch['number'] <= ps['to'][0]]
            for ch in pchs:
                c = ch['number']; lo, hi = span(ch)
                a = ps['from'][1] if c == ps['from'][0] else lo
                bb = ps['to'][1] if c == ps['to'][0] else hi
                opens = a <= lo; first = True
                secs, marks = sections(ch)
                for sec in secs:
                    if sec['v'] < a or sec['v'] > bb: continue
                    kk = (ps['book'], c, sec['v']); assert kk not in used, kk; used[kk] = 1
                    if first and opens and len(pchs) > 1:   # a new chapter inside a passage gets its number
                        h.append(f'<h3 class="chn">{"Psalm" if bk["name"] == "Psalms" else "Chapter"} {c}</h3>')
                        if ch.get('title'): h.append(f'<p class="cht">{esc(ch["title"])}</p>')
                    first = False
                    for pi in sec['ps']:
                        p, kind = ch['paragraphs'][pi], ch['kinds'][pi]
                        if kind == 'heading': h.append(f'<h3 class="sh">{esc(re.sub(r"\s*·.*$", "", p))}</h3>')
                        else: h.append(para_html(p, kind, marks.get(pi, [])))
            h.append('</section>')
            chunk = '\n'.join(h)
            if size + len(chunk) > SPLIT and files_[-1] != [top]: files_.append([]); size = 0
            files_[-1].append(chunk); size += len(chunk)
            fid = pid if len(files_) == 1 else f'{pid}-{len(files_)}'
            items.append((label, f'{fid}.xhtml#{pk}', []))
            finds.setdefault(ps['book'], []).append((label, f'{fid}.xhtml#{pk}'))
        for j, chunks in enumerate(files_):
            add(pid if j == 0 else f'{pid}-{j + 1}', plab, '\n'.join(chunks)); stats['files'] += 1
        nav_books.append((plab, f'{pid}.xhtml', items))
    # every section of the 66 books once
    want = {(b, ch['number'], sec['v']) for b in CANON for ch in B[b]['chapters'] for sec in sections(ch)[0]}
    assert set(used) == want, ('sections missed', sorted(want - set(used))[:5])
    assert sorted(finds) == sorted(CANON), 'a book has no passage'

# front matter, in reading order before the body: (file id, its name in the contents and navigation)
FRONT = [('title', 'Title Page'), ('copyright', 'Copyright'), ('contents', 'Contents')]
FRONT += ([('finding', 'Finding a Book'), ('aboutedition', 'About This Edition')] if CHRONO else []) + [('translation', rtitle)]
FRONT += [('aboutnotes', 'About the Notes')] if ED['notes'] else []
# contents page (inline), the note on the translation and About the Notes go before the books in reading order
contents = ['<section class="contents"><h1>Contents</h1>']
contents += [f'<p class="ct-fm"><a href="{fid}.xhtml">{esc(lbl)}</a></p>' for fid, lbl in FRONT[3:]]
if CHRONO:   # the parts only; each part's passages are in the navigation, and every book's in "Finding a Book"
    contents.append('<p class="ct-books">' + ' '.join(f'<a href="{thref}">{esc(tname)}</a><br/>' for tname, thref, _ in nav_books) + '</p>')
for tname, thref, tbooks in ([] if CHRONO else nav_books):
    contents.append(f'<h2 class="ct-t"><a href="{thref}">{esc(tname)}</a></h2><p class="ct-books">')
    contents.append(' '.join(f'<a href="{h}">{esc(n)}</a><br/>' for n, h, _ in tbooks))
    contents.append('</p>')
contents.append('</section>')
add('contents', 'Contents', '\n'.join(contents), ' class="fm"')
add('translation', rtitle, f'<section epub:type="preface" class="prose"><h1>{esc(rtitle)}</h1>\n'
    + '\n'.join(f'<p{" class=\"first\"" if i == 0 else ""}>{mdi(p)}</p>' for i, p in enumerate(paras)) + '</section>', ' class="fm"')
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
if CHRONO:
    # print's "About This Edition" (frontmatter_chrono.py); its last two sentences told of the print page heads and page
    # numbers, so the eBook says where its own list of passages is instead
    ABOUT = [
        'This edition sets the whole of *The Covenant* in the order its events happened. The psalms stand beside '
        'the stories they grew out of, and the prophets beside the kings they spoke to. The four Gospels are woven into '
        'one account, with each Gospel’s telling of an event set together, and Paul’s letters stand where the book of '
        'Acts shows him writing them.',
        'Nothing has been added and nothing left out. Every verse of the sixty-six books appears once, in the words of '
        '*The Covenant*, and each passage opens with a heading that names its book and chapter. “Finding a Book,” after '
        'the contents, links to every passage of each book.',
        'Where the order of events is uncertain, the arrangement follows one reasonable view among several. It is a way '
        'of reading the Bible straight through as one story, not a claim to settle every date.',
    ]
    add('aboutedition', 'About This Edition', '<section epub:type="preface" class="prose"><h1>About This Edition</h1>\n'
        + '\n'.join(f'<p{" class=\"first\"" if i == 0 else ""}>{mdi(p)}</p>' for i, p in enumerate(ABOUT)) + '</section>', ' class="fm"')
    fl = ['<section class="finding"><h1>Finding a Book</h1>',
          '<p class="fb-i">Each book’s passages, in the order they come. A book read in one passage has one link; the psalms, '
          'the prophets and the Gospels are read in many.</p>']
    for t in TESTS:
        fl.append(f'<h2 class="ct-t">The {esc(t["name"])}</h2>')
        for b in t['books']:
            name = b['name']
            def short(lbl):   # "Psalm 59" -> "59", "1 Kings 2:13–46" -> "2:13–46", "Job" -> "the whole book"
                for pre in (name, 'Psalm'):
                    if lbl == pre or lbl.startswith(pre + ' '): return lbl[len(pre):].strip() or 'the whole book'
                return lbl
            fl.append(f'<p class="fb"><b>{esc(name)}</b>\u2002' + ', '.join(f'<a href="{h}">{esc(short(l))}</a>' for l, h in finds[name]) + '</p>')
    fl.append('</section>')
    add('finding', 'Finding a Book', '\n'.join(fl), ' class="fm"')
if ED['notes']:
  add('aboutnotes', 'About the Notes', '<section epub:type="preface" class="prose"><h1>About the Notes</h1>\n'
    '<p class="first">A small letter after a verse marks a note. Select the letter to read the note; the notes also stand together at the end of each chapter, and each opens with the chapter and verse it belongs to. Select that reference to return to the verse.</p>\n'
    '<h2 class="ab-h">Abbreviations</h2>\n<dl class="abbr">'
    + ''.join(f'<dt>{esc(k)}</dt><dd>{v}</dd>' for k, v in ABBREV) + '</dl></section>', ' class="fm"')
# reading order: the front matter, then the testaments and books (or the parts)
order = [fid for fid, _ in FRONT]
files.sort(key=lambda f: (0, order.index(f[0])) if f[0] in order else (1, 0))

# ---- nav and ncx -------------------------------------------------------------------------------
def navlist():
    o = ['<ol>'] + [f'<li><a href="text/{fid}.xhtml">{esc(lbl)}</a></li>' for fid, lbl in FRONT]
    for tname, thref, tbooks in nav_books:
        o.append(f'<li><a href="text/{thref}">{esc(tname)}</a><ol>')
        for n, h, chs in tbooks:
            o.append(f'<li><a href="text/{h}">{esc(n)}</a>')
            if len(chs) > 1:
                o.append('<ol>' + ''.join(f'<li><a href="text/{ch}">{esc(l)}</a></li>' for l, ch in chs) + '</ol>')
            o.append('</li>')
        o.append('</ol></li>')
    o.append('</ol>'); return '\n'.join(o)
first_body = nav_books[0][1] if CHRONO else nav_books[0][2][0][1]
nav = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head><meta charset="UTF-8"/><title>Contents</title><link rel="stylesheet" type="text/css" href="css/covenant.css"/></head>
<body>
<nav epub:type="toc" id="toc"><h1>Contents</h1>
{navlist()}
</nav>
<nav epub:type="landmarks" id="landmarks" hidden=""><h1>Landmarks</h1><ol>
<li><a epub:type="toc" href="text/contents.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="text/{first_body}">{esc(nav_books[0][0] if CHRONO else nav_books[0][2][0][0])}</a></li>
</ol></nav>
</body>
</html>
'''
BOOKID = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, ED['uid']))
po = [1]
def np(label, src, kids=''):
    i = po[0]; po[0] += 1
    return f'<navPoint id="np{i}" playOrder="{i}"><navLabel><text>{esc(label)}</text></navLabel><content src="{src}"/>'  + kids + '</navPoint>'
def ncxpoints():
    o = [np(lbl, f'text/{fid}.xhtml') for fid, lbl in FRONT]
    for tname, thref, tbooks in nav_books:
        i = po[0]; po[0] += 1; inner = []
        for n, h, chs in tbooks:
            j = po[0]; po[0] += 1
            kids = ''.join(np(l, 'text/' + ch) for l, ch in chs) if len(chs) > 1 else ''
            inner.append(f'<navPoint id="np{j}" playOrder="{j}"><navLabel><text>{esc(n)}</text></navLabel><content src="text/{h}"/>{kids}</navPoint>')
        o.append(f'<navPoint id="np{i}" playOrder="{i}"><navLabel><text>{esc(tname)}</text></navLabel><content src="text/{thref}"/>{"".join(inner)}</navPoint>')
    return '\n'.join(o)
ncx = f'''<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="en">
<head><meta name="dtb:uid" content="{BOOKID}"/><meta name="dtb:depth" content="3"/><meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>
<docTitle><text>{esc(ED['short'])}</text></docTitle>
<navMap>
{ncxpoints()}
</navMap>
</ncx>
'''

CSS = '''@charset "UTF-8";
body { font-family: serif; line-height: 1.45; margin: 0; }
h1, h2, h3 { font-weight: bold; page-break-after: avoid; }
.fm { }
.titlepage { text-align: center; margin-top: 20%; }
.tp-the { font-size: 1.1em; letter-spacing: 0.3em; color: #5C3A1E; margin: 0; text-indent: 0; }
.tp-title { font-size: 2.1em; letter-spacing: 0.12em; color: #2C1A0E; margin: 0.2em 0; }
.tp-rule { width: 30%; margin: 1em auto; border: 0; border-top: 1px solid #9B7B52; }
.tp-tag { font-size: 1.05em; margin: 0 0 0.6em; text-indent: 0; }
.tp-vol { font-style: italic; font-size: 1.3em; color: #5C3A1E; margin: 0.6em 0; text-indent: 0; }
.tp-sub { font-size: 1.05em; margin: 1.2em 0 0; text-indent: 0; }
.copyright { margin-top: 30%; font-size: 0.85em; }
.copyright p { text-indent: 0; margin: 0 0 1em; }
.parttitle { text-align: center; margin-top: 30%; }
.parttitle h1 { font-size: 1.6em; letter-spacing: 0.08em; color: #2C1A0E; }
.contents h1, .prose h1 { text-align: center; font-size: 1.3em; letter-spacing: 0.08em; text-transform: uppercase; color: #2C1A0E; margin: 1em 0 1.2em; }
.contents p { text-indent: 0; }
.ct-fm { margin: 0.3em 0; }
.ct-t { font-size: 0.95em; letter-spacing: 0.08em; text-transform: uppercase; color: #5C3A1E; margin: 1.4em 0 0.5em; }
.ct-books { line-height: 1.7; margin: 0; }
.prose p { text-indent: 1.2em; margin: 0; text-align: justify; }
.prose p.first { text-indent: 0; }
.ab-h { font-size: 0.85em; letter-spacing: 0.08em; text-transform: uppercase; color: #5C3A1E; margin: 1.5em 0 0.6em; }
dl.abbr { margin: 0; }
dl.abbr dt { font-weight: bold; margin-top: 0.4em; }
dl.abbr dd { margin: 0 0 0 1.5em; }
.bt { text-align: center; font-size: 1.5em; letter-spacing: 0.1em; color: #2C1A0E; margin: 1.2em 0 1em; padding-bottom: 0.6em; border-bottom: 1px solid #9B7B52; }
.cgrid { text-align: center; text-indent: 0; font-size: 0.85em; line-height: 2; margin: 0 0 1.5em; }
.cgrid a { text-decoration: none; padding: 0 0.25em; }
.chapter { }
.chn { font-size: 1.15em; color: #9B7B52; margin: 1.6em 0 0.4em; text-align: left; }
.cht { font-style: italic; text-indent: 0; margin: 0 0 0.6em; color: #5C3A1E; }
.sh { font-size: 0.8em; letter-spacing: 0.06em; text-transform: uppercase; color: #5C3A1E; margin: 1.1em 0 0.35em; }
.hx { text-transform: none; font-weight: normal; font-style: italic; letter-spacing: 0; }
p.pr { text-indent: 1.2em; margin: 0; text-align: justify; }
p.po { margin: 0 0 0 2em; text-indent: -1.2em; text-align: left; }
p.lb { margin: 0.8em 0 0.2em; text-indent: 0; font-variant: small-caps; letter-spacing: 0.04em; color: #5C3A1E; }
span.v { font-size: 0.65em; vertical-align: super; line-height: 0; font-weight: bold; color: #9B7B52; }
a.nr { font-size: 0.65em; vertical-align: super; line-height: 0; font-style: italic; color: #5C3A1E; text-decoration: none; padding-left: 0.1em; }
.notes { margin: 1em 0 0; padding-top: 0.4em; border-top: 1px solid #9B7B52; font-size: 0.85em; }
aside.fn p { text-indent: 0; margin: 0 0 0.45em; text-align: left; }
a.fr { font-weight: bold; color: #9B7B52; text-decoration: none; }
.ptitle { text-align: center; margin: 2em 0 1.5em; padding-bottom: 0.6em; border-bottom: 1px solid #9B7B52; }
.pt-n { text-indent: 0; margin: 0; font-size: 0.8em; font-weight: bold; letter-spacing: 0.2em; color: #9B7B52; }
.pt-t { font-size: 1.5em; letter-spacing: 0.1em; color: #2C1A0E; margin: 0.3em 0 0; }
.passage { }
.ph { text-align: center; font-size: 1.05em; letter-spacing: 0.08em; color: #2C1A0E; margin: 1.8em 0 0.5em; }
h3.chn { font-size: 1em; }
.finding h1 { text-align: center; font-size: 1.3em; letter-spacing: 0.08em; text-transform: uppercase; color: #2C1A0E; margin: 1em 0 1.2em; }
p.fb-i { text-indent: 0; margin: 0 0 0.6em; font-size: 0.9em; }
p.fb { text-indent: -1.2em; margin: 0 0 0.35em 1.2em; font-size: 0.9em; line-height: 1.5; text-align: left; }
'''

# ---- write -------------------------------------------------------------------------------------
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
            '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
            '<item id="css" href="css/covenant.css" media-type="text/css"/>']
if A.cover:   # image only, no HTML cover page (KDP: an HTML cover page can show the cover twice)
    manifest.append('<item id="cover-image" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>')
spine = []
for fid, href, title, body, battr in files:
    manifest.append(f'<item id="x-{fid}" href="{href}" media-type="application/xhtml+xml"/>')
    spine.append(f'<itemref idref="x-{fid}"/>')
opf = f'''<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{BOOKID}</dc:identifier>
<dc:title>The Covenant: The Bible in Narrative Present Tense, {esc(ED['volume'] + ': ' + ' '.join(ED['sub']))}</dc:title>
<dc:creator>Christopher Gibson</dc:creator>
<dc:language>en</dc:language>
<dc:rights>Copyright © 2026 Christopher Gibson. All rights reserved.</dc:rights>
<meta property="dcterms:modified">{now}</meta>{chr(10) + '<meta name="cover" content="cover-image"/>' if A.cover else ''}
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine toc="ncx">
{chr(10).join(spine)}
</spine>
</package>
'''
with zipfile.ZipFile(A.out, 'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
    zc = lambda n, s: z.writestr(n, s, compress_type=zipfile.ZIP_DEFLATED)
    zc('META-INF/container.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n')
    zc('OEBPS/content.opf', opf); zc('OEBPS/nav.xhtml', nav); zc('OEBPS/toc.ncx', ncx); zc('OEBPS/css/covenant.css', CSS)
    if A.cover: z.write(A.cover, 'OEBPS/images/cover.jpg', compress_type=zipfile.ZIP_STORED)
    for fid, href, title, body, battr in files:
        zc('OEBPS/' + href, XHTML.format(title=esc(title), body=body, bodyattr=battr))
print(f"books {sum(len(t[2]) for t in nav_books)}, book files {stats['files']}, notes {stats['notes']} "
      f"(cut-first left out {stats['cut']}, placed at chapter end for want of a marker {stats['unplaced']}), markers {stats['markers']}")
