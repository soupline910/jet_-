#!/usr/bin/env python3
"""Numerical equation/branch checks, not experimental component validation."""
import argparse
import json
import math
from pathlib import Path
from integrated_solver import nozzle


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path(__file__).parent/"results/equation_verification.json")
    args=p.parse_args()
    # Independent algebraic reservoir-ratio form, with a purely numerical
    # fixture; these numbers are not engine inputs or selected design points.
    pt,tt,pb,area,cp,r=200000.,500.,150000.,0.001,1005.,287.
    gam=cp/(cp-r);ratio=pb/pt
    expected=area*pt*math.sqrt(2*gam/(r*(gam-1)*tt)*
               (ratio**(2/gam)-ratio**((gam+1)/gam)))
    got=nozzle(pt,tt,pb,area,cp,r)
    rel=abs(got["mdot_kg_s"]-expected)/expected
    deep=nozzle(pt,tt,20000.,area,cp,r)
    shallower=nozzle(pt,tt,50000.,area,cp,r)
    reverse=nozzle(100000.,tt,110000.,area,cp,r)
    expected_choked=area*pt/math.sqrt(tt)*math.sqrt(gam/r)*(2/(gam+1))**((gam+1)/(2*(gam-1)))
    tests={"subsonic_independent_algebra_relative_error":rel,
           "choked_independent_algebra_relative_error":abs(deep["mdot_kg_s"]-expected_choked)/expected_choked,
           "choked_flow_unchanged_below_critical_relative":abs(deep["mdot_kg_s"]-shallower["mdot_kg_s"])/deep["mdot_kg_s"],
           "no_forward_head_returns_zero_flow":reverse["mdot_kg_s"]==0,
           "subsonic_exit_pressure_equals_backpressure":got["p_static_Pa"]==pb,
           "choked_exit_Mach_is_one":deep["Mach"]==1.0,
           "infeasible_positive_area_rejected":False}
    try:
        nozzle(pt,tt,pb,-area,cp,r)
    except RuntimeError:
        tests["infeasible_positive_area_rejected"]=True
    passed=(max(tests[k] for k in tests if k.endswith("relative_error") or k.endswith("relative"))<1e-12
            and all(v for k,v in tests.items() if isinstance(v,bool)))
    result={"schema":"c5.equation_checks.v1","fixture_status":"arbitrary_numerical_benchmark_not_engine_requirement",
            "fixture":{"Pt_Pa":pt,"Tt_K":tt,"backpressure_Pa":pb,"effective_area_m2":area,"cp_J_kg_K":cp,"R_J_kg_K":r},
            "tests":tests,"passed":passed,"physical_validation":False}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    main()
