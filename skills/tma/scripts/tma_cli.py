#!/usr/bin/env python3
"""Standalone launcher for Too Many Agents (`tma`) requiring Python 3.11+ stdlib only."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tma.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
