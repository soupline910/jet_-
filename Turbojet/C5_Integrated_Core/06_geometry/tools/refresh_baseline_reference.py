"""Refresh C5 comparison provenance in baseline GLB, never C3 source geometry."""
from pathlib import Path
import sys,json,hashlib,struct
ROOT=Path(__file__).resolve().parents[1];raw=(ROOT.parent/'shared/parameters.json').read_bytes();p=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();folder=ROOT/'baseline';path=folder/'C3_local_fuel_clearance.glb';before=path.read_bytes();jlen,jkind=struct.unpack_from('<II',before,12);j=json.loads(before[20:20+jlen]);offset=20+jlen;blen,bkind=struct.unpack_from('<II',before,offset);binary=before[offset+8:offset+8+blen]
canonical=lambda q:hashlib.sha256(json.dumps(q,sort_keys=True,separators=(',',':')).encode()).hexdigest()
fields=['meshes','accessors','bufferViews','buffers','nodes'];geometry_before=canonical({k:j[k] for k in fields})
scene=j['scenes'][j.get('scene',0)];extras=scene.setdefault('extras',{});extras['parameters_sha256']=sha;extras['reference_parameter_revision']=p['revision'];extras['C5_reference_parameter_role']='Comparison provenance only: C3 original geometry was NOT designed or regenerated from C5 parameters'
data=json.dumps(j,separators=(',',':'),ensure_ascii=False).encode();data+=b' '*((-len(data))%4);total=12+8+len(data)+8+len(binary);after=struct.pack('<4sII',b'glTF',2,total)+struct.pack('<II',len(data),jkind)+data+struct.pack('<II',len(binary),bkind)+binary;path.write_bytes(after)
assert canonical({k:j[k] for k in fields})==geometry_before
manifest=json.loads((folder/'manifest.json').read_text());manifest['parameters_sha256']=sha;manifest['reference_parameter_revision']=p['revision'];manifest['C5_parameter_role']='Current comparison-reference metadata only; unchanged C3 original source geometry'
sys.path.insert(0,str(ROOT.parents[2]/'Turbojet/ThreeJS/tools'));from validate_glb import validate
report,glb,geometry=validate(path,manifest);report['parameters_sha256']=sha;report['parameter_role']=manifest['C5_parameter_role'];report['glb_sha256']=hashlib.sha256(after).hexdigest();manifest['glb_sha256']=report['glb_sha256'];manifest['validation']=report
(folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');(folder/'validation_report.json').write_text(json.dumps(report,indent=2)+'\n')
proof={'parameters_sha256':sha,'revision':p['revision'],'C3_source_sha256_unchanged':p['baseline']['blend_sha256'],'old_glb_sha256':hashlib.sha256(before).hexdigest(),'new_glb_sha256':hashlib.sha256(after).hexdigest(),'binary_chunk_sha256_before_and_after':hashlib.sha256(binary).hexdigest(),'geometry_json_fields_sha256_before_and_after':geometry_before,'binary_vertex_index_data_bit_identical':True,'geometry_nodes_accessors_mesh_definitions_unchanged':True,'only_scene_comparison_reference_metadata_updated':True}
(folder/'metadata_reference_refresh.json').write_text(json.dumps(proof,indent=2)+'\n');print('C5_BASELINE_REFERENCE_METADATA_PASS',sha)
