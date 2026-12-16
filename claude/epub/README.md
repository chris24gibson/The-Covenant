# Kindle eBook (EPUB 3)

`build_epub.py` builds each of the three editions as a reflowable EPUB 3 that KDP takes directly for the Kindle eBook. It reads `fsb-content.json`, `fsb-chrono.json`, the `claude/print-notes-*.json` lists and `README.md` straight from the repo; it does not convert the print PDFs.

```
python3 claude/epub/build_epub.py TheCovenant-Vol1-Kindle.epub                               # Vol. 1, with notes
python3 claude/epub/build_epub.py TheCovenant-Vol2-Kindle.epub --edition vol2                # Vol. 2, with the Apocrypha
python3 claude/epub/build_epub.py TheCovenant-Chronological-Kindle.epub --edition chrono     # the Chronological Edition
```

- `--edition vol2` (Dec 15): the 66 books with the Apocrypha (Tobit to 2 Maccabees) between the Testaments, as the print Vol. 2; no notes, so no note letters and no "About the Notes"; "A Note on This Translation" keeps its paragraph on the Apocrypha. Title page "Volume Two / The Old and New Testaments with the Apocrypha".
- `--edition chrono` (Dec 15): the 66 books in the order of `fsb-chrono.json`, in its 24 parts, no notes, as the print chronological edition (`claude/chrono/print`). Each part starts a new file under "PART ONE / THE BEGINNING"; each passage opens with the print's heading ("JOB", "PSALM 59", "1 KINGS 2:13–46"), and a passage that runs over more than one chapter shows "Chapter N" where each new chapter starts. Front matter: contents (the parts), "Finding a Book" (each book's passages as links, in the order they come), "About This Edition" (the print's text, with the sentence on page heads and page numbers changed to point to "Finding a Book") and "A Note on This Translation". The navigation lists the parts and their 516 passages. The build checks that every section of the 66 books is used once.
- Vol. 2 and the chronological edition carry Pop's same cover (it names no volume), no ISBN, and their own book ids.
- `--pn PN_DIR`: no longer needed; the nine note lists that once lived only in the claude.ai Bible project are in `claude/` now. It still reads a list from that folder for any book whose `claude/print-notes-*.json` is missing.
- By default the 233 cut-first notes in `claude/print-tools/cutfirst.json` are left out, so the eBook carries the same 1,571 notes as the print book. `--all-notes` keeps all 1,804.
- `--readme FILE`: the text for "A Note on This Translation" (default `README.md`; the poetry line "Poetry and song are set apart as indented lines." comes with PR #307).

Notes: a small superscript letter (a, b, c, restarting each chapter) follows the last words of the verse the note belongs to. It links to the note (`epub:type="noteref"` to an `aside epub:type="footnote"`, so Kindle shows a pop-up). The notes also stand together at the end of each chapter, and each note's reference links back to the verse.

Vol. 1 front matter: title page, copyright page (no ISBN; KDP needs none for an eBook), contents, A Note on This Translation, About the Notes (with the abbreviations). Each book opens with a row of chapter links. The navigation lists testaments, books and chapters. Cover: Pop's cover (`claude/epub/cover.jpg`, 1664×2496) is embedded as the book's cover image (`properties="cover-image"` plus `<meta name="cover">`, no HTML cover page), as KDP asks; `--cover FILE` uses another. KDP also takes the same image as the separate marketing cover upload.

Check the result with EPUBCheck (`java -jar epubcheck.jar FILE.epub`, from github.com/w3c/epubcheck releases). On Dec 15 all three (Vol. 1 as built Dec 13, Vol. 2, chronological) passed EPUBCheck 5.2.1 with no errors or warnings, and every word of their books matched `fsb-content.json` word for word.
