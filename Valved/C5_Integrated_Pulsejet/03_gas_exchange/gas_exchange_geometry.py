#!/usr/bin/env python3
"""Derived geometry only; no fitted losses, mean exchange, or thrust."""
from pathlib import Path
import json,math,hashlib,csv
B=Path(__file__).resolve().parent
def main():
 path=B.parent/'shared/parameters.json';d=json.loads(path.read_text());a=d['system']['ambient'];rho=a['p0_Pa']/(a['R_J_kgK']*a['T0_K']);c=math.sqrt(a['gamma']*a['R_J_kgK']*a['T0_K']);rows=[]
 for variant,can in d['candidates'].items():
  for branch,segs in can['network'].items():
   for s in segs:
    L=s['length_m'];r0=s['diameter_start_m']/2;r1=s['diameter_end_m']/2
    rows.append({'variant':variant,'branch':branch,'segment':s['id'],'length_m':L,'D0_m':2*r0,'D1_m':2*r1,'A0_m2':math.pi*r0*r0,'A1_m2':math.pi*r1*r1,'volume_m3':math.pi*L*(r0*r0+r0*r1+r1*r1)/3,'acoustic_inertance_Pa_s2_m3':rho*L/(math.pi*r0*r1),'cold_travel_time_s':L/c,'wall_half_angle_deg':math.degrees(math.atan2(abs(r1-r0),L)),'status':'derived_from_frozen_surrogate_dimensions_not_measurement'})
 (B/'results').mkdir(exist_ok=True)
 with(B/'results/geometry_sections.csv').open('w')as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 result={'parameter_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'rho_ambient_kg_m3':rho,'sound_speed_m_s':c,'oscillatory_Stokes_layer_at_reference_frequency_m':math.sqrt(2*a['R_J_kgK']*a['T0_K']*d['cold_cfd']['mu_Pa_s']/a['p0_Pa']/(2*math.pi*d['system']['boundary']['radiation_reference_frequency_Hz'])),'reference_frequency_Hz':d['system']['boundary']['radiation_reference_frequency_Hz'],'literal_original_fluid_domain':'undefined because visual cutaway and/or symbolic cassette; baseline_proxy is reconstructed closure assumption','candidate_summary':{},'loss_coefficients':'NOT_CALIBRATED; no steady K or Cd fitted from this cold test'}
 for k in d['candidates']:
  rr=[r for r in rows if r['variant']==k];result['candidate_summary'][k]={'total_centerline_length_m':sum(x['length_m']for x in rr),'total_volume_m3':sum(x['volume_m3']for x in rr),'branch_inertance_Pa_s2_m3':{b:sum(x['acoustic_inertance_Pa_s2_m3']for x in rr if x['branch']==b)for b in ['inlet','chamber','tail']}}
 (B/'results/geometry_screening.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()

