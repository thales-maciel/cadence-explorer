from __future__ import annotations

import matplotlib.pyplot as plt
import polars as pl


def plot_sentence_lengths(df: pl.DataFrame, ax=None, **kwargs):
    ax = ax or plt.gca()
    ax.plot(df["sentence_idx"].to_numpy(), df["word_count"].to_numpy(), lw=0.6, **kwargs)
    ax.set_xlabel("sentence index")
    ax.set_ylabel("words")
    ax.set_title("Sentence length over book")
    return ax


def plot_rolling_mean(df: pl.DataFrame, window: int = 200, ax=None, **kwargs):
    ax = ax or plt.gca()
    rolling = df.select(
        pl.col("sentence_idx"),
        pl.col("word_count").rolling_mean(window_size=window).alias("rolling"),
    )
    ax.plot(rolling["sentence_idx"].to_numpy(), rolling["rolling"].to_numpy(), **kwargs)
    ax.set_xlabel("sentence index")
    ax.set_ylabel(f"rolling mean ({window})")
    ax.set_title("Rolling mean sentence length")
    return ax


def plot_length_histogram(df: pl.DataFrame, bins: int = 60, ax=None, **kwargs):
    ax = ax or plt.gca()
    ax.hist(df["word_count"].to_numpy(), bins=bins, **kwargs)
    ax.set_xlabel("words per sentence")
    ax.set_ylabel("count")
    ax.set_title("Sentence length histogram")
    return ax
