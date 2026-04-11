from __future__ import annotations

from functools import lru_cache
from typing import Iterable, Iterator

import spacy
from spacy.language import Language

from .config import SPACY_MODEL


@lru_cache(maxsize=1)
def get_nlp() -> Language:
    # Keep only the sentencizer-relevant components for speed.
    nlp = spacy.load(SPACY_MODEL, disable=["ner", "lemmatizer", "tagger", "attribute_ruler"])
    if "senter" not in nlp.pipe_names and "parser" not in nlp.pipe_names:
        nlp.add_pipe("sentencizer")
    # spaCy has a 1M char default max; bump for whole books.
    nlp.max_length = 5_000_000
    return nlp


def iter_sentences(paragraphs: Iterable[str]) -> Iterator[tuple[int, int, str]]:
    """Yield (paragraph_idx, sentence_idx_global, sentence_text)."""
    nlp = get_nlp()
    paragraphs = list(paragraphs)
    sent_idx = 0
    for p_idx, doc in enumerate(nlp.pipe(paragraphs, batch_size=64)):
        for sent in doc.sents:
            text = sent.text.strip()
            if not text:
                continue
            yield p_idx, sent_idx, text
            sent_idx += 1
