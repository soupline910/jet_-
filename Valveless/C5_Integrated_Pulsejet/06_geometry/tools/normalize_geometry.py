"""Read-only mapping from root-frozen SI shared parameters to CAD input.

No physical dimension is invented here. Additional valve field names are aliases
of the root's valve.baseline/cad_layout_m fields and geometry.cassette fields.
"""
import argparse,json,hashlib,copy
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--parameters',required=True);p.add_argument('--out',required=True);p.add_argument('--expected-sha',help='Optional frozen-audit SHA; omit for an intentional new parameter revision');a=p.parse_args();source=Path(a.parameters);raw=source.read_bytes();d=json.loads(raw);engine=source.parents[2].name;sha=hashlib.sha256(raw).hexdigest()
if a.expected_sha:assert sha==a.expected_sha,(engine,sha,a.expected_sha)
variants=copy.deepcopy(d['geometry']['variants'])
for name,g in variants.items():
 assert isinstance(g['mesh']['circumferential_segments'],int) and g['mesh']['circumferential_segments']>=16
 assert isinstance(g['mesh']['bend_segments'],int) and g['mesh']['bend_segments']>=12
 assert g['fuel_placeholder']['cold_cap_fitted'] and g['fuel_placeholder']['azimuth_deg']==90
 c=g['chamber'];i=g['inlet'];t=g['tail']
 if engine=='Valveless':
  r=g['rear_transition'];u=g['return_bend'];assert r['x0_m']==u['junction_x_m']==t['x0_m'];assert r['x1_m']==c['x0_m'];assert r['inner_radius_start_m']==t['inner_radius_m']==u['inner_radius_m'];assert r['inner_radius_end_m']==c['inner_radius_m'];assert r['outer_radius_start_m']==t['outer_radius_m']==u['outer_radius_m'];assert r['outer_radius_end_m']==c['outer_radius_m'];assert i['transition_x0_m']==c['x1_m'];assert t['y_m']==2*u['center_y_m']-c['y_m'];assert c['y_m']==u['center_y_m']-u['centerline_radius_m'];u['bend_segments']=g['mesh']['bend_segments']
 else:
  base=d['valve']['baseline'];lay=d['valve']['cad_layout_m'];cs=g['cassette'];tr=g['tail_transition'];assert cs['x1_m']==c['x0_m'];assert tr['x0_m']==c['x1_m'] and tr['x1_m']==t['x0_m'];assert tr['inner_radius_start_m']==c['inner_radius_m'] and tr['inner_radius_end_m']==t['inner_radius_m'];assert i['y_m']==c['y_m']==cs['axis_y_m'] and i['z_m']==c['z_m']==cs['axis_z_m'];assert base['count']==6
  g['valve']={'cassette_x0_m':cs['x0_m'],'cassette_x1_m':cs['x1_m'],'cassette_width_m':cs['width_m'],'cassette_height_m':cs['height_m'],'seat_x_m':lay['seat_center_x'],'seat_thickness_m':lay['seat_thickness'],'column_y_m':lay['reed_y_centers'],'free_start_z_m':[q[0] for q in lay['free_z_ranges']],'free_length_m':base['free_length_m'],'clamp_length_m':base['clamp_length_m'],'reed_width_m':base['width_m'],'reed_thickness_m':base['thickness_m'],'port_width_m':base['port_width_m'],'port_margin_root_m':base['port_start_m'],'port_margin_tip_m':base['free_length_m']-base['port_start_m']-base['port_length_m'],'lift_m':base['stop_lift_m'],'stop_post_offset_y_m':lay['stop_post_offset_y']}
  assert abs(lay['stop_inner_x']-(lay['seat_downstream_x']+base['thickness_m']+base['stop_lift_m']))<1e-12
  for row,(a0,a1) in zip(lay['free_z_ranges'],lay['port_z_ranges']):assert abs(a0-(row[0]+base['port_start_m']))<1e-12 and abs(a1-(row[1]-g['valve']['port_margin_tip_m']))<1e-12
out={'engine':engine,'revision':d['revision'],'parameters_sha256':sha,'source_shared_parameters':'../shared/parameters.json','mapping':'Root geometry.variants exact copy; valve fields are aliases from root valve.baseline+valve.cad_layout_m and geometry.cassette; no dimension override','variants':variants};Path(a.out).write_text(json.dumps(out,indent=2)+'\n');print('CAD_PARAMETER_SOURCE',engine,sha)
