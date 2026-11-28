"""Run the WMIS cleaning module from the Airflow pipeline."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cleaner", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not args.cleaner.is_file():
        raise FileNotFoundError(f"Cleaning script not found: {args.cleaner}")
    if not args.input.is_file():
        raise FileNotFoundError(f"Raw WMIS CSV not found: {args.input}")

    args.output.parent.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            str(args.cleaner),
            str(args.input),
            "--out",
            str(args.output),
        ],
        check=True,
    )

    if not args.output.is_file():
        raise FileNotFoundError(f"Cleaner did not create output: {args.output}")


if __name__ == "__main__":
    main()