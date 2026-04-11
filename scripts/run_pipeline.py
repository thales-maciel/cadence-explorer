from __future__ import annotations

import argparse
import sys

from text_style_analysis.pipeline import run


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the text-style-analysis pipeline.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild cached parquet and cleaned text even if present.",
    )
    args = parser.parse_args()

    sentences, summary = run(force=args.force)
    if sentences.is_empty():
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
