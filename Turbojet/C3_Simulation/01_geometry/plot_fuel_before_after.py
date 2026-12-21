"""Saved triangle-plane sections at x214, before/after the local derived repair."""
import argparse,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np

parser=argparse.ArgumentParser()
parser.add_argument('--audit-dir',default=str(Path(__file__).resolve().parent))
args=parser.parse_args()
root=Path(args.audit_dir)
fuel='Fuel_connected_manifold_branches_and_inlet'
shroud='Radial_diffuser_return_path_outer'
sources=[root/'sections.json',root/'corrected_variant/mesh_audit/sections.json']
fig,axes=plt.subplots(1,2,figsize=(10.8,5.0),sharex=True,sharey=True,layout='constrained')
for index,(ax,path) in enumerate(zip(axes,sources)):
 section=json.loads(path.read_text())['214']
 for name,color,label in [(fuel,'#218247','Saved fuel pipe surfaces'),(shroud,'#62545e','Saved return-shroud surfaces')]:
  lines=[[(p[1],p[2]) for p in segment] for segment in section[name]['segments_mm']]
  ax.add_collection(LineCollection(lines,colors=color,linewidths=1.6,label=label))
 # Fill material between its two actual local section-boundary intersections.
 ys=np.linspace(.0001,4,600)
 lows=[];highs=[]
 for y in ys:
  zs=[]
  for segment in section[shroud]['segments_mm']:
   a,b=segment
   if abs(b[1]-a[1])<1e-10:continue
   fraction=(y-a[1])/(b[1]-a[1])
   if -1e-7<=fraction<=1+1e-7:
    z=a[2]+fraction*(b[2]-a[2])
    if 172<z<180 and not any(abs(z-v)<1e-5 for v in zs):zs.append(z)
  zs.sort()
  lows.append(zs[0] if len(zs)==2 else np.nan)
  highs.append(zs[1] if len(zs)==2 else np.nan)
 ax.fill_between(ys,lows,highs,color='#c7b8c1',alpha=.6)
 ax.axvline(0,ls=':',lw=1,color='#777777')
 ax.plot([.5,.5],[172,180],color='#287cba',lw=2,label='Off-seam probe line y=+0.5')
 ax.scatter([.5]*3,[174.8,175,175.2],color=('#b92635' if index==0 else '#176c47'),s=30,zorder=10)
 ax.annotate(('Shroud material enters\nthe feed bore' if index==0 else 'Local hole clears\nthe three bore samples'),xy=(.5,175),xytext=(-3.7,178.6),arrowprops={'arrowstyle':'->'},fontsize=10)
 ax.text(-3.8,172.3,'Removed visual half: y < 0',fontsize=8.5,color='#555555')
 ax.set(xlim=(-4,4),ylim=(172,180),xlabel='y [mm]',title=('Original saved C1' if index==0 else 'C3 local fuel clearance repair ONLY'))
 ax.grid(alpha=.15)
axes[0].set_ylabel('z [mm], x=214 mm section')
axes[1].legend(loc='lower right',fontsize=8.2)
fig.savefig(root/'fuel_lumen_before_after.png',dpi=180)
fig.savefig(root/'fuel_lumen_before_after.svg')
print(root/'fuel_lumen_before_after.png')
