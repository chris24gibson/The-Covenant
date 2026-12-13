# wordcheck.py BODY.pdf : every word of the 66 books' text (section heads aside) is in the PDF, as often as in fsb-content.json
import json, re, subprocess, sys
from collections import Counter
D = json.load(open('/home/user/fireside-bible/fsb-content.json'))
norm = lambda s: re.findall(r"[a-z0-9]+", re.sub(r"(?<=\w)-(?=\w)", '', s.lower().replace('’', "'").replace("'", '')))  # pdftotext joins words hyphenated at a line end
want = Counter()
for t in D['testaments']:
    if t['name'] == 'Apocrypha': continue
    for b in t['books']:
        for c in b['chapters']:
            for p, k in zip(c['paragraphs'], c['kinds']):
                if k != 'heading': want.update(norm(p.replace('*', '')))
got = Counter(norm(subprocess.run(['pdftotext', sys.argv[1], '-'], capture_output=True, text=True).stdout))
miss = {w: n - got[w] for w, n in want.items() if got[w] < n}
print('words in text', sum(want.values()), 'missing kinds', len(miss), 'missing total', sum(miss.values()))
print(sorted(miss.items(), key=lambda x: -x[1])[:25])
sys.exit(1 if miss else 0)
