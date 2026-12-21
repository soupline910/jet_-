#!/usr/bin/env python3
"""Frozen primary A01 study; passive 1D acoustics, never an actual demand model.

State y=(p,h), h=Zref*Q/i, phasor exp(i*omega*t), path intake -> tail.
dp/ds=omega*rho/(A*Zref)*h; dh/ds=-omega*A*Zref/(rho*c*c)*p.
The exact conical transfer is B1^-1 F B0 for psi=r*p, psi''+k*k*psi=0.
Temperature/density are constant in each named physical part. At each interface
pressure and acoustic volume velocity are continuous. No mean flow or heat source.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import resource
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import brentq

OWN = Path(__file__).resolve().parents[1]
REPO = OWN.parents[2]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def table(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


@dataclass(frozen=True)
class Segment:
    name: str
    part: str
    length: float
    r0: float
    r1: float
    T: float
    rho: float
    c: float

    @property
    def volume(self) -> float:
        return math.pi * self.length * (self.r0**2 + self.r0*self.r1 + self.r1**2) / 3


def geometry(master: dict, cfg: dict) -> list[Segment]:
    g = master["gaspath"]
    order = cfg["profile_order"]
    ret = []
    for name in order:
        p = g[name]
        if name == "return_bend":
            L = math.radians(p["angle_deg"]) * p["centerline_radius_mm"] / 1000
            r0 = r1 = p["inner_diameter_mm"] / 2000
        else:
            L = abs(p["x1_mm"] - p["x0_mm"]) / 1000
            if "inner_diameter_mm" in p:
                r0 = r1 = p["inner_diameter_mm"] / 2000
            else:
                # All pre-bend parts are traversed from larger X to smaller X.
                r0 = p["inner_diameter_x1_mm"] / 2000
                r1 = p["inner_diameter_x0_mm"] / 2000
        ret.append(Segment(name,p["part_id"],L,r0,r1,293.15,1.,1.))
    return ret


def properties(base: list[Segment], temperatures: list[float], cfg: dict,
               pressure_scale: float = 1.) -> list[Segment]:
    return [replace(s,T=T,
                    rho=cfg["ambient_p_Pa_abs"]*pressure_scale/(cfg["R_J_kg_K"]*T),
                    c=math.sqrt(cfg["gamma"]*cfg["R_J_kg_K"]*T))
            for s,T in zip(base,temperatures,strict=True)]


def cylindrical_cells(segs: list[Segment], n: int | None) -> list[Segment]:
    if n is None:
        return segs
    ret = []
    for s in segs:
        if s.r0 == s.r1:
            ret.append(s)
            continue
        edges = np.linspace(s.r0,s.r1,n+1)
        for a,b in zip(edges[:-1],edges[1:],strict=True):
            # Exact cell-average area: every cylinder preserves its cone-cell volume.
            r = math.sqrt((a*a+a*b+b*b)/3.)
            ret.append(replace(s,length=s.length/n,r0=r,r1=r))
    return ret


def step(f, s: Segment, p, h, Zref: float):
    omega = 2*math.pi*np.asarray(f)
    k = omega/s.c
    angle = k*s.length
    co,si = np.cos(angle),np.sin(angle)
    if s.r0 == s.r1:
        z = s.rho*s.c/(math.pi*s.r0*s.r0)/Zref
        return co*p+z*si*h, -si*p/z+co*h
    slope = (s.r1-s.r0)/s.length
    b0 = omega*s.rho/(math.pi*s.r0*s.r0*Zref)
    b1 = omega*s.rho/(math.pi*s.r1*s.r1*Zref)
    psi0 = s.r0*p
    dpsi0 = slope*p+s.r0*b0*h
    psi1 = co*psi0+si/k*dpsi0
    dpsi1 = -k*si*psi0+co*dpsi0
    p1 = psi1/s.r1
    h1 = (dpsi1-slope*p1)/(s.r1*b1)
    return p1,h1


def boundary_beta(f, s: Segment, radius: float, alpha: float, Zref: float):
    return 2*math.pi*np.asarray(f)*s.rho*(alpha*radius)/(math.pi*radius*radius*Zref)


def initial(f, segs, alpha, Zref, left_closed=False):
    if left_closed:
        return np.ones_like(np.asarray(f)),np.zeros_like(np.asarray(f))
    return boundary_beta(f,segs[0],segs[0].r0,alpha,Zref),np.ones_like(np.asarray(f))


def endpoint(f, segs, alpha, Zref, n=None, left_closed=False):
    p,h = initial(f,segs,alpha,Zref,left_closed)
    for s in cylindrical_cells(segs,n):
        p,h = step(f,s,p,h,Zref)
    return p,h


def characteristic(f, segs, alpha, Zref, n=None, left_closed=False):
    p,h = endpoint(f,segs,alpha,Zref,n,left_closed)
    beta = boundary_beta(f,segs[-1],segs[-1].r1,alpha,Zref)
    return p+beta*h


def roots(segs,alpha,Zref,cfg,n=None,left_closed=False):
    limits = cfg["scan_f_Hz"]
    grid = np.arange(limits["min"],limits["max"]+limits["step"],limits["step"])
    val = characteristic(grid,segs,alpha,Zref,n,left_closed)
    idx = np.flatnonzero(np.signbit(val[:-1]) != np.signbit(val[1:]))
    wanted = cfg["requested_modes"]
    found = []
    for i in idx:
        f = brentq(lambda x: float(characteristic(x,segs,alpha,Zref,n,left_closed)),
                   float(grid[i]),float(grid[i+1]),xtol=1e-11,rtol=9e-16)
        if not found or abs(f-found[-1]) > 1e-7:
            found.append(f)
        if len(found) == wanted:
            break
    if len(found) != wanted:
        raise RuntimeError(f"Only {len(found)} roots found; requested {wanted}")
    return found


def matrix(f, segs, Zref):
    columns=[]
    for p,h in [(1.,0.),(0.,1.)]:
        for s in segs:
            p,h=step(f,s,p,h,Zref)
        columns.append([float(p),float(h)])
    return np.asarray(columns).T


def coordinate(name: str, u: float, master: dict):
    g=master["gaspath"][name]
    if name == "return_bend":
        theta=math.radians(g["angle_deg"])*u
        R=g["centerline_radius_mm"]/1000
        return (g["junction_x_mm"]/1000-R*math.sin(theta),
                g["center_y_mm"]/1000-R*math.cos(theta),
                g["center_z_mm"]/1000)
    x=(g["x0_mm"]+(g["x1_mm"]-g["x0_mm"])*(u if name == "tail" else 1-u))/1000
    return (x,g["y_mm"]/1000,g["z_mm"]/1000)


def shapes(profile, segs, fs, alpha, Zref, cfg, master):
    rows=[]
    for mode,f in enumerate(fs,1):
        local=[]
        p0,h0=initial(f,segs,alpha,Zref)
        offset=0.
        for j,s in enumerate(segs):
            for u in np.linspace(0,1,cfg["mode_shape_samples_per_part"]):
                if j and u == 0:
                    continue
                if u == 0:
                    p,h=p0,h0
                else:
                    partial=replace(s,length=s.length*u,r1=s.r0+(s.r1-s.r0)*u)
                    p,h=step(f,partial,p0,h0,Zref)
                x,y,z=coordinate(s.name,float(u),master)
                local.append({"profile":profile,"mode":mode,"f_Hz":f,
                              "part":s.part,"s_m":offset+u*s.length,
                              "x_m":x,"y_m":y,"z_m":z,"T_K_assumed":s.T,
                              "p_shape":float(p),"Q_imag_per_Pa_m3_s":float(h/Zref)})
            p0,h0=step(f,s,p0,h0,Zref)
            offset+=s.length
        norm=max(abs(row["p_shape"]) for row in local)
        for row in local:
            row["p_shape"]/=norm
            row["Q_imag_per_Pa_m3_s"]/=norm
        rows.extend(local)
    return rows


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stage",choices=["pilot","campaign"],required=True)
    ap.add_argument("--out",required=True)
    args=ap.parse_args()
    started=time.monotonic()
    out=Path(args.out).resolve()
    if OWN not in out.parents:
        raise ValueError("Output must remain inside A01 ownership")
    out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((OWN/"inputs/model_inputs.json").read_text())
    frozen=json.loads((OWN/"inputs/gates_prerun.json").read_text())
    master=json.loads((OWN/"inputs/master_nominal_snapshot.json").read_text())
    dump(out/"inputs_frozen.json",cfg)
    dump(out/"gates_frozen.json",frozen)
    base=geometry(master,cfg)
    cold=properties(base,cfg["profiles_K"]["cold_air_293"],cfg)
    Zref=cold[0].rho*cold[0].c/(math.pi*cold[0].r0**2)
    checks=[]
    def gate(name,value,limit,kind="max"):
        okay=(value <= limit) if kind == "max" else (value >= limit)
        checks.append({"gate":name,"observed":float(value),"limit":float(limit),
                       "status":"PASS" if okay else "FAIL"})
    tol=frozen["numerical_acceptance"]
    source=REPO/cfg["master_source"]
    actual_snapshot_hash=digest(OWN/"inputs/master_nominal_snapshot.json")
    source_hash=digest(source) if source.exists() else None
    hash_ok=actual_snapshot_hash == cfg["master_expected_sha256"] and (source_hash is None or source_hash == actual_snapshot_hash)
    gate("geometry_hash_match",0 if hash_ok else 1,0)
    geometry_rows=[]
    offset=0.
    for s in base:
        geometry_rows.append({"name":s.name,"part":s.part,"s0_m":offset,
                              "s1_m":offset+s.length,"length_m":s.length,
                              "r0_m":s.r0,"r1_m":s.r1,"volume_m3":s.volume,
                              "dr_ds":(s.r1-s.r0)/s.length})
        offset+=s.length
    table(out/"geometry_segments.csv",geometry_rows)
    analytic=[]
    u=replace(cold[0],name="uniform_check",length=1.,r0=.025,r1=.025)
    for closed in [False,True]:
        fs=roots([u],0.,Zref,cfg,left_closed=closed)
        for m,f in enumerate(fs,1):
            exact=u.c*(2*m-1)/4 if closed else u.c*m/2
            analytic.append({"boundary":"closed_open" if closed else "open_open",
                             "mode":m,"numerical_f_Hz":f,"analytic_f_Hz":exact,
                             "relative_error":abs(f/exact-1)})
    gate("analytic_uniform_PP_CP_first_four_max_relative_error",
         max(r["relative_error"] for r in analytic),tol["analytic_uniform_PP_CP_first_four_max_relative_error"])
    table(out/"analytic_checks.csv",analytic)
    profiles=cfg["profiles_K"] if args.stage == "campaign" else {"cold_air_293":cfg["profiles_K"]["cold_air_293"]}
    mode_rows=[]
    all_f={}
    determinants=[]
    residuals=[]
    shape_rows=[]
    for name,temps in profiles.items():
        segs=properties(base,temps,cfg)
        for end_name,alpha in cfg["end_mass_alpha"].items():
            fs=roots(segs,alpha,Zref,cfg)
            all_f[(name,end_name)]=fs
            for m,f in enumerate(fs,1):
                p,h=endpoint(f,segs,alpha,Zref)
                beta=boundary_beta(f,segs[-1],segs[-1].r1,alpha,Zref)
                residual=abs(p+beta*h)/((1+abs(beta))*math.hypot(p,h))
                residuals.append(float(residual))
                det=abs(float(np.linalg.det(matrix(f,segs,Zref)))-1)
                determinants.append(det)
                ka0=2*math.pi*f*segs[0].r0/segs[0].c
                ka1=2*math.pi*f*segs[-1].r1/segs[-1].c
                krmax=max(2*math.pi*f*max(s.r0,s.r1)/s.c for s in segs)
                mode_rows.append({"profile":name,"boundary":end_name,"alpha":alpha,
                                  "mode":m,"f_Hz":f,"mouth_intake_ka":ka0,
                                  "mouth_tail_ka":ka1,"max_internal_kr":krmax,
                                  "low_ka_screen_pass":max(ka0,ka1) <= frozen["applicability_flags"]["low_ka_screen_max"],
                                  "boundary_normalized_residual":float(residual),
                                  "transfer_abs_det_minus_one":det})
            if name in ["cold_air_293","nonuniform_B"] and end_name == "unflanged_low_ka":
                shape_rows.extend(shapes(name,segs,fs,alpha,Zref,cfg,master))
    table(out/"modes.csv",mode_rows)
    table(out/"mode_shapes.csv",shape_rows)
    gate("transfer_max_abs_det_minus_one",max(determinants),tol["transfer_max_abs_det_minus_one"])
    gate("eigen_boundary_normalized_residual",max(residuals),tol["eigen_boundary_normalized_residual"])
    conv=[]
    max_final_error=0.
    max_change=0.
    orders=[]
    volume_errors=[]
    for name in ["cold_air_293","nonuniform_B"]:
        if name not in profiles:
            continue
        segs=properties(base,profiles[name],cfg)
        ref=all_f[(name,"unflanged_low_ka")]
        prev=None
        prev_error=None
        for n in cfg["cone_equal_volume_cells_per_cone"]:
            approx=roots(segs,cfg["end_mass_alpha"]["unflanged_low_ka"],Zref,cfg,n=n)
            error=np.abs(np.asarray(approx)/ref-1)
            volume_error=abs(sum(s.volume for s in cylindrical_cells(segs,n))/sum(s.volume for s in segs)-1)
            volume_errors.append(volume_error)
            for m,(f,exact,e) in enumerate(zip(approx,ref,error,strict=True),1):
                order=math.log(prev_error[m-1]/e,2) if prev_error is not None and e > 1e-9 else None
                change=abs(f/prev[m-1]-1) if prev is not None else None
                conv.append({"profile":name,"boundary":"unflanged_low_ka","mode":m,
                             "equal_volume_cylinders_per_cone":n,"f_Hz":f,"exact_cone_f_Hz":exact,
                             "relative_error":float(e),"relative_change_from_previous":change,
                             "observed_order":order,"relative_volume_error":volume_error})
                if order is not None:
                    orders.append(order)
                if n == cfg["cone_equal_volume_cells_per_cone"][-1]:
                    max_final_error=max(max_final_error,float(e))
                    max_change=max(max_change,change)
            prev=approx
            prev_error=error
    table(out/"convergence.csv",conv)
    gate("cone_equal_volume_n64_first_four_max_relative_error_vs_exact",max_final_error,
         tol["cone_equal_volume_n64_first_four_max_relative_error_vs_exact"])
    gate("cone_equal_volume_n32_to_n64_first_four_max_relative_change",max_change,
         tol["cone_equal_volume_n32_to_n64_first_four_max_relative_change"])
    gate("observed_cone_equal_volume_order_min_if_error_above_1e_minus_9",min(orders),
         tol["observed_cone_equal_volume_order_min_if_error_above_1e_minus_9"],"min")
    scale_rows=[]
    scale_errors=[]
    for T in [600.,900.,1200.]:
        name=f"uniform_air_{int(T)}"
        if name not in profiles:
            continue
        for boundary in cfg["end_mass_alpha"]:
            for m,(f,f0) in enumerate(zip(all_f[(name,boundary)],all_f[("cold_air_293",boundary)],strict=True),1):
                ratio=math.sqrt(T/293.15)
                err=abs(f/(f0*ratio)-1)
                scale_errors.append(err)
                scale_rows.append({"profile":name,"boundary":boundary,"mode":m,
                                   "f_Hz":f,"cold_f_Hz":f0,"sqrt_T_ratio":ratio,
                                   "relative_scaling_error":err})
    table(out/"temperature_scaling.csv",scale_rows)
    if scale_errors:
        gate("uniform_temperature_sqrt_scaling_max_relative_error",max(scale_errors),
             tol["uniform_temperature_sqrt_scaling_max_relative_error"])
    probe=properties(base,profiles["cold_air_293"],cfg,cfg["pressure_scale_probe"])
    probe_fs=roots(probe,cfg["end_mass_alpha"]["unflanged_low_ka"],Zref,cfg)
    pscale=[]
    for m,(f,f0) in enumerate(zip(probe_fs,all_f[("cold_air_293","unflanged_low_ka")],strict=True),1):
        pscale.append({"mode":m,"assumed_uniform_p_Pa_abs":cfg["ambient_p_Pa_abs"]*cfg["pressure_scale_probe"],
                       "reference_p_Pa_abs":cfg["ambient_p_Pa_abs"],"f_Hz":f,"reference_f_Hz":f0,
                       "relative_change":abs(f/f0-1)})
    table(out/"mean_pressure_scaling.csv",pscale)
    gate("uniform_mean_pressure_scale_frequency_max_relative_change",max(x["relative_change"] for x in pscale),
         tol["uniform_mean_pressure_scale_frequency_max_relative_change"])
    dump(out/"gates.json",{"checks":checks,"numerical":"PASS" if all(x["status"] == "PASS" for x in checks) else "FAIL",
                          "model_applicability":frozen["applicability_flags"],
                          "identifiability":frozen["identifiability_gates"],
                          "experimental_validation":"NOT_AVAILABLE"})
    bend=master["gaspath"]["return_bend"]
    scope={"model":"distributed variable-area passive Webster transfer; exact linear-radius cones",
           "main_path_length_m":sum(s.length for s in base),"main_path_volume_m3":sum(s.volume for s in base),
           "main_path_parts":[s.part for s in base],
           "capped_service_cavity_included":False,"service_stub_is_injector":False,
           "both_actual_mouths_outward":"+X",
           "bend_centerline_arc_m":next(s.length for s in base if s.name == "return_bend"),
           "bend_radius_over_CLR":bend["inner_diameter_mm"]/2/bend["centerline_radius_mm"],
           "max_cone_abs_dr_ds":max(abs((s.r1-s.r0)/s.length) for s in base),
           "equal_volume_cylinder_max_relative_volume_error":max(volume_errors),
           "c_m_s_293K_assumed":cold[0].c,"Zref_Pa_s_m3":Zref,
           "frequency_count":len(mode_rows),"stage":args.stage,
           "actual_pressure_amplitude_Pa":None,"actual_mean_air_kg_s":None,"actual_fuel_kg_s":None,
           "warning":"All stated temperatures, pressure and end masses are sensitivity inputs. Frequencies and shapes have no amplitude, mean fresh-air flow, fuel demand or self-excited hot validation."}
    dump(out/"summary.json",scope)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig,ax=plt.subplots(figsize=(8,4.5))
        for name in profiles:
            ys=[all_f[(name,b)][0] for b in cfg["end_mass_alpha"]]
            ax.plot(list(cfg["end_mass_alpha"]),ys,"o-",label=name)
        ax.set_ylabel("Passive 1D fundamental [Hz]")
        ax.set_title("Assumed temperature/end inertance sensitivity; not hot operation")
        ax.tick_params(axis="x",labelsize=8)
        ax.grid(alpha=.25)
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out/"fundamental_sensitivity.png",dpi=180)
        plt.close(fig)
        fig,ax=plt.subplots(figsize=(8,4.5))
        for m in range(1,5):
            rows=[r for r in shape_rows if r["profile"] == "cold_air_293" and r["mode"] == m]
            ax.plot([r["s_m"] for r in rows],[r["p_shape"] for r in rows],label=f"Mode {m}")
        for row in geometry_rows[:-1]:
            ax.axvline(row["s1_m"],color="k",alpha=.15)
        ax.set_xlabel("Nominal intake-to-tail centerline coordinate [m]")
        ax.set_ylabel("Normalized pressure shape, arbitrary amplitude")
        ax.set_title("Cold ideal-air/unflanged-inertance modes; internal curve is unrolled")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(out/"normalized_modes.png",dpi=180)
        plt.close(fig)
    except ImportError:
        pass
    input_files=sorted((OWN/"inputs").glob("*.json"))
    sources=sorted((OWN/"sources/raw").glob("*.json"))
    dump(out/"run_manifest.json",{
        "script":str(Path(__file__).relative_to(REPO)),"script_sha256":digest(Path(__file__)),
        "inputs_sha256":{str(p.relative_to(OWN)):digest(p) for p in input_files},
        "source_response_sha256":{str(p.relative_to(OWN)):digest(p) for p in sources},
        "master_original_sha256":source_hash,"master_snapshot_sha256":actual_snapshot_hash,
        "argv":sys.argv,"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
        "elapsed_wall_s":time.monotonic()-started,"max_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "independence":"Primary code; uniform formulas are analytical checks. Independent F review must not import this module.",
        "execution":"COMPLETED","numerical_pass":all(x["status"] == "PASS" for x in checks)})
    print(json.dumps({"out":str(out),"checks":checks,"elapsed_wall_s":time.monotonic()-started}))
    return 0 if all(x["status"] == "PASS" for x in checks) else 2


if __name__ == "__main__":
    raise SystemExit(main())
