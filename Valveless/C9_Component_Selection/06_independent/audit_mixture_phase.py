"""Independent scalar mixture phase/isentropic-path diagnostic, shared HEOS."""
from __future__ import annotations
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import CoolProp.CoolProp as CP
from independent_math import digest

HERE=Path(__file__).resolve().parent


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/mixture_phase_scalar_diagnostic_r1.json')
    args=ap.parse_args()
    fluid='HEOS::Propane[0.8]&n-Butane[0.2]';T=293.15
    names=['Propane','n-Butane'];z=[.8,.2]
    MW=sum(x*CP.PropsSI('MOLAR_MASS',s) for x,s in zip(z,names))
    cp=sum(x*CP.PropsSI('MOLAR_MASS',s)*CP.PropsSI('CP0MASS','T',T,'P',101325,s)
           for x,s in zip(z,names))/MW
    R=8.31446261815324/MW;g=cp/(cp-R);rc=(2/(g+1))**(g/(g-1))
    rows=[]
    for p in [101325.,301325.,501325.]:
        rho=CP.PropsSI('Dmass','T',T,'P',p,fluid)
        dew=CP.PropsSI('P','T',T,'Q',1,fluid)
        r=max(101325/p,rc);Te=T*r**((g-1)/g);pe=p*r
        dewe=CP.PropsSI('P','T',Te,'Q',1,fluid);path=[]
        for k in range(9):
            tk=T+(Te-T)*k/8;pk=p*(tk/T)**(g/(g-1))
            dk=CP.PropsSI('P','T',tk,'Q',1,fluid)
            path.append({'T_K':tk,'p_Pa':pk,'dew_Pa':dk,'p_over_dew':pk/dk})
        rows.append({'p0_Pa':p,'rho_kg_m3':rho,'Z':CP.PropsSI('Z','T',T,'P',p,fluid),
                     'PhaseSI':CP.PhaseSI('T',T,'P',p,fluid),'upstream_dew_Pa':dew,
                     'nozzle_exit_T_K':Te,'nozzle_exit_P_Pa':pe,'exit_dew_Pa':dewe,
                     'exit_p_over_dew':pe/dewe,'path':path})
    result={'created_utc':datetime.now(timezone.utc).isoformat(),
            'code_sha256':digest(Path(__file__)),
            'method':'Independent scalar exit-Mach/isentropic path, direct HEOS QT dew; shared EOS. PhaseSI enum conflict preserved.',
            'CoolProp_version':CP.get_global_param_string('version'),
            'gamma':g,'R':R,'rows':rows,
            'scope':'These3 declared mathematical scalar paths are below dew. This is not a real-gas nozzle, an actual LPG lot, or all coupled-map phases.',
            'all_sampled_path_p_below_dew':all(pt['p_over_dew']<1 for row in rows for pt in row['path'])}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'paths_below_dew':result['all_sampled_path_p_below_dew'],
                      'max_ratio':max(pt['p_over_dew'] for row in rows for pt in row['path'])}))


if __name__=='__main__':main()
