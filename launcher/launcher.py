"""Compatibility entry point for the independent V2 console supervisor."""
from pathlib import Path
import sys

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launcher.service import main

if __name__ == '__main__':
    raise SystemExit(main())
