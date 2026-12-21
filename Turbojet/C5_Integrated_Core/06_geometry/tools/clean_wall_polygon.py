"""Normalize offset-wall polygons with Clipper2 NonZero fill before revolving.
Miter offsets near a curvature/line transition may fold back across themselves;
a valid physical wall must use a simple filled outline, not overlapping facets.
"""
import json,sys
from pathlib import Path
try:import manifold3d as md
except ImportError:sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
import numpy as np
p=json.loads(Path(sys.argv[1]).read_text());cs=md.CrossSection([np.asarray(p['polygon_xr_m'],dtype=np.float64)],md.FillRule.NonZero);polys=cs.to_polygons();assert len(polys)==1,'Offset requires multiple shells/hole handling';q=polys[0].tolist()
Path(sys.argv[2]).write_text(json.dumps({'polygon_xr_m':q,'audit':{'backend':'manifold3d3.5.1 / Clipper2 NonZero fill','parameters_sha256':p['parameters_sha256'],'input_vertices':len(p['polygon_xr_m']),'output_vertices':len(q),'valid_filled_wall_area_m2':cs.area(),'purpose':'Resolve miter-offset self-overlap without altering nominal fluid boundary or wall-thickness design variable'}},separators=(',',':'))+'\n')
