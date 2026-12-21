#!/usr/bin/env python3
"""Fetch an official SciPy wheel, verify PyPI SHA-256, install into a venv.

This script uses Python's standard library only. It does not inspect secrets.
The venv reuses explicitly recorded system NumPy/Matplotlib, but SciPy itself
is forcibly installed from the freshly downloaded wheel.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import venv
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION = "1.17.0"
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
for variable in THREAD_VARS:
    os.environ[variable] = "1"


def execute(command: list[str], log_name: str) -> dict:
    started = time.time()
    completed = subprocess.run(command, cwd=ROOT, check=False, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (ROOT / "logs" / log_name).write_text(completed.stdout)
    record = {"argv": command, "exit_code": completed.returncode,
              "elapsed_s": time.time() - started, "log": f"logs/{log_name}"}
    if completed.returncode:
        raise RuntimeError(f"command failed; see {record['log']}")
    return record


def main() -> None:
    for child in ("logs", "provenance", "wheels", "third_party"):
        (ROOT / child).mkdir(exist_ok=True)
    records = []
    metadata_url = f"https://pypi.org/pypi/scipy/{VERSION}/json"
    with urllib.request.urlopen(metadata_url, timeout=45) as response:
        metadata = json.load(response)
    records.append(execute([
        sys.executable, "-m", "pip", "--isolated", "download",
        "--index-url", "https://pypi.org/simple", "--only-binary=:all:",
        "--no-deps", "--no-cache-dir", "--dest", str(ROOT / "wheels"),
        f"scipy=={VERSION}",
    ], "pip_download.log"))
    candidates = sorted((ROOT / "wheels").glob(f"scipy-{VERSION}-*.whl"))
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one wheel, found {len(candidates)}")
    wheel = candidates[0]
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    upstream = next(item for item in metadata["urls"] if item["filename"] == wheel.name)
    if digest != upstream["digests"]["sha256"]:
        raise RuntimeError("Wheel SHA-256 does not match official PyPI metadata")
    virtual = ROOT / ".venv"
    venv.EnvBuilder(with_pip=True, system_site_packages=True).create(virtual)
    python = virtual / "bin" / "python"
    records.append(execute([
        str(python), "-m", "pip", "--isolated", "install", "--no-index",
        "--no-deps", "--ignore-installed", str(wheel),
    ], "pip_install.log"))
    records.append(execute([
        str(python), "-c",
        "import json,sys,scipy,numpy,matplotlib; "
        "from scipy.integrate import solve_ivp; "
        "print(json.dumps({'python':sys.version,'executable':sys.executable,"
        "'scipy_version':scipy.__version__,'scipy_file':scipy.__file__,"
        "'solve_ivp_module':solve_ivp.__module__,'numpy_version':numpy.__version__,"
        "'matplotlib_version':matplotlib.__version__},indent=2))",
    ], "installed_engine.json"))
    installed = json.loads((ROOT / "logs/installed_engine.json").read_text())
    if "/04_dynamics/.venv/" not in installed["scipy_file"]:
        raise RuntimeError("SciPy was not imported from the dedicated venv")
    with zipfile.ZipFile(wheel) as archive:
        licenses = [name for name in archive.namelist()
                    if ".dist-info/" in name and ("LICENSE" in name.upper())]
        for name in licenses:
            out_name = name.split(".dist-info/", 1)[1].replace("/", "_")
            (ROOT / "third_party" / f"scipy_{out_name}").write_bytes(archive.read(name))
    provenance = {
        "collected_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "purpose": "Official open-source numerical ODE engine; not a turbojet performance simulator",
        "metadata_url": metadata_url,
        "official_project_url": "https://scipy.org/",
        "official_source_repository": "https://github.com/scipy/scipy",
        "official_solver_documentation": "https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html",
        "version": VERSION,
        "filename": wheel.name, "download_url": upstream["url"],
        "size_bytes": wheel.stat().st_size,
        "sha256_local": digest, "sha256_pypi": upstream["digests"]["sha256"],
        "sha256_match": True,
        "upload_time_iso_8601": upstream["upload_time_iso_8601"],
        "license": metadata["info"].get("license_expression") or metadata["info"].get("license"),
        "requires_python": metadata["info"].get("requires_python"),
        "requires_dist": metadata["info"].get("requires_dist"),
        "install_strategy": "venv --system-site-packages; freshly downloaded SciPy wheel force-installed --no-deps --ignore-installed",
        "reused_system_dependencies": {
            name: importlib.metadata.version(name) for name in ("numpy", "matplotlib")
        },
        "thread_limits": {name: "1" for name in THREAD_VARS},
        "commands": records, "installed_engine": installed,
        "pypi_upstream_wheel_record": upstream,
    }
    (ROOT / "provenance/engine_install.json").write_text(json.dumps(provenance, indent=2) + "\n")
    (ROOT / "provenance/wheel_sha256.txt").write_text(f"{digest}  wheels/{wheel.name}\n")
    print(json.dumps({"scipy": VERSION, "wheel": wheel.name,
                      "sha256_match": True, "scipy_import": installed["scipy_file"]}, indent=2))


if __name__ == "__main__":
    main()
