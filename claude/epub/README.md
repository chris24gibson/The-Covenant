# Kindle eBook (EPUB 3)

`build_epub.py` builds Vol. 1 (Old and New Testaments with notes) as a reflowable EPUB 3 that KDP takes directly for the Kindle eBook. It reads `fsb-content.json`, the `claude/print-notes-*.json` lists and `README.md` straight from the repo; it does not convert the print PDF.

```
python3 claude/epub/build_epub.py TheCovenant-Vol1-Kindle.epub --pn PN_DIR
```

- `--pn PN_DIR`: a folder holding the nine note lists that live only in the claude.ai Bible project (Genesis, Exodus, Leviticus, Numbers, Deuteronomy, Joshua, Judges, Ruth, Matthew), saved as `genesis.json` and so on.
- By default the 233 cut-first notes in `claude/print-tools/cutfirst.json` are left out, so the eBook carries the same 1,571 notes as the print book. `--all-notes` keeps all 1,804.
- `--readme FILE`: the text for "A Note on This Translation" (default `README.md`; the poetry line "Poetry and song are set apart as indented lines." comes with PR #307).

Notes: a small superscript letter (a, b, c, restarting each chapter) follows the last words of the verse the note belongs to. It links to the note (`epub:type="noteref"` to an `aside epub:type="footnote"`, so Kindle shows a pop-up). The notes also stand together at the end of each chapter, and each note's reference links back to the verse.

Front matter: title page, copyright page (no ISBN; KDP needs none for an eBook), contents, A Note on This Translation, About the Notes (with the abbreviations). Each book opens with a row of chapter links. The navigation lists testaments, books and chapters. Cover: Pop's cover (`claude/epub/cover.jpg`, 1664×2496) is embedded as the book's cover image (`properties="cover-image"` plus `<meta name="cover">`, no HTML cover page), as KDP asks; `--cover FILE` uses another. KDP also takes the same image as the separate marketing cover upload.

Check the result with EPUBCheck (`java -jar epubcheck.jar FILE.epub`, from github.com/w3c/epubcheck releases); the Dec 5 build passed with no errors or warnings.
