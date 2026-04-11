from __future__ import annotations

from pathlib import Path

import polars as pl

from .clean import clean_text, split_paragraphs
from .config import BOOKS, SUMMARY_PATH, Book
from .io import read_parquet, read_text, write_parquet, write_text
from .metrics import build_sentence_frame, summarize_book
from .tokenize import iter_sentences


def clean_book(book: Book, *, force: bool = False) -> str:
    cleaned_path = book.cleaned_path()
    if cleaned_path.exists() and not force:
        return read_text(cleaned_path)
    raw = read_text(book.raw_path)
    cleaned = clean_text(raw, strip_gutenberg=True)
    write_text(cleaned_path, cleaned)
    return cleaned


def sentence_frame_for(book: Book, *, force: bool = False) -> pl.DataFrame:
    out = book.sentences_path()
    if out.exists() and not force:
        return read_parquet(out)

    cleaned = clean_book(book, force=force)
    paragraphs = split_paragraphs(cleaned)
    rows = list(iter_sentences(paragraphs))
    df = build_sentence_frame(
        book_id=book.book_id,
        title=book.title,
        author=book.author,
        rows=rows,
    )
    write_parquet(df, out)
    return df


def run(
    books: list[Book] | None = None,
    *,
    force: bool = False,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    books = books or BOOKS
    frames: list[pl.DataFrame] = []
    for book in books:
        if not book.raw_path.exists():
            print(f"[skip] {book.book_id}: missing raw file at {book.raw_path}")
            continue
        print(f"[run ] {book.book_id}: {book.title}")
        frames.append(sentence_frame_for(book, force=force))

    if not frames:
        print("[done] no books processed")
        empty = pl.DataFrame()
        return empty, empty

    sentences = pl.concat(frames, how="vertical_relaxed")
    summary = summarize_book(sentences)
    write_parquet(summary, SUMMARY_PATH)
    print(f"[done] wrote {SUMMARY_PATH}")
    return sentences, summary
