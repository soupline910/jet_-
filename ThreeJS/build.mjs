import { build } from 'esbuild';
import { readFileSync, writeFileSync, copyFileSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), sha=b=>createHash('sha256').update(b).digest('hex');
const json=p=>JSON.parse(readFileSync(resolve(root,p),'utf8'));
const models={}, engines=[];
function add(engine,variant,state,role,path,blend,expectedHash,expectedBlendHash,meshCount,boundsSizeM){
  const data=readFileSync(resolve(root,path)), native=readFileSync(resolve(root,blend));
  if(sha(data)!==expectedHash) throw Error('GLB hash mismatch: '+path);
  if(expectedBlendHash && sha(native)!==expectedBlendHash) throw Error('Blender hash mismatch: '+blend);
  const id=[engine,variant,state,role].join('::');
  models[id]={id,engine,variant,state,role,path,filename:path.split('/').pop(),blend,sha256:sha(data),blend_sha256:sha(native),bytes:data.length,meshCount,boundsSizeM,base64:data.toString('base64')};return id;
}
const c3=json('ThreeJS/assets/manifest.json'), c3qa=json('ThreeJS/assets/validation_report.json');
const c3glb='ThreeJS/assets/C3_local_fuel_clearance.glb', c3blend='Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend';
const c3id=add('turbojet','c3','static','cutaway',c3glb,c3blend,sha(readFileSync(resolve(root,c3glb))),c3.source.sha256_after,61,c3qa.physical_bbox_gltf_m.size);
const turboRoot='Turbojet/C5_Integrated_Core', tq=json(turboRoot+'/06_geometry/FINAL_GEOMETRY_VERIFICATION.json');
if(sha(readFileSync(resolve(root,turboRoot+'/shared/parameters.json')))!==tq.parameters_sha256) throw Error('Turbojet parameter hash mismatch');
const turbo={id:'turbojet',name:'Turbojet',ko:'터보제트',defaultVariant:'c3',report:turboRoot+'/README_KO.md',description:'압축기 · 디퓨저 · 연소실 / C3 기준과 C5 조건부 후보',variants:[{id:'c3',label:'C3 · 기존 국부 수정본',revision:'C3',states:['static'],sourceHash:c3.source.sha256_after,models:{static:{cutaway:c3id}},note:'기존 표시용 절개 모델입니다. 전체 형상·유체영역은 C5 후보에서 선택하세요.'}]};
for(const variant of ['minimal_change','performance_candidate']){
  const v={id:variant,label:variant==='minimal_change'?'C5 · 최소 변경안':'C5 · 성능 우선 후보',revision:tq.revision,states:['static'],sourceHash:tq.parameters_sha256,models:{static:{}},note:'미검증 설계 후보. 터빈 맵과 압축기 맵이 없어 자립 운전점·추력을 확정하지 않았습니다.'};
  for(const q of tq.independent_glb_count_bounds_role_checks.filter(x=>x.glb_file.includes('/'+variant+'/'))){
    const role=q.glb_file.includes('_physical_')?'physical':q.glb_file.includes('_presentation_')?'cutaway':'fluid';
    v.models.static[role]=add('turbojet',variant,'static',role,q.glb_file,q.glb_file.replace(/\.glb$/,'.blend'),q.glb_sha256,null,q.mesh_count,q.bounds_gltf_m.size);
  }turbo.variants.push(v);
}engines.push(turbo);
for(const [id,name,ko] of [['valveless','Valveless','무밸브 펄스제트'],['valved','Valved','밸브 펄스제트']]){
  const folder=name+'/C5_Integrated_Pulsejet', m=json(folder+'/06_geometry/manifest.json');
  if(sha(readFileSync(resolve(root,folder+'/shared/parameters.json')))!==m.parameters_sha256)throw Error(name+' parameter hash mismatch');
  const e={id,name,ko,defaultVariant:'minimum_change',report:folder+'/README_KO.md',description:id==='valveless'?'흡입관 · 연소실 · 배기관 / 무밸브 가스 교환':'흡입부 · 리드 밸브 · 연소실 · 배기관',variants:[]};
  for(const variant of ['minimum_change','acoustic_layout']){
    const v={id:variant,label:variant==='minimum_change'?'P5 · 최소 변경안':'P5 · 음향 배치 후보',revision:m.revision,states:id==='valved'?['lifted','closed']:['open'],sourceHash:m.parameters_sha256,models:{},note:'냉간 해석 후보. 음향 에너지 게이트 실패. 자립 연소·평균 추력·고온 수명은 입증하지 않았습니다.'};
    for(const q of m.models.filter(x=>x.variant===variant)){
      const role=q.role==='physical_full360'?'physical':q.role==='presentation_cutaway'?'cutaway':'fluid', state=q.reed_state;v.models[state]??={};
      v.models[state][role]=add(id,variant,state,role,folder+'/06_geometry/'+q.glb,folder+'/06_geometry/'+q.blend,q.glb_sha256,q.blend_sha256,q.mesh_count,[q.bounds_m.size[0],q.bounds_m.size[2],q.bounds_m.size[1]]);
    }e.variants.push(v);
  }engines.push(e);
}
const catalog={version:1,units:'m',dimensions:'mm',placement:'Translation only; no mesh scaling',engines,models};
mkdirSync('dist',{recursive:true});
const metadata=JSON.parse(JSON.stringify(catalog));for(const model of Object.values(metadata.models))delete model.base64;
writeFileSync('assets/engine_catalog.json',JSON.stringify(metadata,null,2)+'\n');
async function bundle(entry){const b=await build({entryPoints:[entry],bundle:true,format:'iife',minify:true,write:false,legalComments:'inline',target:['es2020']});return b.outputFiles[0].text.replaceAll('</script','<\\/script');}
const js=await bundle('src/viewer.js');
const html=readFileSync('src/template.html','utf8').replace('__CATALOG_JSON__',()=>JSON.stringify(catalog).replaceAll('<','\\u003c')).replace('__VIEWER_BUNDLE__',()=>js);
writeFileSync('dist/index.html',html);
const legacyBundle=await bundle('src/legacy_viewer.js');
const legacy=readFileSync('src/legacy_template.html','utf8').replace('__MODEL_BASE64__',readFileSync('assets/C3_local_fuel_clearance.glb').toString('base64')).replace('__VIEWER_BUNDLE__',()=>legacyBundle);
writeFileSync('dist/turbojet-c3.html',legacy);
copyFileSync('assets/C3_local_fuel_clearance.glb','dist/C3_local_fuel_clearance.glb');copyFileSync('node_modules/three/LICENSE','dist/THREE_LICENSE.txt');
const manifest={engines:engines.map(x=>x.name),models:Object.keys(models).length,units:'m',dimensions:'mm',htmlBytes:Buffer.byteLength(html),html_sha256:sha(Buffer.from(html)),catalog_sha256:sha(readFileSync('assets/engine_catalog.json')),legacyC3Preserved:true,externalRuntimeDependencies:0};
writeFileSync('dist/build_manifest.json',JSON.stringify(manifest,null,2)+'\n');console.log(JSON.stringify(manifest,null,2));
