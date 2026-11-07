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

## Privacy
See [privacy.html](privacy.html): no accounts, no tracking, nothing collected.

## Credits
Built and maintained by [From Gravel Hill Enterprises](https://fromgravelhill.ca/).

## Local testing
This site supports two ways to test locally:

```bash
python -m http.server 8000
```
Open `http://localhost:8000/`
