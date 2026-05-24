import polars as pl

from text_style_analysis.metrics import build_sentence_frame, summarize_book, word_count


def test_word_count_handles_apostrophes_and_hyphenated_words() -> None:
    assert word_count("It's a well-known fact in Elizabeth's circle.") == 7


def test_build_sentence_frame_drops_empty_sentences_and_reindexes() -> None:
    df = build_sentence_frame(
        book_id="sample",
        title="Sample Book",
        author="Sample Author",
        rows=[
            (4, 10, "Hello, world!"),
            (4, 11, "---"),
            (5, 12, "It's well-known."),
        ],
    )

    assert df["sentence_idx"].to_list() == [0, 1]
    assert df["paragraph_idx"].to_list() == [4, 5]
    assert df["word_count"].to_list() == [2, 2]
    assert df["sentence_text"].to_list() == ["Hello, world!", "It's well-known."]


def test_build_sentence_frame_returns_typed_empty_frame() -> None:
    df = build_sentence_frame(
        book_id="sample",
        title="Sample Book",
        author="Sample Author",
        rows=[],
    )

    assert df.is_empty()
    assert df.schema["sentence_idx"] == pl.Int64
    assert df.schema["word_count"] == pl.Int64


def test_summarize_book_groups_sentence_metrics() -> None:
    df = build_sentence_frame(
        book_id="sample",
        title="Sample Book",
        author="Sample Author",
        rows=[
            (0, 0, "Short sentence."),
            (0, 1, "This sentence has five words."),
            (1, 2, "This one has four."),
        ],
    )

    summary = summarize_book(df).row(0, named=True)

    assert summary["book_id"] == "sample"
    assert summary["sentence_count"] == 3
    assert summary["min_sentence_length"] == 2
    assert summary["max_sentence_length"] == 5
    assert summary["median_sentence_length"] == 4.0
