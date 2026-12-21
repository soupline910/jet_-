"""ASCII OpenFOAM geometry/field reader; independent of failing runtime functionObjects."""
from pathlib import Path
import re,numpy as np
NUM=r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?'
def block(text,key):
 m=re.search(r'\b'+re.escape(key)+r'\s*\{',text)
 if not m:return ''
 a=m.end();i=a;n=1
 while n:
  if text[i]=='{':n+=1
  elif text[i]=='}':n-=1
  i+=1
 return text[a:i-1]
def listbody(text):
 m=re.search(r'\n\s*(\d+)\s*\n\(\s*\n(.*?)\n\)\s*',text,re.S)
 if not m:raise ValueError('No list body')
 return int(m[1]),m[2]
def value(text,key,n,vector=False):
 if n==0:return np.empty((0,3)) if vector else np.empty(0)
 m=re.search(r'\b'+re.escape(key)+r'\s+(uniform|nonuniform)\s+(.+)',text,re.S)
 if not m:return None
 if m[1]=='uniform':
  a=np.array([float(x) for x in re.findall(NUM,m[2].split(';',1)[0])]);return np.tile(a,(n,1)) if vector else np.full(n,float(a[0]))
 m2=re.search(r'List<\w+>\s+(\d+)\s*\((.*?)\)\s*;',m[2],re.S)
 if not m2:raise ValueError('Malformed nonuniform')
 a=np.array([float(x) for x in re.findall(NUM,m2[2])]);return a.reshape((-1,3)) if vector else a
def mesh(case):
 d=Path(case)/'constant/polyMesh';_,s=listbody((d/'points').read_text());pts=np.asarray([float(x) for x in re.findall(NUM,s)]).reshape((-1,3))
 _,s=listbody((d/'faces').read_text());faces=[np.asarray([int(x) for x in f.split()]) for f in re.findall(r'\d+\(([^)]+)\)',s)]
 _,s=listbody((d/'owner').read_text());own=np.asarray([int(x) for x in re.findall(r'\d+',s)])
 _,s=listbody((d/'neighbour').read_text());nei=np.asarray([int(x) for x in re.findall(r'\d+',s)])
 nc=own.max()+1;sf=[];cf=[];vf=[];mf=[]
 for f in faces:
  p=pts[f];sf.append(.5*np.cross(p,np.roll(p,-1,axis=0)).sum(axis=0));cf.append(p.mean(axis=0));v=0.;m=np.zeros(3)
  for j in range(1,len(f)-1):
   dv=np.dot(p[0],np.cross(p[j],p[j+1]))/6;v+=dv;m+=dv*(p[0]+p[j]+p[j+1])/4
  vf.append(v);mf.append(m)
 vf=np.array(vf);mf=np.array(mf);V=np.bincount(own,weights=vf,minlength=nc)-np.bincount(nei,weights=vf[:len(nei)],minlength=nc)
 M=np.array([np.bincount(own,weights=mf[:,j],minlength=nc)-np.bincount(nei,weights=mf[:len(nei),j],minlength=nc) for j in range(3)]).T
 patches={};txt=(d/'boundary').read_text()
 for n in ['inlet','outlet','wall','wedgeLow','wedgeHigh','axis']:
  b=block(txt,n);patches[n]={'n':int(re.search(r'nFaces\s+(\d+)',b)[1]),'start':int(re.search(r'startFace\s+(\d+)',b)[1])}
 return {'points':pts,'faces':faces,'owner':own,'neighbour':nei,'Sf':np.array(sf),'Cf':np.array(cf),'V':V,'C':M/V[:,None],'patches':patches,'ncells':int(nc)}
def fields(case,time,m):
 out={}
 for n in ['p','T','rho','U','phi']:
  path=Path(case)/str(time)/n
  if not path.exists():continue
  txt=path.read_text();vec=n=='U';a={'internal':value(txt,'internalField',m['ncells'],vec)}
  for k,d in m['patches'].items():
   a[k]=value(block(block(txt,'boundaryField'),k),'value',d['n'],vec)
   if a[k] is None and n!='phi':a[k]=a['internal'][m['owner'][d['start']:d['start']+d['n']]]
  out[n]=a
 return out

