# text-style-analysis

Local-first scaffold for analyzing literary texts by sentence-level metrics
(word count, rolling stats, distributions) across books and authors.

## Data flow

```
data/raw/<book>.txt
        │   clean_text (normalize, strip Gutenberg boilerplate)
        ▼
data/interim/<book_id>.cleaned.txt
        │   paragraphs → spaCy sentence split → per-sentence metrics
        ▼
data/interim/<book_id>.sentences.parquet
        │   polars aggregation across books
        ▼
data/processed/book_summary.parquet
```

All stages are idempotent: existing artifacts are reused unless `--force`
is passed.

## Setup

```bash
uv sync
uv run python -m spacy download en_core_web_sm
```

## Register a book

Edit `src/text_style_analysis/config.py`:

```python
BOOKS = [
    Book(
        book_id="pride_prejudice",
        title="Pride and Prejudice",
        author="Jane Austen",
        raw_path=RAW_DIR / "pride_prejudice.txt",
    ),
]
```

Drop the raw `.txt` into `data/raw/`.

## Run the pipeline

```bash
uv run python scripts/run_pipeline.py
# force full rebuild
uv run python scripts/run_pipeline.py --force
```

## Explore

```bash
uv run jupyter lab
```

Open `notebooks/01_explore.ipynb`.

## Sentence table schema

| column          | type  |
|-----------------|-------|
| book_id         | str   |
| title           | str   |
| author          | str   |
| sentence_idx    | i64   |
| paragraph_idx   | i64   |
| sentence_text   | str   |
| word_count      | i64   |
| char_count      | i64   |

## Book summary schema

`sentence_count`, `mean_sentence_length`, `median_sentence_length`,
`stddev_sentence_length`, `min_sentence_length`, `max_sentence_length`.

## Layout

```
text-style-analysis/
  pyproject.toml
  data/{raw,interim,processed}/
  notebooks/01_explore.ipynb
  src/text_style_analysis/{config,io,clean,tokenize,metrics,plots,pipeline}.py
  scripts/run_pipeline.py
```
