#!/usr/bin/env python3
"""Generate real CalculiX decks, run ccx, and compare with independent disk theory.

All finite-element results come from the Debian CalculiX executable, not from
the analytical comparison functions. Units: N, mm, s, tonne, MPa.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

BASE = Path(__file__).resolve().parents[1]
E = 70000.0
NU = 0.33
RHO = 2.7e-9
RADIUS = 70.0
THICKNESS = 8.0
CCX = BASE / "tools/root/usr/bin/ccx"


def theory(r: float, rpm: float, inner: float = 0.0, radius: float = RADIUS,
           young: float = E, rho: float = RHO, nu: float = NU):
    """Free-edge, constant-thickness, isotropic plane-stress rotating disk."""
    w2 = (2.0 * math.pi * rpm / 60.0)**2
    a, b = inner, radius
    k = (3.0 + nu) * rho * w2 / 8.0
    if inner == 0.0:
        sr = k * (b*b-r*r)
        st = k*b*b - (1.0+3.0*nu)*rho*w2*r*r/8.0
        u = rho*w2*r*((3.0+nu)*(1.0-nu)*b*b-(1.0-nu*nu)*r*r)/(8.0*young)
    else:
        sr = k * (a*a+b*b-r*r-a*a*b*b/(r*r))
        st = k * (a*a+b*b+a*a*b*b/(r*r)) - (1.0+3.0*nu)*rho*w2*r*r/8.0
        u = r * (st-nu*sr)/young
    return {"sr_MPa": sr, "st_MPa": st, "ur_mm": u,
            "vm_MPa": math.sqrt(sr*sr+st*st-sr*st)}


def disk_xy(i, j, n, radius=RADIUS, facets=0):
    """Regular square topology, radial/angle map, no collapsed center elements.

    On each half of the square the outer boundary is parameterized in angle.
    For a polygon, vertices are aligned whenever n is a multiple of facets/8.
    """
    u, v = i/(2*n), j/(2*n)
    q = max(u, v)
    if q == 0:
        return 0.0, 0.0
    angle = math.pi*v/(4*u) if u >= v else math.pi/2-math.pi*u/(4*v)
    boundary_radius = radius
    if facets:
        delta = 2*math.pi/facets
        mid = (math.floor((angle+1e-12)/delta)+0.5)*delta
        boundary_radius *= math.cos(delta/2)/math.cos(angle-mid)
    return q*boundary_radius*math.cos(angle), q*boundary_radius*math.sin(angle)


def mesh_planar(n, inner=0.0, radius=RADIUS, facets=0):
    nodes, elements, lookup = {}, [], {}

    def nid(i, j):
        if (i, j) not in lookup:
            k = len(nodes)+1
            if inner:
                r = inner * math.exp(math.log(radius/inner)*i/(2*n))
                angle = math.pi*j/(4*(2*n))
                xy = (r*math.cos(angle), r*math.sin(angle))
            else:
                xy = disk_xy(i,j,n,radius,facets)
            lookup[i,j] = k
            nodes[k] = (*xy,0.0)
        return lookup[i,j]

    # Annulus uses n radial x 2n circumferential quadrilateral elements.
    ntheta = 2*n if inner else n
    for j in range(ntheta):
        for i in range(n):
            a,b = 2*i,2*j
            ij=[(a,b),(a+2,b),(a+2,b+2),(a,b+2),
                (a+1,b),(a+2,b+1),(a+1,b+2),(a,b+1)]
            elements.append([nid(*p) for p in ij])
    return nodes, elements, lookup


def mesh_solid(n, nz, radius=RADIUS, facets=64, half_thickness=THICKNESS/2):
    nodes,elements,lookup={},{},{}

    def nid(i,j,k):
        key=i,j,k
        if key not in lookup:
            q=len(nodes)+1
            x,y=disk_xy(i,j,n,radius,facets)
            nodes[q]=(x,y,half_thickness*k/(2*nz))
            lookup[key]=q
        return lookup[key]

    for k in range(nz):
        for j in range(n):
            for i in range(n):
                a,b,c=2*i,2*j,2*k
                ijk=[(a,b,c),(a+2,b,c),(a+2,b+2,c),(a,b+2,c),
                     (a,b,c+2),(a+2,b,c+2),(a+2,b+2,c+2),(a,b+2,c+2),
                     (a+1,b,c),(a+2,b+1,c),(a+1,b+2,c),(a,b+1,c),
                     (a+1,b,c+2),(a+2,b+1,c+2),(a+1,b+2,c+2),(a,b+1,c+2),
                     (a,b,c+1),(a+2,b,c+1),(a+2,b+2,c+1),(a,b+2,c+1)]
                elements[len(elements)+1]=[nid(*p) for p in ijk]
    return nodes,list(elements.values()),lookup


def write_set(f, name, ids):
    f.write(f"*NSET,NSET={name}\n")
    for i in range(0,len(ids),16):
        f.write(",".join(str(q) for q in ids[i:i+16])+"\n")


def generate(name, n, rpm=60000, inner=0.0, solid=False, nz=1,
             facets=0, axis=(0,0,1), scale=1.0, clamped=False,
             young=E, rho=RHO, thickness=THICKNESS, frame="local"):
    directory=BASE/"runs"/name
    directory.mkdir(parents=True,exist_ok=True)
    if solid:
        nodes,elements,_=mesh_solid(n,nz,facets=facets)
        etype="C3D20R"
    else:
        nodes,elements,_=mesh_planar(n,inner=inner,facets=facets)
        etype="CPS8"
    # Scaling lengths enables an independent all-SI metre/kg/s unit regression.
    nodes={k:tuple(q*scale for q in xyz) for k,xyz in nodes.items()}
    eps=1e-8*scale
    nx=[k for k,v in nodes.items() if abs(v[0])<eps]
    ny=[k for k,v in nodes.items() if abs(v[1])<eps]
    nz0=[k for k,v in nodes.items() if abs(v[2])<eps]
    outer=[k for k,v in nodes.items() if abs(math.hypot(*v[:2])-RADIUS*scale)<1e-6*scale]
    axis_point=(0.0,0.0,0.0)
    global_axis=axis
    boundary_directions=(1,2,3)
    if frame=="C1":
        if not solid: raise ValueError("C1 coordinate regression uses 3D solids")
        # Right-handed cyclic permutation plus original Blender-axis offset.
        # Local z=0 is the disk midplane, not the original x=142 front face.
        nodes={k:(146*scale+v[2],v[0],90*scale+v[1]) for k,v in nodes.items()}
        axis_point=(146*scale,0.0,90*scale)
        global_axis=(axis[2],axis[0],axis[1])
        boundary_directions=(2,3,1)
    with (directory/"model.inp").open("w") as f:
        f.write("*HEADING\nReal CalculiX rotating disk screening: "+name+"\n")
        f.write("** No allowable speed / strength certification.\n")
        f.write("*NODE,NSET=ALLN\n")
        for k,v in nodes.items():
            f.write(f"{k},"+",".join(f"{x:.14g}" for x in v)+"\n")
        f.write(f"*ELEMENT,TYPE={etype},ELSET=ALLE\n")
        for k,conn in enumerate(elements,1):
            # The CalculiX input parser allows 16 entries including element ID.
            text=[str(k)]+[str(v) for v in conn]
            if len(conn)>16:
                f.write(",".join(text[:16])+"\n"+",".join(text[16:])+"\n")
            else:
                f.write(",".join(text)+"\n")
        write_set(f,"XZERO",nx)
        write_set(f,"YZERO",ny)
        if solid: write_set(f,"ZZERO",nz0)
        if clamped: write_set(f,"RIM",outer)
        f.write(f"*MATERIAL,NAME=ASSUMED_AL\n*ELASTIC\n{young:.14g},{NU}\n*DENSITY\n{rho:.14g}\n")
        f.write("*SOLID SECTION,ELSET=ALLE,MATERIAL=ASSUMED_AL\n")
        if not solid: f.write(f"{thickness*scale:.14g}\n")
        dx,dy,dz=boundary_directions
        f.write(f"*BOUNDARY\nXZERO,{dx},{dx},0\nYZERO,{dy},{dy},0\n")
        f.write(f"ZZERO,{dz},{dz},0\n" if solid else "ALLN,3,3,0\n")
        if clamped: f.write("RIM,1,3,0\n")
        f.write("*STEP\n*STATIC\n*DLOAD\n")
        f.write(f"ALLE,CENTRIF,{(2*math.pi*rpm/60)**2:.14g},"+",".join(str(x) for x in (*axis_point,*global_axis))+"\n")
        f.write("*NODE FILE"+("" if solid else ",OUTPUT=2D")+"\nU,RF\n")
        f.write("*EL FILE"+("" if solid else ",OUTPUT=2D")+"\nS\n")
        f.write("*NODE PRINT,NSET=ALLN\nU,RF\n*END STEP\n")
    meta={"name":name,"n":n,"nz":nz if solid else None,"rpm_sensitivity_only":rpm,
          "inner_radius_mm_assumption":inner,"outer_radius_mm":RADIUS,
          "thickness_mm":thickness,"facets":facets,"solid":solid,
          "element_type":etype,"nodes":len(nodes),"elements":len(elements),
          "E":young,"nu":NU,"rho":rho,"length_scale_mm_to_model":scale,
          "axis":global_axis,"axis_point":axis_point,"coordinate_frame":frame,
          "C1_mapping":"(source_X,source_Y,source_Z)=(146+local_z,local_x,90+local_y) mm; local z0..4 models right half; reflection gives source X142..150",
          "local_boundary_directions_in_global_frame":boundary_directions,
          "clamped_outer_rim_regression_only":clamped,
          "model_fraction":0.125 if solid else 0.25,
          "units":"m,kg,s,Pa" if scale==0.001 else "mm,tonne,s,MPa",
          "centri_value_omega_squared_s-2":(2*math.pi*rpm/60)**2}
    (directory/"model.json").write_text(json.dumps(meta,indent=2))
    (directory/"mesh.json").write_text(json.dumps({"nodes":nodes,"elements":elements}))
    return directory


def run(directory):
    env=os.environ.copy()
    env.update({"OMP_NUM_THREADS":"2","CCX_NPROC_RESULTS":"2",
                "CCX_NPROC_STIFFNESS":"2","OPENBLAS_NUM_THREADS":"2",
                "MKL_NUM_THREADS":"2","OMP_THREAD_LIMIT":"2",
                "LD_LIBRARY_PATH":str(BASE/"tools/root/usr/lib/x86_64-linux-gnu")})
    start=time.monotonic()
    with (directory/"solver.log").open("w") as out:
        completed=subprocess.run([str(CCX),"-i","model"],cwd=directory,env=env,
                                 stdout=out,stderr=subprocess.STDOUT,timeout=240)
    log=(directory/"solver.log").read_text()
    record={"command":[str(CCX),"-i","model"],"cwd":str(directory),
            "returncode":completed.returncode,"elapsed_seconds":time.monotonic()-start,
            "thread_limit":2,"job_finished": "Job finished" in log,
            "ccx_binary_sha256":hashlib.sha256(CCX.read_bytes()).hexdigest()}
    (directory/"execution.json").write_text(json.dumps(record,indent=2))
    if completed.returncode or not record["job_finished"] or "*ERROR" in log:
        raise RuntimeError(f"Actual ccx failed: {directory}; inspect solver.log")
    print(f"CCX_OK {directory.name} {record['elapsed_seconds']:.3f}s",flush=True)


def parse_frd(path):
    blocks={}
    current=None
    for line in path.read_text().splitlines():
        if line.startswith(" -4"):
            current=line.split()[1]
            blocks[current]={}
        elif line.startswith(" -1") and current:
            # The fixed format contains adjacent negative floating fields.
            nums=re.findall(r"[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[EeDd][+-]?\d+)?",line)
            blocks[current][int(nums[1])]=[float(x.replace("D","E")) for x in nums[2:]]
        elif line.startswith(" -3"):
            current=None
    return blocks


def process(directory):
    meta=json.loads((directory/"model.json").read_text())
    mesh=json.loads((directory/"mesh.json").read_text())
    data=parse_frd(directory/"model.frd")
    rows=[]
    scale=meta["length_scale_mm_to_model"]
    stress_to_mpa=1e-6 if scale==0.001 else 1.0
    reaction_x=reaction_y=0.0
    for node,xyz in mesh["nodes"].items():
        k=int(node)
        if k not in data.get("DISP",{}) or k not in data.get("STRESS",{}):
            continue
        x,y,z=[q/scale for q in xyz]
        u,v,w=[q/scale for q in data["DISP"][k][:3]]
        sx,sy,sz,sxy,syz,szx=[q*stress_to_mpa for q in data["STRESS"][k][:6]]
        fx,fy,fz=data.get("FORC",{}).get(k,[0,0,0])[:3]
        if meta.get("coordinate_frame")=="C1":
            x,y,z=y,z-90,x-146
            u,v,w=v,w,u
            sx,sy,sz,sxy,syz,szx=sy,sz,sx,syz,szx,sxy
            fx,fy,fz=fy,fz,fx
        if abs(x)<1e-8: reaction_x+=fx
        if abs(y)<1e-8: reaction_y+=fy
        r=math.hypot(x,y)
        c,s=(x/r,y/r) if r>1e-12 else (1.0,0.0)
        sr=sx*c*c+sy*s*s+2*sxy*c*s
        st=sx*s*s+sy*c*c-2*sxy*c*s
        ur=u*c+v*s
        ut=-u*s+v*c
        vm=math.sqrt(((sx-sy)**2+(sy-sz)**2+(sz-sx)**2)/2+3*(sxy*sxy+syz*syz+szx*szx))
        exact=theory(r,meta["rpm_sensitivity_only"],meta["inner_radius_mm_assumption"])
        rows.append({"node":k,"x_mm":x,"y_mm":y,"z_mm":z,"r_mm":r,
                     "ux_mm":u,"uy_mm":v,"uz_mm":w,"ur_mm":ur,"ut_mm":ut,
                     "sxx_MPa":sx,"syy_MPa":sy,"szz_MPa":sz,
                     "sxy_MPa":sxy,"syz_MPa":syz,"szx_MPa":szx,
                     "sr_MPa":sr,"st_MPa":st,"vm_MPa":vm,
                     "theory_sr_MPa":exact["sr_MPa"],"theory_st_MPa":exact["st_MPa"],
                     "theory_ur_mm":exact["ur_mm"]})
    if not rows: raise RuntimeError(f"No result data: {directory}")
    with (directory/"nodal_results.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    stress_ref=theory(meta["inner_radius_mm_assumption"],meta["rpm_sensitivity_only"],meta["inner_radius_mm_assumption"])["st_MPa"]
    disp_ref=theory(RADIUS,meta["rpm_sensitivity_only"],meta["inner_radius_mm_assumption"])["ur_mm"]
    # Plane stress benchmark output is nodal extrapolated/averaged stress.
    # The reported error norm treats each original node equally, not by volume.
    def rmse(key, ref):
        return math.sqrt(sum((r[key]-r[ref])**2 for r in rows)/len(rows))
    def on_outer(row):
        boundary_radius=RADIUS
        if meta["facets"]:
            angle=math.atan2(row["y_mm"],row["x_mm"])
            delta=2*math.pi/meta["facets"]
            mid=(math.floor((angle+1e-12)/delta)+0.5)*delta
            boundary_radius*=math.cos(delta/2)/math.cos(angle-mid)
        return abs(row["r_mm"]-boundary_radius)<1e-6
    outer=[r for r in rows if on_outer(r)]
    center=[r for r in rows if r["r_mm"]<1e-6]
    bore=[r for r in rows if meta["inner_radius_mm_assumption"]>0 and abs(r["r_mm"]-meta["inner_radius_mm_assumption"])<1e-6]
    first_moment=(RADIUS**3-meta["inner_radius_mm_assumption"]**3)/3
    if meta["facets"]:
        vertices=[(0.0,0.0)]+[(RADIUS*math.cos(2*math.pi*i/meta["facets"]),
                 RADIUS*math.sin(2*math.pi*i/meta["facets"])) for i in range(meta["facets"]//4+1)]+[(0.0,0.0)]
        first_moment=sum((p[0]+q[0])*(p[0]*q[1]-q[0]*p[1])/6 for p,q in zip(vertices,vertices[1:]))
    expected_body=RHO*(2*math.pi*meta["rpm_sensitivity_only"]/60)**2*meta["thickness_mm"]*(0.5 if meta["solid"] else 1.0)*first_moment
    result={**meta,"result_nodes":len(rows),"maximum_nodal_von_mises_MPa":max(r["vm_MPa"] for r in rows),
            "maximum_nodal_hoop_MPa":max(r["st_MPa"] for r in rows),
            "maximum_radial_displacement_mm":max(r["ur_mm"] for r in rows),
            "minimum_radial_displacement_mm":min(r["ur_mm"] for r in rows),
            "maximum_abs_tangential_displacement_mm":max(abs(r["ut_mm"]) for r in rows),
            "center_hoop_MPa":sum(r["st_MPa"] for r in center)/len(center) if center else None,
            "bore_hoop_mean_MPa":sum(r["st_MPa"] for r in bore)/len(bore) if bore else None,
            "outer_ur_mean_mm":sum(r["ur_mm"] for r in outer)/len(outer) if outer else None,
            "outer_ur_min_mm":min(r["ur_mm"] for r in outer) if outer else None,
            "outer_ur_max_mm":max(r["ur_mm"] for r in outer) if outer else None,
            "cut_reaction_local_x_N":reaction_x,"cut_reaction_local_y_N":reaction_y,
            "expected_model_bodyforce_each_transverse_N":expected_body,
            "cut_force_balance_relative_error":max(abs(reaction_x+expected_body),abs(reaction_y+expected_body))/expected_body if expected_body else 0.0,
            "sr_rmse_MPa":rmse("sr_MPa","theory_sr_MPa"),
            "st_rmse_MPa":rmse("st_MPa","theory_st_MPa"),
            "ur_rmse_mm":rmse("ur_mm","theory_ur_mm"),
            "sr_rmse_percent_ref":100*rmse("sr_MPa","theory_sr_MPa")/stress_ref if stress_ref else 0.0,
            "st_rmse_percent_ref":100*rmse("st_MPa","theory_st_MPa")/stress_ref if stress_ref else 0.0,
            "ur_rmse_percent_rim_ref":100*rmse("ur_mm","theory_ur_mm")/disp_ref if disp_ref else 0.0,
            "theory_peak_hoop_MPa":stress_ref,"theory_rim_ur_mm":disp_ref,
            "theory_comparison_valid_for_this_geometry": not meta["solid"] and not meta["facets"] and not meta["clamped_outer_rim_regression_only"],
            "strength_verdict":"NOT_DETERMINED_NO_CERTIFIED_MATERIAL_OR_ALLOWABLE",
            "allowable_rpm":None}
    (directory/"results.json").write_text(json.dumps(result,indent=2))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",choices=["pilot","benchmarks","c1","regressions","all","postprocess"],default="all")
    args=parser.parse_args()
    cases=[]
    if args.stage in ("pilot","benchmarks","all"):
        sizes=[8] if args.stage=="pilot" else [8,16,32]
        for n in sizes:
            cases.append(generate(f"verify_solid_cps8_n{n}",n,thickness=0.08))
            cases.append(generate(f"verify_annulus_a8_cps8_n{n}",n,inner=8,thickness=0.08))
    if args.stage in ("c1","all"):
        for n,nz in [(8,1),(16,2),(32,4)]:
            cases.append(generate(f"c1_backplate_64gon_3d_n{n}_60000",n,solid=True,nz=nz,facets=64))
        for rpm in [30000,90000]:
            cases.append(generate(f"c1_backplate_64gon_3d_n32_{rpm}",32,rpm=rpm,solid=True,nz=4,facets=64))
    if args.stage in ("regressions","all"):
        cases.extend([
            generate("regression_axis_reversed",8,axis=(0,0,-1),thickness=0.08),
            generate("regression_omega_zero",8,rpm=0,thickness=0.08),
            generate("regression_rim_fixed",8,clamped=True,thickness=0.08),
            generate("regression_SI_units",8,scale=0.001,young=E*1e6,rho=2700,thickness=0.08),
            generate("regression_c1_world_Xaxis",8,solid=True,nz=1,facets=64,frame="C1"),
        ])
    for directory in cases:
        run(directory)
        process(directory)
    results=[]
    for path in sorted((BASE/"runs").glob("*/results.json")):
        if (path.parent/"execution.json").exists():
            results.append(json.loads(path.read_text()))
    (BASE/"results.json").write_text(json.dumps({"solver":"CalculiX 2.20 official Debian binary",
        "scope":"C1 backplate only; not complete impeller; RPM inputs are not permitted speeds",
        "cases":results},indent=2))
    keys=["name","element_type","elements","nodes","rpm_sensitivity_only","maximum_nodal_von_mises_MPa",
          "maximum_nodal_hoop_MPa","outer_ur_mean_mm","sr_rmse_percent_ref","st_rmse_percent_ref","ur_rmse_percent_rim_ref"]
    with (BASE/"case_summary.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore");writer.writeheader();writer.writerows(results)
    print(json.dumps([{k:r[k] for k in keys} for r in results],indent=2))


if __name__=="__main__":
    main()
