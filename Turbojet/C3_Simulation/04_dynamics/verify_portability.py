#!/usr/bin/env python3
"""Execute a relocated, Git-free archive copy and verify discovery (MIT).

Copies only this model's source and its six required C2 source documents.
Installs the already verified official SciPy wheel locally into the copied
folder's own venv, then executes all 30 numerical checks from another cwd.
Temporary test copies are removed; bounded logs and metadata are retained.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
MODEL_SHA256 = "54e3c85038e463ed98fe3ef8f1c76944b86f6ac6e4846f6b694ff8bca309bedf"


def invoke(argv, *, cwd, environment, log_stem):
    started = time.perf_counter()
    completed = subprocess.run(argv, cwd=cwd, env=environment, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               check=False)
    (ROOT / "logs" / f"{log_stem}_stdout.log").write_text(completed.stdout)
    (ROOT / "logs" / f"{log_stem}_stderr.log").write_text(completed.stderr)
    if completed.returncode:
        raise RuntimeError(f"Portability command failed: logs/{log_stem}_stderr.log")
    return {"argv": list(map(str, argv)), "cwd": str(cwd), "exit_code": completed.returncode,
            "elapsed_s": time.perf_counter()-started, "log_stem": f"logs/{log_stem}"}


def main():
    assert hashlib.sha256((ROOT / "model.py").read_bytes()).hexdigest() == MODEL_SHA256
    readme_hash = hashlib.sha256((ROOT / "README_KO.md").read_bytes()).hexdigest()
    local = json.loads((ROOT / "provenance/local_sources.json").read_text())
    installation = json.loads((ROOT / "provenance/engine_install.json").read_text())
    actual_repo = Path(local["repo"])
    wheel = ROOT / "wheels" / installation["filename"]
    environment = os.environ.copy()
    for name in ("TURBOJET_REPO", "REPO", "GIT_DIR", "GIT_WORK_TREE"):
        environment.pop(name, None)
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        environment[name] = "1"
    commands = []
    cases = []
    with tempfile.TemporaryDirectory(prefix="relocated_archive_", dir=ROOT / ".venv") as temporary:
        temporary = Path(temporary)
        project = temporary / "arbitrary_project_name"
        destination = project / "Turbojet/C3_Engineering/04_dynamics"
        destination.mkdir(parents=True)
        (destination / "provenance").mkdir()
        for name in ("model.py", "verification.py", "run.py"):
            shutil.copy2(ROOT / name, destination / name)
        shutil.copy2(ROOT / "provenance/engine_install.json", destination / "provenance/engine_install.json")
        for source in local["source_files"]:
            relative = source["relative_path"]
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(actual_repo / relative, target)
        assert not (project / ".git").exists()
        foreign_cwd = temporary / "unrelated_working_directory"
        foreign_cwd.mkdir()
        commands.append(invoke([sys.executable, "-m", "venv", "--system-site-packages", str(destination / ".venv")],
                               cwd=foreign_cwd, environment=environment, log_stem="portability_venv_create"))
        python = destination / ".venv/bin/python"
        commands.append(invoke([str(python), "-m", "pip", "--isolated", "install", "--no-index", "--no-deps",
                                "--ignore-installed", str(wheel)], cwd=foreign_cwd,
                               environment=environment, log_stem="portability_local_wheel_install"))

        def execute_case(name, overrides, expected_method):
            case_env = dict(environment)
            case_env.update(overrides)
            commands.append(invoke([str(python), str(destination / "run.py")], cwd=foreign_cwd,
                                   environment=case_env, log_stem=f"portability_{name}"))
            result = json.loads((destination / "results.json").read_text())
            snapshot = json.loads((destination / "provenance/local_sources.json").read_text())
            checks = list(csv.DictReader((destination / "verification.csv").open()))
            assert len(checks) == 30 and all(row["status"] == "NUMERICAL_VERIFIED" for row in checks)
            assert Path(snapshot["repo"]) == project
            assert snapshot["HEAD"] is None and snapshot["git_metadata_available"] is False
            assert result["repo_HEAD_read_only"] is None and result["git_metadata_available"] is False
            assert snapshot["repo_discovery"]["method"] == expected_method
            assert result["original_requirements_status"] == "NOT_ESTABLISHED"
            assert str(destination / ".venv") in result["engine"]["file"]
            for source, copied in zip(local["source_files"], snapshot["source_files"]):
                assert source["sha256"] == copied["sha256"]
            (ROOT / "provenance" / f"portability_{name}_sources.json").write_text(json.dumps(snapshot, indent=2)+"\n")
            cases.append({"name": name, "source_root": str(project), "working_directory": str(foreign_cwd),
                          "discovery_method": expected_method, "HEAD": None, "git_metadata_available": False,
                          "numerical_checks": len(checks), "all_numerically_verified": True,
                          "source_hashes_unchanged": True,
                          "arrival_time_s": result["scenarios"]["force_cap_calm"]["arrival_time_s"],
                          "arrival_distance_m": result["scenarios"]["force_cap_calm"]["arrival_distance_m"],
                          "original_requirements_status": result["original_requirements_status"]})

        execute_case("ancestor_nongit", {}, "ancestor_of_script")
        execute_case("turbojet_repo_nongit", {"TURBOJET_REPO": str(project)}, "TURBOJET_REPO")
        execute_case("repo_alias_nongit", {"REPO": str(project / "Turbojet/C2_Engineering")}, "REPO")
    assert hashlib.sha256((ROOT / "model.py").read_bytes()).hexdigest() == MODEL_SHA256
    assert hashlib.sha256((ROOT / "README_KO.md").read_bytes()).hexdigest() == readme_hash
    summary = {"scope": "Portable source discovery/Git-optional execution only; physical model unchanged",
               "cases": cases, "commands": commands,
               "model_py_sha256_before_and_after": MODEL_SHA256, "model_py_unchanged": True,
               "README_KO_preserved": True, "temporary_copies_removed_after_execution": True,
               "wheel_sha256": installation["sha256_local"]}
    (ROOT / "provenance/portability_checks.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps({"relocated_nongit_cases": len(cases), "numerical_checks_per_case": 30,
                      "all_verified": True, "model_py_unchanged": True, "README_KO_preserved": True}, indent=2))


if __name__ == "__main__":
    main()
