#!/usr/bin/env python3
"""Verify or restore the split C6 case archives with Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ARCHIVES = {
    "Valved": "Valved/C6_Verification/cases/",
    "Valveless": "Valveless/C6_Verification/cases/",
    "CampaignLogs": "Shared/C6_Verification/resource_pilot/jobs/",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_entry(member, archive, expected, directory, restore):
    name = PurePosixPath(member.name)
    if not member.isfile() or name.is_absolute() or ".." in name.parts:
        raise ValueError(f"Invalid archive member: {member.name}")
    target = (directory / member.name).resolve()
    if not target.is_relative_to(directory) or target != directory / member.name:
        raise ValueError(f"Unsafe destination: {target}")
    if member.size != expected["bytes"]:
        raise ValueError(f"Unexpected member size: {member.name}")
    with archive.extractfile(member) as source:
        payload = source.read()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != expected["sha256"]:
        raise ValueError(f"Member hash mismatch: {member.name}")
    if not restore:
        return
    if target.exists():
        if not target.is_file() or sha256(target) != digest:
            raise ValueError(f"Existing file differs: {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("xb") as stream:
            stream.write(payload)
    except FileExistsError:
        if not target.is_file() or sha256(target) != digest:
            raise


def process(engine, directory, restore):
    folder = HERE / engine
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    expected = {item["path"]: item for item in manifest["files"]}
    if len(expected) != len(manifest["files"]):
        raise ValueError("Duplicate file paths in manifest")
    prefix = ARCHIVES[engine]
    if any(not path.startswith(prefix) for path in expected):
        raise ValueError("File outside the expected engine case directory")

    with tempfile.TemporaryFile() as joined:
        for part in manifest["parts"]:
            name = part["name"]
            if not name.startswith("cases.tar.gz.part") or Path(name).name != name:
                raise ValueError(f"Invalid part name: {name}")
            path = folder / name
            if path.stat().st_size != part["bytes"] or sha256(path) != part["sha256"]:
                raise ValueError(f"Part hash or length mismatch: {path}")
            with path.open("rb") as stream:
                shutil.copyfileobj(stream, joined)
        if joined.tell() != manifest["total_archive_bytes"]:
            raise ValueError("Joined archive length mismatch")
        joined.seek(0)
        if hashlib.file_digest(joined, "sha256").hexdigest() != manifest["archive_sha256"]:
            raise ValueError("Joined archive hash mismatch")
        joined.seek(0)
        with tarfile.open(fileobj=joined, mode="r|gz") as archive:
            for member in archive:
                if member.name not in expected:
                    raise ValueError(f"Unknown or duplicate tar member: {member.name}")
                read_entry(member, archive, expected.pop(member.name), directory, restore)
        if expected:
            raise ValueError(f"{len(expected)} archive members are missing")
    print(json.dumps({"engine": engine, "files_verified": len(manifest["files"]),
                      "mode": "restore" if restore else "check", "status": "PASS"}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--restore", action="store_true")
    parser.add_argument("--engine", choices=ARCHIVES)
    parser.add_argument("--dest", type=Path, default=ROOT)
    args = parser.parse_args()
    for engine in (args.engine,) if args.engine else ARCHIVES:
        process(engine, args.dest.resolve(), args.restore)


if __name__ == "__main__":
    main()
