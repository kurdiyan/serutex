#!/usr/bin/env python3
"""SeruTeX: write a LaTeX thesis on your own computer. Run with no arguments to open the app."""
import sys

if sys.version_info < (3, 9):
    sys.exit("SeruTeX needs Python 3.9 or newer. Get it from https://www.python.org/downloads/")

from serutex.cli import main

if __name__ == "__main__":
    sys.exit(main())
