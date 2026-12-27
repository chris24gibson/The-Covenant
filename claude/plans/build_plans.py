#!/usr/bin/env python3
"""Build the web reader's reading plans (fsb-plans.json).

Four plans: the Bible in a year (365 days) and in 90 days, each in book order
or in the chronological order of fsb-chrono.json. Every plan covers the 66
books once, as the reader has them (Esther and Daniel with their Greek
additions, as in the chronological order); the Apocrypha section is left out,
as it is from the chronological edition.

A plan is cut from the reader's own pages, so each day starts and ends where
a page does: a whole chapter in book order, or a chapter (or the part of one
that a chronological passage covers) in chronological order. The days are
balanced by word count, so a day of genealogies and a day of Psalm 119 read
about the same length.

Each day stores its pages as [book, chapter] (book order) or
[book, chapter, firstVerse, lastVerse] (chronological), which is how the
reader finds them, plus a short label such as "Genesis 1–3".

Usage: python3 claude/plans/build_plans.py
Rerun after any change to fsb-content.json or fsb-chrono.json.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
content = json.load(open(os.path.join(ROOT, 'fsb-content.json'), encoding='utf-8'))
chrono = json.load(open(os.path.join(ROOT, 'fsb-chrono.json'), encoding='utf-8'))

CANON = [t for t in content['testaments'] if t['name'] != 'Apocrypha']
BOOKS = {b['name']: b for t in content['testaments'] for b in t['books']}
WORDS_PER_MIN = 200
WORD = re.compile(r"[A-Za-z0-9\u00C0-\u024F’']+")


def verse_words(ch):
    """Words in each verse of a chapter: {verse: words}. Headings don't count."""
    out = {}
    by_p = {}
    for p, off, v in ch['verses']:
        by_p.setdefault(p, []).append((off, v))
    cur = None
    for i, text in enumerate(ch['paragraphs']):
        kind = (ch.get('kinds') or [None] * len(ch['paragraphs']))[i]
        marks = sorted(by_p.get(i, []))
        if kind in ('heading', 'label') and not marks:
            continue
        text = re.sub(r'</?w:[^>]*>', '', str(text))
        pos = 0
        segs = []
        for off, v in marks:
            if off > pos and cur is not None:
                segs.append((cur, text[pos:off]))
            cur, pos = v, off
        if cur is not None:
            segs.append((cur, text[pos:]))
        for v, s in segs:
            out[v] = out.get(v, 0) + len(WORD.findall(s))
    return out


def span(ch):
    vs = [m[2] for m in ch['verses']]
    return (min(vs), max(vs)) if vs else (1, 1)


def canon_pages():
    pages = []
    for t in CANON:
        for b in t['books']:
            for ch in b['chapters']:
                w = sum(verse_words(ch).values())
                pages.append({'ref': [b['name'], ch['number']], 'book': b['name'],
                              'c': ch['number'], 'whole': True, 'w': w})
    return pages


def chrono_pages():
    """The chronological reader's pages, built exactly as buildChronoIndex does."""
    pages = []
    for part in chrono['parts']:
        for ps in part['passages']:
            b = BOOKS[ps['book']]
            for ch in b['chapters']:
                n = ch['number']
                if n < ps['from'][0] or n > ps['to'][0]:
                    continue
                lo, hi = span(ch)
                a = ps['from'][1] if n == ps['from'][0] else lo
                z = ps['to'][1] if n == ps['to'][0] else hi
                vw = verse_words(ch)
                w = sum(c for v, c in vw.items() if a <= v <= z)
                pages.append({'ref': [b['name'], n, a, z], 'book': b['name'], 'c': n,
                              'a': a, 'z': z, 'whole': a <= lo and z >= hi, 'w': w})
    return pages


def split(pages, days):
    """Cut the pages into `days` runs of about equal length, none empty."""
    out, i, left = [], 0, sum(p['w'] for p in pages)
    for d in range(days):
        rest = days - d
        if rest == 1:
            out.append(pages[i:])
            break
        target = left / rest
        j, acc = i, 0
        # take pages while the day gets closer to its target, keeping one page
        # for every day still to come
        while j < len(pages) - (rest - 1):
            w = pages[j]['w']
            if j > i and abs(acc + w - target) > abs(acc - target):
                break
            acc += w
            j += 1
        out.append(pages[i:j])
        left -= acc
        i = j
    assert sum(len(d) for d in out) == len(pages) and all(out)
    return out


def short(book):
    return 'Psalm' if book == 'Psalms' else book


def runs(day):
    """The day's pages as runs a reader would name: [[label, first page], ...],
    such as 'Genesis 1–3' or '1 Kings 2:13–46'."""
    out = []
    for i, p in enumerate(day):
        r = out[-1] if out else None
        if (r and r['book'] == p['book'] and r['whole'] and p['whole']
                and p['c'] == r['c2'] + 1):
            r['c2'] = p['c']
            continue
        out.append({'book': p['book'], 'c1': p['c'], 'c2': p['c'], 'whole': p['whole'],
                    'a': p.get('a'), 'z': p.get('z'), 'at': i})
    named = []
    for r in out:
        name = r['book']
        if name == 'Psalms':
            name = 'Psalm' if r['c1'] == r['c2'] else 'Psalms'
        if not r['whole']:
            t = f"{name} {r['c1']}:{r['a']}\u2013{r['z']}"
        elif r['c1'] == r['c2']:
            t = f"{name} {r['c1']}"
        else:
            t = f"{name} {r['c1']}\u2013{r['c2']}"
        named.append([t, r['at']])
    return named


LABEL_MAX = 44


def label(rs):
    """A short name for the day: its runs if they fit, else first to last."""
    full = ' \u00b7 '.join(r[0] for r in rs)
    if len(full) <= LABEL_MAX:
        return full
    return rs[0][0] + ' to ' + rs[-1][0]


def build(pages, days):
    cut = split(pages, days)
    total = sum(p['w'] for p in pages)
    return {
        'days': [{'label': label(runs(d)), 'runs': runs(d), 'pages': [p['ref'] for p in d]}
                 for d in cut],
        'words': total,
        'minutes': round(total / days / WORDS_PER_MIN),
    }


def main():
    cp, kp = canon_pages(), chrono_pages()
    # Every verse of the 66 books once, in both orders.
    # 1,189 chapters, plus Daniel 13 and 14, which the reader keeps in Daniel
    assert len(cp) == 1191, len(cp)
    seen = {}
    for p in kp:
        for v in range(p['a'], p['z'] + 1):
            key = (p['book'], p['c'], v)
            assert key not in seen, key
            seen[key] = 1
    plans = {}
    for days, length in ((365, 'year'), (90, '90')):
        plans[f'{length}-canon'] = build(cp, days)
        plans[f'{length}-chrono'] = build(kp, days)
    out = {'note': 'Built by claude/plans/build_plans.py from fsb-content.json and fsb-chrono.json.',
           'plans': plans}
    path = os.path.join(ROOT, 'fsb-plans.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    for k, p in plans.items():
        print(f"{k}: {len(p['days'])} days, about {p['minutes']} min a day; "
              f"first {p['days'][0]['label']!r}, last {p['days'][-1]['label']!r}")
    print('wrote', path, os.path.getsize(path), 'bytes')


if __name__ == '__main__':
    main()
