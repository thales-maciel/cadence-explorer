from __future__ import annotations

import re

_GUTENBERG_START = re.compile(
    r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*\*\*",
    re.IGNORECASE,
)
_GUTENBERG_END = re.compile(
    r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*\*\*",
    re.IGNORECASE,
)

_MULTI_BLANK = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+\n")
_INLINE_WS = re.compile(r"[ \t]{2,}")


def normalize_line_endings(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_gutenberg_boilerplate(text: str) -> str:
    start = _GUTENBERG_START.search(text)
    end = _GUTENBERG_END.search(text)
    if start:
        text = text[start.end():]
    if end:
        # Re-search end in the (possibly trimmed) text.
        end = _GUTENBERG_END.search(text)
        if end:
            text = text[: end.start()]
    return text


def collapse_whitespace(text: str) -> str:
    text = _TRAILING_WS.sub("\n", text)
    text = _INLINE_WS.sub(" ", text)
    text = _MULTI_BLANK.sub("\n\n", text)
    return text.strip() + "\n"


def clean_text(text: str, strip_gutenberg: bool = True) -> str:
    text = normalize_line_endings(text)
    if strip_gutenberg:
        text = strip_gutenberg_boilerplate(text)
    text = collapse_whitespace(text)
    return text


def split_paragraphs(text: str) -> list[str]:
    parts = [p.strip() for p in text.split("\n\n")]
    return [p for p in parts if p]
