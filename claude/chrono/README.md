# Chronological order (Dec 11, 2026)

Our own chronological reading order for the Fireside Bible, built on the general plan of a chronological Bible (events in the order they happened, psalms and prophets placed with their history, the Gospels woven into one account, Paul's letters placed where Acts shows him writing them). Only the Fireside text is used; there is no connecting narration.

Pop's choices: our own order (Dec 11), the Gospels woven by section with every verse kept, the Apocrypha left out (66 books only), and the print book with no notes in one volume set like Vol. 2.

- `order-ot.txt`, `order-nt.txt`: the order. `## Part` starts a part; each line is `Book ch`, `Book ch-ch` or `Book ch:v-ch:v`, with an optional ` | reason` that is not printed.
- `build_order.py`: checks the order against `fsb-content.json` (every verse once, no book missed, every passage starting at a section heading and ending where a section ends) and writes `fsb-chrono.json` at the repo root, which the web reader's Chronological mode reads:

      python3 claude/chrono/build_order.py claude/chrono/order-ot.txt claude/chrono/order-nt.txt

Rerun it after any change to the order or to the section headings in `fsb-content.json`.

## Print edition (`print/`)

One KDP volume, 7×10, 66 books, no notes, set like Vol. 2 (8.5 on 9.2 pt, two columns). **741 pages**: 12 of front matter (half title, title, copyright, contents of the 24 parts, "Finding a Book" with the pages where each book's passages begin, "About This Edition", "A Note on This Translation") and a 729-page body. Each part opens on a new page with its title across the page; each passage opens with a heading naming its book and verses ("JOB", "PSALM 59", "1 KINGS 2:13–46"); the running head names the books and chapters on the page ("1 SAMUEL 18–19 – PSALM 59").

- `build.sh` runs it all: `prep.py BOOK 0 0` for the 66 books (`books66.json`), `plan.py` (the passages and their headings from `fsb-chrono.json`), `build_chrono.js` (the DOCX), `patch.py` and LibreOffice, `mkvol_chrono.py` (running heads and page numbers), `frontmatter_chrono.py` (front matter, the 0.1" gutter shift, the KDP margin check), and `wordcheck.py` (every word of the 66 books present as often as in `fsb-content.json`).
- Setup is as in `claude/print-tools/README.md`. Static Gelasio can be made from Google Fonts' variable `Gelasio[wght].ttf` and `Gelasio-Italic[wght].ttf` with `fontTools.varLib.instancer` (wght 400 and 700); fontconfig then uses Gelasio for the DOCX's Georgia.
- Placeholders for Pop: the ISBN on the copyright page reads "ISBN [to come: Chronological Edition]"; the title page reads "The Chronological Edition / The Old and New Testaments in the Order of Events".
