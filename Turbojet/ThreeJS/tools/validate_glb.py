"""Compatibility import for historical C5 scripts; canonical parser is in /ThreeJS."""
from pathlib import Path
import runpy

_CANONICAL = Path(__file__).resolve().parents[3] / 'ThreeJS/tools/validate_glb.py'
globals().update(runpy.run_path(str(_CANONICAL), run_name=__name__))
