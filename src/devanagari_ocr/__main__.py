"""Unified CLI/GUI entrypoint for python -m devanagari_ocr and PyInstaller builds."""

from __future__ import annotations

import sys

from devanagari_ocr.cli import build_parser, run_cli
from devanagari_ocr.gui import has_display, launch_gui


def main(argv: list[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(raw_args)

    if args.gui:
        return launch_gui()

    # If double-clicked with no arguments on a desktop session, launch the GUI.
    if not raw_args and has_display():
        return launch_gui()

    return run_cli(args)


if __name__ == "__main__":
    sys.exit(main())
