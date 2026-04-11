# text-style-analysis

Local-first scaffold for analyzing literary texts by sentence-level metrics
(word count, rolling stats, distributions) across books and authors.

## Data flow

```
books.toml entry (optional source_url)
        │   urllib fetch if missing
        ▼
data/raw/<book_id>.txt
        │   clean_text: normalize → strip Gutenberg markers →
        │   strip [Illustration:…] blocks → strip italic `_` →
        │   trim front/backmatter (anchored on first chapter heading) →
        │   drop chapter heading lines
        ▼
data/interim/<book_id>.cleaned.txt
        │   split paragraphs → spaCy sentence split →
        │   word/char counts → drop word_count==0 → re-index
        ▼
data/interim/<book_id>.sentences.parquet
        │   polars aggregation across books
        ▼
data/processed/book_summary.parquet
```

All stages are idempotent: existing artifacts are reused unless `--force`
is passed.

## Quick start

```bash
uv run python scripts/run_pipeline.py
```

That's it. On first run `uv` syncs dependencies, the pipeline downloads
the spaCy English model if it's missing, and any book with a `source_url`
is fetched into `data/raw/`. Subsequent runs are cached.

Force a full rebuild:

```bash
uv run python scripts/run_pipeline.py --force
```

## Register a book

Edit `books.toml`:

```toml
[[books]]
book_id = "pride_prejudice"
title = "Pride and Prejudice"
author = "Jane Austen"
source_url = "https://www.gutenberg.org/cache/epub/1342/pg1342.txt"
```

`source_url` is optional — omit it and drop the file yourself at
`data/raw/<book_id>.txt`. The raw path is always derived from `book_id`.

## Explore

```bash
uv run jupyter lab
```

Open `notebooks/01_explore.ipynb`.

## Cleaning

`clean_text` in `src/text_style_analysis/clean.py` runs in order:

1. Normalize line endings.
2. Strip Project Gutenberg `*** START ***` / `*** END ***` markers.
3. Strip `[Illustration: …]` and similar bracketed editor blocks (iteratively, so nested brackets unwrap).
4. Strip standalone italic underscores (Gutenberg `_word_` emphasis).
5. `trim_matter`: finds the first `CHAPTER` heading paragraph as an anchor, walks backward collecting body paragraphs (to pick up Chapter I prose, whose heading is usually decorated away) until it hits a TOC entry (paragraph ending in a page number) or centered / all-caps text. Similarly trims backmatter.
6. Remove standalone chapter heading lines.
7. Final whitespace collapse.

After sentence tokenization, rows with `word_count == 0` (punctuation-only "sentences" spaCy emits for scene breaks) are dropped, and `sentence_idx` is re-indexed contiguous from 0.

## Sentence table schema

| column          | type  | notes                                              |
|-----------------|-------|----------------------------------------------------|
| book_id         | str   |                                                    |
| title           | str   |                                                    |
| author          | str   |                                                    |
| sentence_idx    | i64   | contiguous, 0-based, per book, post zero-filter   |
| paragraph_idx   | i64   | paragraph index from `split_paragraphs`            |
| sentence_text   | str   | stripped                                           |
| word_count      | i64   | via `metrics.word_count` — `\b[\w'’-]+\b` matches |
| char_count      | i64   | `len(sentence_text)`                               |

## Book summary schema

`sentence_count`, `mean_sentence_length`, `median_sentence_length`,
`stddev_sentence_length`, `min_sentence_length`, `max_sentence_length`.

## Layout

```
.
├── books.toml
├── pyproject.toml
├── data/{raw,interim,processed}/
├── notebooks/01_explore.ipynb
├── src/text_style_analysis/{config,io,clean,tokenize,metrics,plots,pipeline}.py
└── scripts/run_pipeline.py
```
