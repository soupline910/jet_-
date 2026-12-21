#!/usr/bin/env python3
"""Conditional tube barrel/thermal-support arithmetic; SI, no FEM/hot life."""
import argparse,csv,hashlib,json,math,pathlib,platform

def sha(path):return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def table(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    here=pathlib.Path(__file__).resolve().parent.parent
    ap=argparse.ArgumentParser();ap.add_argument('--input',type=pathlib.Path,default=here/'inputs/structure_model.json')
    ap.add_argument('--shared',type=pathlib.Path);ap.add_argument('--out',type=pathlib.Path,default=here/'results');args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);c=json.loads(args.input.read_text());m=c['material'];variant_lengths=[]
    if args.shared:
        shared=json.loads(args.shared.read_text());variants=shared['geometry']['variants'];g=variants['minimum_change']
        sections={s['name']:s for s in c['sections']}
        for name in ['chamber','inlet','tail']:
            s=sections[name];gg=g[name]
            for key in ['inner_radius_m','outer_radius_m']:
                if s[key]!=gg[key]:raise ValueError('shared section geometry mismatch:'+name+key)
            if name=='chamber':length=gg['x1_m']-gg['x0_m']
            elif name=='tail':length=gg['mouth_x_m']-gg['x0_m']
            elif 'x0_m' in gg:length=gg['x1_m']-gg['x0_m']
            else:length=gg['mouth_x_m']-gg['transition_x1_m']
            if abs(s['length_m']-length)>1e-12:raise ValueError('shared section length mismatch:'+name)
        if 'return_bend' in g:
            rb=g['return_bend'];ss=sections['U_return_equivalent_straight_barrel']
            if abs(ss['length_m']-math.pi*rb['centerline_radius_m'])>1e-12:raise ValueError('shared bend length mismatch')
        for variant,gg in variants.items():
            for name in ['chamber','inlet','tail']:
                obj=gg[name]
                if name=='chamber':length=obj['x1_m']-obj['x0_m']
                elif name=='tail':length=obj['mouth_x_m']-obj['x0_m']
                elif 'x0_m' in obj:length=obj['x1_m']-obj['x0_m']
                else:length=obj['mouth_x_m']-obj['transition_x1_m']
                for T,alpha in [(100,m['alpha_mean_20_100C_K_inv']),(400,m['alpha_mean_20_400C_K_inv'])]:
                    variant_lengths.append(dict(variant=variant,section=name,length_m=length,uniform_metal_temperature_C=T,
                        free_growth_m=length*alpha*(T-20),source='authoritative shared.geometry.variants'))
    man=dict(input_sha256=sha(args.input),solver_sha256=sha(__file__),shared_sha256=sha(args.shared) if args.shared else None,
        sources={x.name:sha(x) for x in sorted((here/'sources').glob('*')) if x.is_file()},python=platform.python_version(),
        scope='declared engine topology; straight-barrel closed-form mechanics and axial thermal bar support bound only')
    man['frozen_bundle_sha256']=hashlib.sha256(json.dumps(man,sort_keys=True).encode()).hexdigest()
    pressure=[];thermal=[];supports=[];radialerr=0.;axialerr=0.;forceerr=0.
    for s in c['sections']:
        ri,ro,L=s['inner_radius_m'],s['outer_radius_m'],s['length_m'];wall=ro-ri
        area=math.pi*(ro*ro-ri*ri);mass=area*L*m['rho_kg_m3']
        for p in c['pressure_amplitude_scenarios_Pa']:
            a=p*ri*ri/(ro*ro-ri*ri);b=p*ri*ri*ro*ro/(ro*ro-ri*ri)
            sr_i=a-b/(ri*ri);sr_o=a-b/(ro*ro)
            hoop_i=a+b/(ri*ri);hoopthin=p*ri/wall
            axial=a # only the explicitly assumed closed-end load case
            radialerr=max(radialerr,abs(sr_i+p),abs(sr_o))
            axialerr=max(axialerr,abs(axial*area-p*math.pi*ri*ri)/(p*math.pi*ri*ri))
            vm=math.sqrt(((hoop_i-axial)**2+(axial-sr_i)**2+(sr_i-hoop_i)**2)/2)
            pressure.append(dict(section=s['name'],pressure_amplitude_Pa=p,wall_m=wall,mass_kg=mass,
                hoop_inner_amplitude_Pa=hoop_i,axial_closed_end_amplitude_Pa=axial,radial_inner_amplitude_Pa=sr_i,
                von_mises_closed_end_amplitude_Pa=vm,thin_wall_hoop_Pa=hoopthin,thin_wall_relative_error=abs(hoopthin/hoop_i-1),
                applicability='straight intact barrel only; U-bend ovalization/weld notch/buckling omitted'))
        for T in c['temperature_scenarios_C']:
            if T==100:alpha=m['alpha_mean_20_100C_K_inv'];E=m['E_20C_Pa']
            elif T==400:alpha=m['alpha_mean_20_400C_K_inv'];E=m['E_400C_Pa']
            else:raise ValueError('No extrapolation outside sourced endpoints')
            dT=T-c['reference_temperature_C'];strain=alpha*dT;growth=strain*L
            thermal.append(dict(section=s['name'],uniform_metal_temperature_C=T,alpha_mean_K_inv=alpha,
                free_growth_m=growth,fully_restrained_linear_elastic_stress_Pa=E*strain,
                status='bound only; plasticity relaxation creep gradients and hot fatigue not modeled'))
            for ks in c['support_axial_stiffness_scenarios_N_m']:
                kb=E*area/L;force=growth/(1/kb+1/ks);elastic_shortening=force/kb;slider_displacement=force/ks
                residual=abs(growth-elastic_shortening-slider_displacement)/(growth+1e-30);forceerr=max(forceerr,residual)
                supports.append(dict(section=s['name'],uniform_metal_temperature_C=T,support_stiffness_N_m=ks,
                    axial_thermal_force_N=force,bar_thermal_stress_Pa=force/area,support_displacement_m=slider_displacement,
                    free_growth_m=growth,compatibility_relative_residual=residual,
                    status='series axial bar and support spring, no support geometry or friction validation'))
    table(args.out/'pressure_screen.csv',pressure);table(args.out/'free_expansion.csv',thermal);table(args.out/'support_stiffness_sensitivity.csv',supports)
    tol=c['predeclared_gates'];gates={
        'valve_topology':{'status':'PASS' if c['valve_present']==c.get('expected_valve_present',False) else 'FAIL','meaning':'presence matches declared engine topology'},
        'lame_radial_boundary':{'status':'PASS' if radialerr<=tol['lame_pressure_boundary_absolute_Pa'] else 'FAIL','max_absolute_Pa':radialerr},
        'closed_end_equilibrium':{'status':'PASS' if axialerr<=tol['closed_end_axial_equilibrium_relative_residual'] else 'FAIL','max_relative':axialerr},
        'thermal_bar_compatibility':{'status':'PASS' if forceerr<=tol['thermal_bar_force_relative_residual'] else 'FAIL','max_relative':forceerr},
        'thin_wall_approximation':{'status':'PASS' if max(x['thin_wall_relative_error'] for x in pressure)<=tol['thin_wall_error_flag'] else 'FAIL','max_relative_error':max(x['thin_wall_relative_error'] for x in pressure),'meaning':'fails5% gate, therefore exact Lame values used'},
        'hot_weld_fatigue':{'status':'INSUFFICIENT','reason':tol['hot_weld_fatigue']},
        'support_release':{'status':'INSUFFICIENT','reason':tol['support_release']},
        'pressure_stability_and_bend':{'status':'INSUFFICIENT','reason':'external-pressure ovalization, local bend stress, weld residual stress and geometric imperfections absent'}}
    travel=[]
    for T,alpha in [(100,m['alpha_mean_20_100C_K_inv']),(400,m['alpha_mean_20_400C_K_inv'])]:
        eps=alpha*(T-20)
        item=dict(T_C=T,support_pair_growth_m=c['support']['support_pair_separation_m']*eps,
            fixed_to_exit_growth_m=(c['support']['exit_x_m']-c['support']['fixed_station_x_m'])*eps,
            note='kinematic axial growth projection, not bend flexibility or required total clearance')
        if 'U_bend_centreline_radius_m' in c['support']:item['U_centreline_arc_growth_m']=math.pi*c['support']['U_bend_centreline_radius_m']*eps
        travel.append(item)
    if variant_lengths:table(args.out/'variant_lengths_and_expansion.csv',variant_lengths)
    out=dict(manifest=man,gates=gates,pressure_rows=pressure,thermal_rows=thermal,travel=travel,variant_lengths=variant_lengths,
        caveat='all temperature/pressure scenarios are imposed assumptions, not operating predictions or pressure qualification')
    (args.out/'input_manifest.json').write_text(json.dumps(man,indent=2)+'\n')
    (args.out/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({'manifest':man,'gates':gates,'travel':travel},indent=2))

if __name__=='__main__':main()
