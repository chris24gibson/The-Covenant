#!/bin/bash
# build.sh : the chronological Fireside Bible for KDP -> /home/claude/print/FiresideBible-Chronological.pdf
# 66 books, no notes, 8.5 on 9.2 pt as Vol. 2, 7x10, two columns; each part on a new page.
# Needs the work folder /home/claude/print (copy claude/print-tools/* there), /home/claude/fireside-bible
# linked to the repo, static Gelasio in /root/.fonts/gelasio-static/, LibreOffice, and the docx package for node.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); cd /home/claude/print
export NODE_PATH=${NODE_PATH:-$(npm root -g)}
python3 -c "import json;print('\n'.join(json.load(open('$HERE/books66.json'))))" | xargs -P4 -I{} python3 prep.py "{}" 0 0 >/dev/null
python3 "$HERE/plan.py" chrono_plan.json
SZ=17 LEAD=184 CHA=60 node "$HERE/build_chrono.js" chrono_plan.json CHRONO_test.docx
python3 patch.py CHRONO_test.docx
soffice -env:UserInstallation=file:///tmp/lo_chrono --headless --convert-to pdf --outdir . CHRONO_test.docx >/dev/null 2>&1
python3 "$HERE/wordcheck.py" CHRONO_test.pdf
python3 "$HERE/mkvol_chrono.py" CHRONO_test.pdf CHRONO-final.pdf chrono_plan.json
python3 "$HERE/frontmatter_chrono.py" CHRONO-final.pdf FiresideBible-Chronological.pdf chrono_plan.json
python3 "$HERE/wordcheck.py" FiresideBible-Chronological.pdf
