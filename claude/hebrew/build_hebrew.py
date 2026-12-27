#!/usr/bin/env python3
"""Build the data for Ruth in Hebrew (hebrew/data/*.json).

Usage:
    python3 claude/hebrew/build_hebrew.py PATH/TO/morphhb PATH/TO/ruth.json

PATH/TO/morphhb is the Open Scriptures Hebrew Bible (the `wlc/` folder of
https://github.com/openscriptures/morphhb, or the `morphhb` npm package).
The Westminster Leningrad Codex text is public domain; the OSHB lemma and
morphology data are CC BY 4.0, credited in the app's About panel.

PATH/TO/ruth.json is the World English Bible's Ruth as JSON (from the
`world-english-bible` npm package, json/ruth.json; checked against
ebible.org). The WEB is public domain.

What it does
  1. Reads the WEB's English for Ruth. The wording is never changed: the app
     only swaps a learned English word for the Hebrew word that stands
     behind it in the same verse.
  2. Reads the Hebrew of the same verses, with lemma and parsing for every word.
  3. Pairs English words with Hebrew words, using the English forms listed for
     each word in claude/hebrew/vocab.json. A pair is made only when the Hebrew
     word is in that verse; an English word two vocabulary words both claim is
     left alone.
  4. Splits Ruth into the lessons listed in LESSONS, picks each lesson's new
     words, and writes the files.
"""
import json, math, os, re, sys, unicodedata
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OSIS = '{http://www.bibletechnologies.net/2003/OSIS/namespace}'

COURSE = [('Ruth', 'Ruth', [1, 2, 3, 4])]
# (chapter, first verse, last verse, title)
LESSONS = [
    (1, 1, 5, 'Famine and Loss'),
    (1, 6, 10, 'The Road Home'),
    (1, 11, 14, 'Orpah Turns Back'),
    (1, 15, 18, 'Where You Go, I Will Go'),
    (1, 19, 22, 'Call Me Mara'),
    (2, 1, 3, 'Ruth Goes to Glean'),
    (2, 4, 7, 'Boaz Arrives'),
    (2, 8, 13, 'Why Have I Found Favor?'),
    (2, 14, 17, 'Bread and Barley'),
    (2, 18, 23, 'One of Our Redeemers'),
    (3, 1, 5, 'Naomi\u2019s Plan'),
    (3, 6, 9, 'At the Threshing Floor'),
    (3, 10, 13, 'A Worthy Woman'),
    (3, 14, 18, 'Six Measures of Barley'),
    (4, 1, 6, 'At the Gate'),
    (4, 7, 12, 'The Sandal and the Blessing'),
    (4, 13, 17, 'A Son for Naomi'),
    (4, 18, 22, 'From Perez to David'),
]
NEW_PER_LESSON = 10
FUNCTION_POS = ('preposition', 'particle', 'conjunction', 'pronoun', 'adverb')

# Grammar schedule: lesson number (1-based) -> notes shown in that lesson.
# Notes named in UNLOCKS also switch on that piece of the word on screen.
GRAMMAR_AT = {
    1: ['rtl', 'wayyiqtol', 'names'],
    2: ['conj', 'imperative'],
    3: ['article', 'plural'],
    4: ['suffix', 'yiqtol'],
    5: ['construct', 'qatal'],
    6: ['prep', 'participle'],
    7: ['object'],
    8: ['dual'],
    10: ['stems'],
}
UNLOCKS = {'conj', 'article', 'prep', 'suffix'}

ACCENTS = re.compile('[\u0591-\u05AF\u05BD\u05C0\u05C3\u05C4\u05C5\u05C6\u034F]')
WORD = r"[A-Za-z’'\-]+"
NOT_WORD = r"(?<![A-Za-z’'\-])"
END_WORD = r"(?![A-Za-z’'\-])"

PREP_EN = {
    'b': {'in', 'with', 'at', 'by', 'on', 'into', 'among', 'through'},
    'l': {'to', 'for', 'into'},
    'k': {'like', 'as'},
    'm': {'from', 'than'},
}
POSS_EN = {'my', 'your', 'his', 'her', 'its', 'our', 'their'}
OBJ_EN = {'me', 'you', 'him', 'her', 'it', 'us', 'them'}
CLAUSE_AND = {'and', 'then', 'so', 'but'}


def clean(s):
    return unicodedata.normalize('NFC', ACCENTS.sub('', s or ''))


def main_lemma(p):
    return re.sub(r'\s*[a-z+]+$', '', p.strip())


def heb_ref(book, c, v):
    """English verse -> Hebrew verse (Ruth numbers the same in both)."""
    return (c, v)


def read_hebrew(oshb, osis):
    tree = ET.parse(os.path.join(oshb, 'wlc', osis + '.xml'))
    out = {}
    for vv in tree.iter(OSIS + 'verse'):
        _, c, v = vv.get('osisID').split('.')
        words = []
        for el in vv:
            tag = el.tag.replace(OSIS, '')
            if tag == 'w':
                words.append(el)
            elif tag == 'note' and el.get('type') == 'variant':
                # Ketiv/qere: read the qere (the pointed, read-aloud form).
                rdg = el.find(OSIS + 'rdg')
                if rdg is not None and rdg.get('type') == 'x-qere' and words:
                    q = rdg.findall(OSIS + 'w')
                    if q:
                        words[-1:] = q
                        for w in q:
                            w.set('_qere', '1')
            elif tag == 'seg' and el.get('type') == 'x-maqqef' and words:
                words[-1].set('_maq', '1')
        ws = []
        for w in words:
            segs = clean(w.text).split('/')
            lem = (w.get('lemma') or '').split('/')
            morph = w.get('morph') or ''
            mparts = morph[1:].split('/')
            npre = len(lem) - 1
            item = {
                's': segs, 'm': mparts, 'lang': morph[:1],
                'pre': [p.strip() for p in lem[:-1]], 'id': main_lemma(lem[-1]),
                'np': npre,
            }
            if w.get('_maq'):
                item['maq'] = 1
            if w.get('_qere'):
                item['q'] = 1
            ws.append(item)
        out[(int(c), int(v))] = ws
    return out


def verse_regions(ch):
    """Each verse -> list of (paragraph, start, end) in the English text."""
    paras, kinds, vs = ch['paragraphs'], ch['kinds'], ch['verses']
    regs = []
    for i, (pi, off, vn) in enumerate(vs):
        nxt = vs[i + 1] if i + 1 < len(vs) else None
        r = []
        p, s = pi, off
        while True:
            if nxt and p == nxt[0]:
                if nxt[1] > s:
                    r.append((p, s, nxt[1]))
                break
            if kinds[p] != 'heading':
                r.append((p, s, len(paras[p])))
            p += 1
            s = 0
            if p >= len(paras):
                break
        regs.append((vn, r))
    return regs


def form_regex(form):
    parts = [re.escape(x) for x in form.split()]
    return re.compile(NOT_WORD + r'\s+'.join(parts) + END_WORD, re.I)


def prev_word(text, start, floor):
    """The word just before `start` (same paragraph, inside the verse)."""
    m = re.search('(' + WORD + r')(\s+)$', text[floor:start])
    if not m:
        return None
    s = floor + m.start(1)
    return (s, start, m.group(1).lower())


def next_word(text, end, ceil):
    m = re.match(r'(\s+)(' + WORD + ')', text[end:ceil])
    if not m:
        return None
    return (end, end + m.end(2), m.group(2).lower())


def clause_and(text, start, floor):
    """A clause-opening And/Then/So up to five words back (for וַיִּקְטֹל verbs)."""
    seg = text[floor:start]
    # last clause boundary
    cut = max(seg.rfind(ch) for ch in '.!?;:“”"—')
    base = floor + cut + 1 if cut >= 0 else floor
    m = re.match(r'\s*(' + WORD + r')(\s+)', text[base:start])
    if not m:
        return None
    w = m.group(1).lower()
    if w not in CLAUSE_AND:
        return None
    words_between = re.findall(WORD, text[base + m.end():start])
    if len(words_between) > 4:
        return None
    s = base + m.start(1)
    return (s, base + m.end(), w)


def assign(ep, hp, cost_extra, max_gap=0.4):
    """Pair English matches with Hebrew words: as many pairs as possible,
    then the closest positions in the verse (with a small bonus when an
    English "to ___" meets a Hebrew infinitive). Pairs further apart than
    max_gap of the verse are dropped."""
    import itertools
    n, m = len(ep), len(hp)
    def c(i, j):
        return abs(ep[i] - hp[j]) + cost_extra(i, j)
    best, best_cost = [], None
    k = min(n, m)
    if max(n, m) > 7:
        # big lists: pair in order
        return [(i, i) for i in range(k) if abs(ep[i] - hp[i]) <= max_gap]
    for ei in itertools.permutations(range(n), k) if n >= m else [None]:
        pass
    if n >= m:
        for ei in itertools.permutations(range(n), k):
            pairs = [(ei[j], j) for j in range(k)]
            tot = sum(c(i, j) for i, j in pairs)
            if best_cost is None or tot < best_cost:
                best, best_cost = pairs, tot
    else:
        for hj in itertools.permutations(range(m), k):
            pairs = [(i, hj[i]) for i in range(k)]
            tot = sum(c(i, j) for i, j in pairs)
            if best_cost is None or tot < best_cost:
                best, best_cost = pairs, tot
    return [(i, j) for i, j in best if abs(ep[i] - hp[j]) <= max_gap]


PERSON_POSS = {'1cs': {'my'}, '1cp': {'our'}, '2': {'your'}, '3ms': {'his', 'its'}, '3fs': {'her', 'its'}, '3mp': {'their'}, '3fp': {'their'}}
PERSON_OBJ = {'1cs': {'me'}, '1cp': {'us'}, '2': {'you'}, '3ms': {'him', 'it'}, '3fs': {'her', 'it'}, '3mp': {'them'}, '3fp': {'them'}}


def person_words(code, table):
    pgn = code[2:5]   # Sp3ms -> 3ms
    if pgn.startswith('2'):
        return table['2']
    return table.get(pgn, set())


def read_web(path):
    """WEB JSON -> {chapter: {'paragraphs', 'kinds', 'verses'}} (verses as
    [paragraph, offset, verse number], the same shape as the Covenant reader)."""
    items = json.load(open(path, encoding='utf-8'))
    out = {}
    cur = None
    for it in items:
        t = it['type']
        if t == 'paragraph start':
            cur = None
        elif t == 'paragraph text':
            c, v = it['chapterNumber'], it['verseNumber']
            ch = out.setdefault(c, {'paragraphs': [], 'kinds': [], 'verses': []})
            if cur is None or cur[0] != c:
                ch['paragraphs'].append('')
                ch['kinds'].append('prose')
                cur = (c, len(ch['paragraphs']) - 1)
            txt = re.sub(r'\s+', ' ', it['value']).strip()
            pi = cur[1]
            para = ch['paragraphs'][pi]
            if para:
                para += ' '
            if not ch['verses'] or ch['verses'][-1][2] != v:
                ch['verses'].append([pi, len(para), v])
            ch['paragraphs'][pi] = para + txt
        elif t == 'paragraph end':
            cur = None
    return out


def main(oshb, webpath):
    vocab = json.load(open(os.path.join(HERE, 'vocab.json'), encoding='utf-8'))
    grammar = json.load(open(os.path.join(HERE, 'grammar.json'), encoding='utf-8'))
    freq = {}
    for fn in os.listdir(os.path.join(oshb, 'wlc')):
        if fn.endswith('.xml') and fn != 'VerseMap.xml':
            for w in ET.parse(os.path.join(oshb, 'wlc', fn)).iter(OSIS + 'w'):
                m = main_lemma((w.get('lemma') or '').split('/')[-1])
                if m[:1].isdigit():
                    freq[m] = freq.get(m, 0) + 1
    alias = {}
    for e in vocab:
        alias[e['id']] = e['id']
        for m in e.get('merge', []):
            alias[m] = e['id']
    byid = {e['id']: e for e in vocab}
    def forms(e):
        out = []
        for f in sorted(e['en'], key=lambda x: -len(x.split('|')[0])):
            f, _, only = f.partition('|')
            out.append((f, form_regex(f), set(only.split(',')) if only else None))
        return out
    regs_for = {e['id']: forms(e) for e in vocab}

    web = read_web(webpath)

    chapters = []       # text.json
    lessons = []
    stats = {'maps': 0, 'skipped_ambiguous': 0}
    for bname, osis, chs in COURSE:
        heb = read_hebrew(oshb, osis)
        for c in chs:
            ch = web[c]
            paras, kinds = ch['paragraphs'], ch['kinds']
            verses = []
            for vn, regions in verse_regions(ch):
                hw = heb[heb_ref(bname, c, vn)]
                # lemma -> Hebrew word indexes, in order
                hpos = {}
                for i, w in enumerate(hw):
                    lid = alias.get(w['id'])
                    if lid and w['lang'] == 'H':
                        if byid[lid].get('join') and hpos.get(lid) and hpos[lid][-1][-1] == i - 1:
                            hpos[lid][-1].append(i)
                        else:
                            hpos.setdefault(lid, []).append([i])
                # English candidates
                cands = []
                for lid in hpos:
                    for form, rx, only in regs_for[lid]:
                        if only and bname not in only:
                            continue
                        for (p, s, e) in regions:
                            for m in rx.finditer(paras[p], s, e):
                                cands.append((m.end() - m.start(), p, m.start(), m.end(), lid))
                cands.sort(key=lambda x: (-x[0], x[1], x[2]))
                taken = []   # (p, s, e, lid)
                claims = {}
                for ln, p, s, e, lid in cands:
                    key = (p, s, e)
                    if key in claims:
                        claims[key].add(lid)
                        continue
                    if any(tp == p and not (e <= ts or s >= te) for tp, ts, te, _ in taken):
                        continue
                    claims[key] = {lid}
                    taken.append((p, s, e, lid))
                good = []
                for p, s, e, lid in taken:
                    if len(claims[(p, s, e)]) > 1:
                        stats['skipped_ambiguous'] += 1
                        continue
                    good.append((p, s, e, lid))
                good.sort(key=lambda x: (x[0], x[1]))
                # where each English match sits in the verse, 0..1
                total = sum(e - s for _, s, e in regions) or 1
                def epos(p, s):
                    acc = 0
                    for rp, rs, re_ in regions:
                        if rp == p and rs <= s <= re_:
                            return (acc + s - rs) / total
                        acc += re_ - rs
                    return 0.5
                pairs = []
                for lid in hpos:
                    E = [g for g in good if g[3] == lid]
                    H = hpos[lid]
                    if not E:
                        continue
                    ep = [epos(g[0], g[1]) for g in E]
                    hp = [(h[0] + .5) / len(hw) for h in H]
                    def extra(i, j, E=E, H=H):
                        g = E[i]
                        w0 = hw[H[j][0]]
                        mm = w0['m'][w0['np']] if w0['np'] < len(w0['m']) else ''
                        if not mm.startswith('V'):
                            return 0
                        pw = prev_word(paras[g[0]], g[1], 0)
                        to_inf = bool(pw and pw[2] == 'to')
                        is_inf = mm[2:3] in ('c', 'a')
                        return -0.15 if to_inf == is_inf else 0.15
                    pairs += [(E[a], H[b]) for a, b in assign(ep, hp, extra)]
                pairs.sort(key=lambda x: (x[0][0], x[0][1]))
                maps = []
                for (p, s, e, lid), idxs in pairs:
                    text = paras[p]
                    vstart = min(rs for rp, rs, re_ in regions if rp == p)
                    vend = max(re_ for rp, rs, re_ in regions if rp == p)
                    mp = {'p': p, 's': s, 'e': e, 'id': lid, 'w': idxs}
                    w = hw[idxs[0]]
                    if len(idxs) == 1:
                        np_ = w['np']
                        main = w['m'][np_] if np_ < len(w['m']) else ''
                        left = s
                        # suffixes
                        suf = []
                        for j in range(np_ + 1, len(w['s'])):
                            code = w['m'][j] if j < len(w['m']) else ''
                            t = code[1:2] if code.startswith('S') else '?'
                            sd = {'t': t}
                            if t == 'p':
                                if main.startswith(('V', 'R')):
                                    nw = next_word(text, e, vend)
                                    if nw and nw[2] in person_words(code, PERSON_OBJ):
                                        sd['a'] = [nw[0], nw[1]]
                                else:
                                    pw = prev_word(text, left, vstart)
                                    if pw and pw[2] in person_words(code, PERSON_POSS):
                                        sd['a'] = [pw[0], pw[1]]
                                        left = pw[0]
                            suf.append(sd)
                        if suf:
                            mp['suf'] = suf
                        # a noun in a construct chain: English "the X of Y"
                        if main.startswith(('Nc', 'Aa')) and main.endswith('c') and not any(c.startswith(('Td', 'Rd')) for c in w['m'][:np_]):
                            pw = prev_word(text, left, vstart)
                            if pw and pw[2] == 'the':
                                mp['the'] = [pw[0], pw[1]]
                                left = pw[0]
                        # prefixes, innermost first
                        pre = []
                        for j in range(np_ - 1, -1, -1):
                            code = w['m'][j] if j < len(w['m']) else ''
                            letter = w['pre'][j]
                            if code.startswith('C'):
                                t = 'c'
                            elif code.startswith('Td'):
                                t = 'd'
                            elif code.startswith('Rd'):
                                t = 'Rd'
                            elif code.startswith('R'):
                                t = 'R'
                            else:
                                t = 'x'
                            pd = {'t': t, 'j': j}
                            pw = prev_word(text, left, vstart)
                            if t == 'd' and pw and pw[2] == 'the':
                                pd['a'] = [pw[0], pw[1]]
                            elif t in ('R', 'Rd') and letter in PREP_EN:
                                if t == 'Rd':
                                    if pw and pw[2] == 'the':
                                        pw2 = prev_word(text, pw[0], vstart)
                                        if pw2 and pw2[2] in PREP_EN[letter]:
                                            pd['a'] = [pw2[0], pw[1]]
                                        else:
                                            pd['a'] = [pw[0], pw[1]]
                                elif pw and pw[2] in PREP_EN[letter]:
                                    pd['a'] = [pw[0], pw[1]]
                            elif t == 'c':
                                if pw and pw[2] in ('and', 'but'):
                                    pd['a'] = [pw[0], pw[1]]
                                elif main.startswith('V') and main[2:3] == 'w':
                                    ca = clause_and(text, left, vstart)
                                    if ca:
                                        pd['a'] = [ca[0], ca[1]]
                                        pd['far'] = 1
                            if 'a' in pd and not pd.get('far'):
                                left = pd['a'][0]
                            pre.append(pd)
                        if pre:
                            mp['pre'] = pre
                        if main.startswith('V') and main[2:3] == 'w':
                            mp['wy'] = 1
                    maps.append(mp)
                    stats['maps'] += 1
                verses.append({'v': vn, 'r': regions, 'he': [
                    {k: w[k] for k in ('s', 'm', 'pre', 'id', 'np', 'maq', 'q', 'lang') if k in w} for w in hw
                ], 'maps': maps, 'href': '%d:%d' % heb_ref(bname, c, vn)})
            chapters.append({'book': bname, 'c': c, 'paragraphs': paras, 'kinds': kinds, 'verses': verses})

    # Lessons, as listed in LESSONS.
    seq = []
    for c, f, t, title in LESSONS:
        ci = [i for i, ch in enumerate(chapters) if ch['c'] == c][0]
        seq.append({'ci': ci, 'book': chapters[ci]['book'], 'c': c, 'from': f, 'to': t, 'title': title})

    def visible(mp, lesson_no):
        if any(s['t'] == 'p' for s in mp.get('suf', [])):
            return lesson_no >= min(k for k, v in GRAMMAR_AT.items() if 'suffix' in v)
        return True

    occ = []  # (lesson index, id) for every visible pairing
    for li, L in enumerate(seq):
        ch = chapters[L['ci']]
        for v in ch['verses']:
            if L['from'] <= v['v'] <= L['to']:
                for mp in v['maps']:
                    occ.append((li, mp['id'], mp))
    known = set()
    for li, L in enumerate(seq):
        here = {}
        for oli, lid, mp in occ:
            if oli == li and lid not in known and visible(mp, li + 1):
                here[lid] = here.get(lid, 0) + 1
        def score(lid):
            future = sum(1 for oli, x, mp in occ if x == lid and oli >= li)
            content = 0 if byid[lid]['pos'].startswith(FUNCTION_POS) else (4 if li < 6 else 1)
            return future * 3 + math.log(1 + freq.get(lid, 1)) + here[lid] + content
        cap = NEW_PER_LESSON
        pick = sorted(here, key=lambda x: -score(x))[:cap]
        known.update(pick)
        g = GRAMMAR_AT.get(li + 1, [])
        lessons.append({'n': li + 1, 'book': L['book'], 'c': L['c'], 'from': L['from'], 'to': L['to'],
                        'title': L['title'], 'new': pick, 'grammar': g,
                        'unlock': [x for x in g if x in UNLOCKS]})

    used_ids = set(x for L in lessons for x in L['new'])
    vocab_out = {}
    for e in vocab:
        if e['id'] in used_ids:
            d = {k: (unicodedata.normalize('NFC', e[k]) if isinstance(e[k], str) else e[k]) for k in ('he', 'tr', 'gloss', 'pos', 'note', 'say') if k in e}
            d['n'] = sum(1 for _, x, _ in occ if x == e['id'])
            d['f'] = freq.get(e['id'], 0) + sum(freq.get(m, 0) for m in e.get('merge', []))
            vocab_out[e['id']] = d

    outdir = os.path.join(REPO, 'hebrew', 'data')
    os.makedirs(outdir, exist_ok=True)
    course = {
        'lessons': lessons, 'vocab': vocab_out, 'grammar': grammar,
        'books': [b for b, _, _ in COURSE],
        'grammar_at': GRAMMAR_AT,
        'alias': {k: v for k, v in alias.items() if k != v and v in used_ids},
    }
    with open(os.path.join(outdir, 'course.json'), 'w', encoding='utf-8') as f:
        json.dump(course, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(outdir, 'text.json'), 'w', encoding='utf-8') as f:
        json.dump({'chapters': chapters}, f, ensure_ascii=False, separators=(',', ':'))
    print('lessons', len(lessons), 'words taught', len(used_ids), 'of', len(vocab), stats)
    unused = [e['id'] + ' ' + e['gloss'] for e in vocab if e['id'] not in used_ids]
    print('not taught:', unused)
    for L in lessons:
        print(L['n'], L['book'], '%d:%d-%d' % (L['c'], L['from'], L['to']), L['title'], [byid[x]['he'] + ' ' + byid[x]['tr'] for x in L['new']], L['grammar'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
