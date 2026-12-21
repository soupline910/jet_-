import { createRequire } from 'node:module';
import { readFileSync,writeFileSync,mkdirSync,copyFileSync } from 'node:fs';
import { resolve,dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
const here=dirname(fileURLToPath(import.meta.url));process.chdir(here);
let require=createRequire(resolve(here,'package.json'));let build;try{({build}=require('esbuild'))}catch{require=createRequire('/workspace/sites/turbojet-c3-viewer/package.json');({build}=require('esbuild'))}
const pRaw=readFileSync('../../shared/parameters.json');const p=JSON.parse(pRaw);const sha=createHash('sha256').update(pRaw).digest('hex');
const models={baseline:{cutaway:{filename:'C3_local_fuel_clearance.glb',base64:readFileSync('../baseline/C3_local_fuel_clearance.glb').toString('base64')}}};
for(const v of ['minimal_change','performance_candidate']){models[v]={};for(const [role,suffix] of [['physical','physical_full360'],['cutaway','presentation_cutaway'],['fluid','fluid_full_annulus']]){let filename=v+'_'+suffix+'.glb';models[v][role]={filename,base64:readFileSync('../candidate/'+v+'/'+filename).toString('base64')}}}
const specs={baseline:{length_mm:650,body_outer_diameter_mm:180}};for(const [name,g] of Object.entries(p.geometry.variants))specs[name]={length_mm:1000*(g.case.x1_m-g.case.x0_m),body_outer_diameter_mm:2000*(g.case.inner_radius_m+g.case.wall_thickness_m),backface_cavity:g.backface_cavity||null};
const result=await build({entryPoints:['src/viewer.js'],bundle:true,format:'iife',minify:true,write:false,legalComments:'inline',target:['es2020'],nodePaths:[resolve(here,'node_modules'),'/workspace/sites/turbojet-c3-viewer/node_modules']});
const html=readFileSync('src/template.html','utf8').replace('__ASSETS__',()=>JSON.stringify({parametersSHA:sha,revision:p.revision,models,specs})).replace('__BUNDLE__',()=>result.outputFiles[0].text.replaceAll('</script','<\\/script')).replace('__REVISION__',p.revision).replace('__SHA_SHORT__',sha.slice(0,16));
mkdirSync('dist',{recursive:true});writeFileSync('dist/index.html',html);copyFileSync(resolve(dirname(require.resolve('three')),'..','LICENSE'),'dist/THREE_LICENSE.txt');writeFileSync('dist/build_manifest.json',JSON.stringify({parameters_sha256:sha,revision:p.revision,html_bytes:Buffer.byteLength(html),embedded_models:Object.values(models).reduce((n,v)=>n+Object.keys(v).length,0),external_runtime_requests:0},null,2));console.log('C5_OFFLINE_VIEWER_BUILT',Buffer.byteLength(html));
