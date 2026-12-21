"""Shared repository paths for the three editable Blender concepts."""
from pathlib import Path

SHARED_DIR = Path(__file__).resolve().parent
REPOSITORY_ROOT = SHARED_DIR.parents[1]
ENGINE_FOLDERS = {
    '01_valveless_concept': 'Valveless',
    '02_valved_concept': 'Valved',
    '03_turbojet_concept': 'Turbojet',
}


def engine_path(stem, suffix):
    """Return an absolute engine asset path, retaining the original filename."""
    return str(REPOSITORY_ROOT / ENGINE_FOLDERS[stem] / (stem + suffix))
