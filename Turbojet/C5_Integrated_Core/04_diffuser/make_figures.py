#!/usr/bin/env python3
import csv,json,pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=pathlib.Path(__file__).resolve().parent
LABELS={'baseline':'Baseline','minimal_change':'Minimum change','performance_candidate':'Performance vaneless','performance_vaned':'Vaned 6deg: throat FAIL','performance_vaned_12deg':'Vaned 12deg: conditional'}
COLORS={'baseline':'#616f7d','minimal_change':'#247b7b','performance_candidate':'#285fb0','performance_vaned':'#b95252','performance_vaned_12deg':'#a36a14'}
def save(fig,name):
 out=BASE/'figures';out.mkdir(exist_ok=True);fig.savefig(out/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(out/(name+'.svg'),bbox_inches='tight');plt.close(fig)
def main():
 rows=list(csv.DictReader((BASE/'results/common_boundary_loss_curves.csv').open()));fig,axs=plt.subplots(1,2,figsize=(11,4))
 for n in LABELS:
  r=[q for q in rows if q['variant']==n and q['status']=='conditional_ROM'];style='--' if n=='performance_vaned' else '-'
  for ax,key,ylabel in [(axs[0],'Cp','Static recovery Cp'),(axs[1],'loss_Pa','Total-pressure loss (kPa)')]:
   ax.plot([float(x['mdot_kg_s']) for x in r],[float(x[key])/(1000 if key=='loss_Pa' else 1) for x in r],style,marker='o',ms=3,color=COLORS[n],label=LABELS[n]);ax.set(xlabel='Air mass flow (kg/s)',ylabel=ylabel);ax.grid(alpha=.2)
 axs[1].legend(fontsize=8);fig.suptitle('Conditional ROM only | common Pt=241949 Pa, Tt=402.511 K, Ctheta=301.22 m/s');fig.tight_layout();save(fig,'common_condition_loss_ROM')
 s=json.loads((BASE.parent/'shared/parameters.json').read_text());fig,axs=plt.subplots(1,2,figsize=(11,4.3))
 for ax,n in zip(axs,['minimal_change','performance_candidate']):
  d=s['variants'][n]['diffuser'];a=d['inner_wall_xr_m'];b=d['outer_wall_xr_m'];ax.plot([v[0]*1000 for v in a],[v[1]*1000 for v in a],color='#253b50');ax.plot([v[0]*1000 for v in b],[v[1]*1000 for v in b],color='#253b50');poly=a+list(reversed(b));ax.fill([v[0]*1000 for v in poly],[v[1]*1000 for v in poly],color='#bcdced',alpha=.65);ax.set(xlabel='Axial X (mm)',ylabel='Radius (mm)',title=LABELS[n]);ax.set_aspect('equal');ax.grid(alpha=.2)
 fig.suptitle('Shared meridional S2-S3 envelope | no rotor, fuel pipes or combustor holes resolved');fig.tight_layout();save(fig,'physical_CFD_meridional_scope')
 rows=list(csv.DictReader((BASE/'cfd/failure_summary.csv').open()));fig,ax=plt.subplots(figsize=(7,4))
 for n in ['baseline','minimal_change','performance_candidate']:
  r=sorted([q for q in rows if q['variant']==n],key=lambda q:int(q['cells']));ax.plot([int(q['cells']) for q in r],[float(q['failure_time_s'])*1e6 for q in r],marker='x',color=COLORS[n],label=LABELS[n])
 ax.set(xlabel='Cells',ylabel='Solver abort time (microseconds)',title='All nine transient runs FAILED: no CFD performance conclusion');ax.grid(alpha=.2);ax.legend(fontsize=8);fig.tight_layout();save(fig,'failed_CFD_runs')
if __name__=='__main__':main()
