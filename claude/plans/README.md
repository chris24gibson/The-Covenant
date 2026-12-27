# Reading plans (Dec 27, 2026)

The web reader's reading plans: the Bible in a year (365 days) or in 90 days, each in book order or in the chronological order of `fsb-chrono.json`. Pop asked for both lengths with the reader's choice of order.

- **What they cover:** the 66 books, as the reader has them (Esther and Daniel keep their Greek additions, as in the chronological order). The Apocrypha section is left out, as it is from the chronological edition.
- **How days are cut:** from the reader's own pages, so a day starts and ends where a page does (a whole chapter in book order; a chapter or the part of one a passage covers in chronological order). Days are balanced by word count: about 10 minutes a day for a year, about 42 for 90 days.
- **Build:** `python3 claude/plans/build_plans.py` writes `fsb-plans.json` at the repo root. Rerun it after any change to `fsb-content.json` or `fsb-chrono.json`.
- **In the reader:** "Reading plan" sits in the menu above the Hebrew link. Progress (which plan is running, its start date, the days marked read) is saved in the browser on that device, under `fsb-plan`, like bookmarks. Each plan keeps its own progress, so changing plans loses nothing. A strip under each chapter of the plan's reading shows the day, offers the next passage when it isn't the next page (book order skips the Apocrypha), and marks the day read at its end. The service worker saves `fsb-plans.json` for offline use.
