#!/usr/bin/env python3
"""Independent acoustic eigenvalues via weak-form finite elements.

Primary conical transfer matrices are neither imported nor reproduced. For a
given imposed ideal-gas T profile, pressure solves
  -(K p')' = omega^2 W p, K=A/rho, W=A/(rho*c^2).
Conical A is integrated with three-point Gauss quadrature. Reactive exterior
end inertance gives Robin stiffness K/l; zero l gives pressure Dirichlet ends.
Shared ideal-gas assumptions do not validate the curved U engine or amplitude.
"""
import argparse
import csv
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import eigsh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
A = ROOT / "01_engine_airflow"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def geometry(master, cfg):
    result = []
    for name in cfg["profile_order"]:
        d = master["gaspath"][name]
        length = (d["centerline_radius_mm"]*math.radians(d["angle_deg"]) if name == "return_bend"
                  else abs(d["x1_mm"]-d["x0_mm"])) * 1e-3
        if "inner_diameter_mm" in d:
            a = b = d["inner_diameter_mm"]*0.0005
        else:
            # Intake-to-bend traversal is decreasing CAD X.
            a = d["inner_diameter_x1_mm"]*0.0005
            b = d["inner_diameter_x0_mm"]*0.0005
        result.append((name,length,a,b))
    return result


def fem_modes(segs, temps, cfg, alpha, max_edge_m):
    # Every part boundary is an FE vertex, preserving interface flux continuity.
    stiffness_diag = [0.0]
    mass_diag = [0.0]
    stiffness_off = []
    mass_off = []
    gauss_x = [-math.sqrt(3/5), 0., math.sqrt(3/5)]
    gauss_w = [5/9, 8/9, 5/9]
    first_k = last_k = None
    for (name,length,r0,r1),temp in zip(segs,temps,strict=True):
        rho = cfg["ambient_p_Pa_abs"]/(cfg["R_J_kg_K"]*temp)
        c2 = cfg["gamma"]*cfg["R_J_kg_K"]*temp
        n = max(2, math.ceil(length/max_edge_m))
        dx = length/n
        if first_k is None:
            first_k = math.pi*r0*r0/rho
        last_k = math.pi*r1*r1/rho
        for element in range(n):
            k_integral = 0.
            m00 = m01 = m11 = 0.
            for x,w in zip(gauss_x,gauss_w,strict=True):
                local = (1+x)/2
                axial = (element+local)/n
                rad = r0+(r1-r0)*axial
                K = math.pi*rad*rad/rho
                weight = dx*w/2
                k_integral += weight*K
                m00 += weight*K/c2*(1-local)**2
                m01 += weight*K/c2*(1-local)*local
                m11 += weight*K/c2*local**2
            k = k_integral/dx**2
            stiffness_diag[-1] += k
            stiffness_diag.append(k)
            stiffness_off.append(-k)
            mass_diag[-1] += m00
            mass_diag.append(m11)
            mass_off.append(m01)
    if alpha:
        stiffness_diag[0] += first_k/(alpha*segs[0][2])
        stiffness_diag[-1] += last_k/(alpha*segs[-1][3])
    K = diags([stiffness_off,stiffness_diag,stiffness_off],[-1,0,1],format="csc")
    M = diags([mass_off,mass_diag,mass_off],[-1,0,1],format="csc")
    if not alpha:
        K = K[1:-1,1:-1]
        M = M[1:-1,1:-1]
    # A fixed deterministic starting vector avoids nondeterministic eigsh noise.
    v0 = np.linspace(0.5,1.5,K.shape[0])
    vals = eigsh(K,k=cfg["requested_modes"],M=M,sigma=0.,which="LM",tol=1e-11,
                 return_eigenvectors=False,v0=v0)
    return np.sqrt(np.sort(vals))/(2*math.pi), K.shape[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage",choices=["pilot_r0","campaign_r0"],required=True)
    ap.add_argument("--out",required=True)
    args = ap.parse_args()
    started = time.monotonic()
    out = Path(args.out).resolve()
    if HERE not in out.parents or out.exists():
        raise ValueError("Output must be new and inside06_independent")
    files = [A/"inputs/model_inputs.json",A/"inputs/master_nominal_snapshot.json",
             A/"inputs/gates_prerun.json",A/"code/acoustic_study.py",
             A/"results"/args.stage/"modes.csv",A/"results"/args.stage/"geometry_segments.csv"]
    hashes = {str(p.relative_to(ROOT)):sha(p) for p in files}
    cfg = json.loads(files[0].read_text())
    master = json.loads(files[1].read_text())
    segs = geometry(master,cfg)
    checks = []
    raw_geometry = list(csv.DictReader(files[5].open()))
    for (name,length,a,b),r in zip(segs,raw_geometry,strict=True):
        vol = math.pi*length*(a*a+a*b+b*b)/3
        err = max(abs(float(r[k])/val-1) for k,val in [("length_m",length),("r0_m",a),("r1_m",b),("volume_m3",vol)])
        checks.append({"id":"F05:geometry:"+name,"relative_error":err,"pass":r["name"]==name and err <= 1e-8})
    raw = list(csv.DictReader(files[4].open()))
    groups = sorted(set((r["profile"],r["boundary"]) for r in raw))
    rows = []
    for profile,boundary in groups:
        alpha = cfg["end_mass_alpha"][boundary]
        temps = cfg["profiles_K"][profile]
        coarse,nc = fem_modes(segs,temps,cfg,alpha,0.005)
        fine,nf = fem_modes(segs,temps,cfg,alpha,0.0025)
        reference = sorted([r for r in raw if (r["profile"],r["boundary"])==(profile,boundary)],key=lambda r:int(r["mode"]))
        for r,fc,ff in zip(reference,coarse,fine,strict=True):
            fr = float(r["f_Hz"])
            error = abs(float(ff)/fr-1)
            change = abs(float(ff)/float(fc)-1)
            row = {"profile":profile,"boundary":boundary,"mode":int(r["mode"]),
                   "primary_transfer_f_Hz":fr,"independent_FEM_coarse_f_Hz":float(fc),
                   "independent_FEM_fine_f_Hz":float(ff),"relative_difference":error,
                   "FEM_relative_refinement_change":change,"coarse_dof":nc,"fine_dof":nf}
            rows.append(row)
            checks.append({"id":"F05:mode:"+profile+":"+boundary+":"+r["mode"],
                           "relative_error":error,"pass":error<=0.005 and change<=0.001})
    result={"schema":"C10-independent-acoustic-FEM-audit-v1","utc":datetime.now(timezone.utc).isoformat(),
            "implementation_sha256":sha(__file__),"input_hashes":hashes,"primary_functions_imported":False,
            "independent_equation":"weak form -(A/rho*p')'=omega²*A/(rho*c²)*p,3pointGauss consistent mass and stiffness,Robin endpoint springK/l",
            "numerical_gates":"predeclared frequency0.5%; internal FEM mesh change0.1%; geometry1e-8",
            "rows":rows,"checks":checks,"all_checks_pass":all(c["pass"] for c in checks),
            "execution_status":"RUN_COMPLETED","numerical_status":"PASS" if all(c["pass"] for c in checks) else "FAIL",
            "model_status":"SAME_CONDITIONAL_1D_IDEAL_SMALL_SIGNAL_MODEL; curvature/steepcones/mutualradiation/damping/convection/combustion omitted",
            "experimental_status":"NOT_RUN","actual_pressure_amplitude_or_demand_identified":False,
            "input_files_unchanged":all(sha(ROOT/p)==h for p,h in hashes.items()),"elapsed_wall_s":time.monotonic()-started}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"out":str(out),"rows":len(rows),"checks":len(checks),"failed":[c["id"] for c in checks if not c["pass"]],
                      "max_relative_difference":max(r["relative_difference"] for r in rows),
                      "max_refinement_change":max(r["FEM_relative_refinement_change"] for r in rows),
                      "wall_s":result["elapsed_wall_s"]}))
    return 0 if result["all_checks_pass"] and result["input_files_unchanged"] else 1


if __name__=="__main__":
    raise SystemExit(main())
