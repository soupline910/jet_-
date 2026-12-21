"""Plot audited saved-mesh stations and structural overlap; no Blender file edit."""
import argparse
import json
from pathlib import Path
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np

parser=argparse.ArgumentParser()
parser.add_argument('--audit-dir',default=str(Path(__file__).resolve().parent))
options=parser.parse_args()
root=Path(options.audit_dir)
audit=json.loads((root/'realmesh_audit.json').read_text())
sections=json.loads((root/'sections.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(13.4,5.0),gridspec_kw={'width_ratios':[1.6,1]},layout='constrained')
ax=axes[0]
x=np.array([460.0,650.0])
ri=np.array([74.0,51.0])
ro=np.array([78.0,55.0])
ax.fill_between(x,ri,ro,color='#425b6e',label='Saved half-duct wall (retained side)')
ax.fill_between(x,[87,87],[90,90],color='#a6b2bc',label='Separate outer casing')
ax.fill_between([460,550],[22,5],[25,8],color='#997144',label='Saved hollow center cone')
ax.plot([550,550],[5,8],color='#6f401c',lw=3)
ax.fill_between([460,485],0,8,color='#ce9247',label='Shaft (ends at x=485)')
xx=np.array([551.,650.])
rr=74-23*(xx-460)/190
ax.fill_between(xx,0,rr,color='#c1e6f4',alpha=.75,label='Reconstructed fluid region, x=551..650')
ax.axvline(551,color='#157eae',ls='--',lw=1.3)
for row in audit['duct_radius_checks']:
 if row['x_mm'] in (485,550,551,600):
  ax.plot(row['x_mm'],row['saved_mesh_ray_hits_at_station'][0]['radius_mm'],'o',ms=4,color='#142b39')
ax.annotate('r=62.98421 mm\nx=551 mm',xy=(551,62.98421),xytext=(570,78),arrowprops={'arrowstyle':'->','color':'#157eae'},color='#135b7b')
ax.annotate('Cone end cap r=5..8 mm\nx=550 is not a clear inlet plane',xy=(550,6.5),xytext=(565,20),arrowprops={'arrowstyle':'->'},fontsize=9)
ax.annotate('99 mm reconstruction',xy=(551,-3),xytext=(650,-3),arrowprops={'arrowstyle':'<->'},ha='right',va='top',color='#157eae')
ax.set(xlim=(455,655),ylim=(-7,97),xlabel='Axial x [mm]',ylabel='Radius from (y=0,z=90) [mm]',title='Saved exhaust and justified CFD subset')
ax.legend(loc='center left',bbox_to_anchor=(0.0,.58),fontsize=8.1,framealpha=.95)
ax.grid(alpha=.15)

ax=axes[1]
def perimeter(name):
 seg=sections['146'][name]['segments_mm']
 pts={(round(p[1],6),round(p[2]-90,6)) for s in seg for p in s}
 return sorted(pts,key=lambda p:math.atan2(p[1],p[0]))
plate=perimeter('Centrifugal_impeller_backplate_D140')
shaft=perimeter('Common_shaft_LINKS_COMPRESSOR_TO_TURBINE')
ax.add_patch(Polygon(plate,closed=True,facecolor='#c0cfdb',edgecolor='#425b6e',label='Stored 64-sided solid disk'))
ax.add_patch(Polygon(shaft,closed=True,facecolor='#e4ab5b',edgecolor='#9c5d18',hatch='////',label='Separate shaft solid overlaps disk'))
ax.plot([0,70],[0,0],color='#425b6e',lw=1)
ax.text(30,3,'r=70 mm',color='#253f50')
ax.annotate('Shaft r=8 mm\nDisk has no bore',xy=(0,0),xytext=(-64,-47),arrowprops={'arrowstyle':'->'},fontsize=9)
ax.text(0,78,'Disk x=142..150 mm; thickness 8 mm',ha='center',fontsize=9)
ax.set(xlim=(-85,85),ylim=(-85,88),xlabel='y [mm]',ylabel='z - 90 mm [mm]',title='Actual backplate section at x=146 mm',aspect='equal')
ax.grid(alpha=.15)
ax.legend(loc='lower center',fontsize=8.1)
fig.savefig(root/'boundary_scope.png',dpi=180)
fig.savefig(root/'boundary_scope.svg')
print(root/'boundary_scope.png')
