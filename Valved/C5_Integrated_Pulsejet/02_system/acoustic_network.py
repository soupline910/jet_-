#!/usr/bin/env python3
"""Connected, passive, small-signal finite-volume acoustic network.

The model advances pressure perturbations and signed *acoustic volume* flows.
It is not a reacting-flow, mean-transport, reed-FSI or thrust solver.
Only explicit root-frozen inputs are used for candidate calculations.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from dataclasses import dataclass

import numpy as np
import scipy
from scipy import sparse
from scipy.sparse.linalg import splu, eigsh, eigs, spsolve
from scipy.optimize import least_squares


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    def scalar(value):
        if isinstance(value,np.generic):
            return value.item()
        raise TypeError(f"Unsupported JSON type: {type(value).__name__}")
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2,
                                    allow_nan=False,default=scalar) + "\n", encoding="utf-8")


def write_csv(path, rows):
    if not rows:
        return
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@dataclass
class Network:
    cells: list
    edges: list
    B: sparse.csc_matrix
    C: np.ndarray
    M: np.ndarray
    R: np.ndarray
    J: sparse.csc_matrix
    root: dict
    geometry: dict
    inlet_boundary: str
    dx: float
    temperature: float
    rho: float
    c: float
    chamber: np.ndarray
    junction_edges: dict
    mouth_edges: dict
    heat_vector: np.ndarray

    @property
    def np_(self):
        return len(self.cells)

    @property
    def nq(self):
        return len(self.edges)

    @property
    def weights(self):
        return np.sqrt(np.r_[self.C, self.M])


def property_values(system, temperature=None):
    a = system["ambient"]
    T = a["T0_K"] if temperature is None else temperature
    rho = a["p0_Pa"] / (a["R_J_kgK"] * T)
    c = math.sqrt(a["gamma"] * a["R_J_kgK"] * T)
    return T, rho, c


def discretize_segment(seg, branch, target_dx, rho):
    """Exact frustum volume and exact half-cell integral rho/A ds.

    A linearly varying radius has integral dx/(pi*r_left*r_right).
    The segment center is geometric, and no smoothing hides source bore steps.
    """
    L = seg["length_m"]
    if L <= 0:
        raise ValueError("All included segments must have positive length")
    n = max(1, int(math.ceil(L / target_dx)))
    ds = L / n
    rl = seg["diameter_start_m"] / 2
    rr = seg.get("diameter_end_m", seg["diameter_start_m"]) / 2
    if min(rl, rr) <= 0:
        raise ValueError("A positive fluid bore is required")
    cells = []
    for k in range(n):
        r0 = rl + (rr - rl) * k / n
        r1 = rl + (rr - rl) * (k + 1) / n
        rm = (r0 + r1) / 2
        cells.append({
            "branch": branch, "segment_id": seg["id"], "cell_in_segment": k,
            "s_segment_center_m": (k + .5) * ds, "ds_m": ds,
            "radius_left_m": r0, "radius_right_m": r1,
            "volume_m3": math.pi * ds * (r0*r0+r0*r1+r1*r1) / 3,
            "area_center_m2": math.pi*rm*rm,
            "inertance_left_Pa_s2_m3": rho*ds/(2*math.pi*r0*rm),
            "inertance_right_Pa_s2_m3": rho*ds/(2*math.pi*rm*r1),
        })
    return cells


def build_network(root, geometry, dx, inlet_boundary="fixed_open", temperature=None,
                  loss_rate=None, radiation_scale=None, end_factor=None):
    sys_ = root["system"]
    T, rho, c = property_values(sys_, temperature)
    bnd = sys_["boundary"]
    loss = (sys_["loss"]["momentum_decay_rate_s_inv"]
            if loss_rate is None else loss_rate)
    rad_scale = bnd["radiation_resistance_scale"] if radiation_scale is None else radiation_scale
    end = bnd["unflanged_end_correction_radius_factor"] if end_factor is None else end_factor
    if min(loss, rad_scale, end) < 0:
        raise ValueError("Passive loss, radiation and inertance must be nonnegative")
    cells, groups = [], {}
    for branch in ["chamber", "inlet", "tail"]:
        groups[branch] = []
        segments=geometry["network"][branch]
        if branch=="inlet" and inlet_boundary=="closed":
            # Physical rigid closed seat retains its downstream plenum, and
            # disconnects the port bank and upstream inlet. The source baseline
            # has no seat: its closed alternative explicitly uses this frozen
            # physical-seat proxy, rather than inventing a source valve.
            segments=[s for s in segments if s["id"]=="cassette_downstream_plenum"]
            if not segments:
                segments=[s for s in root["candidates"]["minimum_change"]["network"]["inlet"]
                          if s["id"]=="cassette_downstream_plenum"]
        for segment in segments:
            new = discretize_segment(segment, branch, dx, rho)
            groups[branch] += list(range(len(cells), len(cells)+len(new)))
            cells.extend(new)
        distance=0.
        for i in groups[branch]:
            cells[i]["s_branch_center_m"]=distance+cells[i]["ds_m"]/2
            distance+=cells[i]["ds_m"]
    if not groups["chamber"] or not groups["tail"]:
        raise ValueError("The common chamber and tail must exist")
    edges, junction, mouths = [], {}, {}

    def append_edge(source, target, ms, mt, label, branch, extra_mass=0., rad_R=0.):
        # Incidence source -> target, where target=-1 is the ambient reservoir.
        inertance = ms+mt+extra_mass
        edges.append({"source": source, "target": target, "label": label,
                      "branch": branch, "source_half_inertance": ms,
                      "target_half_inertance": mt, "end_inertance": extra_mass,
                      "inertance": inertance, "internal_resistance": loss*(ms+mt),
                      "radiation_resistance": rad_R,
                      "resistance": loss*(ms+mt)+rad_R})
        return len(edges)-1

    for branch, ids in groups.items():
        for i, j in zip(ids[:-1], ids[1:]):
            append_edge(i, j, cells[i]["inertance_right_Pa_s2_m3"],
                        cells[j]["inertance_left_Pa_s2_m3"],
                        f"{branch}_internal", branch)
    if groups["inlet"]:
        i, j = groups["chamber"][0], groups["inlet"][0]
        # Chamber orientation is inlet-facing -> tail-facing; inlet points outward.
        junction["inlet"] = append_edge(i, j, cells[i]["inertance_left_Pa_s2_m3"],
                                      cells[j]["inertance_left_Pa_s2_m3"],
                                      "inlet_chamber_junction", "inlet")
    i, j = groups["chamber"][-1], groups["tail"][0]
    junction["tail"] = append_edge(i, j, cells[i]["inertance_right_Pa_s2_m3"],
                                 cells[j]["inertance_left_Pa_s2_m3"],
                                 "tail_chamber_junction", "tail")
    for branch in ["inlet", "tail"]:
        if not groups[branch]:
            continue
        if branch=="inlet" and inlet_boundary=="closed":
            continue
        i = groups[branch][-1]
        radius = cells[i]["radius_right_m"]
        area = math.pi*radius*radius
        ka = 2*math.pi*bnd["radiation_reference_frequency_Hz"]*radius/c
        radR = rad_scale*rho*c/area*ka**2/4
        mend = rho*end*radius/area
        mouths[branch] = append_edge(i, -1, cells[i]["inertance_right_Pa_s2_m3"],
                                     0., f"{branch}_mouth", branch, mend, radR)
    rows, cols, vals = [], [], []
    for e, edge in enumerate(edges):
        rows.append(edge["source"]); cols.append(e); vals.append(-1.)
        if edge["target"] >= 0:
            rows.append(edge["target"]); cols.append(e); vals.append(1.)
    B = sparse.csc_matrix((vals, (rows, cols)), shape=(len(cells), len(edges)))
    C = np.array([v["volume_m3"]/(rho*c*c) for v in cells])
    M = np.array([e["inertance"] for e in edges])
    R = np.array([e["resistance"] for e in edges])
    A = sparse.diags(1/np.sqrt(C)) @ B @ sparse.diags(1/np.sqrt(M))
    J = sparse.bmat([[None, A], [-A.T, -sparse.diags(R/M)]], format="csc")
    chamber = np.array(groups["chamber"], dtype=int)
    g = np.zeros(len(cells)+len(edges))
    vols = np.array([cells[i]["volume_m3"] for i in chamber])
    beta = (sys_["ambient"]["gamma"]-1)/(sys_["ambient"]["gamma"]*sys_["ambient"]["p0_Pa"])
    g[chamber] = beta*vols/vols.sum()/np.sqrt(C[chamber])
    return Network(cells, edges, B, C, M, R, J, root, geometry, inlet_boundary,
                   dx, T, rho, c, chamber, junction, mouths, g)


def sealed_uniform_network(length, diameter, n, system):
    """Independent analytic test fixture: no candidate geometry is imported."""
    root = {"system": system}
    geom = {"network": {"chamber":[{"id":"uniform", "length_m":length,
                   "diameter_start_m":diameter}], "inlet":[], "tail":[]}}
    T, rho, c = property_values(system)
    dx = length/n
    area = math.pi*diameter**2/4
    C = np.full(n, area*dx/(rho*c*c))
    M = np.full(n-1, rho*dx/area)
    B = sparse.diags([-np.ones(n-1), np.ones(n-1)], [0,-1], shape=(n,n-1), format="csc")
    A = sparse.diags(1/np.sqrt(C)) @ B @ sparse.diags(1/np.sqrt(M))
    J = sparse.bmat([[None,A],[-A.T,None]],format="csc")
    cells=[{"volume_m3":area*dx} for _ in range(n)]
    edges=[{"end_inertance":0.,"internal_resistance":0.,"radiation_resistance":0.} for _ in range(n-1)]
    return Network(cells,edges,B,C,M,np.zeros(n-1),J,root,geom,"closed",dx,T,rho,c,
                   np.arange(n),{},{},np.zeros(2*n-1))


def eigen_data(net, count=4):
    A = sparse.diags(1/np.sqrt(net.C)) @ net.B @ sparse.diags(1/np.sqrt(net.M))
    K = (A @ A.T).tocsc()
    k = min(count, K.shape[0]-1)
    vals, vecs = eigsh(K, k=k, sigma=0., which="LM", tol=1e-11)
    ind = np.argsort(vals)
    vals, vecs = vals[ind], vecs[:,ind]
    if vals[0] <= 0:
        raise ValueError("Candidate is expected to have at least one open mouth")
    omega = math.sqrt(vals[0])
    # A deterministic undamped pressure mode with positive chamber average.
    vp = vecs[:,0]
    p = vp/np.sqrt(net.C)
    weights = np.array([net.cells[i]["volume_m3"] for i in net.chamber])
    pavg = float(np.dot(weights,p[net.chamber])/weights.sum())
    if pavg < 0:
        vp, p, pavg = -vp, -p, -pavg
    if pavg < 1e-12:
        raise ValueError("Compact-chamber mode normalization is singular")
    # Normalize the peak chamber average to the declared initial pressure.
    amp = net.root["system"]["transient"]["initial_chamber_pressure_Pa"]
    p = p*amp/pavg
    qhat = -(net.B.T @ p)/(1j*omega*net.M)
    target = 1j*omega
    damped, _ = eigs(net.J, k=4, sigma=target, which="LM", tol=1e-10)
    positive = [x for x in damped if x.imag > 0]
    lam = min(positive,key=lambda x:abs(x-target))
    return {"frequencies_undamped_Hz": [float(math.sqrt(v)/(2*math.pi)) for v in vals],
            "fundamental_Hz":omega/(2*math.pi),
            "damped_fundamental_Hz":float(lam.imag/(2*math.pi)),
            "modal_decay_s_inv":float(-lam.real),
            "pressure_mode_Pa":p, "flow_mode_m3_s":qhat,
            "scaled_pressure_eigenvector":vp}


def state_values(net,z,forcing_W=0.):
    p=z[:net.np_]/np.sqrt(net.C)
    q=z[net.np_:]/np.sqrt(net.M)
    derivative=net.J @ z+net.heat_vector*forcing_W
    dq=derivative[net.np_:]/np.sqrt(net.M)
    weights=np.array([net.cells[i]["volume_m3"] for i in net.chamber])
    row={"chamber_volumeavg_p_prime_Pa":float(np.dot(weights,p[net.chamber])/weights.sum()),
         "inlet_chamber_p_prime_Pa":float(p[net.chamber[0]]),
         "tail_chamber_p_prime_Pa":float(p[net.chamber[-1]])}
    loss=net.root["system"]["loss"]["momentum_decay_rate_s_inv"]
    for branch in ["inlet","tail"]:
        ji=net.junction_edges.get(branch)
        mi=net.mouth_edges.get(branch)
        if ji is not None:
            edge=net.edges[ji]
            # The source-half loss is the corresponding fraction of internal R.
            rs=edge["internal_resistance"]*edge["source_half_inertance"]/(edge["source_half_inertance"]+edge["target_half_inertance"])
            row[f"{branch}_chamber_p_prime_Pa"]=float(p[edge["source"]]-edge["source_half_inertance"]*dq[ji]-rs*q[ji])
            row[f"{branch}_junction_Q_out_m3_s"]=float(q[ji])
        else:
            row[f"{branch}_junction_Q_out_m3_s"]=0.
        if mi is None:
            row[f"{branch}_mouth_p_prime_Pa"]=None
            row[f"{branch}_mouth_Q_out_m3_s"]=0.
            row[f"{branch}_mouth_mass_prime_kg_s"]=0.
        else:
            edge=net.edges[mi]
            row[f"{branch}_mouth_p_prime_Pa"]=float(edge["end_inertance"]*dq[mi]+edge["radiation_resistance"]*q[mi])
            row[f"{branch}_mouth_Q_out_m3_s"]=float(q[mi])
            row[f"{branch}_mouth_mass_prime_kg_s"]=float(net.rho*q[mi])
    row["chamber_inlet_absolute_pressure_Pa"]=net.root["system"]["ambient"]["p0_Pa"]+row["inlet_chamber_p_prime_Pa"]
    row["ambient_absolute_pressure_Pa"]=net.root["system"]["ambient"]["p0_Pa"]
    # For the fixed-open area-equivalent port bank, report both port-side
    # pressures. A moving reed cannot be driven from an invented ambient plenum.
    row["valve_downstream_p_prime_Pa"]=None
    row["valve_upstream_p_prime_Pa"]=None
    for i,e in enumerate(net.edges):
        if e["target"]<0:
            continue
        ss=net.cells[e["source"]].get("segment_id","")
        st=net.cells[e["target"]].get("segment_id","")
        if ss==st:
            continue
        field=None
        if st=="seat_six_port_area_equivalent":field="valve_downstream_p_prime_Pa"
        if ss=="seat_six_port_area_equivalent":field="valve_upstream_p_prime_Pa"
        if field:
            rs=e["internal_resistance"]*e["source_half_inertance"]/(e["source_half_inertance"]+e["target_half_inertance"])
            row[field]=float(p[e["source"]]-e["source_half_inertance"]*dq[i]-rs*q[i])
    if net.inlet_boundary=="closed":
        pocket=[i for i,c in enumerate(net.cells) if c.get("segment_id")=="cassette_downstream_plenum"]
        if pocket:
            # Rigid end Q=0: zero-gradient finite-volume reconstruction at seat.
            row["valve_downstream_p_prime_Pa"]=float(p[pocket[-1]])
    for side in ["upstream","downstream"]:
        pp=row[f"valve_{side}_p_prime_Pa"]
        row[f"valve_{side}_absolute_p_Pa"]=(None if pp is None else
                     net.root["system"]["ambient"]["p0_Pa"]+pp)
        row[f"valve_{side}_T_K"]=(None if pp is None else net.temperature)
    return row,p,q


def harmonic_response(net,frequency,amplitude=1.,dt=None):
    w=2*math.pi*frequency
    sd=1j*w if dt is None else 2j/dt*math.tan(w*dt/2)
    factor=1. if dt is None else 1/math.cos(w*dt/2)
    z=spsolve(sd*sparse.eye(net.J.shape[0],format="csc")-net.J,net.heat_vector*amplitude*factor)
    p=z[:net.np_]/np.sqrt(net.C)
    q=z[net.np_:]/np.sqrt(net.M)
    dq=sd*q
    def face(branch):
        i=net.junction_edges.get(branch)
        if i is None:
            return p[net.chamber[0]]
        e=net.edges[i]
        rs=e["internal_resistance"]*e["source_half_inertance"]/(e["source_half_inertance"]+e["target_half_inertance"])
        return p[e["source"]]-e["source_half_inertance"]*dq[i]-rs*q[i]
    H=face("tail")/face("inlet")
    packet={"frequency_Hz":frequency,"tail_over_inlet_transfer_real":float(H.real),
              "tail_over_inlet_transfer_imag":float(H.imag),
              "tail_over_inlet_phase_deg":float(np.angle(H,deg=True)),
              "tail_over_inlet_amplitude_ratio":float(abs(H)),
              "peak_pressure_Pa":float(np.max(np.abs(p)))}
    for branch in ["inlet","tail"]:
        j=net.junction_edges.get(branch)
        Z=face(branch)/q[j] if j is not None else None
        packet[f"{branch}_junction_impedance_real_Pa_s_m3"]=None if Z is None else float(Z.real)
        packet[f"{branch}_junction_impedance_imag_Pa_s_m3"]=None if Z is None else float(Z.imag)
    return z,packet


def run_transient(net,dt,duration,out_prefix,kind="passive",mode=None,full_fields=True,initial_support="chamber_only"):
    count=int(math.ceil(duration/dt))
    duration=count*dt
    I=sparse.eye(net.J.shape[0],format="csc")
    step=splu(I-dt/2*net.J)
    rhs=I+dt/2*net.J
    z=np.zeros(net.J.shape[0])
    heat=net.root["system"]["forced_heat_release"]
    forcing_amplitude=0.
    frequency=0.
    if kind=="forced":
        forcing_amplitude=heat["amplitude_W"]
        frequency=mode["fundamental_Hz"]
        # An actual from-rest forced transient, including its build-up. An undamped
        # resonant system has no bounded harmonic steady state to use as an initial
        # condition; this choice also handles that limit without a singular solve.
    elif kind=="eigenmode":
        z[:net.np_]=np.sqrt(net.C)*mode["pressure_mode_Pa"]
    elif kind=="passive":
        amp=net.root["system"]["transient"]["initial_chamber_pressure_Pa"]
        L=sum(net.cells[i]["ds_m"] for i in net.chamber)
        s=0.
        init=net.root["system"]["transient"].get("initial_profile","gaussian")
        width=net.root["system"]["transient"].get("gaussian_sigma_m",
                    net.root["system"]["transient"].get("gaussian_sigma_fraction_chamber_length",.25)*L)
        ids=range(net.np_) if initial_support=="full_straightened_path" else net.chamber
        for i in ids:
            cell=net.cells[i]
            ds=cell["ds_m"]
            branch=cell["branch"]
            sb=cell["s_branch_center_m"]
            distance=(sb-L/2 if branch=="chamber" else
                      -L/2-sb if branch=="inlet" else L/2+sb)
            val=amp if init=="uniform" else amp*math.exp(-.5*(distance/width)**2)
            z[i]=math.sqrt(net.C[i])*val
            s+=ds
    else:
        raise ValueError(kind)
    z_start=z.copy()
    E0=.5*float(z@z)
    mass0=net.rho*float(np.dot(np.sqrt(net.C),z[:net.np_]))
    internalR=np.array([e["internal_resistance"] for e in net.edges])
    radR=np.array([e["radiation_resistance"] for e in net.edges])
    endM=np.array([e["end_inertance"] for e in net.edges])
    diss=rad=work=heat_integral=massout=0.
    mouthwork={b:0. for b in ["inlet","tail"]}
    step_packet={"step_dt_s":0.,"step_mid_time_s":0.,"step_mid_chamber_p_prime_Pa":0.,
                 "step_mid_heat_release_prime_W":0.,"step_Rayleigh_work_J":0.,
                 "step_internal_loss_J":0.,"step_radiation_loss_J":0.,
                 "step_outward_acoustic_mass_kg":0.}
    rows=[]
    fields=np.empty((count+1,net.J.shape[0]),dtype=np.float64) if full_fields else None
    if fields is not None:
        fields[0]=z
    max_energy_residual=max_mass_residual=max_positive_energy_step=0.
    pmax=qmax=0.
    start=time.perf_counter()
    beta=(net.root["system"]["ambient"]["gamma"]-1)/(net.root["system"]["ambient"]["gamma"]*net.root["system"]["ambient"]["p0_Pa"])
    def record(t,current,force):
        nonlocal pmax,qmax,max_energy_residual,max_mass_residual
        row,p,q=state_values(net,current,force)
        E=.5*float(current@current)
        mass_acoustic=net.rho*float(np.dot(np.sqrt(net.C),current[:net.np_]))
        # Under imposed heating p'/c^2 is not the full density fluctuation.
        # Entropy contribution restores the linearized physical mass equation.
        mass_entropy=-(net.root["system"]["ambient"]["gamma"]-1)/net.c**2*heat_integral
        mass=mass_acoustic+mass_entropy
        eres=E-E0+diss+rad-work
        mres=mass-mass0+massout
        max_energy_residual=max(max_energy_residual,abs(eres))
        max_mass_residual=max(max_mass_residual,abs(mres))
        pmax=max(pmax,float(np.max(np.abs(p))))
        qmax=max(qmax,float(np.max(np.abs(q))))
        Emouth=.5*float(np.dot(endM,q*q))
        row={"time_s":float(t),**row,**step_packet,"forcing_heat_release_prime_W":float(force),
             "acoustic_energy_J":E,"interior_acoustic_energy_J":E-Emouth,
             "exterior_end_inertance_energy_J":Emouth,
             "cumulative_internal_loss_J":diss,"cumulative_radiation_loss_J":rad,
             "cumulative_Rayleigh_work_J":work,"cumulative_heat_release_prime_J":heat_integral,
             "inlet_cumulative_physical_mouth_pressure_work_J":mouthwork["inlet"],
             "tail_cumulative_physical_mouth_pressure_work_J":mouthwork["tail"],
             "linear_mass_perturbation_kg":mass,
             "isentropic_compressive_mass_proxy_kg":mass_acoustic,
             "thermal_entropy_mass_correction_kg":mass_entropy,
             "cumulative_outward_acoustic_mass_kg":massout,
             "energy_ledger_residual_J":eres,"mass_ledger_residual_kg":mres,
             "instantaneous_Rayleigh_power_W":beta*row["chamber_volumeavg_p_prime_Pa"]*force}
        rows.append(row)
    record(0.,z,forcing_amplitude)
    for k in range(count):
        force=forcing_amplitude*math.cos(2*math.pi*frequency*(k+.5)*dt)
        nz=step.solve(rhs@z+dt*net.heat_vector*force)
        zm=(nz+z)/2
        qmid=zm[net.np_:]/np.sqrt(net.M)
        dl=dt*float(np.dot(internalR,qmid*qmid))
        dr=dt*float(np.dot(radR,qmid*qmid))
        dw=dt*float(zm@net.heat_vector)*force
        dm=dt*net.rho*sum(qmid[i] for i in net.mouth_edges.values())
        diss+=dl
        rad+=dr
        work+=dw
        heat_integral+=dt*force
        massout+=dm
        step_packet={"step_dt_s":dt,"step_mid_time_s":(k+.5)*dt,
                     "step_mid_chamber_p_prime_Pa":float(zm@net.heat_vector)/beta,
                     "step_mid_heat_release_prime_W":force,"step_Rayleigh_work_J":dw,
                     "step_internal_loss_J":dl,"step_radiation_loss_J":dr,
                     "step_outward_acoustic_mass_kg":float(dm)}
        dqmid=(nz[net.np_:]-z[net.np_:])/(dt*np.sqrt(net.M))
        for branch,eidx in net.mouth_edges.items():
            e=net.edges[eidx]
            pm=e["end_inertance"]*dqmid[eidx]+e["radiation_resistance"]*qmid[eidx]
            mouthwork[branch]+=dt*pm*qmid[eidx]
        if kind!="forced":
            max_positive_energy_step=max(max_positive_energy_step,.5*float(nz@nz-z@z))
        z=nz
        if fields is not None:
            fields[k+1]=z
        record((k+1)*dt,z,forcing_amplitude*math.cos(2*math.pi*frequency*(k+1)*dt))
    prefix=Path(out_prefix)
    prefix.parent.mkdir(parents=True,exist_ok=True)
    csv_path=Path(str(prefix)+".csv")
    npz_path=Path(str(prefix)+".npz")
    write_csv(csv_path,rows)
    npz={"time_s":np.arange(count+1)*dt,"C_m3_Pa":net.C,"M_Pa_s2_m3":net.M,
         "R_Pa_s_m3":net.R,"initial_scaled_state":z_start,"final_scaled_state":z,
         "incidence_row":net.B.tocoo().row,"incidence_column":net.B.tocoo().col,
         "incidence_value":net.B.tocoo().data}
    if fields is not None:
        npz["pressure_prime_Pa"]=fields[:,:net.np_]/np.sqrt(net.C)
        npz["volume_flow_m3_s"]=fields[:,net.np_:]/np.sqrt(net.M)
    np.savez_compressed(npz_path,**npz)
    # Normalize against physical transient scales, not the almost-zero final value.
    energy_scale=max(E0,abs(work),diss+rad,1e-30)
    mass_scale=max(abs(mass0),net.rho*float(np.dot(net.C,np.full(net.np_,pmax))),abs(massout),1e-30)
    final=rows[-1]
    reversals={}
    for branch in ["inlet","tail"]:
        qs=np.array([r[f"{branch}_mouth_Q_out_m3_s"] for r in rows])
        threshold=max(float(np.max(np.abs(qs)))*1e-6,1e-16)
        active=qs[np.abs(qs)>threshold]
        changes=int(np.count_nonzero(active[1:]*active[:-1]<0))
        reversals[f"{branch}_mouth_reversals"]=changes
        reversals[f"{branch}_outward_acoustic_displacement_m3"]=float(np.trapezoid(np.maximum(qs,0),dx=dt))
        reversals[f"{branch}_inward_acoustic_displacement_m3"]=float(-np.trapezoid(np.minimum(qs,0),dx=dt))
    end0=.5*float(np.dot(endM,(z_start[net.np_:]/np.sqrt(net.M))**2))
    mouth_ledger=sum(mouthwork.values())-(final["exterior_end_inertance_energy_J"]-end0)-rad
    return {"kind":kind,"dt_s":dt,"duration_s":duration,"steps":count,
            "initial_support":initial_support,"initialization":"from_rest_external_harmonic" if kind=="forced" else kind,
            "cells":net.np_,"faces":net.nq,"initial_acoustic_energy_J":E0,
            "final_acoustic_energy_J":final["acoustic_energy_J"],
            "internal_loss_J":diss,"radiation_loss_J":rad,"Rayleigh_work_J":work,
            "maximum_energy_ledger_relative":max_energy_residual/energy_scale,
            "maximum_mass_ledger_relative":max_mass_residual/mass_scale,
            "maximum_passive_positive_energy_step_J":max_positive_energy_step,
            "maximum_pressure_perturbation_Pa":pmax,"maximum_volume_flow_m3_s":qmax,
            "maximum_pressure_ratio":pmax/net.root["system"]["ambient"]["p0_Pa"],
            "physical_mouth_pressure_work_ledger_relative":abs(mouth_ledger)/energy_scale,
            **reversals,
            "mean_inlet_acoustic_Q_m3_s":float(np.trapezoid([r["inlet_mouth_Q_out_m3_s"] for r in rows],dx=dt)/duration),
            "mean_tail_acoustic_Q_m3_s":float(np.trapezoid([r["tail_mouth_Q_out_m3_s"] for r in rows],dx=dt)/duration),
            "history_csv":csv_path.name,
            "state_npz":npz_path.name,
            "full_fields_every_timestep":full_fields,
            "wall_seconds":time.perf_counter()-start}


def analytic_verification(system,out):
    gates=system["predeclared_gates"]
    T,rho,c=property_values(system)
    rows=[]
    for n in [25,50,100]:
        L=1.
        area=math.pi*.05**2/4
        dx=L/n
        C=np.full(n,area*dx/(rho*c*c))
        for boundary in ["open_open","closed_open"]:
            # Independently assemble a uniform line with actual half-cell endpoint M.
            pairs=[(j,j+1,rho*dx/area) for j in range(n-1)]
            if boundary=="open_open":
                pairs.append((0,-1,rho*dx/(2*area)))
            pairs.append((n-1,-1,rho*dx/(2*area)))
            B=np.zeros((n,len(pairs)))
            M=[]
            for j,(a,b,m) in enumerate(pairs):
                B[a,j]=-1
                if b>=0:B[b,j]=1
                M.append(m)
            K=(B/np.sqrt(np.asarray(M))[None,:])@(B/np.sqrt(np.asarray(M))[None,:]).T
            K=K/np.sqrt(C)[:,None]/np.sqrt(C)[None,:]
            numerical=math.sqrt(np.linalg.eigvalsh(K)[0])/(2*math.pi)
            analytic=c/(2*L) if boundary=="open_open" else c/(4*L)
            rel=abs(numerical/analytic-1)
            rows.append({"test":"uniform_tube_eigenfrequency","boundary":boundary,"cells":n,
                         "numerical_Hz":numerical,"analytic_Hz":analytic,"relative_error":rel,
                         "tolerance":gates["analytic_frequency_relative"],"pass":rel<=gates["analytic_frequency_relative"]})
    sealed=sealed_uniform_network(1.,.05,40,system)
    rng=np.random.default_rng(20261022)
    z=rng.normal(size=sealed.J.shape[0])*1e-4
    E0=.5*float(z@z)
    m0=sealed.rho*float(np.dot(np.sqrt(sealed.C),z[:sealed.np_]))
    dt=1e-5
    I=sparse.eye(sealed.J.shape[0],format="csc")
    factor=splu(I-dt/2*sealed.J)
    rhs=I+dt/2*sealed.J
    es=[];ms=[]
    for k in range(2000):
        z=factor.solve(rhs@z)
        es.append(abs(.5*float(z@z)/E0-1))
        mass=sealed.rho*float(np.dot(np.sqrt(sealed.C),z[:sealed.np_]))
        ms.append(abs(mass-m0)/max(abs(m0),1e-30))
    rows.append({"test":"sealed_midpoint_energy","relative_error":max(es),
                 "tolerance":gates["sealed_energy_relative"],"pass":max(es)<=gates["sealed_energy_relative"]})
    rows.append({"test":"sealed_linear_mass","relative_error":max(ms),
                 "tolerance":gates["closed_mass_relative"],"pass":max(ms)<=gates["closed_mass_relative"]})
    skew=sealed.J+sealed.J.T
    skew_max=0. if skew.nnz==0 else float(np.max(np.abs(skew.data)))
    rows.append({"test":"sealed_skew_symmetry","maximum_absolute":skew_max,"pass":skew_max<1e-10})
    write_json(Path(out)/"analytic_verification.json",{"tests":rows,"all_pass":all(r["pass"] for r in rows),
                     "scope":"Numerical/mathematical verification only, not physical validation"})
    return rows


def serial_modes(mode):
    return {k:v for k,v in mode.items() if not isinstance(v,np.ndarray)}


def mesh_packet(net):
    return {"cells":[{"id":i,**cell} for i,cell in enumerate(net.cells)],
            "faces":[{"id":i,**e} for i,e in enumerate(net.edges)],
            "inlet_boundary":net.inlet_boundary,"temperature_K":net.temperature,
            "rho_kg_m3":net.rho,"sound_speed_m_s":net.c,
            "connected_components":int(sparse.csgraph.connected_components((abs(net.B)@abs(net.B).T).tocsr(),directed=False)[0]),
            "chamber_volume_m3":sum(net.cells[i]["volume_m3"] for i in net.chamber),
            "Q_sign":"All inlet and tail branch faces point from chamber toward their mouth; chamber internal direction inlet to tail",
            "pressure":"small-signal static perturbation about frozen absolute p0, not total pressure",
            "flow":"zero-mean acoustic volume flow, not bulk mean gas transport"}


def phase_difference(a,b):
    return abs((a-b+180)%360-180)


def interface_packet(root,name,boundary,net,input_hash):
    # Source baseline is a reconstructed proxy, so coordinates are explicitly a
    # reference mapping, not certification of a connected original fluid body.
    key="minimum_change" if name=="baseline_proxy" else name
    geom=root["geometry"]["variants"][key]
    chamber=geom["chamber"]
    vl=root["engine_kind"]=="valveless"
    y,z=chamber["y_m"],chamber["z_m"]
    inlet_x=chamber["x1_m"] if vl else chamber["x0_m"]
    tail_x=chamber["x0_m"] if vl else chamber["x1_m"]
    planes={
        "inlet_chamber_junction":{"xyz_m":[inlet_x,y,z],"normal_from_chamber":[1 if vl else -1,0,0],"p_column":"inlet_chamber_p_prime_Pa","Q_column":"inlet_junction_Q_out_m3_s"},
        "tail_chamber_junction":{"xyz_m":[tail_x,y,z],"normal_from_chamber":[-1 if vl else 1,0,0],"p_column":"tail_chamber_p_prime_Pa","Q_column":"tail_junction_Q_out_m3_s"},
        "inlet_mouth":{"xyz_m":[geom["inlet"]["mouth_x_m"],y,z],"normal_outward":[1 if vl else -1,0,0],"p_column":"inlet_mouth_p_prime_Pa","Q_column":"inlet_mouth_Q_out_m3_s","status":"not_connected_in_closed_alternative" if boundary=="closed" else "active"},
        "tail_mouth":{"xyz_m":[geom["tail"]["mouth_x_m"],geom["tail"]["y_m"],geom["tail"]["z_m"]],"normal_outward":[1,0,0],"p_column":"tail_mouth_p_prime_Pa","Q_column":"tail_mouth_Q_out_m3_s"}}
    if not vl and name!="baseline_proxy" and boundary=="fixed_open":
        layout=root["valve"]["cad_layout_m"]
        center=layout["seat_center_x"];thick=layout["seat_thickness"]
        for side,xx in [("upstream",center-thick/2),("downstream",center+thick/2)]:
            planes[f"valve_{side}"]={"xyz_m":[xx,layout["axis_y"],layout["axis_z"]],
                "p_column":f"valve_{side}_p_prime_Pa","absolute_p_column":f"valve_{side}_absolute_p_Pa",
                "T_column":f"valve_{side}_T_K","status":"fixed_open_area_equivalent_bank_snapshot_not_moving_reed_state"}
    if not vl and boundary=="closed":
        layout=root["valve"]["cad_layout_m"]
        planes["closed_reed_seat_downstream"]={"xyz_m":[layout["seat_downstream_x"],layout["axis_y"],layout["axis_z"]],
            "normal_out_of_model":[-1,0,0],"p_column":"valve_downstream_p_prime_Pa",
            "absolute_p_column":"valve_downstream_absolute_p_Pa","T_column":"valve_downstream_T_K",
            "boundary_volume_flow_m3_s":0.,"status":"rigid_physical_seat_with_downstream_pocket_retained_no_reed_motion"}
    return {"candidate":name,"boundary":boundary,"parameters_sha256":input_hash,
            "engine_kind":root["engine_kind"],"planes":planes,
            "coordinate_status":"proxy_reference_mapping_from_minimum_change_not_literal_source" if name=="baseline_proxy" else "shared_CAD_coordinate_mapping",
            "pressure_basis":"static perturbation relative absolute ambient, SI Pa",
            "temperature_basis":"uniform prescribed reference gas temperature; no solved entropy/temperature field",
            "volume_flow_basis":"acoustic signed m3/s; positive outward from chamber",
            "mass_flow_basis":"rho0 times Qprime, no mean engine transport",
            "closed_boundary":"rigid closure at physical seat downstream plane; retains 19.25mm downstream pocket, omits port/upstream inlet" if boundary=="closed" else None,
            "baseline_closed_seat_origin":"frozen minimum-change physical-seat proxy; original source has no actual reed seat" if boundary=="closed" and name=="baseline_proxy" else None,
            "two_way_reed_coupling":False,"thrust_or_self_running_validated":False}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--parameters",required=True)
    ap.add_argument("--out",required=True)
    ap.add_argument("--verify-only",action="store_true")
    args=ap.parse_args()
    parameters=Path(args.parameters).resolve()
    out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    root=json.loads(parameters.read_text(encoding="utf-8"))
    sys_=root["system"]
    write_json(out/"inputs_snapshot.json",root)
    write_json(out/"run_manifest.json",{"parameters_path":str(parameters),"parameters_sha256":sha256(parameters),
               "solver_sha256":sha256(__file__),"python":sys.version,"numpy":np.__version__,
               "scipy":scipy.__version__,"command":sys.argv,"epoch_start":time.time(),
               "status":"RUNNING","scope":"passive linear acoustic graph; no thrust or reacting CFD"})
    checks=analytic_verification(sys_,out)
    if not all(r["pass"] for r in checks):
        write_json(out/"failures.json",{"stage":"analytic_verification","tests":checks})
        raise SystemExit("Predeclared analytic gates failed; candidate calculations not started")
    if args.verify_only:
        print(json.dumps({"analytic_all_pass":True}))
        return
    candidates=root["candidates"]
    dxs=sys_["transient"]["dx_m"]
    dts=sys_["transient"]["dt_s"]
    nominal_dx=dxs[1]
    nominal_dt=dts[1]
    duration=sys_["transient"]["duration_s"]
    alternatives=(sys_["boundary"]["inlet_alternatives_valved"]
                  if root["engine_kind"]=="valved" else ["fixed_open"])
    case_results=[];sensitivities=[];refinements=[];rayleigh=[];forced_frequency=[];reflection=[];failed=[]
    for name,geometry in candidates.items():
        for boundary in alternatives:
            case=f"{name}__{boundary}"
            print("START",case,flush=True)
            net=build_network(root,geometry,nominal_dx,boundary)
            mode=eigen_data(net)
            _,transfer=harmonic_response(net,sys_["boundary"]["radiation_reference_frequency_Hz"])
            write_json(out/f"{case}__mesh.json",mesh_packet(net))
            write_json(out/f"{case}__interfaces.json",interface_packet(root,name,boundary,net,sha256(parameters)))
            np.savez_compressed(out/f"{case}__fundamental_mode.npz",pressure_Pa=mode["pressure_mode_Pa"],
                                Q_real_m3_s=mode["flow_mode_m3_s"].real,Q_imag_m3_s=mode["flow_mode_m3_s"].imag)
            run=run_transient(net,nominal_dt,duration,out/case,mode=mode)
            gate_energy=run["maximum_energy_ledger_relative"]<=sys_["predeclared_gates"]["passive_energy_relative"]
            gate_mass=run["maximum_mass_ledger_relative"]<=sys_["predeclared_gates"]["mass_ledger_relative"]
            result={"candidate":name,"boundary":boundary,"input_sha256":sha256(parameters),
                    "temperature_K":net.temperature,"rho_kg_m3":net.rho,"c_m_s":net.c,
                    **serial_modes(mode),**transfer,**run,
                    "energy_ledger_pass":gate_energy,"mass_ledger_pass":gate_mass,
                    "model_adequacy":"INSUFFICIENT_FOR_OPERATING_ENGINE",
                    "self_running_validated":False,"thrust_calculated":False}
            for branch,eidx in net.mouth_edges.items():
                e=net.edges[eidx]
                radius=net.cells[e["source"]]["radius_right_m"]
                area=math.pi*radius**2
                for f in [mode["fundamental_Hz"],sys_["boundary"]["radiation_reference_frequency_Hz"]]:
                    Z=e["radiation_resistance"]+2j*math.pi*f*e["end_inertance"]
                    Zc=net.rho*net.c/area
                    refl=(Z-Zc)/(Z+Zc)
                    reflection.append({"case":case,"mouth":branch,"frequency_Hz":f,
                        "ka":2*math.pi*f*radius/net.c,"reflection_pressure_magnitude":float(abs(refl)),
                        "reflection_pressure_phase_deg":float(np.angle(refl,deg=True)),
                        "absorbed_energy_fraction":float(1-abs(refl)**2),
                        "termination_R_Pa_s_m3":e["radiation_resistance"],"termination_M_Pa_s2_m3":e["end_inertance"],
                        "boundary_type":"open_low_ka_surrogate"})
            if boundary=="closed":
                reflection.append({"case":case,"mouth":"closed_reed_seat","frequency_Hz":mode["fundamental_Hz"],
                    "ka":None,"reflection_pressure_magnitude":1.,"reflection_pressure_phase_deg":0.,
                    "absorbed_energy_fraction":0.,"termination_R_Pa_s_m3":None,"termination_M_Pa_s2_m3":None,
                    "boundary_type":"rigid_infinite_impedance_zero_flow"})
            for ratio in sys_["forced_heat_release"]["frequency_ratio_to_passive_fundamental"]:
                f=ratio*mode["fundamental_Hz"]
                zz,hh=harmonic_response(net,f,sys_["forced_heat_release"]["amplitude_W"])
                power=.5*float(np.real(np.vdot(zz,net.heat_vector*sys_["forced_heat_release"]["amplitude_W"])))
                qh=zz[net.np_:]/np.sqrt(net.M)
                loss_avg=.5*float(np.dot(net.R,np.abs(qh)**2))
                forced_frequency.append({"case":case,"ratio":ratio,**hh,"Rayleigh_average_W":power,
                        "loss_average_W":loss_avg,"work_per_cycle_J":power/f,
                        "status":"external_harmonic_resolvent_no_flame_feedback"})
            case_results.append(result)
            if not(gate_energy and gate_mass):failed.append({"case":case,"stage":"main_ledger","energy_pass":gate_energy,"mass_pass":gate_mass})
            # Spatial and temporal studies keep the other discretization fixed.
            grid=[]
            for dx in dxs:
                nn=net if dx==nominal_dx else build_network(root,geometry,dx,boundary)
                mm=mode if dx==nominal_dx else eigen_data(nn)
                _,hh=harmonic_response(nn,sys_["boundary"]["radiation_reference_frequency_Hz"])
                grid_prefix=f"{case}__dx_{int(round(dx*1e6))}um"
                write_json(out/f"{grid_prefix}__mesh.json",mesh_packet(nn))
                rr=run if dx==nominal_dx else run_transient(nn,nominal_dt,duration,out/grid_prefix,full_fields=False)
                grid.append({"case":case,"study":"space","dx_m":dx,"dt_s":nominal_dt,
                             "fundamental_Hz":mm["fundamental_Hz"],"phase_deg":hh["tail_over_inlet_phase_deg"],
                             "energy_ledger_relative":rr["maximum_energy_ledger_relative"],
                             "mass_ledger_relative":rr["maximum_mass_ledger_relative"],
                             "history_csv":rr["history_csv"],"state_npz":rr["state_npz"]})
            fshift=abs(grid[-1]["fundamental_Hz"]/grid[-2]["fundamental_Hz"]-1)
            pshift=phase_difference(grid[-1]["phase_deg"],grid[-2]["phase_deg"])
            grid_pass=fshift<=sys_["predeclared_gates"]["grid_fundamental_relative"] and pshift<=sys_["predeclared_gates"]["grid_phase_deg"]
            result["spatial_refinement"]={"fundamental_relative_shift":fshift,"phase_shift_deg":pshift,"pass":grid_pass}
            refinements+=grid
            timerows=[]
            w=2*math.pi*mode["fundamental_Hz"]
            for dt in dts:
                _,hh=harmonic_response(net,sys_["boundary"]["radiation_reference_frequency_Hz"],dt=dt)
                rr=run if dt==nominal_dt else run_transient(net,dt,duration,out/f"{case}__dt_{int(round(dt*1e6))}us",full_fields=False)
                fmid=2/dt*math.atan(w*dt/2)/(2*math.pi)
                timerows.append({"case":case,"study":"time","dx_m":nominal_dx,"dt_s":dt,
                                 "fundamental_Hz":fmid,"phase_deg":hh["tail_over_inlet_phase_deg"],
                                 "energy_ledger_relative":rr["maximum_energy_ledger_relative"],
                                 "mass_ledger_relative":rr["maximum_mass_ledger_relative"],
                                 "history_csv":rr["history_csv"],"state_npz":rr["state_npz"]})
            ft=abs(timerows[-1]["fundamental_Hz"]/timerows[-2]["fundamental_Hz"]-1)
            pt=phase_difference(timerows[-1]["phase_deg"],timerows[-2]["phase_deg"])
            time_pass=ft<=sys_["predeclared_gates"]["time_fundamental_relative"] and pt<=sys_["predeclared_gates"]["time_phase_deg"]
            result["time_refinement"]={"fundamental_relative_shift":ft,"phase_shift_deg":pt,"pass":time_pass}
            refinements+=timerows
            if not grid_pass:failed.append({"case":case,"stage":"spatial_refinement",**result["spatial_refinement"]})
            if not time_pass:failed.append({"case":case,"stage":"time_refinement",**result["time_refinement"]})
            # All uncertainty values are read from the frozen input. No fit is made.
            sweeps=[("uniform_temperature_K",sys_["temperature_sensitivity_K"],"temperature"),
                    ("momentum_decay_rate_s_inv",sys_["loss"]["momentum_decay_rate_s_inv_sensitivity"],"loss_rate"),
                    ("radiation_scale",sys_["boundary"]["radiation_resistance_scale_sensitivity"],"radiation_scale"),
                    ("end_correction_radius_factor",sys_["boundary"]["end_correction_radius_factor_sensitivity"],"end_factor")]
            for label,values,key in sweeps:
                for val in values:
                    sn=build_network(root,geometry,nominal_dx,boundary,**{key:val})
                    sm=eigen_data(sn)
                    _,tr=harmonic_response(sn,sys_["boundary"]["radiation_reference_frequency_Hz"])
                    sensitivities.append({"case":case,"parameter":label,"value":val,
                                          **serial_modes(sm),**tr,
                                          "status":"ONE_AT_A_TIME_CONDITIONAL_NOT_CONFIDENCE_INTERVAL"})
            # Compact prescribed pressure/heat phase study: not feedback closure.
            pmode=mode["pressure_mode_Pa"]
            qmode=mode["flow_mode_m3_s"]
            loss_power=.5*float(np.dot(net.R,np.abs(qmode)**2))
            phaseamp=sys_["forced_heat_release"]["amplitude_W"]
            pamp=sys_["transient"]["initial_chamber_pressure_Pa"]
            beta=(sys_["ambient"]["gamma"]-1)/(sys_["ambient"]["gamma"]*sys_["ambient"]["p0_Pa"])
            for phase in sys_["forced_heat_release"]["phase_deg"]:
                source_power=.5*beta*pamp*phaseamp*math.cos(math.radians(phase))
                denom=.5*beta*pamp*math.cos(math.radians(phase))
                critical=loss_power/denom if denom>1e-15 else None
                rayleigh.append({"case":case,"frequency_Hz":mode["fundamental_Hz"],
                                 "prescribed_chamber_pressure_peak_Pa":pamp,
                                 "prescribed_heat_release_peak_W":phaseamp,"q_relative_to_p_phase_deg":phase,
                                 "Rayleigh_source_average_W":source_power,"passive_mode_loss_average_W":loss_power,
                                 "Rayleigh_work_J_per_cycle":source_power/mode["fundamental_Hz"],
                                 "passive_loss_J_per_cycle":loss_power/mode["fundamental_Hz"],
                                 "threshold_q_peak_W_if_positive_phase":critical,
                                 "status":"PRESCRIBED_MODE_PHASE_DIAGNOSTIC_NO_FLAME_RESPONSE_OR_SELF_RUNNING_PROOF"})
            # Actual forced transient for minimum-change alternatives only.
            if name=="minimum_change":
                dur=sys_["forced_heat_release"]["cycles"]/mode["fundamental_Hz"]
                forced=run_transient(net,nominal_dt,dur,out/f"{case}__forced",kind="forced",mode=mode,full_fields=True)
                forced["small_signal_pressure_ratio_limit"]=sys_["forced_heat_release"]["pressure_ratio_limit"]
                forced["small_signal_pass"]=forced["maximum_pressure_ratio"]<=sys_["forced_heat_release"]["pressure_ratio_limit"]
                forced["energy_ledger_pass"]=forced["maximum_energy_ledger_relative"]<=sys_["predeclared_gates"]["harmonic_energy_ledger_relative"]
                result["forced_transient"]=forced
                if not forced["energy_ledger_pass"]:failed.append({"case":case,"stage":"forced_energy_ledger",**forced})
            # Exact p=ambient mouth alternative for comparison with cold CFD.
            if name=="minimum_change" and boundary=="fixed_open":
                compare_geometry={"network":root["cold_cfd"]["equivalent_network"]}
                cn=build_network(root,compare_geometry,nominal_dx,boundary,loss_rate=0.,radiation_scale=0.,end_factor=0.)
                cdt=root["cold_cfd"]["numerical"]["dt_s"]
                cr=run_transient(cn,cdt,root["cold_cfd"]["end_time_s"],out/f"{case}__ambient_mouth_CFD_comparator",full_fields=True,initial_support="full_straightened_path")
                cdtfine=root["cold_cfd"]["numerical"]["time_refined_dt_s"]
                crfine=run_transient(cn,cdtfine,root["cold_cfd"]["end_time_s"],out/f"{case}__ambient_mouth_CFD_comparator_dt_fine",full_fields=False,initial_support="full_straightened_path")
                cr["time_refined_comparator"]=crfine
                result["cold_CFD_boundary_comparator"]=cr
            write_json(out/"partial_results.json",{"cases":case_results,"failures":failed})
            print("DONE",case,"f_Hz",mode["fundamental_Hz"],"energy_rel",run["maximum_energy_ledger_relative"],flush=True)
    write_json(out/"results.json",{"input_sha256":sha256(parameters),"solver_sha256":sha256(__file__),
                 "analytic_tests":checks,"cases":case_results,"failures":failed,
                 "all_numerical_gates_pass":not failed,
                 "physical_model_validated":False,"self_running_validated":False,"thrust_available":False})
    write_json(out/"sensitivity_results.json",sensitivities)
    # CSV entries have nested lists; expose first mode consistently for independent checks.
    sr=[]
    for row in sensitivities:
        rr=dict(row);rr["frequencies_undamped_Hz"]=json.dumps(rr["frequencies_undamped_Hz"])
        sr.append(rr)
    write_csv(out/"sensitivities.csv",sr)
    write_csv(out/"refinement.csv",refinements)
    write_csv(out/"rayleigh_prescribed_phase.csv",rayleigh)
    write_csv(out/"forced_frequency_sensitivity.csv",forced_frequency)
    write_csv(out/"mouth_reflection.csv",reflection)
    write_json(out/"failures.json",failed)
    summary=[]
    for r in case_results:
        summary.append({"candidate":r["candidate"],"inlet_boundary":r["boundary"],
                        "f_undamped_Hz":r["fundamental_Hz"],"f_damped_Hz":r["damped_fundamental_Hz"],
                        "decay_s_inv":r["modal_decay_s_inv"],"E_initial_J":r["initial_acoustic_energy_J"],
                        "E_final_J":r["final_acoustic_energy_J"],"internal_loss_J":r["internal_loss_J"],
                        "radiation_loss_J":r["radiation_loss_J"],"energy_relative_residual":r["maximum_energy_ledger_relative"],
                        "mass_relative_residual":r["maximum_mass_ledger_relative"],
                        "space_pass":r["spatial_refinement"]["pass"],"time_pass":r["time_refinement"]["pass"]})
    write_csv(out/"case_summary.csv",summary)
    manifest=json.loads((out/"run_manifest.json").read_text())
    manifest.update(status="COMPLETED",epoch_end=time.time(),numerical_gates_pass=not failed)
    write_json(out/"run_manifest.json",manifest)
    print(json.dumps({"cases":len(case_results),"sensitivity_rows":len(sensitivities),"failures":len(failed)}))


if __name__=="__main__":
    main()
