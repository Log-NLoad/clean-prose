"""Module entrypoint for `python3 -m clean_prose`."""

from __future__ import annotations

import sys

from clean_prose.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
