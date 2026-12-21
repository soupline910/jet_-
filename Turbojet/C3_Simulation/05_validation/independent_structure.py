"""Independent CalculiX deck/FRD parser, reference profiles and load checks."""
from pathlib import Path
import csv
import json
import math
import re


def parse_frd(text):
    fields={};current=None
    for line in text.splitlines():
        if line.startswith(' -4'):
            current=line.split()[1];fields[current]={}
        elif line.startswith(' -3'):current=None
        elif current and line.startswith(' -1'):
            node=int(line[3:13])
            fields[current][node]=[float(line[i:i+12]) for i in range(13,len(line),12) if line[i:i+12].strip()]
    return fields


def parse_deck(text):
    sections=[];current=None
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('**'):continue
        if line.startswith('*'):
            current=[line.upper(),[]];sections.append(current)
        elif current:current[1].append(line)
    nodes={};sets={};element_count=0;etype=None;bound=[];load=None;E=nu=rho=None;thickness=None
    for header,rows in sections:
        if header.startswith('*NODE,') and not header.startswith(('*NODE FILE','*NODE PRINT')):
            for row in rows:
                v=row.split(',');nodes[int(v[0])]=tuple(map(float,v[1:4]))
        elif header.startswith('*ELEMENT,'):
            etype=re.search(r'TYPE=(\w+)',header)[1]
            # Input ID starts each element; C3D20 continuation rows have five entries.
            element_count=sum(len(r.split(','))>5 for r in rows)
        elif header.startswith('*NSET,'):
            name=re.search(r'NSET=(\w+)',header)[1]
            sets[name]=[int(x) for row in rows for x in row.split(',') if x]
        elif header=='*BOUNDARY':bound=rows
        elif header=='*DLOAD':load=rows[0].split(',')
        elif header=='*ELASTIC':E,nu=map(float,rows[0].split(',')[:2])
        elif header=='*DENSITY':rho=float(rows[0].split(',')[0])
        elif header.startswith('*SOLID SECTION') and rows:thickness=float(rows[0].split(',')[0])
    return {'nodes':nodes,'sets':sets,'element_count':element_count,'element_type':etype,'boundaries':bound,'load':load,'E':E,'nu':nu,'rho':rho,'thickness':thickness}


def reference(radius_m,r_m,rho_kg_m3,E_Pa,nu,omega2,inner_m=0):
    # Independent dimensional SI formulation; no team comparison columns used.
    k=rho_kg_m3*omega2/8
    if inner_m:
        sr=(3+nu)*k*(radius_m**2+inner_m**2-r_m**2-inner_m**2*radius_m**2/r_m**2)
        st=k*((3+nu)*(radius_m**2+inner_m**2+inner_m**2*radius_m**2/r_m**2)-(1+3*nu)*r_m**2)
    else:
        sr=(3+nu)*k*(radius_m**2-r_m**2)
        st=k*((3+nu)*radius_m**2-(1+3*nu)*r_m**2)
    ur=r_m*(st-nu*sr)/E_Pa
    return sr/1e6,st/1e6,ur*1000


def first_moments_polygon64(R):
    vertices=[(0.,0.)]+[(R*math.cos(i*math.pi/32),R*math.sin(i*math.pi/32)) for i in range(17)]
    sums=[0.,0.]
    for a,b in zip(vertices,vertices[1:]+vertices[:1]):
        c=a[0]*b[1]-a[1]*b[0]
        sums[0]+=(a[0]+b[0])*c/6
        sums[1]+=(a[1]+b[1])*c/6
    return sums


def audit_case(folder,reader=lambda p:Path(p).read_text()):
    meta=json.loads(reader(folder/'model.json'))
    inp=reader(folder/'model.inp');deck=parse_deck(inp)
    frd=parse_frd(reader(folder/'model.frd'))
    log=reader(folder/'solver.log')
    if not {'DISP','STRESS','FORC'}.issubset(frd):raise ValueError('Missing FRD result fields')
    units=meta['units'];is_SI=units=='m,kg,s,Pa';length_to_m=1. if is_SI else .001
    stress_to_mpa=1e-6 if is_SI else 1.
    E=deck['E'] if is_SI else deck['E']*1e6
    rho=deck['rho'] if is_SI else deck['rho']*1e12
    nu=deck['nu'];omega2=float(deck['load'][2]);axis=list(map(float,deck['load'][-3:]))
    radius=max(math.hypot(*p[:2]) for p in deck['nodes'].values())*length_to_m
    inner=min(math.hypot(*p[:2]) for p in deck['nodes'].values())*length_to_m
    rows=[];diff_csv=0
    compare={int(r['node']):r for r in csv.DictReader(reader(folder/'nodal_results.csv').splitlines())}
    for n,p in deck['nodes'].items():
        if n not in frd['STRESS']:continue
        x,y,z=[v*length_to_m for v in p];r=math.hypot(x,y)
        c,s=(x/r,y/r) if r>1e-12 else (1.,0.)
        ux,uy,uz=[v*length_to_m*1000 for v in frd['DISP'][n][:3]]
        sx,sy,sz,txy,tyz,tzx=[v*stress_to_mpa for v in frd['STRESS'][n][:6]]
        sr=sx*c*c+sy*s*s+2*txy*s*c;st=sx*s*s+sy*c*c-2*txy*s*c
        ur=ux*c+uy*s
        vm=math.sqrt(.5*((sx-sy)**2+(sy-sz)**2+(sz-sx)**2)+3*(txy*txy+tyz*tyz+tzx*tzx))
        ref=reference(radius,r,rho,E,nu,omega2,inner)
        rows.append((r,sr,st,ur,vm,ref))
        csvrow=compare[n]
        diff_csv=max(diff_csv,abs(sr-float(csvrow['sr_MPa'])),abs(st-float(csvrow['st_MPa'])),abs(ur-float(csvrow['ur_mm'])))
    theorycentre=reference(radius,inner,rho,E,nu,omega2,inner)[1]
    rmse=[math.sqrt(sum((r[j+1]-r[5][j])**2 for r in rows)/len(rows)) for j in range(3)]
    rim=[r for r in rows if abs(r[0]-radius)<1e-8]
    centre=[r for r in rows if r[0]<1e-12]
    reaction={}
    if meta['facets']==64:
        moments=first_moments_polygon64(radius/length_to_m)
    elif inner:
        moments=[((radius/length_to_m)**3-(inner/length_to_m)**3)/3]*2
    else:moments=[(radius/length_to_m)**3/3]*2
    thickness=deck['thickness']
    if meta['solid']:thickness=max(p[2] for p in deck['nodes'].values())-min(p[2] for p in deck['nodes'].values())
    for index,name in enumerate(('XZERO','YZERO')):
        observed=sum(frd['FORC'][n][index] for n in deck['sets'][name])
        expected=-deck['rho']*omega2*thickness*moments[index]
        reaction[name]={'observed_N':observed,'expected_N':expected,'relative_error':abs(observed-expected)/abs(expected)}
    return {'name':folder.name,'normal_job_finished':'Job finished' in log,'error_marker':'*ERROR' in log,'input_nodes':len(deck['nodes']),'frd_nodes':len(rows),'input_elements':deck['element_count'],'element_type':deck['element_type'],
      'units':units,'rho_kg_m3':rho,'E_Pa':E,'nu':nu,'outer_radius_m':radius,'inner_radius_m':inner,
      'omega_squared_s-2':omega2,'rpm_from_load':math.sqrt(omega2)*60/(2*math.pi),'omega_squared_relative_error':abs(omega2-(2*math.pi*meta['rpm_sensitivity_only']/60)**2)/omega2,
      'solver_axis':axis,'C1_axis_mapping':'solver z -> C1 x, solver x/y -> C1 y/(z-90), midplane at C1 x146mm' if meta['solid'] else 'independent plane-stress benchmark, not C1 thickness',
      'boundaries':deck['boundaries'],'load_record':deck['load'],'free_outer_rim':not any('RIM' in s for s in deck['boundaries']),
      'maximum_nodal_vm_MPa':max(r[4] for r in rows),'maximum_nodal_hoop_MPa':max(r[2] for r in rows),
      'centre_hoop_mean_MPa':sum(r[2] for r in centre)/len(centre) if centre else None,
      'rim_ur_mean_mm':sum(r[3] for r in rim)/len(rim),'maximum_ur_mm':max(r[3] for r in rows),
      'plane_stress_reference_peak_hoop_MPa':theorycentre,'sr_st_ur_unweighted_RMSE_MPa_MPa_mm':rmse,
      'sr_st_RMSE_relative_to_peak':[rmse[0]/theorycentre,rmse[1]/theorycentre],
      'raw_frd_vs_team_csv_max_abs_numerical_difference':diff_csv,'symmetry_plane_reaction_checks':reaction,
      'reference_comparison_is_exact_model_benchmark':not meta['solid'] and meta['facets']==0 and axis==[0.,0.,1.] and not meta['clamped_outer_rim_regression_only'],
      'material_allowable_rpm':None,'scope':'Numerical linear elastic response only; no material strength, temperature, blades, hub, shaft, bore fit, fatigue or rotor-dynamics qualification'}


def audit_all(root,reader=lambda p:Path(p).read_text()):
    results=[]
    for inp in sorted((root/'03_structure/runs').glob('*/model.inp')):
        folder=inp.parent
        # Regression cases deliberately use zero load, clamping or a different
        # coordinate mapping and are not the Z-axis free-disc reference model.
        if not folder.name.startswith(('verify_','c1_backplate_')):
            continue
        if (folder/'nodal_results.csv').exists() and 'Job finished' in reader(folder/'solver.log'):
            results.append(audit_case(folder,reader))
    return results


def audit_regressions(root,reader=lambda p:Path(p).read_text()):
    runs=root/'03_structure/runs'
    def raw(name):
        folder=runs/name
        deck=reader(folder/'model.inp');log=reader(folder/'solver.log')
        if 'Job finished' not in log or '*ERROR' in log:raise ValueError('Regression solver incomplete')
        return parse_frd(reader(folder/'model.frd'))
    base=raw('verify_solid_cps8_n8');reverse=raw('regression_axis_reversed');SI=raw('regression_SI_units');zero=raw('regression_omega_zero')
    diffs={}
    for field,scale in (('DISP',1000.),('STRESS',1e-6)):
        d=max(abs(a-b) for n,values in base[field].items() for a,b in zip(values,reverse[field][n]))
        dsi=max(abs(a-scale*b) for n,values in base[field].items() for a,b in zip(values,SI[field][n]))
        peak=max(abs(a) for values in base[field].values() for a in values)
        diffs[field]={'axis_reversal_max_abs_difference':d,'SI_vs_mm_max_abs_difference':dsi,'SI_vs_mm_difference_normalized_by_peak':dsi/peak,'zero_rotation_max_abs_response':max(abs(a) for values in zero[field].values() for a in values)}
    local=raw('c1_backplate_64gon_3d_n8_60000');world=raw('regression_c1_world_Xaxis')
    for field,mapping in (('DISP',(1,2,0)),('STRESS',(1,2,0,4,5,3))):
        diffs[field]['C1_world_X_vs_local_Z_max_abs_difference']=max(abs(a-world[field][n][mapping[i]]) for n,values in local[field].items() for i,a in enumerate(values[:len(mapping)]))
    return {'source':'Independent original deck/log/FRD comparison, no team CSV imports','cases':diffs,'limit':'Unit and coordinate regressions validate implementation mappings; no material or engine qualification'}


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    result=audit_all(root)
    (root/'05_validation/independent_structure.json').write_text(json.dumps(result,indent=2)+'\n')
    (root/'05_validation/independent_structure_regressions.json').write_text(json.dumps(audit_regressions(root),indent=2)+'\n')
    print(json.dumps([{'name':r['name'],'nodes':r['input_nodes'],'elements':r['input_elements'],'vm_MPa':r['maximum_nodal_vm_MPa'],'csv_difference':r['raw_frd_vs_team_csv_max_abs_numerical_difference'],'reaction_error_max':max(x['relative_error'] for x in r['symmetry_plane_reaction_checks'].values())} for r in result],indent=2))
