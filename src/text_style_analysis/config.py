from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

SPACY_MODEL = "en_core_web_sm"


@dataclass(frozen=True)
class Book:
    book_id: str
    title: str
    author: str
    raw_path: Path

    def cleaned_path(self) -> Path:
        return INTERIM_DIR / f"{self.book_id}.cleaned.txt"

    def sentences_path(self) -> Path:
        return INTERIM_DIR / f"{self.book_id}.sentences.parquet"


SUMMARY_PATH = PROCESSED_DIR / "book_summary.parquet"


# Example registry. Add real books here.
BOOKS: list[Book] = [
    Book(
        book_id="example",
        title="Example Book",
        author="Anonymous",
        raw_path=RAW_DIR / "example.txt",
    ),
]
