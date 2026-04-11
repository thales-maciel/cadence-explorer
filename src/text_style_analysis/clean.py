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

# [Illustration: ...] and similar editor-inserted bracketed blocks.
# Non-greedy, matches across newlines, single-level (no nesting).
_BRACKETED_BLOCK = re.compile(r"\[[^\[\]]*\]", re.DOTALL)

# Gutenberg italic markers — `_word_` wrappers. Underscores never appear
# in natural prose, so we drop them entirely.
_UNDERSCORE = re.compile(r"_")

# Chapter heading lines: "CHAPTER I.", "Chapter 12", "CHAPTER XLVII." etc.
_CHAPTER_HEADING = re.compile(
    r"^\s*(?:CHAPTER|Chapter)\s+[IVXLCDM\d]+\.?\s*$",
    re.MULTILINE,
)

_MULTI_BLANK = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+\n")
_INLINE_WS = re.compile(r"[ \t]{2,}")

# Minimum words for a paragraph to count as "real prose" when scanning
# past frontmatter / before backmatter.
_PROSE_MIN_WORDS = 20
# Any line indented by at least this many spaces is treated as centered
# (title page / colophon / decorative heading).
_CENTERED_INDENT = 5


def normalize_line_endings(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_gutenberg_boilerplate(text: str) -> str:
    start = _GUTENBERG_START.search(text)
    if start:
        text = text[start.end():]
    end = _GUTENBERG_END.search(text)
    if end:
        text = text[: end.start()]
    return text


def strip_bracketed_blocks(text: str) -> str:
    """Remove [Illustration: ...] and similar editor-inserted markers."""
    prev = None
    while prev != text:
        prev = text
        text = _BRACKETED_BLOCK.sub("", text)
    return text


def strip_italic_markers(text: str) -> str:
    return _UNDERSCORE.sub("", text)


def remove_chapter_headings(text: str) -> str:
    return _CHAPTER_HEADING.sub("", text)


def _mostly_uppercase(paragraph: str) -> bool:
    letters = [c for c in paragraph if c.isalpha()]
    if not letters:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.5


def _is_centered(paragraph: str) -> bool:
    lines = [l for l in paragraph.split("\n") if l.strip()]
    if not lines:
        return True
    return any(len(l) - len(l.lstrip(" ")) >= _CENTERED_INDENT for l in lines)


def _ends_with_page_number(paragraph: str) -> bool:
    """TOC entries end with a page number: 'Heading to Chapter IV. 18'."""
    tokens = paragraph.split()
    return bool(tokens) and tokens[-1].rstrip(".,").isdigit()


def _looks_like_prose(paragraph: str) -> bool:
    """Strict test — substantial, left-aligned, mixed-case prose."""
    if not paragraph.strip():
        return False
    if _is_centered(paragraph):
        return False
    if len(paragraph.split()) < _PROSE_MIN_WORDS:
        return False
    if _mostly_uppercase(paragraph):
        return False
    return True


def _looks_like_body(paragraph: str) -> bool:
    """Loose test — any left-aligned body paragraph, including short
    dialogue. Used for the backwards walk from a chapter anchor where
    short lines of dialogue are real content, but we still need to reject
    TOC entries (page-number tail) and colophons (all-caps centered)."""
    if not paragraph.strip():
        return False
    if _is_centered(paragraph):
        return False
    if _mostly_uppercase(paragraph):
        return False
    if _ends_with_page_number(paragraph):
        return False
    return True


def _is_chapter_heading(paragraph: str) -> bool:
    return bool(_CHAPTER_HEADING.match(paragraph.strip()))


def trim_matter(text: str) -> str:
    """Drop frontmatter and backmatter by scanning paragraphs for prose.

    Uses the first chapter heading as a strong anchor: walks backward from
    it to pick up any preceding prose paragraphs (which belong to chapter I,
    whose heading is typically decorated away) until a non-prose paragraph
    marks the end of preface/TOC/front material.
    """
    paragraphs = text.split("\n\n")

    first_chapter = next(
        (i for i, p in enumerate(paragraphs) if _is_chapter_heading(p)),
        None,
    )

    if first_chapter is not None:
        start = first_chapter
        for i in range(first_chapter - 1, -1, -1):
            if _looks_like_body(paragraphs[i]):
                start = i
            else:
                break
    else:
        start = next(
            (i for i, p in enumerate(paragraphs) if _looks_like_prose(p)),
            0,
        )

    end = next(
        (
            len(paragraphs) - 1 - i
            for i, p in enumerate(reversed(paragraphs))
            if _looks_like_body(p)
        ),
        len(paragraphs) - 1,
    )
    return "\n\n".join(paragraphs[start : end + 1])


def collapse_whitespace(text: str) -> str:
    text = _TRAILING_WS.sub("\n", text)
    text = _INLINE_WS.sub(" ", text)
    text = _MULTI_BLANK.sub("\n\n", text)
    return text.strip() + "\n"


def clean_text(text: str, strip_gutenberg: bool = True) -> str:
    text = normalize_line_endings(text)
    if strip_gutenberg:
        text = strip_gutenberg_boilerplate(text)
    text = strip_bracketed_blocks(text)
    text = strip_italic_markers(text)
    text = collapse_whitespace(text)
    text = trim_matter(text)
    text = remove_chapter_headings(text)
    text = collapse_whitespace(text)
    return text


def split_paragraphs(text: str) -> list[str]:
    parts = [p.strip() for p in text.split("\n\n")]
    return [p for p in parts if p]
