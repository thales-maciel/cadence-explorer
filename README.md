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

That's it. On first run `uv` syncs dependencies, including the spaCy English
model, and any book with a `source_url` is fetched into `data/raw/`.
Subsequent runs are cached.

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

The interactive Marimo explorer can be run locally:

```bash
uv run marimo run notebooks/02_cadence_explorer.py
```

## GitHub Pages

The repository includes a GitHub Actions workflow that builds the cached
analysis data, copies the browser-readable CSV files into
`notebooks/public/data/`, and exports the Marimo explorer as a WASM-powered
static site for GitHub Pages. In the GitHub repository settings, set Pages to
deploy from GitHub Actions; pushes to `main` will publish the explorer.

To build the static page locally:

```bash
uv run python scripts/run_pipeline.py
uv run python scripts/prepare_pages_data.py
uv run marimo export html-wasm notebooks/02_cadence_explorer.py -o site --mode run --no-show-code -f
```

## Tests

```bash
uv run pytest
```

## Cleaning

`clean_text` in `src/text_style_analysis/clean.py` runs in order:

1. Normalize line endings.
2. Strip Project Gutenberg `*** START ***` / `*** END ***` markers.
3. Strip `[Illustration: …]` and similar bracketed editor blocks (iteratively, so nested brackets unwrap).
4. Strip standalone italic underscores (Gutenberg `_word_` emphasis).
5. `trim_matter` — drop frontmatter and backmatter:
    - **Detect a table of contents first.** A TOC is either (a) one paragraph containing three or more `"N. Title"` numbered entries (Alice, Dracula — the TOC gets collapsed onto one line by whitespace normalization), or (b) a run of at least three adjacent chapter-heading paragraphs (Moby Dick, Huck Finn — one entry per paragraph). TOC detection is restricted to the region before the first substantial prose paragraph, so Melville's Cetology taxonomy and similar numbered lists deep in body text don't get misflagged.
    - **Anchor on a "real" chapter heading.** A real chapter heading is a paragraph matching `CHAPTER N[. Title]` where (i) the paragraph isn't itself TOC-like, (ii) the adjacent paragraph isn't also a chapter heading (TOC entries cluster), and (iii) the next few paragraphs contain at least one substantial prose paragraph. The search starts after the detected TOC.
    - **Decide whether to walk back.** If the first real anchor is chapter 1/I *and* a TOC was detected, start exactly at the anchor — reaching back would pull in dedications, etymology sections or editorial notes sitting between the TOC and chapter 1. Otherwise walk body paragraphs backward from the anchor to pick up a missing chapter 1 whose heading got stripped earlier (Pride's decorated `"Chapter I."`, Frankenstein's Walton letters).
    - **Walk forward from the last anchor** through body paragraphs to pick up final-chapter content. Each walk stops at a non-body paragraph (centered, mostly uppercase, ends with a page number, TOC-like, or chapter heading) or after five consecutive short paragraphs, which signals a TOC-style block.
    - **Fallback** for books without a `CHAPTER` heading at all (Doyle's `"I. A Scandal in Bohemia"` story titles): scan from each end for the first non-TOC-like `_looks_like_prose` paragraph.
6. Drop whole paragraphs whose first line is a chapter heading (catches both single-line `"CHAPTER II."` and the two-line form `"CHAPTER I.\nDown the Rabbit-Hole"`).
7. Drop short all-caps paragraphs that act as section headers (`"JONATHAN HARKER'S JOURNAL"`, publisher colophons).
8. Final whitespace collapse.

After sentence tokenization, rows with `word_count == 0` (punctuation-only "sentences" spaCy emits for scene breaks, em-dashes, asterisks) are dropped, and `sentence_idx` is re-indexed contiguous from 0.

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
