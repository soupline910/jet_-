"""Locate the source repository after moving C3 artifacts to another machine."""
from pathlib import Path
import os


def find_repo(c3_root=None):
    root=Path(c3_root or Path(__file__).resolve().parents[1]).resolve()
    def valid(p):return (p/'Turbojet/C2_Engineering').is_dir() and (p/'Turbojet/03_turbojet_concept.blend').is_file()
    explicit=os.environ.get('TURBOJET_REPO') or os.environ.get('REPO')
    if explicit:
        p=Path(explicit).expanduser().resolve()
        if not valid(p):raise FileNotFoundError('TURBOJET_REPO/REPO must identify the repository containing Turbojet/C2_Engineering and03_turbojet_concept.blend')
        return p
    # Covers repo/Turbojet/C3_Simulation as well as a scratch folder beside repo.
    candidates=[]
    for start in (root,Path.cwd().resolve()):
        for p in (start,*start.parents):
            if p not in candidates:candidates.append(p)
    for p in candidates:
        if valid(p):return p
    nearby=set()
    for p in candidates:
        if p==Path(p.anchor):continue
        try:matches=[q for q in p.iterdir() if q.is_dir() and valid(q)]
        except (PermissionError,OSError):continue
        nearby.update(q.resolve() for q in matches)
    if len(nearby)==1:return next(iter(nearby))
    if len(nearby)>1:raise FileNotFoundError('Multiple nearby repositories found; set TURBOJET_REPO or REPO explicitly')
    raise FileNotFoundError('Source repository not found; set TURBOJET_REPO or REPO to the repository root')
