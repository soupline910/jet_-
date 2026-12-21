"""Engineering review figures from freshly reopened saved-mesh triangles.

Views/sections are geometry evidence. Gas-phase arrows are explicitly assumed
phase directions, not measured/CFD streamlines or a combustion simulation.
"""
import sys,json,math,argparse
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection,LineCollection

COL={'metal':'#667580','gas':'#288bb0','reed':'#c78b29','ink':'#213b45','muted':'#6b7e87','paper':'#f7f9fa'}
def triangles(root,variant,state,role):
 p=root/'candidate'/variant/f'{variant}_{state}_{role}_source_triangles.json'
 d=json.loads(p.read_bytes());return d['triangles_blender_m']
def plane_segments(tris,axis,value):
 out=[]
 for group in tris.values():
  for tri in group:
   pts=[]
   for a,b in zip(tri,tri[1:]+tri[:1]):
    da=a[axis]-value;db=b[axis]-value
    if abs(da-db)<1e-12:continue
    f=da/(da-db)
    if -1e-10<=f<=1+1e-10 and not (da*db>1e-16):
     p=np.array(a)+(np.array(b)-a)*f
     if not any(np.linalg.norm(p-q)<1e-9 for q in pts):pts.append(p)
   if len(pts)==2:out.append(np.delete(pts,axis,axis=1)*1000)
 return out
def projected(ax,tris,axes,color,alpha=1):
 polys=np.asarray([tri for group in tris.values() for tri in group])[:,:,axes]*1000
 ax.add_collection(PolyCollection(polys,facecolor=color,edgecolor='none',alpha=alpha,rasterized=True));ax.autoscale();ax.set_aspect('equal');ax.grid(True,color='#e2e8eb',lw=.6)
def style(ax,title,xlabel,ylabel):
 ax.set_title(title,loc='left',fontsize=11,fontweight='bold',color=COL['ink']);ax.set_xlabel(xlabel);ax.set_ylabel(ylabel);ax.spines[['top','right']].set_visible(False);ax.tick_params(labelsize=8)
def dim(ax,a,b,y,label):
 ax.annotate('',(b,y),(a,y),arrowprops={'arrowstyle':'|-|','color':COL['ink'],'lw':.9});ax.text((a+b)/2,y,label,ha='center',va='bottom',fontsize=9,color=COL['ink'])
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);a=ap.parse_args();root=Path(a.root);g=json.loads((root/'normalized_geometry.json').read_bytes());engine=g['engine'];state='lifted' if engine=='Valved' else 'open';plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'savefig.facecolor':'#f7f9fa','figure.facecolor':'#f7f9fa','axes.facecolor':'#f7f9fa','text.color':COL['ink'],'axes.labelcolor':COL['muted']});images=root/'images'
 fig=plt.figure(figsize=(16,10),layout='constrained');sub=fig.subfigures(2,1)
 for sf,variant in zip(sub,['minimum_change','acoustic_layout']):
  v=g['variants'][variant];raw=triangles(root,variant,state,'physical_full360');axes=sf.subplots(1,2,gridspec_kw={'width_ratios':[1.4,1]});sf.suptitle(variant.replace('_',' ').upper()+' | actual reopened physical mesh',x=.04,ha='left',fontsize=13,fontweight='bold')
  for ax,view,label in [(axes[0],[0,1],'TOP: X-Y'),(axes[1],[0,2],'SIDE: X-Z')]:
   projected(ax,raw,view,COL['metal']);style(ax,label,'X [mm]',('Y' if view[1]==1 else 'Z')+' [mm]');ax.margins(.04,.3)
   pts=np.asarray([p for group in raw.values() for tri in group for p in tri]);lo=pts.min(0)*1000;hi=pts.max(0)*1000;dy=(hi[view[1]]-lo[view[1]])*.18;dim(ax,lo[0],hi[0],lo[view[1]]-dy,f'{hi[0]-lo[0]:.1f} mm actual body')
  c=v['chamber'];axes[0].text(.02,.98,f"Chamber OD/ID {2000*c['outer_radius_m']:.0f}/{2000*c['inner_radius_m']:.0f} mm  |  L {1000*(c['x1_m']-c['x0_m']):.0f} mm\nWall 4 mm nominal radial | source frame excluded | physical cold fuel cap fitted",transform=axes[0].transAxes,va='top',fontsize=9,bbox={'facecolor':'white','edgecolor':'#d9e1e5','alpha':.95})
 fig.suptitle(engine.upper()+' C5 / CONDITIONAL COLD GEOMETRY',x=.04,ha='left',fontsize=19,fontweight='bold');fig.savefig(images/'dimensions_and_sections.png',dpi=180);plt.close(fig)
 # Three actual circular sections, with triangle area evidence and actual ports.
 variant='acoustic_layout';report=json.loads((root/'candidate'/variant/f'{variant}_{state}_fluid_full360_reopen.json').read_bytes());checks=report['actual_mesh_sections'];fig,axes=plt.subplots(1,4 if engine=='Valved' else 3,figsize=(16,5),layout='constrained')
 for ax,check in zip(axes,checks):
  if 'all_loops' in check:
   loops=check['all_loops'];best=min(loops,key=lambda q:abs(q['area_m2']-check['actual_triangle_area_m2']));p=np.array(best['vertices_yz_m'])*1000;ax.fill(p[:,0],p[:,1],color=COL['gas'],alpha=.2);ax.plot(*np.vstack([p,p[0]]).T,color=COL['gas']);title=check['section'].upper();text=f"X {check['x_m']*1000:.1f} mm\nActual area {check['actual_triangle_area_m2']*1e6:.3f} mm²\nCircle area {check['analytic_circle_area_m2']*1e6:.3f} mm²\n128-gon error {100*check['relative_error_to_analytic']:.5f}%"
  else:
   # Read actual saved triangles; the port outline is not redrawn from config.
   segments=plane_segments(triangles(root,variant,state,'fluid_full360'),0,check['x_m']);ax.add_collection(LineCollection(segments,colors=COL['gas'],linewidths=1.5));ax.update_datalim(np.asarray(segments).reshape(-1,2));ax.autoscale()
   title='SIX REAL SEAT PORTS';text=f"X {check['x_m']*1000:.2f} mm\nActual area {check['actual_triangle_area_m2']*1e6:.3f} mm²\nAnalytic {check['analytic_rectangular_area_m2']*1e6:.3f} mm²"
  ax.set_aspect('equal');ax.grid(True,color='#e2e8eb');style(ax,title,'Y [mm]','Z [mm]');ax.text(.02,-.26,text,transform=ax.transAxes,fontsize=9)
 fig.suptitle('ACTUAL SAVED-MESH SECTIONS | geometric area, no flow coefficient',x=.02,ha='left',fontsize=16,fontweight='bold');fig.savefig(images/'actual_mesh_sections.png',dpi=180,bbox_inches='tight');plt.close(fig)
 # Fuel penetration and physical cap evidence from the saved physical and gas meshes.
 v=g['variants'][variant];c=v['chamber'];f=v['fuel_placeholder'];xf=c['x0_m']+(c['x1_m']-c['x0_m'])*f['axial_fraction'];fig,ax=plt.subplots(figsize=(8,7),layout='constrained')
 for role,color,lw in [('physical_full360',COL['metal'],2),('fluid_full360',COL['gas'],1)]:
  seg=plane_segments(triangles(root,variant,state,role),0,xf);ax.add_collection(LineCollection(seg,colors=color,linewidths=lw,label=role))
 cy=c['y_m']*1000;z=c['z_m']*1000;ax.set_xlim(cy-12,cy+12);ax.set_ylim(z+c['inner_radius_m']*1000-8,z+c['outer_radius_m']*1000+f['external_length_m']*1000+5);ax.set_aspect('equal');ax.grid(True,color='#e2e8eb');style(ax,'HOLLOW SERVICE STUB + PHYSICAL COLD CAP','Y [mm]','Z [mm]');ax.legend(loc='upper left',fontsize=8);ax.text(.02,.02,f"Saved-mesh cut at X={xf*1000:.1f} mm\nOD/ID 6/3 mm; open tip intrudes 2 mm\n1 mm removable metal cap closes external end\nPosition placeholder; no selected atomizer",transform=ax.transAxes,fontsize=9,bbox={'facecolor':'white','edgecolor':'#d9e1e5'});fig.savefig(images/'fuel_path_and_cold_cap.png',dpi=180);plt.close(fig)
 # Prescribed phase diagrams use actual fluid projection as a background.
 raw=triangles(root,variant,state,'fluid_full360');fig,axes=plt.subplots(4,1,figsize=(15,10),layout='constrained');labels=['ASSUMED INTAKE / REED OPEN IF FITTED','ASSUMED COMPRESSION / REED CLOSING IF FITTED','ASSUMED EXPANSION / EXHAUST','ASSUMED EXCHANGE / REVERSAL POSSIBLE']
 for j,(ax,label) in enumerate(zip(axes,labels)):
  projected(ax,raw,[0,1],COL['gas'],.13);style(ax,label,'X [mm]','Y [mm]');ax.set_ylim((-165,155) if engine=='Valveless' else (-65,65))
  ym=c['y_m']*1000;tailym=(2*v['return_bend']['center_y_m']-c['y_m'])*1000 if engine=='Valveless' else ym;xm=v['inlet']['mouth_x_m']*1000;xt=v['tail']['mouth_x_m']*1000
  if engine=='Valveless':
   sign=-1 if j in [0,3] else 1;ax.annotate('',(xm+sign*90,ym),(xm-sign*10,ym),arrowprops={'arrowstyle':'->','lw':2,'color':COL['gas'] if sign<0 else '#b65d39'});ax.annotate('',(xt+45,tailym),(xt-70,tailym),arrowprops={'arrowstyle':'->','lw':2,'color':'#b65d39'});ax.text(xm+10,ym-35,'same +X mouth normals',fontsize=8)
  else:
   if j in [0,3]:ax.annotate('',(100,ym),(0,ym),arrowprops={'arrowstyle':'->','lw':2,'color':COL['gas']})
   else:ax.text(90,ym,'×',ha='center',va='center',fontsize=24,color='#b65d39')
   ax.annotate('',(xt+35,ym),(xt-90,ym),arrowprops={'arrowstyle':'->','lw':2,'color':'#b65d39'})
  ax.margins(.06,.1)
 fig.suptitle(engine.upper()+' / ASSUMED GAS-PHASE DIRECTIONS',x=.02,ha='left',fontsize=17,fontweight='bold');fig.supxlabel('Arrows explain a candidate cycle only. No CFD streamlines, pressure trace, ignition or self-sustained operation is demonstrated.',fontsize=10);fig.savefig(images/'gas_phase_assumed_arrows.png',dpi=160);plt.close(fig)
 print('ACTUAL_MESH_FIGURES_WRITTEN',engine)
if __name__=='__main__':main()
