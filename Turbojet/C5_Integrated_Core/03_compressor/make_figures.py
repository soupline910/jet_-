#!/usr/bin/env python3
"""Render C5 conditional-model results; source values remain in CSV/JSON."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "shared" / "parameters.json"
raw = CONFIG.read_bytes()
cfg = json.loads(raw)
res = json.loads((HERE / "results" / "results.json").read_text())
assert res["config_sha256"] == hashlib.sha256(raw).hexdigest(), "stale compressor results"
rows = list(csv.DictReader((HERE / "results" / "reduced_order_speed_flow_sweep.csv").open()))
figdir = HERE / "figures"
figdir.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .2, "figure.dpi": 140})
names = list(cfg["variants"])
labels = {"baseline": "Baseline: hypothetical surrogate", "minimal_change": "D140 conditional candidate",
          "performance_candidate": "D160 conditional candidate"}
speeds = sorted(set(cfg["system"]["exploration"]["N_rpm"] + [v["compressor"]["N_ref_rpm"] for v in cfg["variants"].values()]))
colors = plt.cm.viridis(np.linspace(.1,.85,len(speeds)))
fig, axes = plt.subplots(2, 3, figsize=(13.4,7.4), sharex=True)
for col, name in enumerate(names):
    for color, speed in zip(colors, speeds):
        rr = [r for r in rows if r["variant"] == name and float(r["N_rpm"]) == speed]
        for rownum, field in enumerate(["PR_impeller", "eta_tt_impeller"]):
            xx = np.array([float(r["mdot_kg_s"]) for r in rr])
            yy = np.array([float(r[field]) if r[field] else np.nan for r in rr])
            valid = np.array([r["valid"] == "True" for r in rr])
            axes[rownum,col].plot(xx,np.where(valid,yy,np.nan),color=color,label=f"{speed/1000:g} krpm")
        # Curves outside the declared envelope are intentionally omitted.
    ref = res["references"][name]
    axes[0,col].plot(ref["inputs"]["mdot_air_kg_s"],ref["PR_impeller"],"o",ms=6,color="#c43f37")
    axes[1,col].plot(ref["inputs"]["mdot_air_kg_s"],ref["eta_tt_impeller"],"o",ms=6,color="#c43f37")
    axes[0,col].set_title(labels[name])
    axes[1,col].set_xlabel("Air mass flow [kg/s]")
    axes[0,col].set_ylim(1,4.8)
    axes[1,col].set_ylim(.15,.85)
    axes[0,col].set_xlim(0,.60)
axes[0,0].set_ylabel("Impeller PR, absolute-total S2/S1")
axes[1,0].set_ylabel("Assumed impeller efficiency, total-to-total")
axes[0,2].legend(loc="upper right",frameon=False)
fig.suptitle("UNCALIBRATED REDUCED-ORDER FAMILY — no measured map, surge line, or allowed RPM",fontsize=12,y=.98)
fig.text(.5,.015,"Finite q/N/Mach model envelope only. Curves use assumed slip/efficiency; red dots are separate reference sizing choices.",ha="center",fontsize=10)
fig.tight_layout(rect=(0,.04,1,.94))
for suffix in ["png","svg"]: fig.savefig(figdir/f"conditional_impeller_family.{suffix}")
plt.close(fig)

fig, axes = plt.subplots(2,2,figsize=(10.4,8))
for col,name in enumerate(["minimal_change","performance_candidate"]):
    geom=cfg["geometry"]["variants"][name]["compressor"]
    mer=geom["meridional"]
    for key,color,label in [("hub_local_xr_m","#245c88","Hub"),("shroud_local_xr_m","#c07132","Shroud")]:
        arr=np.array(mer[key])*1000
        axes[0,col].plot(arr[:,0],arr[:,1],"o-",color=color,label=label)
    axes[0,col].set_aspect("equal",adjustable="datalim")
    axes[0,col].set_title(labels[name])
    axes[0,col].set_xlabel("Local axial x from main-blade LE [mm]")
    axes[0,col].set_ylabel("Radius [mm]")
    axes[0,col].legend(frameon=False)
    for key,style in [("beta_hub_deg","-"),("beta_mid_deg","--"),("beta_shroud_deg",":")]:
        axes[1,col].plot(geom["angle_t"],mer[key],style,label=key.replace("beta_","").replace("_deg",""))
    axes[1,col].set_xlabel("Meridional design parameter t")
    axes[1,col].set_ylabel("Relative metal angle from tangent [deg]")
    axes[1,col].legend(frameon=False)
fig.suptitle("New parametric candidate geometry — no source-clone or aerodynamic validation",fontsize=12)
fig.tight_layout(rect=(0,0,1,.96))
for suffix in ["png","svg"]:fig.savefig(figdir/f"candidate_meridional_and_angles.{suffix}")
plt.close(fig)
print(json.dumps({"config_sha256":res["config_sha256"],"figures":[str(p) for p in figdir.glob("*")]},indent=2))
