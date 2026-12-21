"""Independent ASCII OpenFOAM face/field parser and balances; no team imports."""
from pathlib import Path
import json
import math
import re

NUM=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'


def clean(s):
    return re.sub(r'/\*.*?\*/|//[^\n]*','',s,flags=re.S)


def bracket(s,start,left='{',right='}'):
    i=s.index(left,start);depth=1;j=i+1
    while depth:
        if s[j]==left:depth+=1
        if s[j]==right:depth-=1
        j+=1
    return s[i+1:j-1],j


def valarray(s,key='internalField'):
    m=re.search(r'\b'+re.escape(key)+r'\s+(uniform|nonuniform)\s+',s)
    if not m:return None
    tail=s[m.end():]
    if m[1]=='uniform':
        if tail.lstrip().startswith('('):
            body,_=bracket(tail,0,'(',')');return [tuple(map(float,re.findall(NUM,body)))]
        return [float(re.match(NUM,tail.lstrip())[0])]
    m2=re.match(r'\s*List<\w+>\s+(\d+)\s*',tail)
    if not m2:raise ValueError('Unrecognized nonuniform syntax')
    body,_=bracket(tail,m2.end(),'(',')')
    if '(' in body:
        vals=[tuple(map(float,re.findall(NUM,z))) for z in re.findall(r'\(([^()]*)\)',body)]
    else:vals=list(map(float,re.findall(NUM,body)))
    if len(vals)!=int(m2[1]):raise ValueError('Field length differs from header')
    return vals


def list_body(s):
    m=re.search(r'\b\d+\s*\(',s)
    return bracket(s,m.end()-1,'(',')')[0]


def patches(s):
    body,_=bracket(s,s.index('boundaryField'))
    result={};i=0
    while True:
        m=re.search(r'([A-Za-z][\w]*)\s*\{',body[i:])
        if not m:break
        b,j=bracket(body,i+m.end()-1);result[m[1]]=b;i=j
    return result


def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def face_area(points,face):
    q=[points[i] for i in face]
    xs=[cross(q[i],q[(i+1)%len(q)]) for i in range(len(q))]
    return .5*math.sqrt(sum(sum(x[j] for x in xs)**2 for j in range(3)))


def audit_case(case,reader=lambda p:Path(p).read_text()):
    def get(p):return clean(reader(case/p))
    pts=[tuple(map(float,re.findall(NUM,z))) for z in re.findall(r'\(([^()]*)\)',list_body(get('constant/polyMesh/points')))]
    faces=[list(map(int,z.split())) for z in re.findall(r'\d+\(([^()]*)\)',list_body(get('constant/polyMesh/faces')))]
    owner=list(map(int,re.findall(r'\d+',list_body(get('constant/polyMesh/owner')))))
    bd=get('constant/polyMesh/boundary')
    boundary={}
    for m in re.finditer(r'([A-Za-z][\w]*)\s*\{([^{}]*)\}',bd):
        n=re.search(r'nFaces\s+(\d+)',m[2]);s=re.search(r'startFace\s+(\d+)',m[2])
        if n and s:boundary[m[1]]=(int(s[1]),int(n[1]))
    p0=float(re.search(r'p0\s+uniform\s+('+NUM+r')',get('0/p'))[1])
    t0=float(re.search(r'T0\s+uniform\s+('+NUM+r')',get('0/T'))[1])
    cp=float(re.search(r'Cp\s+('+NUM+r')',get('constant/thermophysicalProperties'))[1])
    gamma=float(re.search(r'gamma\s+('+NUM+r')',get('0/p'))[1])
    theta=2*math.atan2(max(abs(p[2]) for p in pts),max(p[1] for p in pts))
    time_dirs=sorted((p for p in case.iterdir() if p.is_dir() and re.fullmatch(r'\d+(?:\.\d+)?',p.name) and (p/'phi').exists()),key=lambda p:float(p.name))
    history=[]
    last_fields=None
    for tm in time_dirs[-4:]:
        fields={};raw={};pb={}
        for name in ('phi','p','T','U','rho'):
            raw[name]=clean(reader(tm/name));fields[name]=valarray(raw[name]);pb[name]=patches(raw[name])
        d={'iteration':float(tm.name)}
        for patch in ('inlet','outlet','wall','wedgeLow','wedgeHigh'):
            start,n=boundary[patch]
            pf={}
            for name in fields:
                v=valarray(pb[name].get(patch,''),'value')
                if v is None:
                    v=[fields[name][owner[i]] if len(fields[name])>1 else fields[name][0] for i in range(start,start+n)]
                elif len(v)==1:v=v*n
                if len(v)!=n:raise ValueError(f'{patch}/{name}: incompatible field length')
                pf[name]=v
            ph=pf['phi'];flux=sum(ph);areas=[face_area(pts,faces[i]) for i in range(start,start+n)]
            aa=sum(areas)
            if patch in ('inlet','outlet'):
                weights=[abs(x) for x in ph];norm=sum(weights)
                mean=lambda z:sum(w*x for w,x in zip(weights,z))/norm
                speed2=[sum(x*x for x in u) for u in pf['U']]
                totalT=[tt+u2/(2*cp) for tt,u2 in zip(pf['T'],speed2)]
                totalP=[pp*(Tt/tt)**(gamma/(gamma-1)) for pp,Tt,tt in zip(pf['p'],totalT,pf['T'])]
                r_eff=math.sqrt(2*aa/math.sin(theta))
                d[patch]={'sector_mass_flow_kg_s':flux,'mesh_face_area_m2':aa,'effective_circle_radius_m':r_eff,
                  'full_flow_by_angle_kg_s':flux*2*math.pi/theta,'full_flow_by_face_area_kg_s':flux*math.pi*r_eff*r_eff/aa,
                  'sector_mass_flow_reconstructed_from_rho_U_area_kg_s':(-1 if patch=='inlet' else 1)*sum(rr*u[0]*a for rr,u,a in zip(pf['rho'],pf['U'],areas)),
                  'mass_weighted_static_p_Pa':mean(pf['p']),'mass_weighted_static_T_K':mean(pf['T']),
                  'mass_weighted_total_T_K':mean(totalT),'mass_weighted_total_p_Pa':mean(totalP),
                  'mass_weighted_speed_m_s':mean([math.sqrt(u) for u in speed2]),
                  'mass_weighted_axial_U_m_s':mean([u[0] for u in pf['U']]),
                  'convected_total_enthalpy_W':sum(f*(cp*t+.5*u2) for f,t,u2 in zip(ph,pf['T'],speed2))}
                d[patch]['rho_U_area_vs_phi_relative_difference']=(d[patch]['sector_mass_flow_reconstructed_from_rho_U_area_kg_s']-flux)/flux
            else:d[patch+'_mass_flow_kg_s']=flux
        mi,mo=d['inlet']['sector_mass_flow_kg_s'],d['outlet']['sector_mass_flow_kg_s']
        d['mass_imbalance_fraction']=abs(mi+mo)/max(abs(mi),abs(mo))
        hi,ho=d['inlet']['convected_total_enthalpy_W'],d['outlet']['convected_total_enthalpy_W']
        d['convective_total_energy_imbalance_fraction']=abs(hi+ho)/max(abs(hi),abs(ho))
        d['total_T_out_in_difference_K']=d['outlet']['mass_weighted_total_T_K']-d['inlet']['mass_weighted_total_T_K']
        history.append(d);last_fields=fields
    log=reader(case/'log.rhoSimpleFoam');meshlog=reader(case/'log.checkMesh')
    residual={}
    for m in re.finditer(r'Solving for (\w+), Initial residual = ('+NUM+r'), Final residual = ('+NUM+r')',log):
        residual[m[1]]={'initial':float(m[2]),'final':float(m[3])}
    ratios=[]
    for pp,tt,rr in zip(last_fields['p'],last_fields['T'],last_fields['rho']):ratios.append(pp/tt/rr)
    last=history[-1]
    if len(history)>1:
        previous=history[-2]
        delta={x:(last['outlet'][x]-previous['outlet'][x])/previous['outlet'][x] for x in ('full_flow_by_face_area_kg_s','mass_weighted_total_T_K','mass_weighted_speed_m_s')}
    else:delta={}
    return {'case':str(case),'mesh_OK':'Mesh OK.' in meshlog,'normal_End':bool(re.search(r'\nEnd\s*$',log)),'cells':max(owner)+1,
      'theta_rad':theta,'angle_scale_360':2*math.pi/theta,'mesh_area_scale_360':2*math.pi/math.sin(theta),
      'chord_to_sector_area_ratio':math.sin(theta)/theta,'p0_Pa':p0,'T0_K':t0,'Cp_J_kgK':cp,'gamma':gamma,
      'R_from_eos_internal_min_max':[min(ratios),max(ratios)],
      'minimum_T_K':min(last_fields['T']),'minimum_p_Pa':min(last_fields['p']),
      'history_last_saved':history,'last_saved_output_relative_change':delta,'last_residuals':residual,
      'energy_balance_limit':'Convective h0 flux diagnostic only; molecular open-boundary conductive flux not independently integrated',
      'interpretation_limit':'Prescribed upstream total state and exit static pressure; output flow is not compressor/turbine map-matched performance. Slip laminar nonreacting downstream duct only.'}


def audit_all(root,reader=lambda p:Path(p).read_text()):
    cases=[]
    for log in sorted((root/'02_cfd/cases').glob('*/*/log.rhoSimpleFoam')):
        if re.search(r'\nEnd\s*$',reader(log)) and (log.parent/'2500/phi').exists():
            cases.append(audit_case(log.parent,reader))
    return cases


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    result=audit_all(root)
    (root/'05_validation/independent_cfd.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps([{'case':d['case'],'cells':d['cells'],'mass_imbalance':d['history_last_saved'][-1]['mass_imbalance_fraction'],'Uout':d['history_last_saved'][-1]['outlet']['mass_weighted_speed_m_s']} for d in result],indent=2))
