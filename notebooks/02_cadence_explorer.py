# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo",
#     "matplotlib",
#     "numpy",
#     "pandas>=2.2,<3",
# ]
# ///

import marimo

__generated_with = "0.23.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _(mo):
    import json
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    import tomllib
    from pathlib import Path

    def _is_url(location):
        return location.startswith(("http://", "https://"))

    def _read_text(path):
        location = str(path)
        if _is_url(location):
            from pyodide.http import open_url

            return open_url(location).read()
        return Path(path).read_text(encoding="utf-8")

    def read_frame(path):
        location = str(path)
        is_csv = location.split("?", 1)[0].lower().endswith(".csv")
        if _is_url(location):
            if not is_csv:
                raise ValueError(f"Static browser data must be CSV: {location}")
            from pyodide.http import open_url

            return pd.read_csv(open_url(location))
        return pd.read_csv(location) if is_csv else pd.read_parquet(location)

    def _load_manifest():
        public_data_dir = mo.notebook_location() / "public" / "data"
        try:
            return public_data_dir, json.loads(
                _read_text(public_data_dir / "manifest.json")
            )
        except Exception as exc:
            if _is_url(str(public_data_dir)):
                raise RuntimeError(
                    "Could not load static Pages data from "
                    f"{public_data_dir}. Run scripts/prepare_pages_data.py "
                    "before exporting the WASM notebook."
                ) from exc
            project_root = Path(__file__).resolve().parents[1]
            books_toml = tomllib.loads(
                (project_root / "books.toml").read_text(encoding="utf-8")
            )
            return project_root / "data", {
                "books": [
                    {
                        "book_id": book["book_id"],
                        "title": book["title"],
                        "author": book["author"],
                        "sentences_path": (
                            f"interim/{book['book_id']}.sentences.parquet"
                        ),
                    }
                    for book in books_toml.get("books", [])
                ],
                "summary_path": "processed/book_summary.parquet",
                "fingerprint_path": "processed/book_fingerprint.parquet",
            }

    data_dir, data_manifest = _load_manifest()
    return data_dir, data_manifest, np, pd, plt, read_frame


@app.cell
def _(data_dir, data_manifest, read_frame):
    sentences_by_book = {
        _book["book_id"]: read_frame(data_dir / _book["sentences_path"])
        for _book in data_manifest["books"]
    }
    return (sentences_by_book,)


@app.cell
def _(data_dir, data_manifest, read_frame):
    summary = read_frame(data_dir / data_manifest["summary_path"]).sort_values(
        "mean_sentence_length"
    )
    return (summary,)


@app.cell
def _(mo):
    mo.md(r"""
    # Cadence Explorer

    Cross-book sentence-length analysis. All plots read from cached
    browser data — no tokenization here. Use the controls below to filter
    books, tune the rolling window, and drill into individual texts.
    """)
    return


@app.cell
def _(mo):
    mo.accordion({
        "What counts as a sentence?": mo.md(r"""
        Sentences come from **spaCy's English pipeline** (`en_core_web_sm`)
        applied paragraph-by-paragraph. spaCy's statistical parser (or
        `sentencizer` fallback) decides where sentence boundaries fall —
        handling dialogue, abbreviations like "Mr.", ellipses, em-dashes,
        and multi-clause periods.

        Before tokenization, each book's raw Gutenberg text is cleaned:

        - Gutenberg header/footer markers stripped
        - `[Illustration: …]` editor blocks removed
        - Italic `_word_` underscores dropped
        - Front/backmatter (title pages, TOC, dedications, colophons)
          trimmed via chapter-heading anchors
        - Chapter/book/part heading paragraphs removed
        - Short all-caps section headers removed

        Then paragraphs are split on blank lines and fed to spaCy.

        **What counts as a word** inside a sentence:
        the regex `\b[\w'’-]+\b` — alphanumerics plus apostrophes
        (straight and curly) and hyphens. So "it's", "well-known",
        and "Elizabeth's" each count as one word.

        **Post-filter**: sentences with `word_count == 0` (punctuation-
        only "sentences" spaCy emits for scene breaks, lone em-dashes,
        or stray asterisks) are dropped, and `sentence_idx` is re-indexed
        contiguous from 0 per book.

        **Known boundary noise**: a handful of books still carry ~1–3
        junk sentences from dedications, epigraphs, or story-title
        TOCs that weren't structurally strippable (Treasure Island's
        dedication, War of the Worlds' Kepler epigraph, Dubliners' story
        list). They don't meaningfully shift aggregate stats across
        thousands of sentences, but individual sentence inspection near
        the start of those books will surface them.
        """),
    })
    return


@app.cell
def _(mo, sentences_by_book):
    _all_ids = sorted(sentences_by_book.keys())
    book_select = mo.ui.multiselect(
        options=_all_ids,
        value=_all_ids,
        label="books to include",
    )
    window_slider = mo.ui.slider(
        start=50, stop=500, step=25, value=200,
        label="rolling window",
    )
    threshold_slider = mo.ui.slider(
        start=40, stop=200, step=10, value=80,
        label="hotspot threshold (words)",
    )
    sort_by = mo.ui.radio(
        options={"median": "median", "mean": "mean", "name": "name"},
        value="median",
        label="sort violin by",
    )
    def _helped(elem, help_text):
        return mo.vstack([elem, mo.md(f"<small><em>{help_text}</em></small>")])

    mo.hstack(
        [
            mo.vstack([
                _helped(book_select, "Filter all overview plots to this subset of books"),
                _helped(sort_by, "Reorder the violin plot's x-axis by this statistic"),
            ]),
            mo.vstack([
                _helped(
                    window_slider,
                    "Sentences averaged for the rolling mean — "
                    "lower = noisier/local, higher = smoother/lagged",
                ),
                _helped(
                    threshold_slider,
                    "Minimum words to appear in the hotspot plot — "
                    "raise to isolate true outliers",
                ),
            ]),
        ],
        justify="start",
        gap=2,
    )
    return book_select, sort_by, threshold_slider, window_slider


@app.cell
def _(book_select, sentences_by_book, sort_by, summary):
    selected_ids = book_select.value or list(sentences_by_book.keys())
    selected_books = {k: v for k, v in sentences_by_book.items() if k in selected_ids}
    _sort_col = {
        "median": "median_sentence_length",
        "mean": "mean_sentence_length",
        "name": "book_id",
    }[sort_by.value]
    selected_summary = (
        summary.loc[summary["book_id"].isin(selected_ids)]
        .sort_values(_sort_col)
        .reset_index(drop=True)
    )
    return selected_books, selected_ids, selected_summary


@app.cell
def _(mo, selected_summary):
    mo.md("## Summary")
    return


@app.cell
def _(selected_summary):
    selected_summary
    return


@app.cell
def _(mo, selected_books):
    _total = sum(len(_df) for _df in selected_books.values())
    mo.hstack(
        [
            mo.stat(value=str(len(selected_books)), label="books"),
            mo.stat(value=f"{_total:,}", label="sentences"),
        ],
        justify="start",
    )
    return


@app.cell
def _(mo):
    mo.md("## Distribution by book")
    return


@app.cell
def _(plt, selected_books, selected_summary):
    _ordered = selected_summary["book_id"].to_list()
    _data = [selected_books[_b]["word_count"].to_numpy() for _b in _ordered]
    _labels = [
        f"{_r['book_id']}\n({_r['author']})"
        for _r in selected_summary.to_dict("records")
    ]

    fig_violin, ax_violin = plt.subplots(figsize=(12, 6))
    if _data:
        _parts = ax_violin.violinplot(_data, showmedians=True, widths=0.85)
        for _pc in _parts["bodies"]:
            _pc.set_alpha(0.55)
        ax_violin.set_xticks(range(1, len(_labels) + 1))
        ax_violin.set_xticklabels(_labels, rotation=35, ha="right", fontsize=9)
    ax_violin.set_ylabel("words per sentence")
    ax_violin.set_ylim(0, 100)
    ax_violin.set_title("Sentence length distribution (clipped at 100)")
    ax_violin.grid(axis="y", alpha=0.3)
    fig_violin.tight_layout()
    fig_violin
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## Mean vs variability

    Upper-right = long and uneven. Lower-left = short and steady.
    """)
    return


@app.cell
def _(plt, selected_summary):
    fig_scatter, ax_scatter = plt.subplots(figsize=(9, 6))
    if len(selected_summary) > 0:
        ax_scatter.scatter(
            selected_summary["mean_sentence_length"].to_numpy(),
            selected_summary["stddev_sentence_length"].to_numpy(),
            s=110, alpha=0.75, edgecolor="k",
        )
        for _r in selected_summary.to_dict("records"):
            ax_scatter.annotate(
                _r["book_id"],
                (_r["mean_sentence_length"], _r["stddev_sentence_length"]),
                xytext=(7, 5), textcoords="offset points", fontsize=9,
            )
    ax_scatter.set_xlabel("mean sentence length (words)")
    ax_scatter.set_ylabel("stddev sentence length (words)")
    ax_scatter.set_title("Each book as one point")
    ax_scatter.grid(alpha=0.3)
    fig_scatter.tight_layout()
    fig_scatter
    return


@app.cell
def _(mo, window_slider):
    mo.md(
        f"## Cadence curves (window = {window_slider.value})\n\n"
        "Each panel shows one book's rolling mean. "
        "Shared X axis (0 = start, 1 = end). "
        "Toggle **normalize Y** to remove absolute-level differences and compare shapes only."
    )
    return


@app.cell
def _(mo):
    normalize_y = mo.ui.switch(value=False, label="normalize Y per book")
    mo.hstack([normalize_y], justify="start")
    return (normalize_y,)


@app.cell
def _(normalize_y, np, plt, selected_books, window_slider):
    _w = window_slider.value
    _books = [(bid, df) for bid, df in selected_books.items() if len(df) > _w]
    _n = len(_books)

    _ncols = min(4, _n) if _n else 1
    _nrows = int(np.ceil(_n / _ncols)) if _n else 1
    fig_curves, _axes = plt.subplots(
        _nrows, _ncols,
        figsize=(12, 2.6 * _nrows),
        sharex=True,
        squeeze=False,
    )
    _axs = _axes.flatten()
    _cmap = plt.get_cmap("tab20")

    for _i, (_bid, _df) in enumerate(_books):
        _ax = _axs[_i]
        _rm = _df["word_count"].rolling(window=_w).mean().dropna().to_numpy()
        _pos = np.linspace(0, 1, len(_rm))
        if normalize_y.value:
            _lo, _hi = _rm.min(), _rm.max()
            _rm = (_rm - _lo) / (_hi - _lo) if _hi > _lo else _rm * 0
        _ax.plot(_pos, _rm, lw=1.4, color=_cmap(_i % 20))
        _ax.set_title(_bid, fontsize=8, pad=3)
        _ax.grid(alpha=0.25)
        _ax.tick_params(labelsize=7)
        if normalize_y.value:
            _ax.set_ylim(-0.05, 1.05)

    for _j in range(_n, len(_axs)):
        _axs[_j].set_visible(False)

    _ylabel = "rolling mean (normalized)" if normalize_y.value else f"rolling mean (window {_w})"
    fig_curves.supxlabel("position in book", fontsize=9, y=0.01)
    fig_curves.supylabel(_ylabel, fontsize=9, x=0.01)
    fig_curves.suptitle("Cadence across the arc of each book", fontsize=11, y=1.01)
    fig_curves.tight_layout()
    fig_curves
    return


@app.cell
def _(mo, threshold_slider):
    mo.md(
        f"## Long-sentence hotspots (≥ {threshold_slider.value} words)\n\n"
        "Dot size proportional to word count."
    )
    return


@app.cell
def _(plt, selected_books, selected_summary, threshold_slider):
    fig_hot, ax_hot = plt.subplots(figsize=(12, 6))
    _order = selected_summary["book_id"].to_list()
    _thresh = threshold_slider.value
    for _y, _bid in enumerate(_order):
        _df = selected_books[_bid]
        _long = _df.loc[_df["word_count"] >= _thresh]
        if len(_long) == 0:
            continue
        _pos = _long["sentence_idx"].to_numpy() / max(1, len(_df) - 1)
        ax_hot.scatter(
            _pos, [_y] * len(_long),
            s=_long["word_count"].to_numpy() * 0.6,
            alpha=0.45, color="crimson", edgecolor="none",
        )
    ax_hot.set_yticks(range(len(_order)))
    ax_hot.set_yticklabels(_order)
    ax_hot.set_xlabel("position in book (0 = start, 1 = end)")
    ax_hot.set_xlim(-0.01, 1.01)
    ax_hot.set_title(f"Sentences ≥ {_thresh} words")
    ax_hot.grid(axis="x", alpha=0.3)
    fig_hot.tight_layout()
    fig_hot
    return


@app.cell
def _(mo):
    mo.md("---\n## Drill into a single book")
    return


@app.cell
def _(mo, sentences_by_book):
    picker = mo.ui.dropdown(
        options=sorted(sentences_by_book.keys()),
        value="pride_prejudice",
        label="book",
    )
    show_raw = mo.ui.switch(value=True, label="show raw sentence points")
    n_longest = mo.ui.number(start=3, stop=20, value=5, label="top N longest")
    def _helped(elem, help_text):
        return mo.vstack([elem, mo.md(f"<small><em>{help_text}</em></small>")])

    mo.hstack(
        [
            _helped(picker, "Single book for the detailed plots below"),
            _helped(
                show_raw,
                "Faint per-sentence scatter behind the rolling curve — "
                "useful for spikes but clutters dense books",
            ),
            _helped(
                n_longest,
                "How many longest sentences to show in the table",
            ),
        ],
        justify="start",
        gap=2,
    )
    return n_longest, picker, show_raw


@app.cell
def _(picker, sentences_by_book):
    sel_df = sentences_by_book[picker.value]
    return (sel_df,)


@app.cell
def _(mo, sel_df):
    _mean = float(sel_df["word_count"].mean())
    _median = float(sel_df["word_count"].median())
    _std = float(sel_df["word_count"].std())
    _max = int(sel_df["word_count"].max())
    mo.hstack(
        [
            mo.stat(value=str(len(sel_df)), label="sentences"),
            mo.stat(value=f"{_mean:.1f}", label="mean wc"),
            mo.stat(value=f"{_median:.0f}", label="median wc"),
            mo.stat(value=f"{_std:.1f}", label="stddev"),
            mo.stat(value=str(_max), label="max wc"),
        ],
        justify="start",
    )
    return


@app.cell
def _(np, picker, plt, sel_df, show_raw, window_slider):
    _w = window_slider.value
    fig_detail, ax_detail = plt.subplots(2, 1, figsize=(12, 7))

    sel_rolling = sel_df.assign(rm=sel_df["word_count"].rolling(window=_w).mean())
    _xs = sel_rolling["sentence_idx"].to_numpy()

    if show_raw.value:
        ax_detail[0].plot(
            _xs, sel_df["word_count"].to_numpy(),
            lw=0.3, alpha=0.3, color="steelblue", label="per sentence",
        )
    ax_detail[0].plot(
        _xs, sel_rolling["rm"].to_numpy(),
        lw=1.7, color="crimson", label=f"rolling mean ({_w})",
    )
    ax_detail[0].set_xlabel("sentence index")
    ax_detail[0].set_ylabel("words")
    ax_detail[0].set_title(f"{picker.value}: sentence length over the book")
    ax_detail[0].legend(loc="upper right")
    ax_detail[0].grid(alpha=0.3)

    _mean = float(sel_df["word_count"].mean())
    _median = float(sel_df["word_count"].median())
    ax_detail[1].hist(
        sel_df["word_count"].to_numpy(),
        bins=np.arange(0, 120, 2),
        color="steelblue", edgecolor="white",
    )
    ax_detail[1].axvline(_mean, color="crimson", lw=1.5, label=f"mean={_mean:.1f}")
    ax_detail[1].axvline(
        _median, color="orange", lw=1.5, ls="--", label=f"median={_median:.1f}"
    )
    ax_detail[1].set_xlabel("words per sentence")
    ax_detail[1].set_ylabel("count")
    ax_detail[1].set_xlim(0, 120)
    ax_detail[1].set_title("Distribution")
    ax_detail[1].legend()
    ax_detail[1].grid(alpha=0.3)

    fig_detail.tight_layout()
    fig_detail
    return


@app.cell
def _(mo):
    mo.md("### Longest sentences")
    return


@app.cell
def _(n_longest, sel_df):
    top_longest = (
        sel_df.sort_values("word_count", ascending=False)
        .head(n_longest.value)[["sentence_idx", "word_count", "sentence_text"]]
    )
    top_longest
    return


@app.cell
def _(mo):
    mo.md(r"""
    ---
    ## Author fingerprint

    Each book is reduced to eight normalized features (0 = lowest in the corpus, 1 = highest).
    The radar shows where each title sits relative to the full 28-book corpus — not just within
    the author's own range — so shapes are directly comparable across authors.
    """)
    return


@app.cell
def _(mo):
    mo.accordion({
        "Feature glossary": mo.md(r"""
        | axis | what it measures |
        |---|---|
        | **avg length** | mean words per sentence |
        | **variability** | CV = stddev ÷ mean — scale-free spread |
        | **right skew** | how far the long-sentence tail pulls |
        | **short sents** | fraction ≤ 7 words (dialogue, exclamations) |
        | **long sents** | fraction ≥ 40 words (rhetorical, complex) |
        | **cadence cluster** | lag-1 autocorrelation — do long sentences cluster together? |
        | **IQR** | interquartile range (p75 − p25) |
        | **irregularity** | burstiness = (σ − μ) / (σ + μ), normalized — higher = more erratic rhythm |

        All values are **min-max normalized** across the full corpus, so 0 and 1 are anchored
        to the corpus extremes, not the author's own range.
        """),
    })
    return


@app.cell
def _(data_dir, data_manifest, read_frame):
    fingerprint = read_frame(data_dir / data_manifest["fingerprint_path"])
    return (fingerprint,)


@app.cell
def _(fingerprint):
    _FEATURES = [
        ("mean_wc",       "avg length"),
        ("cv_wc",         "variability"),
        ("skewness_wc",   "right skew"),
        ("short_ratio",   "short sents"),
        ("long_ratio",    "long sents"),
        ("lag1_autocorr", "cadence cluster"),
        ("iqr_wc",        "IQR"),
        ("burstiness",    "irregularity"),
    ]
    _cols = [f for f, _ in _FEATURES]
    radar_labels = [l for _, l in _FEATURES]
    _lo = {c: float(fingerprint[c].min()) for c in _cols}
    _hi = {c: float(fingerprint[c].max()) for c in _cols}

    def _norm(row):
        return [
            (row[c] - _lo[c]) / (_hi[c] - _lo[c]) if _hi[c] > _lo[c] else 0.5
            for c in _cols
        ]

    fp_norm = {
        row["book_id"]: _norm(row)
        for row in fingerprint.to_dict("records")
    }
    fp_authors = sorted(fingerprint["author"].unique().tolist())
    fp_by_author = {
        a: fingerprint.loc[fingerprint["author"] == a, "book_id"].tolist()
        for a in fp_authors
    }
    return fp_norm, radar_labels, fp_authors, fp_by_author


@app.cell
def _(np, plt, radar_labels):
    def draw_radar(ax, book_ids, norm_vals, color_offset=0):
        """Draw one author's books onto a pre-created polar axis.

        Each book gets its own line; traces are overlaid so shapes are easy to compare.
        color_offset shifts the tab10 palette so left/right panels don't share colours.
        """
        N = len(radar_labels)
        angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
        angles += angles[:1]
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_thetagrids(np.degrees(angles[:-1]), radar_labels, fontsize=8)
        ax.set_ylim(0, 1)
        ax.set_yticks([0.25, 0.5, 0.75])
        ax.set_yticklabels(["25%", "50%", "75%"], fontsize=6, color="grey")
        ax.grid(True, alpha=0.3)
        _cmap = plt.get_cmap("tab10")
        for i, bid in enumerate(book_ids):
            vals = norm_vals[bid] + [norm_vals[bid][0]]
            color = _cmap((i + color_offset) % 10)
            ax.plot(angles, vals, "o-", lw=1.8, color=color, label=bid, alpha=0.9)
            ax.fill(angles, vals, alpha=0.08, color=color)
        ax.legend(loc="upper right", bbox_to_anchor=(1.45, 1.2), fontsize=8)
    return (draw_radar,)


@app.cell
def _(mo):
    mo.md("### Single author")
    return


@app.cell
def _(fp_authors, mo):
    fp_author_pick = mo.ui.dropdown(
        options=fp_authors,
        value="Jane Austen",
        label="author",
    )
    mo.hstack([fp_author_pick], justify="start")
    return (fp_author_pick,)


@app.cell
def _(draw_radar, fp_author_pick, fp_by_author, fp_norm, plt):
    _author = fp_author_pick.value
    fig_radar, ax_radar = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
    draw_radar(ax_radar, fp_by_author[_author], fp_norm)
    ax_radar.set_title(_author, pad=15, fontsize=12, fontweight="bold")
    fig_radar.tight_layout()
    fig_radar
    return


@app.cell
def _(mo):
    mo.md("### Compare two authors")
    return


@app.cell
def _(fp_authors, mo):
    cmp_left = mo.ui.dropdown(options=fp_authors, value="Jane Austen", label="left")
    cmp_right = mo.ui.dropdown(options=fp_authors, value="Charles Dickens", label="right")
    mo.hstack([cmp_left, cmp_right], justify="start", gap=2)
    return (cmp_left, cmp_right)


@app.cell
def _(cmp_left, cmp_right, draw_radar, fp_by_author, fp_norm, plt):
    fig_cmp, (ax_l, ax_r) = plt.subplots(
        1, 2, figsize=(13, 6), subplot_kw=dict(polar=True)
    )
    for _ax, _a in [(ax_l, cmp_left.value), (ax_r, cmp_right.value)]:
        draw_radar(_ax, fp_by_author[_a], fp_norm)
        _ax.set_title(_a, pad=15, fontsize=11, fontweight="bold")
    fig_cmp.tight_layout()
    fig_cmp
    return


if __name__ == "__main__":
    app.run()
