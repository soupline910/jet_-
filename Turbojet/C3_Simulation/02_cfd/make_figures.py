#!/usr/bin/env python3
from pathlib import Path
import json,re,csv,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from analyze_results import mesh,fields,NUM,listbody
B=Path(__file__).resolve().parent
(B/'figures').mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180})
D=json.loads((B/'results.json').read_text())
fig,axes=plt.subplots(2,2,figsize=(11,6),layout='constrained')
for row,name in enumerate(['C1_downstream_D102','hypothetical_D33']):
 d=B/'cases'/name/'40x12';m=mesh(d);f=fields(d,2500,m);meta=json.loads((d/'case_metadata.json').read_text());n=meta['cells']
 _,body=listbody((d/'constant/polyMesh/neighbour').read_text());nei=[int(x) for x in re.findall(r'\d+',body)];verts=[set() for _ in range(n)]
 for k,face in enumerate(m['faces']):
  verts[m['owner'][k]].update(face)
  if k<len(nei):verts[nei[k]].update(face)
 polys=[]
 for ids in verts:
  pp=m['points'][sorted(ids)];xy=np.unique(np.round(np.c_[pp[:,0],np.linalg.norm(pp[:,1:],axis=1)],12),axis=0);c=xy.mean(axis=0);poly=xy[np.argsort(np.arctan2(xy[:,1]-c[1],xy[:,0]-c[0]))];polys.append(poly*1000)
 speed=np.linalg.norm(f['U']['internal'],axis=1);Ma=speed/np.sqrt(meta['gamma']*meta['R_J_kgK']*f['T']['internal'])
 for col,vals,label,cmap in [(0,f['p']['internal']/1000,'Static pressure (kPa)','viridis'),(1,Ma,'Mach number','magma')]:
  ax=axes[row,col];pc=PolyCollection(polys,array=vals,cmap=cmap,edgecolors='none');ax.add_collection(pc);ax.autoscale();ax.set_aspect('equal',adjustable='box');ax.set_xlabel('Axial x (mm, original C1 coordinates)');ax.set_ylabel('Radius (mm)');ax.set_title(('C1 reconstructed downstream duct, D102' if row==0 else 'Hypothetical D33 comparison')+'\n480 cells; slip/adiabatic, conditional inlet state');fig.colorbar(pc,ax=ax,label=label,shrink=.85)
 # Outlet radial evidence from actual patch face centres.
 p=m['patches']['outlet'];cf=m['Cf'][p['start']:p['start']+p['n']];U=f['U']['outlet'];T=f['T']['outlet'];rho=f['rho']['outlet'];sp=np.linalg.norm(U,axis=1)
 with (B/'figures'/f'{name}_outlet_profile.csv').open('w',newline='') as h:
  w=csv.writer(h);w.writerow(['r_center_mm','p_Pa','T_K','Ux_m_s','Ur_m_s','speed_m_s','Mach','T0_K','phi_sector_kg_s'])
  for i in range(p['n']):w.writerow([np.linalg.norm(cf[i,1:])*1000,f['p']['outlet'][i],T[i],U[i,0],U[i,1],sp[i],sp[i]/np.sqrt(meta['gamma']*meta['R_J_kgK']*T[i]),T[i]+sp[i]**2/(2*meta['Cp_J_kgK']),f['phi']['outlet'][i]])
fig.savefig(B/'figures/pressure_mach.png');plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(11,3.8),layout='constrained')
for name,ax in zip(['C1_downstream_D102','hypothetical_D33'],axes):
 rows=[r for r in D['results'] if r['metadata']['name']==name];N=np.array([r['metadata']['cells'] for r in rows]);v=np.array([r['mass_flow_kg_s'] for r in rows]);ref=rows[-1]['ideal_1D_reference_not_CFD']['gas_mass_flow_kg_s'];ax.plot(N,v,'o-',label='CFD numerical face flux');ax.axhline(ref,color='0.4',ls='--',label='Ideal 1D reference');ax.set_xlabel('Finite-volume cells (axial × radial)');ax.set_ylabel('Restored full-circle gas mass flow (kg/s)');ax.set_title(name);ax.legend(fontsize=8);ax.grid(alpha=.2)
fig.suptitle('Grid study: steady SIMPLE iteration 2500; D33 remains coarse at the outlet');fig.savefig(B/'figures/grid_convergence.png');plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(11,3.8),layout='constrained')
for name,ax in zip(['C1_downstream_D102','hypothetical_D33'],axes):
 text=(B/'cases'/name/'40x12/log.rhoSimpleFoam').read_text();steps=re.split(r'\nTime = (\d+)\n',text)
 for field in ['p','Ux','Uy','h']:
  xs=[];ys=[]
  for i in range(1,len(steps),2):
   vals=re.findall(r'Solving for '+field+r', Initial residual = ('+NUM+')',steps[i+1])
   if vals:xs.append(int(steps[i]));ys.append(float(vals[-1]))
  ax.semilogy(xs,np.maximum(ys,1e-16),label=field)
 ax.set_title(name+' / 480 cells');ax.set_xlabel('SIMPLE iteration (not seconds)');ax.set_ylabel('Initial linear-equation residual');ax.grid(alpha=.2);ax.legend(fontsize=8)
fig.savefig(B/'figures/residuals.png');plt.close(fig)
print('Created pressure_mach.png, grid_convergence.png, residuals.png, outlet profile CSVs')
