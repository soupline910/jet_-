#!/usr/bin/env python3
"""Independent saved-source dimension audit. No primary geometry/model imports."""
from pathlib import Path
import json,gzip,hashlib,math
import numpy as np
from scipy.spatial import ConvexHull

HERE=Path(__file__).resolve().parent
d=json.load(gzip.open(HERE/'baseline_saved_mesh.json.gz','rt'))
objects={o['name']:o for o in d['objects']}

def ring(name,x):
    v=np.array(objects[name]['vertices_world_BU'])
    yz=v[np.isclose(v[:,0],x,rtol=0,atol=1e-5),1:]
    yz=np.unique(np.round(yz,7),axis=0)
    outer=yz[ConvexHull(yz).vertices]
    A=np.column_stack((2*outer[:,0],2*outer[:,1],np.ones(len(outer))))
    a,b,c=np.linalg.lstsq(A,np.sum(outer**2,axis=1),rcond=None)[0]
    radii=np.linalg.norm(yz-[a,b],axis=1)
    return dict(object=name,x_mm=x,center_yz_mm=[float(a),float(b)],
                inner_diameter_mm=float(2*min(radii)),outer_diameter_mm=float(2*max(radii)),
                circle_fit_max_error_mm=float(max(abs(np.linalg.norm(outer-[a,b],axis=1)-math.sqrt(c+a*a+b*b)))))

engine=HERE.parents[1].name
if engine=='Valveless':
    slices=[ring('Small_inlet_OD45_EXIT_PLUS_X',540),ring('Chamber_to_inlet_transition',540),
            ring('Chamber_OD120_L300_cutaway',170),ring('Rear_transition',170),
            ring('Long_tail_OD65_EXIT_PLUS_X',125)]
    defects=[dict(id='inlet_ID_radial_step',upstream_ID_mm=slices[1]['inner_diameter_mm'],downstream_ID_mm=slices[0]['inner_diameter_mm'],
                  radial_step_mm=(slices[0]['inner_diameter_mm']-slices[1]['inner_diameter_mm'])/2),
             dict(id='rear_chamber_ID_radial_step',upstream_ID_mm=slices[3]['inner_diameter_mm'],downstream_ID_mm=slices[2]['inner_diameter_mm'],
                  radial_step_mm=(slices[3]['inner_diameter_mm']-slices[2]['inner_diameter_mm'])/2),
             dict(id='display_half_shell',objects=['Chamber_OD120_L300_cutaway','Chamber_to_inlet_transition'],
                  physical_full360_wall=False)]
else:
    slices=[ring('Inlet_opening',75),ring('Chamber_front_rim',110),ring('Chamber_tail_transition',435),ring('Tail_OD65',435)]
    defects=[dict(id='unsealed_cassette_span',gap_x_mm=slices[1]['x_mm']-slices[0]['x_mm'],
                  axis_offset_mm=float(np.linalg.norm(np.array(slices[1]['center_yz_mm'])-slices[0]['center_yz_mm'])),
                  sealed_duct_or_reed_definition_present=False),
             dict(id='transition_tail_ID_radial_step',upstream_ID_mm=slices[2]['inner_diameter_mm'],downstream_ID_mm=slices[3]['inner_diameter_mm'],
                  radial_step_mm=(slices[3]['inner_diameter_mm']-slices[2]['inner_diameter_mm'])/2),
             dict(id='display_half_shell',objects=['Chamber_OD110_L260_cutaway','Chamber_tail_transition'],physical_full360_wall=False)]

selected=[o for o in d['objects'] if not o['custom_properties'].get('excluded_from_engine_envelope',False)]
lo=np.min([o['bbox_min_BU'] for o in selected],axis=0);hi=np.max([o['bbox_max_BU'] for o in selected],axis=0)
r=dict(engine=engine,source=d['source'],sha256=d['sha256'],source_units='mm; physical SI = BU * saved scale_length',
       unit_scale_m_per_BU=d['unit_scale_m_per_BU'],saved_envelope_mm=(hi-lo).tolist(),
       ring_measurements=slices,findings=defects,
       objects_with_unmerged_coincident_seams=[o['name'] for o in d['objects'] if o['raw_edges']['boundary']>0 and o['coincident_weld_edges']['boundary']==0],
       scope='Saved source display geometry audit only. Does not certify a sealed full360 gas domain, valve function, acoustic tuning or thrust.')
(HERE/'baseline_geometry_audit.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(engine=engine,source_sha256=d['sha256'],saved_envelope_mm=r['saved_envelope_mm'],findings=defects),ensure_ascii=False))
