from __future__ import annotations

import re

import polars as pl

_WORD_RE = re.compile(r"\b[\w'’-]+\b", re.UNICODE)


def word_count(text: str) -> int:
    """Simple, explicit word count. Swap later if needed."""
    return len(_WORD_RE.findall(text))


def char_count(text: str) -> int:
    return len(text)


def build_sentence_frame(
    *,
    book_id: str,
    title: str,
    author: str,
    rows: list[tuple[int, int, str]],
) -> pl.DataFrame:
    """rows: list of (paragraph_idx, sentence_idx, sentence_text)."""
    if not rows:
        return pl.DataFrame(
            schema={
                "book_id": pl.Utf8,
                "title": pl.Utf8,
                "author": pl.Utf8,
                "sentence_idx": pl.Int64,
                "paragraph_idx": pl.Int64,
                "sentence_text": pl.Utf8,
                "word_count": pl.Int64,
                "char_count": pl.Int64,
            }
        )

    paragraph_idx, _, sentence_text = zip(*rows)
    df = pl.DataFrame(
        {
            "book_id": [book_id] * len(rows),
            "title": [title] * len(rows),
            "author": [author] * len(rows),
            "paragraph_idx": list(paragraph_idx),
            "sentence_text": list(sentence_text),
        }
    ).with_columns(
        pl.col("sentence_text").map_elements(word_count, return_dtype=pl.Int64).alias("word_count"),
        pl.col("sentence_text").str.len_chars().alias("char_count"),
    )

    # Drop punctuation-only "sentences" (scene breaks, stray glyphs) and
    # re-number sentence_idx so it stays contiguous.
    df = df.filter(pl.col("word_count") > 0).with_row_index(name="sentence_idx")
    return df.select(
        "book_id",
        "title",
        "author",
        pl.col("sentence_idx").cast(pl.Int64),
        "paragraph_idx",
        "sentence_text",
        "word_count",
        "char_count",
    )


def summarize_book(df: pl.DataFrame) -> pl.DataFrame:
    return df.group_by(["book_id", "title", "author"]).agg(
        pl.len().alias("sentence_count"),
        pl.col("word_count").mean().alias("mean_sentence_length"),
        pl.col("word_count").median().alias("median_sentence_length"),
        pl.col("word_count").std().alias("stddev_sentence_length"),
        pl.col("word_count").min().alias("min_sentence_length"),
        pl.col("word_count").max().alias("max_sentence_length"),
    )
