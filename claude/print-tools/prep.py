# prep.py BOOK MAXPER WORDS [NOTELIST.json]
# Build print blocks straight from the pinned verse markers in fsb-content.json
# (align.py retired), choose/trim notes, and write BOOK.print.json.
# If NOTELIST.json is given ({"1": [{"v":..,"orig":..,"why":..}, ...]}), those
# hand-picked, hand-trimmed notes are used instead of the automatic rule.
import json, re, sys
BOOK = sys.argv[1]; MAXPER = int(sys.argv[2]); WMAX = int(sys.argv[3])
NOTELIST = sys.argv[4] if len(sys.argv) > 4 else None
d = json.load(open('/home/claude/the-covenant/fsb-content.json'))
N = json.load(open('/home/claude/the-covenant/fsb-notes.json')).get(BOOK, {})
bk = [b for t in d['testaments'] for b in t['books'] if b['name'] == BOOK][0]

def blocks_for(ch):
    paras, kinds, marks = ch['paragraphs'], ch['kinds'], ch.get('verses')
    if marks is None:
        sys.exit(f'{BOOK} {ch["number"]}: no pinned markers (run align.py as a stopgap)')
    by_p = {}
    for pi, off, v in marks:
        by_p.setdefault(pi, []).append((off, v))
    out = []; pending = None
    for pi, (p, k) in enumerate(zip(paras, kinds)):
        if k == 'heading':
            pending = p; continue
        cuts = sorted(by_p.get(pi, []))
        segs = []
        if not cuts or cuts[0][0] > 0:
            end = cuts[0][0] if cuts else len(p)
            segs.append([None, p[:end].rstrip()])
        for j, (off, v) in enumerate(cuts):
            end = cuts[j + 1][0] if j + 1 < len(cuts) else len(p)
            segs.append([v, p[off:end].rstrip()])
        # lossless check: rejoining the segments gives the paragraph back
        assert ' '.join(s for _, s in segs) == p.rstrip(), (ch['number'], pi)
        out.append({'kind': k, 'heading': pending, 'segs': segs})
        pending = None
    return out

KEY = r'\b(MT|Masoretic|LXX|Septuagint|Qumran|ketiv|qere|pun|wordplay|play on|sounds like|name|means|literally|echo|same word|same verb|same root|Hebrew)\b'
def trim(t):
    sents = re.split(r'(?<=[.!?])\s+', t.strip()); out = []
    for s in sents:
        if len(' '.join(out + [s]).split()) > WMAX and out: break
        out.append(s)
        if len(' '.join(out).split()) >= WMAX * 0.6: break
    r = ' '.join(out); w = r.split()
    if len(w) > WMAX: r = ' '.join(w[:WMAX]).rstrip(',;:') + '…'
    return r

hand = json.load(open(NOTELIST)) if NOTELIST else None
res = {}; kept = 0; words = 0; nmarks = 0
for ch in bk['chapters']:
    c = str(ch['number']); blocks = blocks_for(ch); nmarks += len(ch['verses'])
    fn = []
    if hand is not None:
        for x in hand.get(c, []):
            fn.append({'v': int(x['v']), 'ref': x.get('ref', f'{c}:{x["v"]}'), 'orig': x['orig'], 'why': x['why']})
    else:
        notes = N.get(c, {}).get('notes', []) if MAXPER else []   # no notes asked for (Vol. 2)
        scored = [(len(re.findall(KEY, x['why'])) + (2 if j == 0 else 0), j, x) for j, x in enumerate(notes)]
        pick = sorted(sorted(scored, key=lambda t: -t[0])[:MAXPER], key=lambda t: t[1])
        for sc, j, x in pick:
            m = re.match(r'(?:(\d+):)?(\d+)', x['v']); vc = int(m.group(1) or c); vv = int(m.group(2))
            if vc != int(c): vv = 1
            orig = x['original'].split('·')[0].split('  ')[0].strip(' —')
            fn.append({'v': vv, 'ref': f'{c}:{vv}', 'orig': orig, 'why': trim(x['why'])})
    for n in fn:
        kept += 1; words += len((n['orig'] + ' ' + n['why']).split())
    res[c] = {'blocks': blocks, 'notes': fn}
json.dump(res, open(f'/home/claude/print/{BOOK}.print.json', 'w'), ensure_ascii=False)
print('chapters', len(res), 'markers', nmarks, 'notes kept', kept, 'words', words)
