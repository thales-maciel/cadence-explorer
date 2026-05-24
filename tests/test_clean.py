from text_style_analysis.clean import clean_text, split_paragraphs


def test_clean_text_strips_gutenberg_markup_and_book_matter() -> None:
    raw = """Project note that should disappear.

*** START OF THE PROJECT GUTENBERG EBOOK SAMPLE ***

Title Page

CHAPTER I. The Start

CHAPTER II. The Middle

CHAPTER III. The End

CHAPTER I. The Start

This is the first real paragraph of the book, with enough ordinary prose words
to be treated as body text by the cleaner and kept in the final output.

[Illustration: a nested [map] block]

This _italic_ sentence remains after Gutenberg emphasis markers are stripped.

CHAPTER II. The Middle

Another substantial paragraph appears near the end of the body, with enough
words to pass the prose detector and prevent this from looking like a title.

THE END

*** END OF THE PROJECT GUTENBERG EBOOK SAMPLE ***
"""

    cleaned = clean_text(raw)

    assert "Project note" not in cleaned
    assert "START OF THE PROJECT GUTENBERG" not in cleaned
    assert "CHAPTER" not in cleaned
    assert "Illustration" not in cleaned
    assert "_italic_" not in cleaned
    assert "italic sentence remains" in cleaned
    assert "THE END" not in cleaned
    assert cleaned.endswith("\n")


def test_split_paragraphs_strips_blanks_and_paragraph_edges() -> None:
    assert split_paragraphs("  First paragraph.  \n\n\nSecond paragraph.\n\n") == [
        "First paragraph.",
        "Second paragraph.",
    ]
