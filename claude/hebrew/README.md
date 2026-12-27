# Ruth in Hebrew: build notes

The app lives in `hebrew/` and is served by GitHub Pages at `/hebrew/` beside the Covenant reader. It has its own manifest and service worker, scoped to `hebrew/`, so it installs as its own app and never touches the reader's offline files.

## Files

- `hebrew/index.html`, `hebrew/app.js`: the app (Covenant "Gallery" look: Inter, black and white, one red accent; Noto Serif Hebrew for Hebrew).
- `hebrew/data/course.json`: lessons, the words each lesson teaches, glosses, grammar notes.
- `hebrew/data/text.json`: the WEB's Ruth, the Hebrew of each verse with lemma and parsing, and which English words stand for which Hebrew words.
- `hebrew/sw.js`, `hebrew/manifest.webmanifest`, `hebrew/icons/`: the installable, offline app.

## Sources

- English: World English Bible (public domain). Taken from the `world-english-bible` npm package (`json/ruth.json`), checked against eBible.org.
- Hebrew: Westminster Leningrad Codex (public domain), with lemmas and parsing from the Open Scriptures Hebrew Bible (`morphhb`), CC BY 4.0. The credit line is in the app's About panel. Accents are stripped; ketiv is replaced by qere.
- Glosses, notes, lessons and questions: written for this app (`vocab.json`, `grammar.json`).

## Rebuilding the data

```
npm pack morphhb world-english-bible        # downloads the two data packages; runs nothing
tar xzf morphhb-*.tgz -C /tmp/oshb
tar xzf world-english-bible-*.tgz -C /tmp/web
python3 claude/hebrew/build_hebrew.py /tmp/oshb/package /tmp/web/package/json/ruth.json
```

The build prints each lesson's new words and any vocabulary word that never got taught.

- `vocab.json`: one entry per word taught. `en` lists the English forms the WEB uses for it; a form with `|Book` only counts in that book. `merge` folds another lemma number into the entry.
- `grammar.json`: the grammar notes. `GRAMMAR_AT` in the build script says which lesson shows each note. `conj`, `article`, `prep` and `suffix` also switch on that part of the word on screen; until then a learned word shows without its "and," "the," preposition or ending.
- `LESSONS` in the build script sets the lesson breaks and titles.

## How the matching works

For each verse, an English word is paired with a Hebrew word only when that Hebrew word is in the verse and the English word is one of its listed forms. When a word appears more than once, pairs go by position in the verse (with a nudge for "to ___" and infinitives), and pairs too far apart are dropped. English "and," "the," prepositions and possessives that the Hebrew carries as prefixes or endings are folded into the Hebrew word when they sit right beside it.

## Icons

`python3 claude/hebrew/make_icons.py NotoSerifHebrew-SemiBold.ttf hebrew/icons`: רות in the Covenant icon's navy and gold.
