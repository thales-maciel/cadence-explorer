from pathlib import Path

from text_style_analysis.config import Book, load_books


def test_book_paths_are_derived_from_book_id() -> None:
    book = Book(
        book_id="pride_prejudice",
        title="Pride and Prejudice",
        author="Jane Austen",
    )

    assert book.raw_path.as_posix().endswith("data/raw/pride_prejudice.txt")
    assert book.cleaned_path.as_posix().endswith(
        "data/interim/pride_prejudice.cleaned.txt"
    )
    assert book.sentences_path.as_posix().endswith(
        "data/interim/pride_prejudice.sentences.parquet"
    )


def test_load_books_reads_registered_books(tmp_path: Path) -> None:
    books_toml = tmp_path / "books.toml"
    books_toml.write_text(
        """
[[books]]
book_id = "sample"
title = "Sample Book"
author = "Sample Author"
source_url = "https://example.com/sample.txt"
""",
        encoding="utf-8",
    )

    assert load_books(books_toml) == [
        Book(
            book_id="sample",
            title="Sample Book",
            author="Sample Author",
            source_url="https://example.com/sample.txt",
        )
    ]
