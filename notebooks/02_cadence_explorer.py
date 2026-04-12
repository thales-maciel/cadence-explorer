import marimo

__generated_with = "0.23.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _():
    import matplotlib.pyplot as plt
    import numpy as np
    import polars as pl

    from text_style_analysis.config import BOOKS, SUMMARY_PATH
    from text_style_analysis.io import read_parquet
    return BOOKS, SUMMARY_PATH, np, pl, plt, read_parquet


@app.cell
def _(BOOKS, pl, read_parquet):
    sentences_by_book = {
        _b.book_id: read_parquet(_b.sentences_path) for _b in BOOKS
    }
    all_sentences = pl.concat(
        list(sentences_by_book.values()), how="vertical_relaxed"
    )
    return all_sentences, sentences_by_book


@app.cell
def _(SUMMARY_PATH, read_parquet):
    summary = read_parquet(SUMMARY_PATH).sort("mean_sentence_length")
    return (summary,)


@app.cell
def _(mo):
    mo.md(r"""
    # Cadence Explorer

    Cross-book sentence-length analysis. All plots read from cached
    parquet — no tokenization here. Use the controls below to filter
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
def _(book_select, pl, sentences_by_book, sort_by, summary):
    selected_ids = book_select.value or list(sentences_by_book.keys())
    selected_books = {k: v for k, v in sentences_by_book.items() if k in selected_ids}
    _sort_col = {
        "median": "median_sentence_length",
        "mean": "mean_sentence_length",
        "name": "book_id",
    }[sort_by.value]
    selected_summary = (
        summary.filter(pl.col("book_id").is_in(selected_ids))
        .sort(_sort_col)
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
    _total = sum(_df.height for _df in selected_books.values())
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
        for _r in selected_summary.iter_rows(named=True)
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
    if selected_summary.height > 0:
        ax_scatter.scatter(
            selected_summary["mean_sentence_length"].to_numpy(),
            selected_summary["stddev_sentence_length"].to_numpy(),
            s=110, alpha=0.75, edgecolor="k",
        )
        for _r in selected_summary.iter_rows(named=True):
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
        "Rolling mean on normalized 0→1 x-axis for cross-length comparison."
    )
    return


@app.cell
def _(np, pl, plt, selected_books, window_slider):
    fig_curves, ax_curves = plt.subplots(figsize=(12, 6))
    _w = window_slider.value
    _cmap = plt.get_cmap("tab10")
    for _i, (_bid, _df) in enumerate(selected_books.items()):
        if _df.height <= _w:
            continue
        _rolling = (
            _df.with_columns(
                pl.col("word_count").rolling_mean(window_size=_w).alias("rm")
            ).drop_nulls("rm")
        )
        _pos = np.linspace(0, 1, _rolling.height)
        ax_curves.plot(
            _pos, _rolling["rm"].to_numpy(),
            lw=1.5, alpha=0.85, label=_bid, color=_cmap(_i % 10),
        )
    ax_curves.set_xlabel("position in book (0 = start, 1 = end)")
    ax_curves.set_ylabel(f"rolling mean (window {_w})")
    ax_curves.set_title("Cadence across the arc of each book")
    ax_curves.legend(loc="upper right", fontsize=8, ncols=2)
    ax_curves.grid(alpha=0.3)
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
def _(pl, plt, selected_books, selected_summary, threshold_slider):
    fig_hot, ax_hot = plt.subplots(figsize=(12, 6))
    _order = selected_summary["book_id"].to_list()
    _thresh = threshold_slider.value
    for _y, _bid in enumerate(_order):
        _df = selected_books[_bid]
        _long = _df.filter(pl.col("word_count") >= _thresh)
        if _long.height == 0:
            continue
        _pos = _long["sentence_idx"].to_numpy() / max(1, _df.height - 1)
        ax_hot.scatter(
            _pos, [_y] * _long.height,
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
            mo.stat(value=str(sel_df.height), label="sentences"),
            mo.stat(value=f"{_mean:.1f}", label="mean wc"),
            mo.stat(value=f"{_median:.0f}", label="median wc"),
            mo.stat(value=f"{_std:.1f}", label="stddev"),
            mo.stat(value=str(_max), label="max wc"),
        ],
        justify="start",
    )
    return


@app.cell
def _(np, picker, pl, plt, sel_df, show_raw, window_slider):
    _w = window_slider.value
    fig_detail, ax_detail = plt.subplots(2, 1, figsize=(12, 7))

    sel_rolling = sel_df.with_columns(
        pl.col("word_count").rolling_mean(window_size=_w).alias("rm")
    )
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
    top_longest = sel_df.sort("word_count", descending=True).head(
        n_longest.value
    ).select("sentence_idx", "word_count", "sentence_text")
    top_longest
    return


if __name__ == "__main__":
    app.run()
