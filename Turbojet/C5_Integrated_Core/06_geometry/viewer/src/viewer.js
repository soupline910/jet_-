import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const data=JSON.parse(document.getElementById('assets').textContent),$=id=>document.getElementById(id),stage=$('stage');
const scene=new THREE.Scene();scene.background=new THREE.Color('#eef1ec');
const camera=new THREE.PerspectiveCamera(34,1,.001,20),renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;
stage.prepend(renderer.domElement);renderer.domElement.setAttribute('aria-label','C5 터보제트 조건부 형상의 3D 보기');
scene.add(new THREE.HemisphereLight(0xffffff,0x60736b,2));
for(const [color,intensity,pos] of [[0xfff3dd,3,[.2,.8,1]],[0xc4e2ff,1.3,[-.5,.3,-1]]]){let l=new THREE.DirectionalLight(color,intensity);l.position.set(...pos);scene.add(l)}
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.minDistance=.08;controls.maxDistance=3;
const grid=new THREE.GridHelper(1.6,32,0xc1ccbf,0xdce3d7);grid.position.set(.325,-.16,0);scene.add(grid);
const axis=new THREE.AxesHelper(.06);axis.position.set(-.03,-.14,0);scene.add(axis);
let model,meshes=[],variant='performance_candidate',role='cutaway',basePositions=new Map(),selected;
const raycaster=new THREE.Raycaster(),mouse=new THREE.Vector2();
const roleNames={physical:'360° 물리 형상',cutaway:'표시용 절개',fluid:'금속을 제외한 공기 영역'};
const nameMap={baseline:'C3 기준 형상',minimal_change:'최소 변경 후보',performance_candidate:'성능 우선 후보'};
function bytes(b64){const s=atob(b64),b=new Uint8Array(s.length);for(let i=0;i<s.length;i++)b[i]=s.charCodeAt(i);return b;}
function dispose(){if(!model)return;scene.remove(model);model.traverse(o=>{if(o.isMesh){o.geometry.dispose();for(let m of Array.isArray(o.material)?o.material:[o.material])m.dispose()}});model=null;meshes=[];basePositions.clear();selected=null;}
function visibility(){for(const o of meshes){o.visible=!o.userData.flow_annotation&&(!$('hide-case').checked||!o.name.includes('Packaging_case'));let base=basePositions.get(o);o.position.copy(base);if($('explode').checked&&role!=='fluid'&&variant!=='baseline'){let s=o.userData.assembly_stage;o.position.x+={compressor:-.072,diffuser:0,combustor:.085,fuel:.085,hot_interface:.15,exhaust:.20,case:0}[s]||0;if(s==='case')o.position.y+=.32;}}grid.visible=$('grid').checked;updateQA();}
function updateQA(){if(!model)return;let box=new THREE.Box3().setFromObject(model),size=box.getSize(new THREE.Vector3());window.__C5_QA={ready:true,variant,role,meshCount:meshes.length,visibleMeshes:meshes.filter(o=>o.visible).length,boundsSizeM:size.toArray(),parametersSHA:data.parametersSHA,sourceRoles:[...new Set(meshes.map(o=>o.userData.model_role||o.userData.viewer_role))]};}
function frame(){if(!model)return;const box=new THREE.Box3().setFromObject(model),center=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3());let distance=Math.max(size.x,1.4*size.y)/(2*Math.tan(THREE.MathUtils.degToRad(camera.fov)/2))*1.2;distance=Math.max(distance,.75);controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(-.24,.32,distance));controls.update();}
async function load(){
  dispose();$('loading').hidden=false;$('loading').textContent='실제 메시를 불러오는 중…';
  if(variant==='baseline')role='cutaway';$('role').value=role;[...$('role').options].forEach(o=>o.disabled=variant==='baseline'&&o.value!=='cutaway');
  const item=data.models[variant][role];if(!item){$('loading').textContent='이 형상 파일이 없습니다.';return;}
  const b=bytes(item.base64);const gltf=await new Promise((resolve,reject)=>new GLTFLoader().parse(b.buffer,'',resolve,reject));model=gltf.scene;scene.add(model);meshes=[];
  model.traverse(o=>{if(o.isMesh){meshes.push(o);basePositions.set(o,o.position.clone());for(let m of Array.isArray(o.material)?o.material:[o.material]){m.side=THREE.DoubleSide;if(role==='fluid'){m.color.set('#168cb1');m.metalness=.05;m.roughness=.38}}}});
  $('caption').textContent=nameMap[variant]+' / '+roleNames[role];$('part').textContent='부품을 클릭하면 이름과 치수를 확인할 수 있습니다.';
  $('note').textContent=variant==='baseline'?'C3 저장 메시를 보존한 원래 절개 모델입니다. 360° 물리 모델이 아니며 기존 날개는 설명용입니다.':role==='fluid'?'실제 돔·라이너 구멍과 3 mm 안쪽 공급 통로를 포함합니다. 압축기 방사 출구→연소기 출구의 공기 체적이며, 연료관 내강·터빈·연소 반응은 제외합니다. 뒤판 뒤 실제 0.3 mm 간극 공동과 미해결 축 밀봉 인터페이스를 포함하며, 해당 포트의 계산상 마감은 물리적 밀봉 벽이 아닙니다. CFD 격자·계산 유선이 아닙니다.':role==='physical'?'360° 고체 형상입니다. 새 날개는 공통 파라미터의 자오면·금속각·두께로 생성했습니다. 터빈/NGV는 경계 연결부이며 검증된 회전 날개가 없습니다.':'360° 저장 형상에서 표시를 위해 반쪽을 절개했습니다. 이 절개를 CFD 유체 벽이나 누설 경로로 사용하지 않습니다.';
  $('size').textContent=`${data.specs[variant].length_mm.toFixed(0)} × Ø${data.specs[variant].body_outer_diameter_mm.toFixed(0)} mm`;
  document.querySelectorAll('[data-variant]').forEach(b=>{b.classList.toggle('active',b.dataset.variant===variant);b.setAttribute('aria-pressed',b.dataset.variant===variant)});
  $('loading').hidden=true;visibility();frame();
}
for(let b of document.querySelectorAll('[data-variant]'))b.onclick=()=>{variant=b.dataset.variant;$('explode').checked=false;load()};
$('role').onchange=()=>{role=$('role').value;$('explode').checked=false;load()};
for(let id of ['hide-case','explode','grid'])$(id).onchange=visibility;
$('reset').onclick=()=>{$('hide-case').checked=false;$('explode').checked=false;visibility();frame()};
$('download').onclick=()=>{let item=data.models[variant][role];const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([bytes(item.base64)],{type:'model/gltf-binary'}));a.download=item.filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
let down;renderer.domElement.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY]);renderer.domElement.addEventListener('pointerup',e=>{if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;const rect=renderer.domElement.getBoundingClientRect();mouse.set((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1);raycaster.setFromCamera(mouse,camera);const hit=raycaster.intersectObjects(meshes).find(h=>h.object.visible);if(!hit)return;selected=hit.object;let size=new THREE.Box3().setFromObject(selected).getSize(new THREE.Vector3()).multiplyScalar(1000);$('part').textContent=selected.name+' · '+size.toArray().map(n=>n.toFixed(1)).join(' × ')+' mm';});
new ResizeObserver(()=>{const w=stage.clientWidth,h=stage.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}).observe(stage);
function tick(){requestAnimationFrame(tick);controls.update();renderer.render(scene,camera)}tick();load().catch(e=>{$('loading').textContent='모델을 불러오지 못했습니다: '+e.message;window.__C5_QA={error:e.message};throw e});
