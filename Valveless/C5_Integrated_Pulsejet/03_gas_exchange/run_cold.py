#!/usr/bin/env python3
"""Reproduce the passive cold surrogate in a fresh directory without overwriting release cases."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[3]
DEFAULT_ENV = REPO / "Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def foam_command(command, log, foam_env):
    with Path(log).open("w") as stream:
        result = subprocess.run(
            ["bash", "-c", 'source "$1"; shift; exec "$@"', "cold-cfd", str(foam_env), *map(str, command)],
            stdout=stream, stderr=subprocess.STDOUT,
        )
    return result.returncode

def execute(job):
    case, base, source, kind, foam_env = job
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    codes = {}
    execution = {
        "started_utc": started,
        "parameter_sha256": sha(source),
        "generator_sha256": sha(base / "cold_case.py"),
        "analyzer_sha256": sha(base / "analyze_cold.py"),
        "ascii_reader_sha256": sha(base / "foam_ascii.py"),
        "driver_sha256": sha(__file__),
        "foam_env_path": str(foam_env),
        "foam_env_sha256": sha(foam_env),
    }
    resolved = subprocess.run(
        ["bash", "-c", 'source "$1"; command -v rhoPimpleFoam', "cold-cfd", str(foam_env)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    execution["rhoPimpleFoam_path"] = resolved
    execution["rhoPimpleFoam_sha256"] = sha(resolved)
    (case / "execution_manifest.json").write_text(json.dumps(execution, indent=2) + "\n")
    codes["blockMesh"] = foam_command(["blockMesh", "-case", case], case / "log.blockMesh", foam_env)
    if codes["blockMesh"] == 0:
        codes["checkMesh"] = foam_command(["checkMesh", "-case", case, "-allGeometry", "-allTopology"], case / "log.checkMesh", foam_env)
    if codes.get("checkMesh") == 0:
        init = subprocess.run(
            [sys.executable, str(base / "cold_case.py"), "initialize", "--parameters", str(source), "--engine", kind, "--case", str(case)],
            capture_output=True, text=True,
        )
        (case / "log.initialize").write_text(init.stdout + init.stderr)
        codes["initialize"] = init.returncode
    if codes.get("initialize") == 0:
        codes["solver"] = foam_command(["rhoPimpleFoam", "-case", case], case / "log.rhoPimpleFoam", foam_env)
    (case / "exitcode").write_text(str(codes.get("solver", -999)) + "\n")
    record = {
        "started_utc": started,
        "ended_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "codes": codes,
    }
    (case / "exit_codes.json").write_text(json.dumps(record, indent=2) + "\n")
    print(str(case), codes, flush=True)
    if codes.get("solver") == 0:
        result = subprocess.run([sys.executable, str(base / "analyze_cold.py"), str(case)], capture_output=True, text=True)
        (case / "log.analysis").write_text(result.stdout + result.stderr)
        codes["analysis"] = result.returncode
    return {"case": str(case), "exitcodes": codes}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Both engine packages, at most two solver processes combined")
    parser.add_argument("--output-root", type=Path, help="Fresh external directory; default is this package/cfd")
    parser.add_argument("--foam-env", type=Path, default=DEFAULT_ENV, help="Shell environment wrapper for installed OpenFOAM v1912")
    parser.add_argument("--parameters", type=Path, help="Alternative input JSON for one engine package")
    parser.add_argument("--allow-input-revision", action="store_true", help="Explicitly permit a different input hash; new results are not the P5-R1 release")
    parser.add_argument("--prepare-only", action="store_true", help="Generate input cases, do not mesh or solve")
    options = parser.parse_args()
    if options.all and options.parameters:
        parser.error("--parameters applies to one package; omit --all")
    if options.allow_input_revision and options.output_root is None:
        parser.error("Intentional input revisions require a fresh --output-root")
    if not options.foam_env.is_file():
        parser.error("Missing OpenFOAM environment wrapper: " + str(options.foam_env))
    bases = [REPO / name / "C5_Integrated_Pulsejet/03_gas_exchange" for name in ["Valveless", "Valved"]] if options.all else [Path(__file__).resolve().parent]
    jobs = []
    outputs = []
    for base in bases:
        kind = base.parents[1].name.lower()
        source = (options.parameters or (base.parent / "shared/parameters.json")).resolve()
        plan = json.loads((base / "run_plan_predeclared.json").read_text())
        actual_hash = sha(source)
        if actual_hash != plan["parameter_sha256"] and not options.allow_input_revision:
            raise ValueError("Input hash differs from release plan. Use an external output root and --allow-input-revision for an intentional new revision.")
        target = options.output_root.resolve() / base.parents[1].name if options.output_root and options.all else options.output_root.resolve() if options.output_root else base / "cfd"
        target.mkdir(parents=True, exist_ok=True)
        outputs.append(target)
        used = dict(plan, actual_parameter_path=str(source), actual_parameter_sha256=actual_hash, intentional_input_revision=actual_hash != plan["parameter_sha256"])
        (target / "run_plan_used.json").write_text(json.dumps(used, indent=2) + "\n")
        for specification in plan["cases"]:
            case = target / "cases" / specification["name"]
            if case.exists():
                raise RuntimeError("Existing case preserved; choose a fresh --output-root: " + str(case))
            subprocess.run(
                [sys.executable, str(base / "cold_case.py"), "generate", "--parameters", str(source), "--engine", kind,
                 "--case", str(case), "--dx", str(specification["dx_target_m"]), "--nr", str(specification["nr_base"]),
                 "--dt", str(specification["dt_s"]), "--end", str(specification["end_s"])],
                check=True,
            )
            jobs.append((case, base, source, kind, options.foam_env.resolve()))
    if options.prepare_only:
        return
    records = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(execute, job) for job in jobs]):
            records.append(future.result())
    for target in outputs:
        selected = [row for row in records if Path(row["case"]).is_relative_to(target)]
        (target / "run_exit_summary.json").write_text(json.dumps(selected, indent=2) + "\n")

if __name__ == "__main__":
    main()

