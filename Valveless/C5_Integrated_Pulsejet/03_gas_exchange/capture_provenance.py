#!/usr/bin/env python3
"""Hash release artifacts and raw fields after all writes complete; never self-hash."""
from pathlib import Path
import hashlib, json, datetime, platform
B = Path(__file__).resolve().parent
REPO = B.parents[2]
RUNTIME = Path("/workspace/work/turbojet_c3/02_cfd/tools/openfoam")
def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
def main():
    paths = []
    for p in sorted(B.rglob("*")):
        if p.is_file() and p.name != "provenance_sha256.json" and "__pycache__" not in p.parts:
            paths.append({"path": str(p.relative_to(B)), "bytes": p.stat().st_size, "sha256": digest(p)})
    external = []
    for p in [
        B.parent / "shared/parameters.json",
        REPO / "Shared/Blender/generate_concepts.py",
        REPO / "Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh",
        *[RUNTIME / "usr/bin" / name for name in ["rhoPimpleFoam", "blockMesh", "checkMesh"]],
    ]:
        external.append({"path": str(p), "sha256": digest(p)})
    value = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope": "All new gas-exchange deliverables including raw mesh and time fields; external dependencies read only",
        "runtime_hash_capture": "Audited after final runs; installed runtime was reused read only",
        "python": platform.python_version(),
        "file_count": len(paths),
        "total_bytes": sum(p["bytes"] for p in paths),
        "external_dependencies": external,
        "files": paths,
        "self_hash": "Excluded to avoid recursive digest",
    }
    (B / "provenance_sha256.json").write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps({k: value[k] for k in ["file_count", "total_bytes", "created_utc"]}))
if __name__ == "__main__":
    main()

