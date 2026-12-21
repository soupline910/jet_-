#!/usr/bin/env python3
"""Reinstall pinned official Debian ccx packages in this artifact's tools/ only.

No administrator access, global package installation, credential access, or
environment dump is performed. TLS verification remains enabled. Existing
proxy/CA configuration is inherited by urllib and the child executable.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import urllib.request

BASE=Path(__file__).resolve().parents[1]


def sha256(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def download(info, directory):
    target=directory/info["filename"]
    if not target.exists() or sha256(target)!=info["sha256"]:
        temporary=target.with_suffix(target.suffix+".partial")
        urllib.request.urlretrieve(info["url"],temporary)
        if sha256(temporary)!=info["sha256"]:
            temporary.unlink()
            raise RuntimeError(f"SHA256 mismatch for official package {info['filename']}")
        temporary.replace(target)
    if sha256(target)!=info["sha256"]:raise RuntimeError("Package hash verification failed")
    return target


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--source",action="store_true",help="also download/extract the optional official ccx source archive")
    args=parser.parse_args()
    if platform.system()!="Linux" or platform.machine() not in ("x86_64","amd64"):
        raise SystemExit("Pinned binary requires Linux amd64. See solver_manifest.json for official source URL.")
    if not shutil.which("dpkg-deb"):
        raise SystemExit("dpkg-deb is required to extract official Debian packages (usually supplied by dpkg).")
    policy_path=Path("/etc/codex/network-policy.json")
    if policy_path.exists():
        policy=json.loads(policy_path.read_text())
        http=policy.get("http_network_policy",{})
        allowed={r.get("host") for r in http.get("egress_rules",[])}
        if http.get("type")=="restricted" and "deb.debian.org" not in allowed:
            raise SystemExit("Network policy does not allow official package host deb.debian.org; no bypass attempted.")
    manifest=json.loads((BASE/"solver_manifest.json").read_text())
    packages=BASE/"tools/packages";root=BASE/"tools/root"
    packages.mkdir(parents=True,exist_ok=True);root.mkdir(parents=True,exist_ok=True)
    for package in manifest["packages"]:
        archive=download(package,packages)
        subprocess.run(["dpkg-deb","-x",str(archive),str(root)],check=True)
        print(f"Installed locally: {package['name']} {package['version']} (SHA256 verified)")
    binary=root/"usr/bin/ccx"
    if sha256(binary)!=manifest["binary_sha256"]:raise RuntimeError("Extracted ccx binary hash mismatch")
    env=os.environ.copy();env.update({"LD_LIBRARY_PATH":str(root/"usr/lib/x86_64-linux-gnu"),"OMP_NUM_THREADS":"2","OMP_THREAD_LIMIT":"2"})
    libs=subprocess.run(["ldd",str(binary)],capture_output=True,text=True,env=env,check=True)
    if "not found" in libs.stdout:
        missing=[line.strip() for line in libs.stdout.splitlines() if "not found" in line]
        raise SystemExit("Missing system ABI dependencies: "+"; ".join(missing)+". See solver_manifest.json runtime_dependencies and INSTALL_KO.md.")
    # Upstream 2.20 deliberately calls its Fortran STOP routine for -v and the
    # official Debian binary returns 201 after printing the version. Actual
    # analysis jobs are separately required to exit0 and report Job finished.
    version=subprocess.run([str(binary),"-v"],capture_output=True,text=True,env=env)
    if "Version 2.20" not in version.stdout+version.stderr:raise RuntimeError("Unexpected solver version")
    if args.source:
        archive=download(manifest["source_archive"],packages)
        with tarfile.open(archive) as tar:
            # Reject archives that would escape the dedicated tools directory.
            for member in tar.getmembers():
                target=(BASE/"tools"/member.name).resolve()
                if not target.is_relative_to((BASE/"tools").resolve()):raise RuntimeError("Unsafe source archive path")
            tar.extractall(BASE/"tools",filter="data")
    installation={"solver_version":version.stdout.strip(),"version_probe_returncode":version.returncode,
                  "version_probe_exit_note":"Official ccx2.20 -v invokes Fortran STOP and returns201; analysis jobs must return0",
                  "ccx_binary_sha256":sha256(binary),
                  "official_packages_verified":True,"system_dependencies_ldd":libs.stdout.splitlines(),
                  "all_changes_within_artifact_tools":True,"threads":2}
    (BASE/"tools/installation.json").write_text(json.dumps(installation,indent=2))
    (BASE/"sources/solver_installation.json").write_text(json.dumps(installation,indent=2))
    print("CalculiX 2.20 is executable; installation evidence: tools/installation.json")


if __name__=="__main__":main()
