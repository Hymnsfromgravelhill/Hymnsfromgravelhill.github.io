# Hymns from Gravel Hill — Hymn Browser

This repository is a **static website** (no backend) designed for **GitHub Pages** hosting.

## Features
- Switch between hymn books (datasets)
- Search by **number, title, lyrics, author**
- Sort by number or alphabetical
- Favorites (stored locally in your browser)
- Clean list view + hymn detail view
- Copy + Print
- Light / dark / match-device theme (button in the header, remembered)
- Results update as you type, even while a hymn is open
- Android app (see `android/`): the same hymn books with a phone-first layout, works offline
- Hymn books in English, Spanish (Español) and Tamil (தமிழ்); the book list groups them by language
- Hymn book repository for the From Gravel Hill Bible app (see `bible-repo/`), built from the same files

## Privacy
See [privacy.html](privacy.html): no accounts and nothing personal collected. The Android app has no analytics; the website uses Google Analytics 4 (`assets/js/analytics.js`, property hymns.fromgravelhill.ca) to count visits.

## One set of hymn files, three places
Every hymn book lives once, in `hymnals/*.txt`, and is listed in `config.json`. From there it reaches:

1. **The website** (this repository on GitHub Pages) – reads the files directly.
2. **The Hymns from Gravel Hill Android app** – the `Build Android app` workflow copies them into the app.
3. **The From Gravel Hill Bible app** – `tools/build_bible_repo.py` turns them into a hymn book
   repository in `bible-repo/`. In the Bible app: **Hymns → Hymn books → Manage repositories →
   Add repository**, and paste:

       https://hymns.fromgravelhill.ca/bible-repo/index.json

After changing or adding a hymn file, run this once before committing (the `Check Bible app hymn
repository` workflow fails if you forget):

```bash
python tools/build_bible_repo.py
```

### Adding a hymn book
1. Put the book in `hymnals/` in the TXT format (a JSON hymn book in the Basic Bible format can be
   converted with `python tools/json_to_txt.py SOURCE.json hymnals/NAME.txt --title "Title"`).
2. Add it to `config.json` (`name`, `path`, `type: "txt"`, `language`: `en`, `es`, `ta`, ...).
3. Add an entry for it to `bible-repo/books.json` (an `id` made of lower-case letters, digits and
   dashes, plus any publisher / copyright details).
4. Run `python tools/build_bible_repo.py` and commit everything.

To take a book down from the Bible app, remove it from `bible-repo/books.json`, add its `id` to
`withdrawn` there, and rebuild.

## Credits
Built and maintained by [From Gravel Hill Enterprises](https://fromgravelhill.ca/).

The Spanish and Tamil hymn books, and the idea of a hymn book repository for the Bible app, come
from PopGTN's work ([Basic Bible](https://github.com/PopGTN) and his hymn book repository). With
thanks.

## Local testing
This site supports two ways to test locally:

```bash
python -m http.server 8000
```
Open `http://localhost:8000/`
