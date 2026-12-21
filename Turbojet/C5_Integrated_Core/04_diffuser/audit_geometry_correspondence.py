#!/usr/bin/env python3
"""Compare physical meridional wall polylines, excluding omitted solid details."""
import json,pathlib,math,hashlib
import numpy as np
BASE=pathlib.Path(__file__).resolve().parent
def distance(p,line):
 best=math.inf
 for a,b in zip(line,line[1:]):
  a=np.array(a);b=np.array(b);d=b-a;t=np.clip(np.dot(p-a,d)/np.dot(d,d),0,1);best=min(best,float(np.linalg.norm(p-a-t*d)))
 return best
def max_distance(a,b):
 return max(distance(np.array(x)*(1-t)+np.array(y)*t,b) for x,y in zip(a,a[1:]) for t in np.linspace(0,1,51))
def main():
 shared=BASE.parent/'shared/parameters.json';s=json.loads(shared.read_text());rows=[]
 for name in ['baseline','minimal_change','performance_candidate']:
  meta=json.loads((BASE/'cfd/cases'/name/'100x10/case_metadata.json').read_text());st=meta['stations_xr_m'];inner=[q[0] for q in st];outer=[q[1] for q in st];geom=s['variants'][name]['diffuser'];di=max(max_distance(inner,geom['inner_wall_xr_m']),max_distance(geom['inner_wall_xr_m'],inner));do=max(max_distance(outer,geom['outer_wall_xr_m']),max_distance(geom['outer_wall_xr_m'],outer));rows.append({'variant':name,'max_bidirectional_inner_wall_distance_m':di,'max_bidirectional_outer_wall_distance_m':do,'matches_frozen_polyline_to_1nm':max(di,do)<1e-9,'CAD_reference':'frozen geometry.variants diffuser walls' if name!='baseline' else 'frozen reconstructed C3 surrogate only; not an exact C3 surface extraction','cfd_omissions':['rotor blades/disks upstream of boundary','circumferential jet-wake variations and unsteady blade passing','fuel manifold and branches (ROM blockage only)','individual combustor dome/liner holes','reacting chamber/turbine/exhaust','small joint steps and actual metal roughness'],'wall_facets':'12 quarter-arc subdivisions at 7.5deg for performance outerR12mm/innerR4mm; same facets as shared CAD, not exact analytic arcs' if name=='performance_candidate' else 'piecewise miter walls; sharp corners retained','max_outer_arc_to_analytic_chord_sagitta_m':.012*(1-math.cos(math.radians(7.5/2))) if name=='performance_candidate' else None,'max_inner_arc_to_analytic_chord_sagitta_m':.004*(1-math.cos(math.radians(7.5/2))) if name=='performance_candidate' else None})
 out={'shared_sha256':hashlib.sha256(shared.read_bytes()).hexdigest(),'comparison_scope':'Only S2->S3 physical wall envelope in meridional plane; no equality of complete fluid topology or actual fuel/holes claimed','additional_CAD_difference':'Full CAD adds a rotor-backface clearance cavity and declared seal interface after interference review. CFD omits that cavity, rotor windage/backface pumping and seal leakage. A 2% assumed seal fraction is not measured cavity leakage.','results':rows};(BASE/'cfd/geometry_correspondence.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
