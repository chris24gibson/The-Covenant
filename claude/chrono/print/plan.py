# plan.py OUT.json : the chronological print plan from fsb-chrono.json and fsb-content.json.
# Each part lists its passages; each passage has its book, its printed heading ("JOB", "PSALM 90",
# "1 KINGS 2:13–46") and, per chapter, the verse range it covers.
import json, sys
REPO = '/home/user/fireside-bible'
C = json.load(open(f'{REPO}/fsb-chrono.json'))
D = json.load(open(f'{REPO}/fsb-content.json'))
B = {b['name']: b for t in D['testaments'] for b in t['books']}
def span(ch):
    vs = [m[2] for m in ch.get('verses', [])]
    return (min(vs), max(vs)) if vs else (1, 1)
def label(ps):
    bk = B[ps['book']]; chs = {c['number']: c for c in bk['chapters']}
    f, t = ps['from'], ps['to']; fs, ts = span(chs[f[0]]), span(chs[t[0]])
    wf, wt = f[1] <= fs[0], t[1] >= ts[1]; nums = sorted(chs)
    name = bk['name']
    if f[0] == nums[0] and t[0] == nums[-1] and wf and wt: return name
    if name == 'Psalms' and f[0] == t[0]: name = 'Psalm'
    if f[0] == t[0]: return f'{name} {f[0]}' + ('' if wf and wt else f':{f[1]}–{t[1]}')
    if wf and wt: return f'{name} {f[0]}–{t[0]}'
    return f'{name} {f[0]}:{f[1]}–{t[0]}:{t[1]}'
parts = []
for part in C['parts']:
    pp = {'title': part['title'], 'passages': []}
    for ps in part['passages']:
        bk = B[ps['book']]; chs = []
        for ch in bk['chapters']:
            n = ch['number']
            if n < ps['from'][0] or n > ps['to'][0]: continue
            lo, hi = span(ch)
            a = ps['from'][1] if n == ps['from'][0] else lo
            b = ps['to'][1] if n == ps['to'][0] else hi
            chs.append({'c': n, 'a': a, 'b': b, 'opens': a <= lo})
        pp['passages'].append({'book': ps['book'], 'label': label(ps), 'chapters': chs})
    parts.append(pp)
json.dump({'parts': parts}, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
print('parts', len(parts), 'passages', sum(len(p['passages']) for p in parts))
