from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

BOOKS_TOML = PROJECT_ROOT / "books.toml"
SUMMARY_PATH = PROCESSED_DIR / "book_summary.parquet"
FINGERPRINT_PATH = PROCESSED_DIR / "book_fingerprint.parquet"

SPACY_MODEL = "en_core_web_sm"


@dataclass(frozen=True)
class Book:
    book_id: str
    title: str
    author: str
    source_url: str | None = None

    @property
    def raw_path(self) -> Path:
        return RAW_DIR / f"{self.book_id}.txt"

    @property
    def cleaned_path(self) -> Path:
        return INTERIM_DIR / f"{self.book_id}.cleaned.txt"

    @property
    def sentences_path(self) -> Path:
        return INTERIM_DIR / f"{self.book_id}.sentences.parquet"


def load_books(path: Path = BOOKS_TOML) -> list[Book]:
    if not path.exists():
        return []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [Book(**entry) for entry in data.get("books", [])]


BOOKS: list[Book] = load_books()
