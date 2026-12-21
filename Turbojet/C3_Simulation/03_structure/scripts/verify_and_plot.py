#!/usr/bin/env python3
"""Numerical acceptance checks, exact mesh audit, and reproducible figures."""
from __future__ import annotations
import csv
import importlib.util
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator
import numpy as np

BASE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("rotor_fea",BASE/"scripts/rotor_fea.py")
fea=importlib.util.module_from_spec(spec);spec.loader.exec_module(fea)
FIG=BASE/"figures";FIG.mkdir(exist_ok=True)


def shape8(q):
    x,y=q
    c=[(-1,-1),(1,-1),(1,1),(-1,1)]
    n=[(1+a*x)*(1+b*y)*(a*x+b*y-1)/4 for a,b in c]
    n.extend([(1-x*x)*(1-y)/2,(1+x)*(1-y*y)/2,
              (1-x*x)*(1+y)/2,(1-x)*(1-y*y)/2])
    return np.array(n)


def shape20(q):
    x,y,z=q
    corners=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
             (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
    n=[(1+a*x)*(1+b*y)*(1+c*z)*(a*x+b*y+c*z-2)/8 for a,b,c in corners]
    n.extend([(1-x*x)*(1-y)*(1-z)/4,(1+x)*(1-y*y)*(1-z)/4,
              (1-x*x)*(1+y)*(1-z)/4,(1-x)*(1-y*y)*(1-z)/4,
              (1-x*x)*(1-y)*(1+z)/4,(1+x)*(1-y*y)*(1+z)/4,
              (1-x*x)*(1+y)*(1+z)/4,(1-x)*(1-y*y)*(1+z)/4,
              (1-x)*(1-y)*(1-z*z)/4,(1+x)*(1-y)*(1-z*z)/4,
              (1+x)*(1+y)*(1-z*z)/4,(1-x)*(1+y)*(1-z*z)/4])
    return np.array(n)


def mesh_audit(directory):
    info=json.loads((directory/"model.json").read_text())
    mesh=json.loads((directory/"mesh.json").read_text())
    dimension=3 if info["solid"] else 2
    shape=shape20 if dimension==3 else shape8
    coords=np.array([[mesh["nodes"][str(k)][:dimension] for k in c] for c in mesh["elements"]])
    # Translated global C1 coordinates retain positive orientation under the
    # right-handed cyclic permutation. Local and global determinants agree.
    abscissae,weights=np.polynomial.legendre.leggauss(3)
    grads=[];qw=[];partition_error=0.0
    import itertools
    for inds in itertools.product(range(3),repeat=dimension):
        point=np.array([abscissae[i] for i in inds],dtype=complex)
        deriv=[]
        for j in range(dimension):
            p=point.copy();p[j]+=1e-30j
            deriv.append(shape(p).imag/1e-30)
        grads.append(np.array(deriv).T)
        qw.append(math.prod(weights[i] for i in inds))
        partition_error=max(partition_error,float(abs(shape(point).sum()-1)))
    jac=np.einsum("eni,qnj->eqij",coords,np.array(grads))
    det=np.linalg.det(jac)
    measure=float(np.einsum("eq,q->",det,np.array(qw)))
    if dimension==2: measure*=info["thickness_mm"]*info["length_scale_mm_to_model"]
    full_volume=measure/info["model_fraction"]/(info["length_scale_mm_to_model"]**3)
    if info["facets"]:
        exact_area=info["facets"]*fea.RADIUS**2*math.sin(2*math.pi/info["facets"])/2
    else:
        exact_area=math.pi*(fea.RADIUS**2-info["inner_radius_mm_assumption"]**2)
    exact_volume=exact_area*info["thickness_mm"]
    record={"elements":len(coords),"audit_quadrature":"3 points per natural coordinate (27 in 3D; 9 in 2D)",
        "minimum_Jacobian_determinant":float(det.min()),"maximum_Jacobian_determinant":float(det.max()),
        "all_sampled_Jacobians_positive":bool((det>0).all()),"shape_partition_unity_error":partition_error,
        "integrated_full_volume_mm3":full_volume,"exact_full_volume_mm3":exact_volume,
        "volume_relative_error":abs(full_volume-exact_volume)/exact_volume}
    (directory/"mesh_quality.json").write_text(json.dumps(record,indent=2))
    return record


def load_rows(name):
    with (BASE/"runs"/name/"nodal_results.csv").open() as f:
        return [{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]


def compare_rows(a,b,keys):
    ra,rb=load_rows(a),load_rows(b)
    assert len(ra)==len(rb)
    return max(abs(x[k]-y[k]) for x,y in zip(ra,rb) for k in keys)


def main():
    cases={d["name"]:d for d in json.loads((BASE/"results.json").read_text())["cases"]}
    checks=[]
    def check(name,passed,measured,tolerance,note=""):
        checks.append({"name":name,"numerical_check_passed":bool(passed),"measured":measured,"tolerance":tolerance,"note":note})
    mesh_records={}
    for name,case in cases.items():
        directory=BASE/"runs"/name
        execution=json.loads((directory/"execution.json").read_text())
        log=(directory/"solver.log").read_text()
        check(f"{name}: real solver completion",execution["returncode"]==0 and "Job finished" in log and "*ERROR" not in log,
              {"returncode":execution["returncode"],"Job_finished":execution["job_finished"]},"exit0 and Job finished; no *ERROR")
        qa=mesh_audit(directory);mesh_records[name]=qa
        check(f"{name}: positive mesh Jacobians",qa["all_sampled_Jacobians_positive"],qa["minimum_Jacobian_determinant"],">0 at all 3-point audit samples")
        check(f"{name}: integrated mesh volume",qa["volume_relative_error"]<1e-5,qa["volume_relative_error"],"<1e-5 relative")
    for family in ["verify_solid_cps8","verify_annulus_a8_cps8"]:
        rs=[cases[f"{family}_n{n}"] for n in [8,16,32]]
        for key in ["sr_rmse_percent_ref","st_rmse_percent_ref","ur_rmse_percent_rim_ref"]:
            vals=[r[key] for r in rs]
            check(f"{family}: {key} converges",vals[0]>vals[1]>vals[2],vals,"strict decrease across n8,n16,n32")
        for key in ["sr_rmse_percent_ref","st_rmse_percent_ref"]:
            check(f"{family}: fine {key}",rs[-1][key]<0.1,rs[-1][key],"<0.1 percent of analytic peak hoop stress")
        check(f"{family}: force direction and balance",rs[-1]["cut_force_balance_relative_error"]<0.001,
              rs[-1]["cut_force_balance_relative_error"],"<0.001 relative; negative cut reactions balance positive outward body load")
    base="verify_solid_cps8_n8"
    keys=["ux_mm","uy_mm","uz_mm","sxx_MPa","syy_MPa","szz_MPa","sxy_MPa","syz_MPa","szx_MPa"]
    for name in ["regression_axis_reversed"]:
        diff=compare_rows(base,name,keys)
        check(name+": complete nodal equivalence",diff<1e-7,diff,"<1e-7 in converted MPa/mm fields")
    # Unit changes alter matrix scale and the finite-precision FRD text values.
    # Compare each field family against a physical reference, not an absolute
    # mixed-unit tolerance that is tighter than the output precision.
    for fields,reference,label in [(keys[:3],cases[base]["maximum_radial_displacement_mm"],"displacement"),
                                    (keys[3:],cases[base]["maximum_nodal_von_mises_MPa"],"stress")]:
        difference=compare_rows(base,"regression_SI_units",fields)
        relative=difference/reference
        check("SI unit regression: "+label,relative<1e-5,
              {"absolute_difference_in_mm_or_MPa":difference,"normalized_difference":relative},
              "<1e-5 normalized by baseline peak; matrix scaling and finite FRD precision")
    diff=compare_rows("c1_backplate_64gon_3d_n8_60000","regression_c1_world_Xaxis",keys)
    check("original C1 X-axis vs local Z-axis: nodal equivalence",diff<1e-7,diff,"<1e-7 MPa/mm after inverse permutation",
          "Global C1 axis point(146,0,90), direction(1,0,0); local axis point(0,0,0), direction(0,0,1)")
    zero=cases["regression_omega_zero"]
    check("zero rotation produces zero response",zero["maximum_nodal_von_mises_MPa"]==0 and zero["maximum_radial_displacement_mm"]==0,
          [zero["maximum_nodal_von_mises_MPa"],zero["maximum_radial_displacement_mm"]],"exactly zero")
    clamped=cases["regression_rim_fixed"]
    check("rim clamp regression changes solution",abs(clamped["outer_ur_max_mm"])<1e-12 and clamped["maximum_nodal_von_mises_MPa"]<cases[base]["maximum_nodal_von_mises_MPa"]*0.8,
          {"clamped_rim_ur_mm":clamped["outer_ur_max_mm"],"clamped_peak_MPa":clamped["maximum_nodal_von_mises_MPa"]},
          "rim displacement0 and peak differs by >20 percent","Artificial rim clamp is a regression only, not the C1 boundary condition")
    for prefix in ["verify_solid_cps8_n32","verify_annulus_a8_cps8_n32","c1_backplate_64gon_3d_n32_60000"]:
        rows=load_rows(prefix)
        bc=max([abs(r["ux_mm"]) for r in rows if abs(r["x_mm"])<1e-8]+[abs(r["uy_mm"]) for r in rows if abs(r["y_mm"])<1e-8])
        check(prefix+": symmetry essential BCs",bc<1e-12,bc,"<1e-12 mm")
        check(prefix+": outward radial response",min(r["ur_mm"] for r in rows)>-1e-10,min(r["ur_mm"] for r in rows),">=-1e-10 mm")
    c1=[cases[f"c1_backplate_64gon_3d_n{n}_60000"] for n in [8,16,32]]
    for key in ["maximum_nodal_von_mises_MPa","outer_ur_mean_mm"]:
        fine_change=abs(c1[-1][key]-c1[-2][key])/abs(c1[-1][key])
        check("C1 3D: medium to fine "+key,fine_change<0.002,fine_change,"<0.002 relative, observed convergence only")
    c1fine=c1[-1]
    for rpm in [30000,90000]:
        r=cases[f"c1_backplate_64gon_3d_n32_{rpm}"]
        for key in ["maximum_nodal_von_mises_MPa","outer_ur_mean_mm"]:
            deviation=abs(r[key]/c1fine[key]-(rpm/60000)**2)/((rpm/60000)**2)
            check(f"C1 {rpm}rpm: omega-squared scaling of {key}",deviation<2e-5,deviation,"<2e-5 relative; finite FRD print precision")
    check("C1 3D: outward load force balance",c1fine["cut_force_balance_relative_error"]<0.001,c1fine["cut_force_balance_relative_error"],"<0.001 relative")
    numerical_ok=all(c["numerical_check_passed"] for c in checks)
    output={"numerical_verification_all_passed":numerical_ok,"checks_count":len(checks),"checks":checks,
            "strength_verdict":"NOT_DETERMINED","allowable_rpm":None,
            "scope":"These are numerical model checks only; no strength or operating approval"}
    (BASE/"verification_checks.json").write_text(json.dumps(output,indent=2))
    with (BASE/"verification_checks.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                         "axes.grid":True,"grid.alpha":0.22,"figure.facecolor":"white","savefig.facecolor":"white"})
    # Stress/deflection convergence against the independent closed-form theory.
    fig,axes=plt.subplots(1,3,figsize=(12.3,3.8),constrained_layout=True)
    for family,label,color in [("verify_solid_cps8","Solid disk", "#147d92"),("verify_annulus_a8_cps8","Free bore a=8mm","#b55c25")]:
        for ax,key,title in zip(axes,["sr_rmse_percent_ref","st_rmse_percent_ref","ur_rmse_percent_rim_ref"],
                                ["Radial stress", "Hoop stress", "Radial displacement"]):
            vals=[cases[f"{family}_n{n}"][key] for n in [8,16,32]]
            ax.loglog([8,16,32],vals,"o-",label=label,color=color)
            ax.set(xlabel="Mesh parameter n",ylabel="Normalized nodal RMSE (%)",title=title,xticks=[8,16,32])
            ax.set_xticklabels([8,16,32])
            ax.xaxis.set_minor_locator(NullLocator())
    axes[0].legend(fontsize=9)
    fig.suptitle("Real CalculiX CPS8 verification against rotating-disk theory | R70mm, t0.08mm, 60krpm input")
    fig.savefig(FIG/"benchmark_convergence.svg");fig.savefig(FIG/"benchmark_convergence.png",dpi=180);plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(12.6,6.5),constrained_layout=True)
    for j,(name,a,label) in enumerate([("verify_solid_cps8_n32",0,"Solid disk"),("verify_annulus_a8_cps8_n32",8,"Free-bore annulus")]):
        rows=[r for r in load_rows(name) if abs(r["y_mm"])<1e-7]
        rows.sort(key=lambda r:r["r_mm"])
        rvals=np.linspace(a if a else 0,70,400)
        for k,(fkey,tkey,ylabel) in enumerate([("sr_MPa","sr_MPa","Radial stress (MPa)"),("st_MPa","st_MPa","Hoop stress (MPa)"),("ur_mm","ur_mm","Radial displacement (mm)")]):
            ax=axes[j,k]
            ax.plot(rvals,[fea.theory(r,60000,a)[tkey] for r in rvals],label="Closed form",color="#24364b")
            ax.plot([r["r_mm"] for r in rows],[r[fkey] for r in rows],".",label="CalculiX nodes",color="#de7428",ms=4)
            ax.set(xlabel="Radius (mm)",ylabel=ylabel,title=label)
        axes[j,0].legend(fontsize=8)
    fig.suptitle("Independent theory comparison | 0.08mm verification coupons, not the 8mm C1 part")
    fig.savefig(FIG/"benchmark_profiles.svg");fig.savefig(FIG/"benchmark_profiles.png",dpi=180);plt.close(fig)
    # Geometry / boundary / governing-equation schematic.
    fig=plt.figure(figsize=(12.4,6.2));gs=fig.add_gridspec(2,2,height_ratios=[2.2,1.4])
    ax=fig.add_subplot(gs[0,0]);mesh=json.loads((BASE/"runs/c1_backplate_64gon_3d_n8_60000/mesh.json").read_text())
    for conn in mesh["elements"]:
        if all(abs(mesh["nodes"][str(k)][2])<1e-12 for k in conn[:4]):
            poly=[mesh["nodes"][str(conn[i])] for i in [0,8,1,9,2,10,3,11,0]]
            ax.plot([p[0] for p in poly],[p[1] for p in poly],color="#6c8a99",lw=.5)
    for ang in [.20,.75,1.3]:
        for r in [28,52]:
            ax.arrow(r*math.cos(ang),r*math.sin(ang),6*math.cos(ang),6*math.sin(ang),head_width=1.7,color="#c66326",length_includes_head=True)
    ax.plot([0,0],[0,70],color="#176a91",lw=2);ax.plot([0,70],[0,0],color="#176a91",lw=2)
    ax.set(xlim=(-5,78),ylim=(-5,78),aspect="equal",xlabel="Local x = C1 Y (mm)",ylabel="Local y = C1 Z - 90 (mm)",title="Quarter sector; original 64-sided boundary")
    ax.text(15,71,"R = 70mm at polygon vertices",fontsize=9)
    ax=fig.add_subplot(gs[0,1]);ax.grid(False);ax.axis("off")
    ax.add_patch(plt.Rectangle((.13,.2),.72,.24,facecolor="#c8dce5",edgecolor="#24364b",transform=ax.transAxes))
    ax.plot([.49,.49],[.14,.52],"--",color="#176a91",transform=ax.transAxes)
    for x,label in [(.13,"142"),(.49,"146"),(.85,"150mm")]:
        ax.text(x,.56,label,ha="center",transform=ax.transAxes,fontsize=11)
    ax.text(.02,.56,"C1 X:",ha="right",transform=ax.transAxes,fontsize=11)
    ax.text(.13,.1,"Full thickness 8mm; solve the right half (4mm).",transform=ax.transAxes,fontsize=10)
    ax.text(.13,.84,"Symmetry: local x=0: ux=0; y=0: uy=0; z=0: uz=0.\nAll remaining faces are free. No rim clamp.\nNo shaft, hub, blades, fit, fastener, or thermal load.",transform=ax.transAxes,fontsize=10,linespacing=1.6)
    ax.set_title("C1 backplate only; one eighth of full disk")
    ax=fig.add_subplot(gs[1,:]);ax.grid(False);ax.axis("off")
    equations=[r"$\omega=2\pi n/60,\quad \mathbf{b}=\rho\omega^2[\mathbf{q}-(\mathbf{q}\cdot\hat{\mathbf{a}})\hat{\mathbf{a}}],\quad \nabla\cdot\boldsymbol{\sigma}+\mathbf{b}=0$",
               r"$\sigma_r=\frac{3+\nu}{8}\rho\omega^2(b^2-r^2),\quad \sigma_\theta=\frac{\rho\omega^2}{8}[(3+\nu)b^2-(1+3\nu)r^2]\quad (a=0)$",
               "Deck units: N, mm, s, tonne, MPa; E=70000MPa, nu=0.33, rho=2.7e-9 tonne/mm^3 (assumed).",
               "Coordinate map: (C1 X,Y,Z) = (146+local z, local x, 90+local y) mm. Local Z-axis = C1 X-axis.",
               "RPM values are sensitivity inputs. No material allowable, strength verdict, or allowable speed is issued."]
    for i,line in enumerate(equations):ax.text(.02,.91-i*.20,line,transform=ax.transAxes,fontsize=11 if i<2 else 10)
    fig.suptitle("Rotating-disk model, boundary conditions, and theory | actual CalculiX execution")
    fig.tight_layout();fig.savefig(FIG/"model_and_equations.svg");fig.savefig(FIG/"model_and_equations.png",dpi=180);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11.6,4),constrained_layout=True)
    axes[0].plot([r["elements"] for r in c1],[r["maximum_nodal_von_mises_MPa"] for r in c1],"o-",color="#176a91")
    axes[0].set(xscale="log",xlabel="3D elements in one-eighth model",ylabel="Peak averaged nodal von Mises (MPa)",title="C1 64-gon backplate, 8mm thickness | 60krpm input")
    for r in c1:axes[0].annotate(f"{r['maximum_nodal_von_mises_MPa']:.3f}",(r["elements"],r["maximum_nodal_von_mises_MPa"]),xytext=(0,7),textcoords="offset points",ha="center",fontsize=9)
    rvals=np.array([30,60,90]);vals=[cases[f"c1_backplate_64gon_3d_n32_{int(r*1000)}"]["maximum_nodal_von_mises_MPa"] for r in rvals]
    axes[1].plot(rvals,vals,"o-",color="#c66326")
    axes[1].set(xlabel="Rotation input (krpm), sensitivity only",ylabel="Peak averaged nodal von Mises (MPa)",title="Linear-elastic response scales with rpm squared")
    fig.suptitle("C1 backplate only | no blades, hub, shaft connection, temperature, fatigue, or strength approval")
    fig.savefig(FIG/"c1_convergence_sensitivity.svg");fig.savefig(FIG/"c1_convergence_sensitivity.png",dpi=180);plt.close(fig)
    rows=[r for r in load_rows("c1_backplate_64gon_3d_n32_60000") if abs(r["z_mm"])<1e-8]
    xx=np.array([r["x_mm"] for r in rows]);yy=np.array([r["y_mm"] for r in rows])
    fig,axes=plt.subplots(1,2,figsize=(11,4.9),constrained_layout=True)
    for ax,key,title,cmap in zip(axes,["vm_MPa","ur_mm"],["Averaged nodal von Mises (MPa)","Radial displacement (mm)"],["viridis","cividis"]):
        field=np.array([r[key] for r in rows])
        cf=ax.tricontourf(xx,yy,field,levels=24,cmap=cmap)
        ang=np.linspace(0,math.pi/2,17)
        ax.plot(70*np.cos(ang),70*np.sin(ang),color="#24364b",lw=.7)
        ax.set(aspect="equal",xlabel="C1 Y (mm)",ylabel="C1 Z - 90 (mm)",title=title,xlim=(0,70),ylim=(0,70))
        fig.colorbar(cf,ax=ax,shrink=.85)
        ax.grid(False)
    fig.suptitle("C1 backplate midplane (source X=146mm), quarter model | 60krpm sensitivity input\n8mm full thickness, 64-gon, assumed elastic Al; no material allowable or strength verdict")
    fig.savefig(FIG/"c1_midplane_contour.svg");fig.savefig(FIG/"c1_midplane_contour.png",dpi=200);plt.close(fig)
    print(json.dumps({"numerical_verification_all_passed":numerical_ok,"checks_count":len(checks),"failed":[c for c in checks if not c["numerical_check_passed"]]},indent=2))
    if not numerical_ok: raise SystemExit(1)


if __name__=="__main__":main()
