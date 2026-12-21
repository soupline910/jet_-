"""Conditional design-variable blade loft; no measured aerodynamics or stresses.
Beta is relative flow angle FROM TANGENTIAL, not axial/meridional.
The local camber equation is dtheta/ds_meridional = -cot(beta)/r.
"""
import math
from mathutils import Vector
from mesh_kernel import mesh,lathe


def interp(table,t):
    if t<=table[0][0]:return table[0][1]
    for a,b in zip(table,table[1:]):
        if t<=b[0]:return a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0])
    return table[-1][1]


def interp_curve(points,t):
    u=t*(len(points)-1);i=min(int(u),len(points)-2);a=u-i
    return [points[i][j]*(1-a)+points[i+1][j]*a for j in range(2)]


def blades(config,ncirc,material,collection):
    """Build finite-volume blade lofts with hub/mid/shroud angle variables."""
    hub=config['meridional_hub_xr_m'];shroud=config['meridional_shroud_xr_m']
    table=config['beta_table_deg'];thick=config['thickness_table_m'];gap=config['tip_clearance_m']
    nt=config['streamwise_samples'];ns=config['spanwise_samples']
    ts=[i/(nt-1) for i in range(nt)]
    span=[i/(ns-1) for i in range(ns)]
    surfaces=[]
    for v in span:
        xr=[];beta=[]
        for t in ts:
            h=interp_curve(hub,t);s=interp_curve(shroud,t);s[1]-=gap
            xr.append([h[0]*(1-v)+s[0]*v,h[1]*(1-v)+s[1]*v])
            if v<=.5:
                a=interp(list(zip(table['t'],table['hub'])),t);b=interp(list(zip(table['t'],table['mid'])),t);w=2*v
            else:
                a=interp(list(zip(table['t'],table['mid'])),t);b=interp(list(zip(table['t'],table['shroud'])),t);w=2*v-1
            beta.append(math.radians(a*(1-w)+b*w))
        theta=[0.]*nt
        for j in range(nt-2,-1,-1):
            ds=math.hypot(xr[j+1][0]-xr[j][0],xr[j+1][1]-xr[j][1])
            f0=-1/(math.tan(beta[j])*xr[j][1]);f1=-1/(math.tan(beta[j+1])*xr[j+1][1])
            theta[j]=theta[j+1]-(f0+f1)*ds/2
        surfaces.append([(xr[j][0],xr[j][1],theta[j]) for j in range(nt)])
    objects=[];main=config['blade_count'];split=config['splitter_count']
    rows=[('main',i,2*math.pi*i/main,0.) for i in range(main)]
    rows += [('splitter',i,2*math.pi*(i+.5)/split,config['splitter_start_t']) for i in range(split)] if split else []
    for typ,index,phase,tstart in rows:
        start=min(range(nt),key=lambda j:abs(ts[j]-tstart));use=list(range(start,nt));nu=len(use)
        mid=[]
        for i,v in enumerate(span):
            for j in use:
                x,r,theta=surfaces[i][j];a=theta+phase
                mid.append(Vector((x,r*math.cos(a),r*math.sin(a))))
        verts=[]
        for side in [-1,1]:
            for i,v in enumerate(span):
                for k,j in enumerate(use):
                    left=mid[i*nu+max(0,k-1)];right=mid[i*nu+min(nu-1,k+1)]
                    low=mid[max(0,i-1)*nu+k];high=mid[min(ns-1,i+1)*nu+k]
                    normal=(right-left).cross(high-low).normalized()
                    h=interp(list(zip(thick['t'],thick['value'])),ts[j])/2
                    verts.append(tuple(mid[i*nu+k]+normal*(side*h)))
        layer=ns*nu;faces=[]
        for side in range(2):
            for i in range(ns-1):
                for k in range(nu-1):
                    a=side*layer+i*nu+k;faces.append((a,a+1,a+nu+1,a+nu))
        for i in range(ns-1):
            for k in [0,nu-1]:
                a=i*nu+k;b=(i+1)*nu+k;faces.append((a,b,b+layer,a+layer))
        for k in range(nu-1):
            for i in [0,ns-1]:
                a=i*nu+k;b=a+1;faces.append((a,b,b+layer,a+layer))
        o=mesh('Compressor_'+typ+'_blade_'+str(index+1).zfill(2),verts,faces,material,collection)
        o['blade_definition']='Conditional new meridional/beta camber loft, normal thickness, tangential reference'
        o['theta_integration']='dtheta/ds=-cot(beta)/r, TE theta=0'
        o['blade_row']=typ;o['blade_start_t']=ts[start];o['not_fabrication_ready']=True
        o['allowed_attachment_intersection']='blade root/backplate contact, no fillet or manufacturing join designed'
        objects.append(o)
    return objects
