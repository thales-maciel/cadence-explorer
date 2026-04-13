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
_BRACKETED_BLOCK = re.compile(r"\[[^\[\]]*\]", re.DOTALL)

# Gutenberg italic markers.
_UNDERSCORE = re.compile(r"_")

# Chapter/book/part/volume heading lines. Allows an optional title after the
# number, so "CHAPTER 1. Loomings.", "CHAPTER I. Down the Rabbit-Hole",
# "BOOK the First--Recalled to Life", "PART THE SECOND", and
# "CHAPTER THE LAST" all match. Case-insensitive throughout.
_CHAPTER_HEADING = re.compile(
    r"^\s*(?:CHAPTER|BOOK|PART|VOLUME)"
    r"\s+(?:the\s+)?"
    r"(?:[IVXLCDM\d]+|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"
    r"\b.*$",
    re.MULTILINE | re.IGNORECASE,
)

# TOC-style entry: roman numeral or digit, a period, then a capitalized
# word. Used to count how "list-of-titles" a paragraph looks.
_TOC_ENTRY = re.compile(r"(?:^|\s)(?:[IVXLCDM]+|\d+)\.?\s+[A-Z]")

_MULTI_BLANK = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+\n")
_INLINE_WS = re.compile(r"[ \t]{2,}")

# A paragraph with fewer than this many words is "substantial prose".
_PROSE_MIN_WORDS = 20
# Leading-space threshold above which a line is considered centered.
_CENTERED_INDENT = 5
# Lookahead used to decide whether a chapter heading is "real" (i.e.
# followed by substantial prose, as opposed to a TOC entry sitting in
# a run of other TOC entries).
_CHAPTER_LOOKAHEAD = 4
# A paragraph is "short" for the purpose of detecting TOC-style blocks
# if it has fewer than this many words.
_SHORT_PARAGRAPH_WORDS = 15
# Stop a walk if we see this many consecutive short paragraphs. Real
# chapters mix short dialogue with longer narrative paragraphs, so a
# long uninterrupted run of short paragraphs signals TOC / colophon.
_MAX_CONSECUTIVE_SHORT = 5
# A paragraph is TOC-like if it contains at least this many roman-or-
# digit numbered title entries.
_TOC_ENTRY_MIN = 3
# A run of this many or more adjacent chapter heading paragraphs counts
# as a table of contents block.
_TOC_CLUSTER_MIN = 3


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
    """Drop whole paragraphs that start with a chapter heading. This
    catches both single-line headings ("CHAPTER II.") and two-line
    forms where the number and the title sit on separate lines
    ("CHAPTER I.\\nDown the Rabbit-Hole")."""
    kept = []
    for p in text.split("\n\n"):
        stripped = p.strip()
        if stripped and _is_chapter_heading(stripped):
            continue
        kept.append(p)
    return "\n\n".join(kept)


def remove_section_headers(text: str) -> str:
    """Drop short all-caps paragraphs that act as section headers —
    'JONATHAN HARKER'S JOURNAL', 'THE SECRET WAY', etc. Keeps dialogue
    and short narrative paragraphs, which are mixed case."""
    kept = []
    for p in text.split("\n\n"):
        words = p.split()
        if 0 < len(words) <= 10 and _mostly_uppercase(p):
            continue
        kept.append(p)
    return "\n\n".join(kept)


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
    """TOC entries often end with a page number: 'Heading to Chapter IV. 18'."""
    tokens = paragraph.split()
    return bool(tokens) and tokens[-1].rstrip(".,").isdigit()


def _is_toc_like(paragraph: str) -> bool:
    """Paragraph contains several 'N. Title' numbered entries — a TOC
    collapsed onto one paragraph by whitespace normalization."""
    return len(_TOC_ENTRY.findall(paragraph)) >= _TOC_ENTRY_MIN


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
    if _is_toc_like(paragraph):
        return False
    return True


def _strip_leading_non_prose(text: str) -> str:
    """After trim_matter, the text may still begin with a few short
    non-prose paragraphs — titles ('Wuthering Heights'), bylines
    ('by Emily Brontë'), story-title TOCs ('The Sisters / An Encounter
    / Araby'), or short epigraphs. Skip forward to the first paragraph
    that passes the strict prose test."""
    paragraphs = text.split("\n\n")
    start = next(
        (i for i, p in enumerate(paragraphs) if _looks_like_prose(p)),
        0,
    )
    return "\n\n".join(paragraphs[start:])


def _is_chapter_heading(paragraph: str) -> bool:
    return bool(_CHAPTER_HEADING.match(paragraph.strip()))


_CHAPTER_NUMBER = re.compile(
    r"^\s*(?:CHAPTER|BOOK|PART|VOLUME)\s+(?:the\s+)?(\w+)",
    re.IGNORECASE,
)
_FIRST_CHAPTER_TOKENS = {"1", "I", "i"}


def _chapter_number(paragraph: str) -> str | None:
    m = _CHAPTER_NUMBER.match(paragraph.strip())
    return m.group(1) if m else None


def _looks_like_body(paragraph: str) -> bool:
    """Loose test — any left-aligned body paragraph, including short
    dialogue. Used for the walks from chapter anchors where short lines
    of dialogue are real content, but we still need to reject TOC
    entries, colophons, and standalone chapter headings."""
    if not paragraph.strip():
        return False
    if _is_centered(paragraph):
        return False
    if _mostly_uppercase(paragraph):
        return False
    if _ends_with_page_number(paragraph):
        return False
    if _is_toc_like(paragraph):
        return False
    if _is_chapter_heading(paragraph):
        return False
    return True


def _is_real_chapter_heading(paragraphs: list[str], idx: int) -> bool:
    """A chapter heading that sits in a run of prose, not in a TOC.

    TOC heuristics used to reject false positives:
      - the paragraph itself is TOC-like (many 'N. Title' entries);
      - the next paragraph is also a chapter heading (TOC entries cluster);
      - none of the next few paragraphs contain substantial prose."""
    p = paragraphs[idx]
    if not _is_chapter_heading(p):
        return False
    if _is_toc_like(p):
        return False
    if idx + 1 < len(paragraphs) and _is_chapter_heading(paragraphs[idx + 1]):
        return False
    for q in paragraphs[idx + 1 : idx + 1 + _CHAPTER_LOOKAHEAD]:
        if _looks_like_prose(q):
            return True
    return False


def _walk_body(
    paragraphs: list[str], anchor: int, step: int
) -> int:
    """Walk from `anchor` in direction `step` (+1 or -1), collecting
    paragraphs that pass `_looks_like_body`. Stops at a non-body
    paragraph, or after `_MAX_CONSECUTIVE_SHORT` short paragraphs in a
    row (which indicates a TOC-style block). Returns the furthest
    index actually included."""
    current = anchor
    short_run = 0
    i = anchor + step
    while 0 <= i < len(paragraphs):
        p = paragraphs[i]
        if not _looks_like_body(p):
            break
        if len(p.split()) < _SHORT_PARAGRAPH_WORDS:
            short_run += 1
            if short_run >= _MAX_CONSECUTIVE_SHORT:
                break
        else:
            short_run = 0
        current = i
        i += step
    return current


def _find_toc_end(paragraphs: list[str]) -> int:
    """Return the index of the last paragraph belonging to a detected
    table of contents, or -1 if none is found.

    TOCs always sit before the first substantial prose paragraph of the
    book, so we only look in that head region — otherwise Melville's
    Cetology taxonomy and Seward's list of patients masquerade as TOCs.

    Two TOC shapes are recognized within that region:
      (a) a single paragraph that's TOC-like (multi-entry numbered list
          collapsed by whitespace normalization — Alice, Dracula);
      (b) a run of `_TOC_CLUSTER_MIN`+ adjacent chapter-heading paragraphs
          (Moby Dick, Huck Finn — one entry per paragraph)."""
    first_prose = next(
        (i for i, p in enumerate(paragraphs) if _looks_like_prose(p)),
        len(paragraphs),
    )
    last = -1
    for i in range(first_prose):
        if _is_toc_like(paragraphs[i]):
            last = max(last, i)
    i = 0
    while i < first_prose:
        if _is_chapter_heading(paragraphs[i]):
            j = i
            while j + 1 < len(paragraphs) and _is_chapter_heading(paragraphs[j + 1]):
                j += 1
            if j - i + 1 >= _TOC_CLUSTER_MIN:
                last = max(last, j)
            i = j + 1
        else:
            i += 1
    return last


def trim_matter(text: str) -> str:
    """Drop frontmatter and backmatter.

    1. Detect a TOC block and remember where it ends.
    2. Anchor on the first and last "real" chapter heading after the TOC
       — one whose neighbors aren't also chapter headings and that sits
       just before substantial prose.
    3. If the first anchor is chapter 1/I and a TOC was found, start
       there exactly (don't reach back past the TOC into dedications,
       editorial notes or etymology sections). Otherwise walk body
       paragraphs backward from the anchor to pick up missing chapter
       1 content (Pride's decorated heading, Frankenstein's Walton
       letters).
    4. Walk forward from the last anchor to pick up final chapter
       content and stop at backmatter colophons.
    5. If no chapter anchor is found at all (Doyle's "I. Title" style),
       fall back to scanning for the first/last substantial non-TOC
       prose paragraph from each end."""
    paragraphs = text.split("\n\n")

    toc_end = _find_toc_end(paragraphs)
    search_from = toc_end + 1

    first_chapter = next(
        (
            i
            for i in range(search_from, len(paragraphs))
            if _is_real_chapter_heading(paragraphs, i)
        ),
        None,
    )
    last_chapter = next(
        (
            i
            for i in range(len(paragraphs) - 1, max(search_from - 1, -1), -1)
            if _is_real_chapter_heading(paragraphs, i)
        ),
        None,
    )

    had_toc = toc_end >= 0

    if first_chapter is not None:
        num = _chapter_number(paragraphs[first_chapter])
        is_first = num in _FIRST_CHAPTER_TOKENS
        if is_first and had_toc:
            start = first_chapter
        else:
            start = _walk_body(paragraphs, first_chapter, -1)
            if had_toc:
                start = max(start, search_from)
    else:
        start = next(
            (
                i
                for i in range(search_from, len(paragraphs))
                if _looks_like_prose(paragraphs[i])
            ),
            search_from,
        )

    if last_chapter is not None:
        end = _walk_body(paragraphs, last_chapter, +1)
    else:
        end = next(
            (
                len(paragraphs) - 1 - i
                for i, p in enumerate(reversed(paragraphs))
                if _looks_like_prose(p)
            ),
            len(paragraphs) - 1,
        )

    if end < start:
        return text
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
    text = _strip_leading_non_prose(text)
    text = remove_chapter_headings(text)
    text = remove_section_headers(text)
    text = collapse_whitespace(text)
    return text


def split_paragraphs(text: str) -> list[str]:
    parts = [p.strip() for p in text.split("\n\n")]
    return [p for p in parts if p]
