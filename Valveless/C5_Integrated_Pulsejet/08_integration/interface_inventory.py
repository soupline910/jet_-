#!/usr/bin/env python3
"""Compare frozen network geometry and saved physical solids without hiding gaps."""
import hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=json.loads((ROOT/'shared/parameters.json').read_text())
sha=hashlib.sha256((ROOT/'shared/parameters.json').read_bytes()).hexdigest()

def branch_volume(segments):
    return sum(math.pi*s['length_m']*(s['diameter_start_m']**2+s['diameter_start_m']*s['diameter_end_m']+s['diameter_end_m']**2)/12 for s in segments)

rows=[]
for name,g in p['geometry']['variants'].items():
    state='open' if p['engine_kind']=='valveless' else 'lifted'
    auditpath=ROOT/'06_geometry/candidate'/name/f'{name}_{state}_solid_audit.json'
    if not auditpath.exists():continue
    audit=json.loads(auditpath.read_text())
    if audit['parameters_sha256']!=sha:raise ValueError('staleCAD'+str(auditpath))
    network=p['candidates'][name]['network']
    nv={b:branch_volume(ss) for b,ss in network.items()}
    nominal=sum(nv.values())
    actual=audit['fluid']['volume_m3']
    c=g['chamber'];r=c['inner_radius_m'];ro=c['outer_radius_m']
    row=dict(candidate=name,physical_state=state,
        network_branch_gas_volume_m3=nv,network_total_gas_volume_m3=nominal,
        saved_CAD_gas_volume_m3=actual,
        CAD_minus_network_gas_volume_relative=(actual-nominal)/nominal,
        saved_metal_union_volume_m3=audit['metal']['volume_m3'],
        uniform_7900kg_m3_metal_mass_proxy_kg=audit['metal']['volume_m3']*7900,
        mass_proxy_status='uniform_reference_density_screen_only; no mounts,lines,fuel,cart or material purchase validation',
        chamber_inner_area_m2=math.pi*r*r,chamber_inner_volume_m3=math.pi*r*r*(c['x1_m']-c['x0_m']),
        chamber_wall_m=ro-r,
        inlet_area_m2=math.pi*g['inlet']['inner_radius_m']**2,
        tail_area_m2=math.pi*g['tail']['inner_radius_m']**2,
        physical_fluid_connected_components=audit['fluid']['boundary_components'],
        network_and_CAD_identical=False,
        intentional_differences=['CAD mesh faceting','cold fuel dead-leg omitted by network']+
          (['U centreline straightened in1D; volume is not 3D bend loss'] if p['engine_kind']=='valveless' else
           ['network six ports replaced by area-equivalent circular duct','actual lifted reeds/stops omitted by1D','dynamic lift not coupled']))
    if p['engine_kind']=='valved':
        b=p['valve']['baseline'];lay=p['valve']['cad_layout_m'];z=c['z_m']
        corners=[math.hypot(y+sg*b['port_width_m']/2,zz-z)
                 for y in lay['reed_y_centers'] for sg in [-1,1]
                 for rr in lay['port_z_ranges'] for zz in rr]
        aperture=b['count']*b['port_width_m']*b['port_length_m']
        row.update(port_bank_geometric_area_m2=aperture,
                   port_to_inlet_area_ratio=aperture/row['inlet_area_m2'],
                   maximum_port_corner_radius_m=max(corners),
                   port_corner_margin_to_upstream_bore_m=g['inlet']['inner_radius_m']-max(corners),
                   geometric_containment_only=True,
                   mass_flow_capacity_validated=False)
    rows.append(row)
cfdn=p['cold_cfd']['equivalent_network']
result=dict(parameters_sha256=sha,revision=p['revision'],engine_kind=p['engine_kind'],candidates=rows,
    cold_CFD_surrogate_network_volume_m3=sum(branch_volume(s) for s in cfdn.values()),
    matching_status='conditional_geometric_comparison_only_not_physical_flow_validation',
    frame_note='Actualmouthnormals are inshared.interface; straightenedU CFDmomentum cannot giveactual thrust',
    cold_CFD_excluded_physics=p['cold_cfd']['excluded_physics'])
(ROOT/'08_integration/interface_inventory.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
