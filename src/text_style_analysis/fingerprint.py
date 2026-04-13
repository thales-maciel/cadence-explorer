from __future__ import annotations

import numpy as np
import polars as pl


def fingerprint_book(df: pl.DataFrame) -> dict:
    """Compute per-book style fingerprint features from a sentence DataFrame.

    Features
    --------
    Distribution shape
        mean_wc, median_wc, stddev_wc
        cv_wc           coefficient of variation (stddev / mean) — scale-free variability
        skewness_wc     right-skew = rare very long sentences pull the tail
        kurtosis_wc     excess kurtosis — heavier tails than normal = more extremes

    Percentiles & spread
        p10, p25, p75, p90 (word counts at those quantiles)
        iqr             p75 − p25
        spread_9010     p90 − p10 (wider = more range across the book)

    Sentence-type ratios  (fraction of all sentences)
        short_ratio     word_count ≤ 7   — dialogue fragments, exclamations
        long_ratio      word_count ≥ 40  — complex or rhetorical sentences
        very_long_ratio word_count ≥ 70  — extreme outliers

    Cadence / temporal structure
        lag1_autocorr   lag-1 Pearson autocorrelation of the word_count series.
                        Positive = long sentences cluster together (slow stretches
                        followed by slow stretches); negative = alternating rhythm.
        burstiness      (stddev − mean) / (stddev + mean).
                        B ≈ −1 → very regular; B ≈ 0 → Poisson-like;
                        B ≈ +1 → highly bursty (extreme swings).
    """
    wc = df["word_count"]
    n = len(wc)

    mean = float(wc.mean())
    std = float(wc.std())
    median = float(wc.median())

    p10 = float(wc.quantile(0.10, interpolation="nearest"))
    p25 = float(wc.quantile(0.25, interpolation="nearest"))
    p75 = float(wc.quantile(0.75, interpolation="nearest"))
    p90 = float(wc.quantile(0.90, interpolation="nearest"))

    arr = wc.to_numpy().astype(float)
    lag1_autocorr = float(np.corrcoef(arr[:-1], arr[1:])[0, 1]) if n > 1 else 0.0

    return {
        # identity
        "book_id":        df["book_id"][0],
        "title":          df["title"][0],
        "author":         df["author"][0],
        "sentence_count": n,
        # distribution shape
        "mean_wc":        mean,
        "median_wc":      median,
        "stddev_wc":      std,
        "cv_wc":          std / mean if mean else 0.0,
        "skewness_wc":    float(wc.skew()),
        "kurtosis_wc":    float(wc.kurtosis()),
        # percentiles
        "p10_wc":         p10,
        "p25_wc":         p25,
        "p75_wc":         p75,
        "p90_wc":         p90,
        "iqr_wc":         p75 - p25,
        "spread_9010":    p90 - p10,
        # sentence-type ratios
        "short_ratio":      float((wc <= 7).sum()) / n,
        "long_ratio":       float((wc >= 40).sum()) / n,
        "very_long_ratio":  float((wc >= 70).sum()) / n,
        # cadence
        "lag1_autocorr":  lag1_autocorr,
        "burstiness":     (std - mean) / (std + mean) if (std + mean) else 0.0,
    }


def fingerprint_all(books_frames: dict[str, pl.DataFrame]) -> pl.DataFrame:
    """Build a fingerprint DataFrame, one row per book."""
    rows = [fingerprint_book(df) for df in books_frames.values()]
    return pl.DataFrame(rows)
