import importlib.util
import json
from pathlib import Path

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "prepare_pages_data",
    PROJECT_ROOT / "scripts" / "prepare_pages_data.py",
)
assert _SPEC is not None
assert _SPEC.loader is not None
prepare_pages_data = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(prepare_pages_data)


def test_build_pages_data_writes_csv_manifest(
    tmp_path: Path, monkeypatch
) -> None:
    books_toml = tmp_path / "books.toml"
    interim_dir = tmp_path / "interim"
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "public" / "data"

    interim_dir.mkdir()
    processed_dir.mkdir()

    books_toml.write_text(
        """
[[books]]
book_id = "sample"
title = "Sample Book"
author = "Sample Author"
""",
        encoding="utf-8",
    )
    pl.DataFrame(
        {
            "book_id": ["sample"],
            "sentence_idx": [0],
            "word_count": [3],
            "sentence_text": ["One short sentence."],
        }
    ).write_parquet(interim_dir / "sample.sentences.parquet")
    pl.DataFrame(
        {
            "book_id": ["sample"],
            "title": ["Sample Book"],
            "author": ["Sample Author"],
            "mean_sentence_length": [3.0],
        }
    ).write_parquet(processed_dir / "book_summary.parquet")
    pl.DataFrame(
        {
            "book_id": ["sample"],
            "author": ["Sample Author"],
            "mean_wc": [3.0],
        }
    ).write_parquet(processed_dir / "book_fingerprint.parquet")

    monkeypatch.setattr(prepare_pages_data, "BOOKS_TOML", books_toml)
    monkeypatch.setattr(prepare_pages_data, "INTERIM_DIR", interim_dir)
    monkeypatch.setattr(
        prepare_pages_data,
        "SUMMARY_PATH",
        processed_dir / "book_summary.parquet",
    )
    monkeypatch.setattr(
        prepare_pages_data,
        "FINGERPRINT_PATH",
        processed_dir / "book_fingerprint.parquet",
    )

    prepare_pages_data.build_pages_data(output_dir)

    manifest = json.loads((output_dir / "manifest.json").read_text())

    assert manifest["books"] == [
        {
            "book_id": "sample",
            "title": "Sample Book",
            "author": "Sample Author",
            "sentences_path": "sentences/sample.csv",
        }
    ]
    assert manifest["summary_path"] == "processed/book_summary.csv"
    assert manifest["fingerprint_path"] == "processed/book_fingerprint.csv"
    assert (output_dir / "sentences" / "sample.csv").exists()
    assert not (output_dir / "sentences" / "sample.parquet").exists()
    assert pl.read_csv(output_dir / "sentences" / "sample.csv")[
        "sentence_text"
    ].to_list() == ["One short sentence."]
