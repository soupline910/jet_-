#!/usr/bin/env python3
"""Conditional C5 0D/1D matching; no measured maps and no operating release.

Only shared/parameters.json supplies engineering inputs. Component models are
loaded at runtime. All thermodynamic pressures are absolute total pressures
unless a field explicitly says static. Python standard library is sufficient.
"""
from __future__ import annotations
import argparse
import copy
import csv
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
CORE = HERE.parent


class ModelError(RuntimeError):
    pass


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ModelError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def required(d, key):
    if key not in d:
        raise ModelError(f"Required shared input missing: {key}")
    return d[key]


def finite(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def gamma(cp, gas_R):
    if cp <= gas_R or gas_R <= 0:
        raise ModelError("Require cp>R>0")
    return cp / (cp - gas_R)


def nozzle(Pt, Tt, p_back, CdA, cp, gas_R):
    """Isentropic equivalent convergent exit of effective flow area CdA.

    This function also defines the conditional turbine swallowing
    *shape*. In the latter use Pt6 is a total-pressure ratio argument of an
    unknown-map surrogate, not a claim that the turbine is a simple nozzle.
    """
    if min(Pt, Tt, p_back, CdA) <= 0:
        raise ModelError("Nonpositive nozzle/capacity input")
    if Pt <= p_back:
        return dict(mdot_kg_s=0.0, Mach=0.0, velocity_m_s=0.0,
                    p_static_Pa=p_back, T_static_K=Tt, choked=False,
                    branch="no_forward_pressure_head")
    gam = gamma(cp, gas_R)
    critical = ((gam + 1.0) / 2.0) ** (gam / (gam - 1.0))
    pr = Pt / p_back
    choked = pr >= critical
    pe = Pt / critical if choked else p_back
    mach = 1.0 if choked else math.sqrt(2.0 / (gam - 1.0) *
             (pr ** ((gam - 1.0) / gam) - 1.0))
    ts = Tt / (1.0 + 0.5 * (gam - 1.0) * mach * mach)
    vel = mach * math.sqrt(gam * gas_R * ts)
    mdot = CdA * Pt / math.sqrt(Tt) * math.sqrt(gam / gas_R) * mach * (
        1.0 + 0.5 * (gam - 1.0) * mach * mach
    ) ** (-(gam + 1.0) / (2.0 * (gam - 1.0)))
    return dict(mdot_kg_s=mdot, Mach=mach, velocity_m_s=vel,
                p_static_Pa=pe, T_static_K=ts, choked=choked,
                critical_pressure_ratio=critical, branch="choked" if choked else "subsonic")


def bisect(fn, lo, hi, abs_tol, rel_tol, max_iter, logger=None, label="root", residual_only=False):
    flo, fhi = fn(lo), fn(hi)
    if not (finite(flo) and finite(fhi)) or flo * fhi > 0:
        raise ModelError(f"Unbracketed {label}: {lo},{hi},{flo},{fhi}")
    if abs(flo) <= abs_tol:
        return lo
    if abs(fhi) <= abs_tol:
        return hi
    for k in range(max_iter):
        mid = (lo + hi) / 2.0
        fm = fn(mid)
        if not finite(fm):
            raise ModelError(f"Nonfinite residual in {label}")
        if logger is not None:
            logger.append(dict(solver=label, iteration=k, lower=lo, upper=hi,
                               iterate=mid, residual=fm, residual_units="caller_defined"))
        if abs(fm) <= abs_tol or (not residual_only and hi - lo <= rel_tol * max(abs(mid), 1e-12)):
            return mid
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    raise ModelError(f"Maximum iterations reached: {label}")


class CoupledCore:
    def __init__(self, shared, shared_path, component_root=CORE):
        self.shared = shared
        self.shared_path = Path(shared_path).resolve()
        self.system = required(shared, "system")
        self.variants = required(shared, "variants")
        self.p = required(self.system, "properties")
        self.ca = required(self.p, "cp_air_J_kg_K")
        self.cg = required(self.p, "cp_gas_J_kg_K")
        self.R = required(self.p, "R_J_kg_K")
        self.href = required(self.p, "enthalpy_reference_K")
        self.num = required(self.system, "numerics")
        paths = shared.get("component_model_paths", {})
        self.component_paths = {
            "compressor": component_root / paths.get("compressor", "03_compressor/compressor_model.py"),
            "diffuser": component_root / paths.get("diffuser", "04_diffuser/diffuser_model.py"),
            "combustor": component_root / paths.get("combustor", "05_combustor/combustor_model.py"),
        }
        self.b = load_module("c5_compressor", self.component_paths["compressor"])
        self.c = load_module("c5_diffuser", self.component_paths["diffuser"])
        self.d = (load_module("c5_combustor", self.component_paths["combustor"])
                  if self.component_paths["combustor"].exists() else None)
        self.logs = []

    def total_inlet(self):
        a = required(self.system, "ambient")
        pa, ta, vel = (required(a, k) for k in
                       ("pressure_Pa", "temperature_K", "flight_velocity_m_s"))
        tt = ta + vel * vel / (2.0 * self.ca)
        pt0 = pa * (tt / ta) ** (self.ca / self.R)
        pt1 = pt0 * required(self.system, "inlet_total_pressure_recovery")
        return pa, ta, vel, tt, pt0, pt1

    def get_variant(self, variant):
        return copy.deepcopy(required(self.variants, variant))

    def upstream(self, variant, mdot, speed, overrides=None):
        v = self.get_variant(variant)
        for section in ("compressor", "diffuser", "combustor", "nozzle"):
            v.setdefault(section, {}).update((overrides or {}).get(section, {}))
        v["compressor"]["diagnostic_air_viscosity"] = copy.deepcopy(
            required(self.p, "diagnostic_air_viscosity"))
        pa, ta, vel, tt1, pt0, pt1 = self.total_inlet()
        bc = self.b.evaluate(mdot, speed, pt1, tt1, required(v, "compressor"))
        # An out-of-envelope physical solution is not an admissible matching point.
        if bc.get("status") in ("invalid", "outside_model_envelope"):
            raise ModelError("compressor:" + ";".join(map(str, bc.get("reasons", bc.get("limits", [])))))
        scope = bc.get("pressure_scope")
        if scope == "impeller_only":
            if not all(finite(bc.get(k)) for k in ("Pt2_Pa", "Tt2_K", "dh_J_kg_air")):
                raise ModelError("Incomplete impeller-only result")
            dc = self.c.evaluate(mdot, bc["Pt2_Pa"], bc["Tt2_K"], bc,
                                 required(v, "diffuser"))
            if dc.get("status") == "invalid" or dc.get("validity") is False:
                raise ModelError("diffuser:" + str(dc.get("reasons", dc.get("validity"))))
            pt3, tt3 = dc["Pt3_Pa"], dc["Tt3_K"]
        elif scope == "system_with_embedded_losses":
            dc = {"scope": "not_applied_embedded_system_losses", "loss_Pa": None}
            pt3, tt3 = bc["Pt3_Pa"], bc["Tt3_K"]
        else:
            raise ModelError("Explicit compressor pressure_scope is mandatory")
        pt4 = pt3 * v.get("combustor_inlet_total_pressure_recovery", 1.0)
        if pt4 <= pa or tt3 <= 0 or pt3 > bc.get("Pt2_Pa", pt3) * (1 + 1e-9):
            raise ModelError("No admissible downstream pressure / diffuser total-pressure increase")
        dh = bc["dh_J_kg_air"]
        eta_system = tt1 * ((pt3 / pt1) ** (self.R / self.ca) - 1.0) / (tt3 - tt1)
        return dict(variant=v, compressor=bc, diffuser=dc, mdot=mdot, speed=speed,
                    pa=pa, ta=ta, vel=vel, tt0=tt1, pt0=pt0, pt1=pt1,
                    pt3=pt3, tt3=tt3, pt4=pt4, tt4=tt3, dh=dh,
                    compressor_power_W=mdot * dh, eta_system=eta_system)

    def burner(self, up, TIT, mode):
        mdot, pt4, tt4 = up["mdot"], up["pt4"], up["tt4"]
        cfg = copy.deepcopy(self.system.get("burner", {}))
        cfg.update(up["variant"].get("combustor", {}))
        if "geometry" not in cfg and "combustor" in up["variant"].get("geometry", {}):
            cfg["geometry"] = up["variant"]["geometry"]["combustor"]
        cfg["properties"] = {"cp_air_J_kgK": self.ca, "cp_gas_J_kgK": self.cg,
                             "R_J_kgK": self.R}
        # Bypass cooling leaves S3 and rejoins downstream of the turbine. It is
        # distinct from liner-cooling air, which D mixes before station S5.
        bypass_frac = required(self.system, "turbine_bypass_cooling_fraction_compressor_air")
        if not 0 <= bypass_frac < 1:
            raise ModelError("Invalid cooling bypass fraction")
        bypass = mdot * bypass_frac
        m4 = mdot - bypass
        cold = mode == "cold_external_drive"
        if cold:
            TIT = tt4
        if not cold and (TIT is None or TIT <= tt4):
            raise ModelError("Hot TIT must exceed combustor inlet total temperature")
        if self.d is None:
            raise ModelError("Branch requires the frozen D combustor module")
        if not math.isclose(self.d.TREF,self.href,abs_tol=1e-12):
            raise ModelError("D and system enthalpy reference mismatch")
        dr = self.d.evaluate(m4, pt4, tt4, TIT, cfg, cold=cold)
        if dr.get("status") == "invalid":
            raise ModelError("combustor:" + str(dr.get("reasons", dr)))
        mf = dr.get("fuel_kg_s", dr.get("fuel_mass_flow_kg_s"))
        mh = dr.get("hot_mdot_kg_s", dr.get("hot_gas_mass_flow_kg_s"))
        pt5 = dr.get("Pt5_Pa")
        if not all(finite(x) for x in (mf, mh, pt5)) or mf < 0 or min(mh, pt5) <= 0:
            raise ModelError("Incomplete or nonphysical D burner result")
        # Derive measured ledger residual rather than overwrite D's hot flow.
        leak = m4 + mf - mh
        combair = m4 - leak
        q = dr["energy_balance"]["external_heat_loss_W"]
        eta_b = required(cfg,"eta_combustion")
        lhv = required(required(cfg,"fuel"),"LHV_J_kg")
        cph = self.ca if cold else self.cg
        eb = combair * self.ca * (tt4-self.href) + mf*eta_b*lhv - mh*cph*(TIT-self.href) - q
        return dict(Pt5_Pa=pt5, Tt5_K=TIT, fuel_kg_s=mf,
                    hot_mdot_kg_s=mh, leak_mdot_kg_s=leak,
                    bypass_mdot_kg_s=bypass, cp_hot=cph,
                    loss_fraction=dr.get("loss_fraction", (pt4-pt5)/pt4),
                    heat_loss_W=q, burner_energy_residual_W=eb,
                    released_chemical_W=mf*eta_b*lhv,
                    fuel_LHV_input_W=dr["energy_balance"]["fuel_LHV_input_W"],
                    unreleased_chemical_W=dr["energy_balance"]["unreleased_chemical_W"],
                    component_compatible=dr["admissible"],
                    air_split=dr.get("air_split", {}), component_result=dr,
                    model_source="D combustor model")

    def downstream(self, up, burn, Pt6_core, tcfg, ncfg):
        pt5, tt5, cp = burn["Pt5_Pa"], burn["Tt5_K"], burn["cp_hot"]
        mh, mc = burn["hot_mdot_kg_s"], burn["bypass_mdot_kg_s"]
        if mc > 0 and "cooling_mix_total_pressure_recovery" not in tcfg:
            raise ModelError("Nonzero turbine-bypass cooling requires explicit mixing-pressure recovery")
        eta = required(tcfg, "eta_tt_assumed")
        nref = required(tcfg, "N_ref_rpm")
        eta = eta * (1.0 - tcfg.get("eta_speed_coefficient", 0.0) *
                      (up["speed"] / nref - 1.0) ** 2)
        if not 0 <= eta <= 1 or not 0 < Pt6_core < pt5:
            raise ModelError("Invalid turbine efficiency or expansion")
        tt6core = tt5 * (1.0 - eta * (1.0 - (Pt6_core / pt5) ** (self.R / cp)))
        # Perfect adiabatic mixing at common total-pressure approximation.
        # Unknown mixing total-pressure loss is an explicit additional recovery.
        mixed_m = mh + mc
        cp_mix = (mh * cp + mc * self.ca) / mixed_m
        hmixed = mh * cp * (tt6core-self.href) + mc*self.ca*(up["tt4"]-self.href)
        tt6 = self.href + hmixed / (mixed_m*cp_mix)
        pt6 = Pt6_core * tcfg.get("cooling_mix_total_pressure_recovery", 1.0)
        pt7 = pt6 * required(self.system, "exhaust_total_pressure_recovery")
        area = required(ncfg, "exit_area_m2")
        cd = required(ncfg, "discharge_coefficient")
        noz = nozzle(pt7, tt6, up["pa"], area*cd, cp_mix, self.R)
        # This capacity curve is conditional and has no calibrated N dependence.
        ae = required(tcfg, "effective_CdA_m2") * (1.0 +
             tcfg.get("capacity_speed_coefficient", 0.0) * (up["speed"] / nref-1.0))
        capacity = nozzle(pt5, tt5, Pt6_core, ae, cp, self.R)
        turbine_gas_W = mh * cp * (tt5-tt6core)
        turbine_shaft_W = turbine_gas_W * required(self.system, "mechanical_efficiency")
        aux = required(self.system, "shaft_aux_power_W")
        external = up["compressor_power_W"] + aux - turbine_shaft_W
        # Cd is an equivalent effective-area scale, not an extra velocity
        # efficiency. All exit fluxes and pressure thrust use that same area.
        effective_area = area*cd
        pressure_thrust = (noz["p_static_Pa"]-up["pa"])*effective_area
        gross = mixed_m*noz["velocity_m_s"]
        net = gross-up["mdot"]*up["vel"]+pressure_thrust
        omega=up["speed"]*2*math.pi/60.0
        return dict(Pt6_core_Pa=Pt6_core, Tt6_core_K=tt6core,
                    Pt6_Pa=pt6, Tt6_K=tt6, Pt7_Pa=pt7, cp_mix=cp_mix,
                    nozzle_mdot_required_kg_s=mixed_m, nozzle=noz,
                    nozzle_geometric_area_m2=area,nozzle_effective_exit_area_m2=effective_area,
                    turbine_capacity=capacity, turbine_effective_CdA_m2=ae,
                    turbine_eta_tt=eta, turbine_gas_power_W=turbine_gas_W,
                    turbine_actual_N_rpm=up["speed"],
                    turbine_corrected_N_rpm=up["speed"]/math.sqrt(tt5/self.system["ambient"]["temperature_K"]),
                    turbine_map_status="unknown_no_fixed_N_measured_flow_or_efficiency_map",
                    turbine_shaft_power_W=turbine_shaft_W,
                    mechanical_loss_W=turbine_gas_W-turbine_shaft_W,
                    shaft_aux_power_W=aux, external_shaft_required_W=external,
                    turbine_shaft_torque_N_m=turbine_shaft_W/omega,
                    compressor_shaft_torque_N_m=up["compressor_power_W"]/omega,
                    external_shaft_torque_required_N_m=external/omega,
                    gross_momentum_thrust_N=gross, pressure_thrust_N=pressure_thrust,
                    ram_drag_N=up["mdot"]*up["vel"], conditional_net_thrust_N=net)

    def at_flow(self, variant, speed, TIT, mode, mdot, overrides=None, keep_inner=False):
        up = self.upstream(variant, mdot, speed, overrides)
        burn = self.burner(up, TIT, mode)
        tc = copy.deepcopy(required(self.system, "turbine"))
        nc = copy.deepcopy(required(self.system, "nozzle"))
        nc.update(required(up["variant"], "nozzle"))
        if "exit_area_m2" not in nc and "exit_diameter_m" in nc:
            nc["exit_area_m2"] = math.pi * nc["exit_diameter_m"]**2 / 4.0
        overrides = overrides or {}
        tc.update(overrides.get("turbine", {}))
        nc.update(overrides.get("nozzle", {}))
        pt5 = burn["Pt5_Pa"]
        recovery = required(self.system, "exhaust_total_pressure_recovery") * tc.get("cooling_mix_total_pressure_recovery", 1.0)
        lo = up["pa"] / recovery * (1+1e-10)
        hi = pt5 * (1-1e-10)
        if lo >= hi:
            raise ModelError("No forward ambient-discharge pressure interval")
        target = burn["hot_mdot_kg_s"] + burn["bypass_mdot_kg_s"]
        def f_pressure(p6):
            return self.downstream(up,burn,p6,tc,nc)["nozzle"]["mdot_kg_s"]-target
        if f_pressure(hi) < 0:
            raise ModelError("Nozzle capacity insufficient below turbine inlet total pressure")
        innerlog = [] if keep_inner else None
        p6 = bisect(f_pressure,lo,hi,target*self.num["capacity_relative_tolerance"]*0.05,
                    self.num["pressure_relative_tolerance"]*0.05,
                    self.num["maximum_root_iterations"],innerlog,"Pt6_nozzle",residual_only=True)
        down = self.downstream(up,burn,p6,tc,nc)
        residual = down["turbine_capacity"]["mdot_kg_s"]-burn["hot_mdot_kg_s"]
        return dict(up=up,burner=burn,down=down,flow_residual_kg_s=residual,
                    inner_iterations=innerlog or [],mode=mode,TIT_K=burn["Tt5_K"])

    def match_flow(self, variant, speed, TIT, mode, overrides=None, record=True):
        cfg = required(self.system,"exploration")
        low, high = required(cfg,"mdot_search_bounds_kg_s")
        count = required(self.num,"root_flow_scan_points")
        scan, valid = [], []
        for i in range(count):
            mdot = low*(high/low)**(i/(count-1))
            try:
                point = self.at_flow(variant,speed,TIT,mode,mdot,overrides)
                residual = point["flow_residual_kg_s"]
                valid.append((i,mdot,residual))
                scan.append(dict(mdot_air_kg_s=mdot,residual_kg_s=residual,status="evaluated"))
            except (ModelError,ValueError,ZeroDivisionError,OverflowError) as e:
                scan.append(dict(mdot_air_kg_s=mdot,residual_kg_s=None,status="excluded",reason=str(e)))
        brackets = []
        for a,b in zip(valid,valid[1:]):
            if b[0] == a[0]+1 and a[2]*b[2] <= 0:
                brackets.append((a[1],b[1]))
        roots = []
        for lo,hi in brackets:
            outlog = []
            def fn(m):
                return self.at_flow(variant,speed,TIT,mode,m,overrides)["flow_residual_kg_s"]
            mass_abs_tol = max(lo,1e-3)*self.num["capacity_relative_tolerance"]*0.02
            root = bisect(fn,lo,hi,mass_abs_tol,1e-9,self.num["maximum_root_iterations"],outlog,"mdot_capacity")
            point = self.at_flow(variant,speed,TIT,mode,root,overrides,keep_inner=record)
            point["outer_iterations"] = outlog
            point["scan"] = scan if record else []
            point["bracket_kg_s"] = [lo,hi]
            roots.append(point)
        return dict(status="conditional_matched" if roots else "no_admissible_root_in_declared_domain",
                    roots=roots,scan=scan if record else [],
                    root_count=len(roots), variant=variant,N_rpm=speed,mode=mode,
                    commanded_TIT_K=TIT,overrides=overrides or {})

    def hot_equilibrium(self,variant,speed,overrides=None):
        low,high = self.system["exploration"]["hot_TIT_bounds_K"]
        count = self.num["hot_temperature_scan_points"]
        scan, valid = [], []
        for i in range(count):
            tit=low+(high-low)*i/(count-1)
            match=self.match_flow(variant,speed,tit,"hot_conditional",overrides,record=False)
            if len(match["roots"]) == 1:
                ext=match["roots"][0]["down"]["external_shaft_required_W"]
                valid.append((i,tit,ext))
                scan.append(dict(TIT_K=tit,external_shaft_required_W=ext,status="unique_flow_root"))
            else:
                scan.append(dict(TIT_K=tit,external_shaft_required_W=None,status=match["status"],root_count=len(match["roots"])))
        roots=[]
        for a,b in zip(valid,valid[1:]):
            if b[0]!=a[0]+1 or a[2]*b[2]>0:
                continue
            tlog=[]
            def fn(t):
                result=self.match_flow(variant,speed,t,"hot_conditional",overrides,record=False)
                if len(result["roots"])!=1:
                    raise ModelError("Ambiguous or absent flow root during TIT closure")
                return result["roots"][0]["down"]["external_shaft_required_W"]
            tr=bisect(fn,a[1],b[1],0.005,1e-9,self.num["maximum_root_iterations"],tlog,"TIT_shaft")
            p=self.match_flow(variant,speed,tr,"hot_conditional",overrides,record=True)["roots"][0]
            p["temperature_iterations"]=tlog
            p["temperature_scan"]=scan
            p["mode"]="hot_conditional_zero_external_shaft"
            roots.append(p)
        return dict(status="conditional_zero_shaft_root" if roots else "no_zero_shaft_root_in_declared_TIT_domain",
                    roots=roots,temperature_scan=scan,variant=variant,N_rpm=speed,
                    mode="hot_conditional_zero_external_shaft",overrides=overrides or {})

    def finalize(self,point,case_id):
        u,b,d=point["up"],point["burner"],point["down"]
        m,mf,mh,mc,ml = (u["mdot"],b["fuel_kg_s"],b["hot_mdot_kg_s"],
                          b["bypass_mdot_kg_s"],b["leak_mdot_kg_s"])
        outmass=mh+mc
        mass_res=m+mf-outmass-ml
        # Independently evaluate component enthalpy fluxes from saved stations.
        comp_res=m*self.ca*(u["tt3"]-u["tt0"])-u["compressor_power_W"]
        turb_res=mh*b["cp_hot"]*(b["Tt5_K"]-d["Tt6_core_K"])-d["turbine_gas_power_W"]
        mix_res=(mh*b["cp_hot"]*(d["Tt6_core_K"]-self.href)+mc*self.ca*(u["tt4"]-self.href)
                 -outmass*d["cp_mix"]*(d["Tt6_K"]-self.href))
        nozzle_res=outmass*(d["cp_mix"]*(d["Tt6_K"]-self.href)
                     -d["cp_mix"]*(d["nozzle"]["T_static_K"]-self.href)
                     -0.5*d["nozzle"]["velocity_m_s"]**2)
        cap_t=point["flow_residual_kg_s"]/mh
        cap_n=(d["nozzle"]["mdot_kg_s"]-outmass)/outmass
        gam_exit=gamma(d["cp_mix"],self.R)
        reconstructed_pt=d["nozzle"]["p_static_Pa"]*(1+0.5*(gam_exit-1)*d["nozzle"]["Mach"]**2)**(gam_exit/(gam_exit-1))
        pressure_res=(reconstructed_pt-d["Pt7_Pa"])/d["Pt7_Pa"]
        e_scale=max(u["compressor_power_W"],d["turbine_gas_power_W"],1.0)
        shaft_res=d["turbine_shaft_power_W"]+d["external_shaft_required_W"]-u["compressor_power_W"]-d["shaft_aux_power_W"]
        overall_in=m*self.ca*(u["tt0"]-self.href)+b["fuel_LHV_input_W"]+d["external_shaft_required_W"]
        exit_h=outmass*(d["cp_mix"]*(d["nozzle"]["T_static_K"]-self.href)+
                       0.5*d["nozzle"]["velocity_m_s"]**2)
        overall_out=(exit_h+ml*self.ca*(u["tt4"]-self.href)+b["heat_loss_W"]+
                     b["unreleased_chemical_W"]+d["mechanical_loss_W"]+d["shaft_aux_power_W"])
        overall_res=overall_in-overall_out
        checks={"mass_relative":abs(mass_res)/max(m+mf,1e-12),
                "compressor_energy_relative":abs(comp_res)/e_scale,
                "burner_energy_relative":abs(b["burner_energy_residual_W"])/max(e_scale,b["released_chemical_W"],1),
                "turbine_energy_relative":abs(turb_res)/e_scale,
                "mixing_energy_relative":abs(mix_res)/e_scale,
                "nozzle_energy_relative":abs(nozzle_res)/e_scale,
                "overall_energy_relative":abs(overall_res)/max(abs(overall_in),e_scale,1),
                "turbine_capacity_relative":abs(cap_t),"nozzle_capacity_relative":abs(cap_n),
                "pressure_reconstruction_relative":abs(pressure_res),
                "shaft_bookkeeping_relative":abs(shaft_res)/e_scale,
                "zero_external_shaft_relative":abs(d["external_shaft_required_W"])/max(u["compressor_power_W"]+d["shaft_aux_power_W"],1)}
        gates={"mass_pass":checks["mass_relative"]<=self.num["mass_relative_tolerance"],
               "energy_pass":max(checks[k] for k in checks if "energy_relative" in k)<=self.num["energy_relative_tolerance"],
               "capacity_pass":max(abs(cap_t),abs(cap_n))<=self.num["capacity_relative_tolerance"],
               "pressure_pass":abs(pressure_res)<=self.num["pressure_relative_tolerance"],
               "shaft_bookkeeping_pass":checks["shaft_bookkeeping_relative"]<=self.num["shaft_relative_tolerance"],
               "zero_external_shaft_pass":(checks["zero_external_shaft_relative"]<=self.num["shaft_relative_tolerance"]
                                           if point["mode"]=="hot_conditional_zero_external_shaft" else None),
               "measured_map_validation_pass":False,"mechanical_release_pass":False}
        gates["component_compatibility_pass"]=b["component_compatible"]
        gates["component_model_sufficiency_pass"]=False
        gates["component_model_sufficiency_reasons"]=[
            "unmeasured compressor slip/efficiency and no actual map",
            "uncalibrated diffuser and combustor losses",
            "unknown NGV/turbine capacity and efficiency map at same N",
            "no resolved or tested atomization, flameholding, temperature pattern or hot durability"]
        gates["same_actual_shaft_N_pass"]=math.isclose(u["speed"],d["turbine_actual_N_rpm"],abs_tol=1e-12)
        def st(name,pt,tt,md,cp):
            return dict(case_id=case_id,station_id=name,Pt_Pa=pt,Tt_K=tt,mdot_kg_s=md,
                        enthalpy_flux_W=md*cp*(tt-self.href),cp_J_kg_K=cp,
                        pressure_kind="absolute_total",temperature_kind="absolute_total",frame="stationary_absolute")
        stations=[st("S0",u["pt0"],u["tt0"],m,self.ca),st("S1",u["pt1"],u["tt0"],m,self.ca)]
        if u["compressor"]["pressure_scope"]=="impeller_only":
            stations.append(st("S2",u["compressor"]["Pt2_Pa"],u["compressor"]["Tt2_K"],m,self.ca))
        stations += [st("S3",u["pt3"],u["tt3"],m,self.ca),st("S4",u["pt4"],u["tt4"],m-mc,self.ca),
                     st("S5",b["Pt5_Pa"],b["Tt5_K"],mh,b["cp_hot"]),
                     st("S6",d["Pt6_Pa"],d["Tt6_K"],outmass,d["cp_mix"]),
                     st("S7",d["Pt7_Pa"],d["Tt6_K"],outmass,d["cp_mix"])]
        summary=dict(case_id=case_id,variant=point["variant_name"],mode=point["mode"],N_rpm=u["speed"],
                     mdot_air_kg_s=m,fuel_kg_s=mf,leak_kg_s=ml,bypass_cooling_kg_s=mc,
                     TIT_K=b["Tt5_K"],PR_impeller=u["compressor"].get("PR_impeller"),
                     PR_system=u["pt3"]/u["pt1"],eta_tt_system_derived=u["eta_system"],
                     Pt7_over_ambient=d["Pt7_Pa"]/u["pa"],compressor_power_W=u["compressor_power_W"],
                     turbine_shaft_power_W=d["turbine_shaft_power_W"],
                     external_shaft_required_W=d["external_shaft_required_W"],
                     conditional_net_thrust_N=d["conditional_net_thrust_N"],
                     nozzle_choked=d["nozzle"]["choked"],numerical_pass=all(x for x in
                        (gates["mass_pass"],gates["energy_pass"],gates["capacity_pass"],gates["pressure_pass"],gates["shaft_bookkeeping_pass"])),
                     empirical_validation=False,mechanical_release=False)
        summary["component_compatible"]=b["component_compatible"]
        summary["conditional_feasibility_status"]=("conditional_map_unvalidated" if b["component_compatible"] else
                                                    "INCOMPATIBLE_COMPONENT_NETWORK")
        return dict(summary=summary,stations=stations,checks=checks,gates=gates,
                    balance_residuals=dict(mass_kg_s=mass_res,compressor_energy_W=comp_res,
                        burner_energy_W=b["burner_energy_residual_W"],turbine_energy_W=turb_res,
                        mixing_energy_W=mix_res,nozzle_energy_W=nozzle_res,shaft_W=shaft_res,
                        overall_energy_W=overall_res,overall_energy_input_W=overall_in,
                        overall_energy_output_W=overall_out),
                    raw_point=point)


def write_csv(path, rows):
    if not rows:
        path.write_text("",encoding="utf-8")
        return
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",newline="",encoding="utf-8") as f:
        wr=csv.DictWriter(f,fieldnames=keys)
        wr.writeheader()
        wr.writerows(rows)


def geometry_only_comparison(model):
    cfg=required(model.system,"geometry_only_equal_coefficients")
    rows=[];raw=[]
    for variant in model.variants:
        try:
            # Root-authorized study intervention: compensate the known q-loss
            # so actual eta equals the one shared study target for every shape.
            # This is algebraically identical to removing the flow penalty for
            # this boundary comparison; the engine's frozen coefficients stay
            # unchanged in every integrated matching calculation.
            intervention=copy.deepcopy(cfg)
            vc=model.variants[variant]["compressor"]
            _,_,_,tt1,_,pt1=model.total_inlet()
            theta=tt1/vc["reference_Tt_K"];delta=pt1/vc["reference_Pt_Pa"]
            scale=vc["mdot_ref_kg_s"]*(cfg["N_rpm"]/vc["N_ref_rpm"])*delta/theta
            q=cfg["mdot_air_kg_s"]/scale
            target=cfg["compressor"]["eta_tt_impeller_ref"]
            compensated=target+vc["eta_penalty_quadratic"]*(q-1)**2
            intervention["compressor"]["eta_tt_impeller_ref"]=compensated
            u=model.upstream(variant,cfg["mdot_air_kg_s"],cfg["N_rpm"],intervention)
            b,c=u["compressor"],u["diffuser"]
            row=dict(comparison="geometry_only_equal_coefficients",variant=variant,
                status="conditional_component_boundary_only",N_rpm=u["speed"],mdot_air_kg_s=u["mdot"],
                eta_actual_shared_target=target,eta_ref_compensated_for_study=compensated,
                flow_ratio_q=q,study_intervention="flow_penalty_compensated_actual_eta_equal_to_shared_target",
                slip_input=cfg["compressor"]["slip_factor"],
                eta_tt_impeller_actual=b["eta_tt_impeller"],
                PR_impeller=b["PR_impeller"],PR_system=u["pt3"]/u["pt1"],
                eta_tt_system_derived=u["eta_system"],
                Euler_head_J_kg=u["dh"],compressor_power_W=u["compressor_power_W"],
                Pt2_Pa=b["Pt2_Pa"],Tt2_K=b["Tt2_K"],Pt3_Pa=u["pt3"],
                diffuser_loss_Pa=c["loss_Pa"],diffuser_Cp=c["Cp"],
                exit_radial_velocity_m_s=b["Cr2_m_s"],exit_tangential_velocity_m_s=b["Ctheta2_m_s"],
                actual_system_point=False)
            raw.append(dict(variant=variant,upstream=u,derived_study_overrides=intervention))
        except (ModelError,ValueError) as e:
            row=dict(comparison="geometry_only_equal_coefficients",variant=variant,status="excluded",reason=str(e))
        rows.append(row)
    return dict(inputs=cfg,rows=rows,raw=raw,
                scope="Same imposed compressor-flow boundary, N and declared model coefficients. No independent downstream pressure is imposed; this is not a coupled operating point.")


def run(shared_path, out, quick=False):
    shared_path=Path(shared_path).resolve()
    shared=json.loads(shared_path.read_text())
    model=CoupledCore(shared,shared_path)
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    cases=[];attempts=[];counter=0
    def collect(result):
        nonlocal counter
        attempts.append({k:v for k,v in result.items() if k!="roots"})
        for point in result["roots"]:
            counter+=1
            point["variant_name"]=result["variant"]
            cases.append(model.finalize(point,f"C5A_{counter:04d}"))
    speeds=model.system["exploration"]["N_rpm"]
    variants=list(model.variants)
    for variant in variants:
        variant_speeds=sorted(set(speeds+[model.variants[variant]["compressor"]["N_ref_rpm"]]))
        for speed in variant_speeds:
            collect(model.match_flow(variant,speed,None,"cold_external_drive"))
            for tit in model.system["exploration"]["hot_TIT_fixed_K"]:
                collect(model.match_flow(variant,speed,tit,"hot_conditional"))
            if not quick:
                collect(model.hot_equilibrium(variant,speed))
    geometry_comparison=geometry_only_comparison(model)
    sensitivity=[];sensitivity_cases=[]
    if not quick:
        speed=model.system["turbine"]["N_ref_rpm"]
        tit=model.system["exploration"]["hot_TIT_fixed_K"][-1]
        area_bounds=model.system["turbine"]["effective_CdA_bounds_m2"]
        eta_bounds=model.system["turbine"]["eta_tt_bounds"]
        def sensitivity_point(variant,label,overrides,descriptors=None):
            result=model.match_flow(variant,speed,tit,"hot_conditional",overrides,record=False)
            row=dict(variant=variant,scenario=label,N_rpm=speed,TIT_K=tit,
                     status=result["status"],root_count=len(result["roots"]),
                     overrides_json=json.dumps(overrides,sort_keys=True),**(descriptors or {}))
            if len(result["roots"])==1:
                p=result["roots"][0];p["variant_name"]=variant
                f=model.finalize(p,f"sensitivity_{len(sensitivity_cases)+1:04d}")
                sensitivity_cases.append(f)
                row.update(f["summary"]);row.pop("case_id",None)
            sensitivity.append(row)
        for variant in variants:
            for area in [area_bounds[0],model.system["turbine"]["effective_CdA_m2"],area_bounds[-1]]:
                for eta in [eta_bounds[0],model.system["turbine"]["eta_tt_assumed"],eta_bounds[-1]]:
                    sensitivity_point(variant,"turbine_capacity_eta_corner",
                        {"turbine":{"effective_CdA_m2":area,"eta_tt_assumed":eta}},
                        {"turbine_CdA_m2":area,"turbine_eta_tt":eta})
            vc=model.variants[variant]
            for eta in vc["compressor"]["eta_bounds"]:
                for slip in vc["compressor"]["slip_bounds"]:
                    sensitivity_point(variant,"compressor_eta_slip_corner",
                        {"compressor":{"eta_tt_impeller_ref":eta,"slip_factor":slip}})
            for key in ("Darcy_f","inlet_velocity_COV"):
                for value in vc["diffuser"][key+"_range"]:
                    sensitivity_point(variant,"diffuser_"+key,
                        {"diffuser":{key:value}})
            for value in model.system["burner"]["total_pressure_loss_fraction_bounds"]:
                sensitivity_point(variant,"combustor_total_loss",
                    {"combustor":{"total_pressure_loss_fraction_ref":value}})
            for value in model.system["nozzle"]["discharge_coefficient_bounds"]:
                sensitivity_point(variant,"nozzle_effective_area_coefficient",
                    {"nozzle":{"discharge_coefficient":value}})
    result=dict(schema="c5.integrated_system.results.v1",generated_utc=datetime.now(timezone.utc).isoformat(),
        status="CONDITIONAL_MODELS_NO_MEASURED_MAP_NO_OPERATING_RELEASE",
        shared_input_path=str(shared_path),shared_input_sha256=sha256(shared_path),
        shared_inputs=shared,code_sha256=sha256(__file__),
        component_sha256={k:sha256(p) for k,p in model.component_paths.items() if p.exists()},
        component_paths={k:str(p.resolve()) for k,p in model.component_paths.items()},
        numerical_gates=model.num,cases=cases,attempts=attempts,sensitivities=sensitivity,
        sensitivity_cases=sensitivity_cases,geometry_only_equal_coefficients=geometry_comparison,
        cavity_and_seal_limits={"cavity_geometry_is_conditional_clearance_architecture":True,
            "seal_overboard_fraction_is_assumed_not_cavity_prediction":True,
            "cavity_windage_power_W":None,"cavity_recirculation_resolved":False,
            "cavity_heat_transfer_resolved":False,"actual_seal_leakage_measured_kg_s":None,
            "shaft_aux_power_includes_predicted_cavity_windage":False},
        interpretation_limits=["All compressor/diffuser/combustor/turbine characteristics are conditional until measured.",
        "A bracketed numerical root is not an experimentally validated engine operating point.",
        "Same N is supplied to compressor and turbine; turbine speed dependence is uncalibrated.",
        "No rotor speed or hot temperature is authorized by this calculation.",
        "The conditional rotor-backplate clearance cavity / declared shaft-seal boundary is geometric only. The 2% overboard seal leak is assumed, not predicted from that cavity. Cavity windage, recirculation, heat transfer and actual seal leakage are not modeled.",
        "No current thrust, drag, acceleration, 600 s endurance, mass or cost requirement is imposed.",
        "Turbine swallowing shape uses a conditional total-pressure-ratio equivalent-area curve, not a validated NGV/turbine map.",
        "Leak thrust and cooling-jet reaction are not included; reported net thrust is a core-nozzle conditional value."])
    (out/"results.json").write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    (out/"inputs_snapshot.json").write_text(json.dumps(shared,indent=2,ensure_ascii=False)+"\n")
    write_csv(out/"case_summary.csv",[c["summary"] for c in cases])
    write_csv(out/"station_states.csv",[s for c in cases for s in c["stations"]])
    write_csv(out/"balances.csv",[dict(case_id=c["summary"]["case_id"],**c["balance_residuals"],**c["checks"]) for c in cases])
    write_csv(out/"sensitivities.csv",sensitivity)
    write_csv(out/"geometry_only_equal_coefficients.csv",geometry_comparison["rows"])
    (out/"geometry_only_equal_coefficients.json").write_text(json.dumps(geometry_comparison,indent=2)+"\n")
    logs=[]
    for c in cases:
        p=c["raw_point"]
        for key in ("outer_iterations","inner_iterations","temperature_iterations"):
            logs.extend(dict(case_id=c["summary"]["case_id"],**row) for row in p.get(key,[]))
    write_csv(out/"iteration_log.csv",logs)
    exclusions=[]
    for i,a in enumerate(attempts):
        if a["status"].startswith("no_"):
            exclusions.append(dict(attempt=i,variant=a["variant"],N_rpm=a["N_rpm"],mode=a["mode"],status=a["status"]))
    write_csv(out/"infeasible_branches.csv",exclusions)
    write_csv(out/"incompatible_component_branches.csv",[c["summary"] for c in cases if not c["summary"]["component_compatible"]])
    summary=dict(matched_cases=len(cases),attempts=len(attempts),no_root_attempts=len(exclusions),
                 numerical_failures=[c["summary"]["case_id"] for c in cases if not c["summary"]["numerical_pass"]],
                 measured_map_validation=False,mechanical_release=False,
                 incompatible_component_branches=sum(not c["summary"]["component_compatible"] for c in cases),
                 sensitivity_scenarios=len(sensitivity),sensitivity_matched_cases=len(sensitivity_cases),
                 shared_input_sha256=result["shared_input_sha256"])
    (out/"run_summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters",type=Path,default=CORE/"shared/parameters.json")
    parser.add_argument("--out",type=Path,default=HERE/"results")
    parser.add_argument("--quick",action="store_true",help="Development only: omit shaft TIT root and sensitivities")
    args=parser.parse_args()
    run(args.parameters,args.out,args.quick)


if __name__=="__main__":
    main()
