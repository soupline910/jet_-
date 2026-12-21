#!/usr/bin/env python3
"""Classify SAVED BVH candidates using a separate stdlib triangle algorithm.

This does not turn unreported/unclassified BVH pairs into a zero-intersection
claim. A candidate at a shared geometric vertex remains explicitly unresolved.
"""
from collections import Counter
import json
import math
from pathlib import Path
from independent_glb import read_world,sha

ROOT=Path(__file__).resolve().parents[3]
EPS=1e-10


def sub(a,b):return [a[k]-b[k] for k in range(3)]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def norm(a):return math.sqrt(dot(a,a))


def plane(t):
    n=cross(sub(t[1],t[0]),sub(t[2],t[0]));length=norm(n)
    return ([x/length for x in n],length/2) if length>2e-20 else (None,length/2)


def point_in_tri(p,t,n):
    return all(dot(cross(sub(t[(i+1)%3],t[i]),sub(p,t[i])),n)>=-EPS*max(norm(sub(t[(i+1)%3],t[i])),EPS) for i in range(3))


def coplanar_area(a,b,n):
    drop=max(range(3),key=lambda i:abs(n[i]));keep=[i for i in range(3) if i!=drop]
    aa=[[p[i] for i in keep] for p in a];bb=[[p[i] for i in keep] for p in b]
    def orient(a,b,p):return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    sign=1 if orient(bb[0],bb[1],bb[2])>=0 else -1
    polygon=aa
    for i in range(3):
        if not polygon:break
        first,second=bb[i],bb[(i+1)%3];previous=polygon[-1];prev=sign*orient(first,second,previous);new=[]
        for current in polygon:
            cur=sign*orient(first,second,current)
            if (cur>=0)!=(prev>=0):
                frac=prev/(prev-cur);new.append([previous[k]+frac*(current[k]-previous[k]) for k in range(2)])
            if cur>=0:new.append(current)
            previous,prev=current,cur
        polygon=new
    if len(polygon)<3:return 0.
    area=abs(sum(polygon[i][0]*polygon[(i+1)%len(polygon)][1]-polygon[(i+1)%len(polygon)][0]*polygon[i][1] for i in range(len(polygon))))/2
    return area/max(abs(n[drop]),1e-30)


def classify(a,b):
    na,area=plane(a);nb,areab=plane(b)
    if na is None or nb is None:return {"kind":"degenerate_triangle_candidate","minimum_triangle_area_m2":min(area,areab)}
    da=[dot(na,sub(p,a[0])) for p in b];db=[dot(nb,sub(p,b[0])) for p in a]
    if all(x>EPS for x in da) or all(x<-EPS for x in da) or all(x>EPS for x in db) or all(x<-EPS for x in db):
        return {"kind":"separated_planes_at_declared_epsilon"}
    shared=sum(any(math.dist(p,q)<=EPS for q in b) for p in a)
    if shared:return {"kind":"shared_geometric_vertex_candidate_unclassified","shared_vertices":shared}
    if max(abs(x) for x in da+db)<=EPS and norm(cross(na,nb))<=1e-8:
        overlap=coplanar_area(a,b,na)
        return {"kind":"coplanar_positive_area_overlap" if overlap>1e-20 else "coplanar_contact_or_separation",
                "overlap_area_m2":overlap}
    points=[]
    for t,other,n,distances in [(a,b,nb,db),(b,a,na,da)]:
        for i in range(3):
            p,q=t[i],t[(i+1)%3];dp,dq=distances[i],distances[(i+1)%3]
            if abs(dp)<=EPS and point_in_tri(p,other,n):points.append(p)
            if dp*dq<0 and abs(dp-dq)>EPS:
                f=dp/(dp-dq);r=[p[k]+f*(q[k]-p[k]) for k in range(3)]
                if point_in_tri(r,other,n):points.append(r)
    length=max((math.dist(p,q) for p in points for q in points),default=0.)
    both_straddle=min(da)<-EPS and max(da)>EPS and min(db)<-EPS and max(db)>EPS
    return {"kind":"proper_noncoplanar_crossing" if length>EPS and both_straddle else "edge_touch_or_tolerance_unclassified",
            "intersection_segment_length_m":length,"both_triangles_straddle_other_plane":both_straddle}


def main():
    declaration={"distance_epsilon_m":EPS,"area_floor_m2":1e-20,"scope":"Mathematical candidate classification only; no geometry mutation. Shared geometric vertices and edge contacts remain unclassified. Prefer separately tagged complete candidate readback when available; otherwise declare any unstored pairs.","declared_before_results":True}
    tests=[("crossing",[(0,0,0),(2,0,0),(0,2,0)],[(.5,-.2,-1),(.5,1,1),(.5,1,-1)],"proper_noncoplanar_crossing"),
           ("separate",[(0,0,0),(1,0,0),(0,1,0)],[(0,0,1),(1,0,1),(0,1,1)],"separated_planes_at_declared_epsilon"),
           ("coplanar",[(0,0,0),(2,0,0),(0,2,0)],[(.2,.2,0),(.5,.2,0),(.2,.5,0)],"coplanar_positive_area_overlap")]
    checks=[{"name":name,"expected":expected,"actual":classify(a,b)} for name,a,b,expected in tests]
    if any(c["actual"]["kind"]!=c["expected"] for c in checks):raise AssertionError(checks)
    for engine in ["Turbojet","Valveless","Valved"]:
        directory=ROOT/engine/"C6_Verification/geometry";config=directory/"intersection_classification_predeclared.json"
        if not config.exists():config.write_text(json.dumps(declaration,indent=2)+"\n")
        results=[]
        inventory=json.loads((directory/'model_inventory.json').read_text())
        selected=[]
        for model in inventory['models']:
            f=ROOT/model['run_directory']/'fresh_blend.json'
            alternate=f.parent.with_name(f.parent.name+('_double_unit_scale' if model['scope']=='retained_original' else '_all_bvh_pairs'))/'fresh_blend.json'
            if alternate.exists():f=alternate
            selected.append(f)
        for f in selected:
            d=json.loads(f.read_text());objects=[]
            for obj in d["mesh_objects"]:
                check=obj["self_intersection_candidate_check"];pairs=check.get("all_pairs",check.get("first_100_pairs",[]))
                if not pairs:continue
                v,t=read_world(obj,f.parent);classified=[]
                for i,j in pairs:classified.append({"pair":[i,j],**classify([v[k] for k in t[i]],[v[k] for k in t[j]])})
                objects.append({"name":obj["object_name"],"vertices_sha256":obj["vertices_sha256"],"triangles_sha256":obj["triangles_sha256"],
                    "BVH_candidate_total":check["nonadjacent_BVH_overlap_pairs"],"classified_candidates":len(classified),
                    "not_saved_candidates":check["nonadjacent_BVH_overlap_pairs"]-len(classified),
                    "classification_counts":dict(Counter(p["kind"] for p in classified)),"pairs":classified})
            results.append({"model":f.parent.name,"fresh_readback_sha256":sha(f),"objects":objects})
        out={"execution":"COMPLETED","numerical":"NOT_ASSESSED","model_applicability":"CONDITIONAL","experimental_validation":"NOT_APPLICABLE",
             "mathematical_tests":checks,"declaration":declaration,"models":results,"script_sha256":sha(__file__),
             "interpretation":"Proper crossing/coplanar area overlap is a geometric finding for those saved pairs only. Unknown pairs, overlap volumes and fluid-metal partition remain NOT_ASSESSED; zero confirmed crossings is not an engine geometry PASS."}
        (directory/"intersection_classification.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
        counts=Counter(p["kind"] for r in results for o in r["objects"] for p in o["pairs"])
        print(engine,dict(counts))


if __name__=="__main__":main()
