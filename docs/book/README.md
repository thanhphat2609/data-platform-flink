# Streams and Icebergs

A short book in plain words: what Grab does with Flink, what Netflix does with Iceberg, and what we built from both.

<img src="cover.svg" width="260" alt="The cover: an iceberg in the sea, with streams of data around it">

| | Chapter |
|---|---|
| | [About this book](00-about.md) |
| 1 | [The problem](01-the-problem.md) |
| 2 | [Flink in plain words](02-flink.md) |
| 3 | [What Grab does with Flink](03-grab.md) |
| 4 | [What Netflix does with Iceberg](04-netflix.md) |
| 5 | [What we built](05-our-platform.md) |
| 6 | [The demo, step by step](06-the-demo.md) |
| 7 | [What we learned](07-what-we-learned.md) |
| | [Words](08-words.md), [Sources](09-sources.md) |

## For an e-reader

`make book` makes the EPUB in `dist/`. It needs `pandoc`, and the browser of the web tests (`npx playwright install chromium` in `apps/web`). To read it on a Kindle, send the file to the Kindle's own mail address, from an address that Amazon knows.

When a picture of the demo changes its layout, look at `PARTS` in `scripts/build_book.mjs`: it says which part of each picture goes into the book.
