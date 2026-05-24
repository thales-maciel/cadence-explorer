from __future__ import annotations

import argparse
import json
import shutil
import tomllib
from pathlib import Path

import polars as pl

from text_style_analysis.config import (
    BOOKS_TOML,
    FINGERPRINT_PATH,
    INTERIM_DIR,
    SUMMARY_PATH,
)


DEFAULT_OUTPUT_DIR = Path("notebooks/public/data")


def _reset_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for child in path.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def build_pages_data(output_dir: Path = DEFAULT_OUTPUT_DIR) -> None:
    output_dir = output_dir.resolve()
    _reset_dir(output_dir)

    sentences_dir = output_dir / "sentences"
    processed_dir = output_dir / "processed"
    sentences_dir.mkdir()
    processed_dir.mkdir()

    books_data = tomllib.loads(BOOKS_TOML.read_text(encoding="utf-8"))
    books = books_data.get("books", [])
    manifest_books = []

    for book in books:
        book_id = book["book_id"]
        source = INTERIM_DIR / f"{book_id}.sentences.parquet"
        target = sentences_dir / f"{book_id}.csv"
        if not source.exists():
            raise FileNotFoundError(
                f"{source} is missing; run scripts/run_pipeline.py first"
            )
        pl.read_parquet(source).write_csv(target)
        manifest_books.append(
            {
                "book_id": book_id,
                "title": book["title"],
                "author": book["author"],
                "sentences_path": f"sentences/{book_id}.csv",
            }
        )

    for source in (SUMMARY_PATH, FINGERPRINT_PATH):
        if not source.exists():
            raise FileNotFoundError(
                f"{source} is missing; run scripts/run_pipeline.py first"
            )
        target = processed_dir / source.with_suffix(".csv").name
        pl.read_parquet(source).write_csv(target)

    manifest = {
        "books": manifest_books,
        "summary_path": "processed/book_summary.csv",
        "fingerprint_path": "processed/book_fingerprint.csv",
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[pages] wrote {output_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare static data files for the Marimo Pages export."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory to write data files into (default: {DEFAULT_OUTPUT_DIR}).",
    )
    args = parser.parse_args()

    build_pages_data(args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
