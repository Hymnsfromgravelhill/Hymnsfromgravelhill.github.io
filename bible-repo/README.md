# Hymn book repository for the From Gravel Hill Bible app

Built and maintained by [From Gravel Hill Enterprises](https://fromgravelhill.ca/).

Address to add in the Bible app (**Hymns → Hymn books → Manage repositories → Add repository**):

    https://hymns.fromgravelhill.ca/bible-repo/index.json

| File | What it is |
|---|---|
| `books.json` | Details for each book: id, short title, publisher, copyright, rights status. Edit by hand. |
| `index.json` | The repository index the app reads. Generated – don't edit. |
| `hymnals/*.json.gz` | Each book in the app's hymnal v1 format, gzipped. Generated – don't edit. |

The hymns themselves come from `../hymnals/*.txt` (the same files as the website and the Android
app) and each book's title and language from `../config.json`. Rebuild after any change, from the
repository root:

    python tools/build_bible_repo.py           # rebuild
    python tools/build_bible_repo.py --check   # only check it is up to date

Commit `index.json` and `hymnals/` together: the app refuses a book whose size or SHA-256 checksum
doesn't match the index.

Book options in `books.json` besides the standard book fields: `source` (file name in
`../hymnals/`), and `topLineIsAuthor: true` when the line under each hymn's title is its author.

Format reference: `docs/repositories.md` in the bible-data repository. Based on PopGTN's hymn book
repository and build script, with thanks.
