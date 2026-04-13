from __future__ import annotations

import urllib.request

import polars as pl

from .clean import clean_text, split_paragraphs
from .config import BOOKS, FINGERPRINT_PATH, SUMMARY_PATH, Book
from .io import read_parquet, read_text, write_parquet, write_text
from .fingerprint import fingerprint_all
from .metrics import build_sentence_frame, summarize_book
from .tokenize import iter_sentences


def ensure_raw(book: Book) -> None:
    if book.raw_path.exists():
        return
    if not book.source_url:
        raise FileNotFoundError(
            f"{book.raw_path} missing and no source_url set for {book.book_id}"
        )
    book.raw_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[fetch] {book.book_id}: {book.source_url}")
    urllib.request.urlretrieve(book.source_url, book.raw_path)


def clean_book(book: Book, *, force: bool = False) -> str:
    cleaned_path = book.cleaned_path
    if cleaned_path.exists() and not force:
        return read_text(cleaned_path)
    ensure_raw(book)
    raw = read_text(book.raw_path)
    cleaned = clean_text(raw, strip_gutenberg=True)
    write_text(cleaned_path, cleaned)
    return cleaned


def sentence_frame_for(book: Book, *, force: bool = False) -> pl.DataFrame:
    out = book.sentences_path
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
    if not books:
        print("[done] no books registered in books.toml")
        empty = pl.DataFrame()
        return empty, empty

    frames: list[pl.DataFrame] = []
    for book in books:
        print(f"[run ] {book.book_id}: {book.title}")
        frames.append(sentence_frame_for(book, force=force))

    sentences = pl.concat(frames, how="vertical_relaxed")

    summary = summarize_book(sentences)
    write_parquet(summary, SUMMARY_PATH)
    print(f"[done] wrote {SUMMARY_PATH}")

    book_frames = {book.book_id: frames[i] for i, book in enumerate(books)}
    fingerprint = fingerprint_all(book_frames)
    write_parquet(fingerprint, FINGERPRINT_PATH)
    print(f"[done] wrote {FINGERPRINT_PATH}")

    return sentences, summary
