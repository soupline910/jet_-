import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import reviewedPaths from '../assets/air_paths.json';

const $ = id => document.getElementById(id);
const container = $('stage');
const scene = new THREE.Scene();
scene.background = new THREE.Color('#ecefe9');
const camera = new THREE.PerspectiveCamera(34, 1, 0.001, 20);
let renderer;
try {
  renderer = new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'high-performance'});
} catch (e) {
  $('loading').innerHTML = '3D 표시를 시작하지 못했습니다.<br>브라우저의 하드웨어 가속 또는 WebGL 설정을 확인해 주세요.';
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
container.prepend(renderer.domElement);
renderer.domElement.setAttribute('aria-label', 'C3 국부 수정 터보제트 3D 모델. 마우스 드래그로 회전, 휠로 확대합니다.');
const pmrem = new THREE.PMREMGenerator(renderer);
const room = new RoomEnvironment();
scene.environment = pmrem.fromScene(room, 0.04).texture;
room.dispose(); pmrem.dispose();
scene.add(new THREE.HemisphereLight(0xffffff, 0x68746c, .65));
const sun = new THREE.DirectionalLight(0xfff9ed,2); sun.position.set(0.4,1,1);scene.add(sun);
const fill = new THREE.DirectionalLight(0xd8edff,.75);fill.position.set(-1,0.2,-1);scene.add(fill);
const controls = new OrbitControls(camera,renderer.domElement);
controls.enableDamping=true;controls.dampingFactor=.08;controls.minDistance=.02;controls.maxDistance=2.8;
controls.target.set(.325,.095,0);
const grid = new THREE.GridHelper(1.6,32,0xc5cec3,0xdde3d9);grid.position.set(.325,-.009,0);scene.add(grid);
const axes = new THREE.Group();axes.visible=false;scene.add(axes);
const lineMat = new THREE.LineBasicMaterial({color:0x758477,transparent:true,opacity:.65});
function line(points,mat=lineMat){const l=new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p))),mat);axes.add(l);return l;}
line([[0,-.025,.11],[.65,-.025,.11]]);
for(const x of [0,.65])line([[x,-.019,.11],[x,-.031,.11]]);
const repairPoint=new THREE.Vector3(.214,.175,0);
const ring = new THREE.Mesh(new THREE.TorusGeometry(.008,.00065,8,48),new THREE.MeshBasicMaterial({color:0xf16d37,depthTest:false}));
ring.position.copy(repairPoint);ring.renderOrder=10;scene.add(ring);
const pin = new THREE.Mesh(new THREE.SphereGeometry(.0017,12,8),new THREE.MeshBasicMaterial({color:0xf16d37,depthTest:false}));pin.position.copy(repairPoint);pin.renderOrder=11;scene.add(pin);
let model,meshList=[],selected=null,selectedMaterials=[],currentView='full',move=null;
const airPathGroup=new THREE.Group();airPathGroup.visible=false;scene.add(airPathGroup);
let routeCount=0;
const seenSegments=new Set();
for(const route of reviewedPaths.routes){
  const pts=route.pointsMM.map(([x,y,z])=>new THREE.Vector3(x*.001,z*.001,-y*.001));
  const color=route.id==='main'?0x096fba:0x7566bd;
  const material=new THREE.MeshBasicMaterial({color,transparent:true,opacity:.95,depthTest:false,depthWrite:false});
  for(let i=1;i<pts.length;i++){
    const a=pts[i-1],b=pts[i],delta=b.clone().sub(a),length=delta.length();
    const key=[...a.toArray(),...b.toArray()].map(n=>n.toFixed(7)).join(',');if(seenSegments.has(key))continue;seenSegments.add(key);
    const tube=new THREE.Mesh(new THREE.CylinderGeometry(.00048,.00048,length,8),material);tube.position.copy(a).add(b).multiplyScalar(.5);tube.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize());airPathGroup.add(tube);
    if(length>.010){const at=a.clone().lerp(b,.6),head=new THREE.Mesh(new THREE.ConeGeometry(.0019,.0045,12),material);head.position.copy(at);head.quaternion.copy(tube.quaternion);airPathGroup.add(head);}
  }
  routeCount++;
}
const selectionBox = new THREE.Box3Helper(new THREE.Box3(),0xf16d37);selectionBox.visible=false;scene.add(selectionBox);
const friendly = name => {
  const names={Radial_diffuser_return_path_outer:'수정한 디퓨저 복귀 유로 외벽',Fuel_connected_manifold_branches_and_inlet:'연료 입구 · 연결 매니폴드',Common_shaft_LINKS_COMPRESSOR_TO_TURBINE:'압축기–터빈 공통 축',Centrifugal_impeller_backplate_D140:'원심 압축기 뒷판',Centrifugal_impeller_central_eye_hub:'원심 압축기 입구 허브',Radial_diffuser_front_shroud:'디퓨저 앞 슈라우드',Radial_diffuser_back_shroud:'디퓨저 뒤 슈라우드',Radial_diffuser_return_path_inner:'디퓨저 복귀 유로 내벽',Central_axial_intake_eye:'압축기 축 방향 공기 입구',Blue_inlet_lip:'흡입구 립'};
  if(names[name])return names[name];
  if(name.includes('symbolic_blade'))return name.startsWith('Centrifugal')?'압축기 블레이드 · 개념 형상':'터빈 블레이드 · 개념 형상';
  if(name.includes('shell'))return '절개 외피';
  if(name.includes('liner'))return '연소실 라이너';
  if(name.includes('Nozzle')||name.includes('nozzle'))return '연료 노즐 · 개념 형상';
  return name.replaceAll('_',' ');
};
function isShell(o){return o.name.includes('shell_cutaway')||o.name.includes('full_envelope_rim');}
function isFlow(o){return Boolean(o.userData.flow_annotation)||/arrow|flow_visual/i.test(o.name);}
function setSelected(o){
  if(selected){const temp=Array.isArray(selected.material)?selected.material:[selected.material];temp.forEach(m=>m.dispose());selected.material=selectedMaterials;}
  selected=o;selectedMaterials=[];
  if(!o){selectionBox.visible=false;$('part-name').textContent='부품을 선택해 보세요';$('part-id').textContent='모델의 부품을 클릭하면 이름과 크기가 표시됩니다.';$('part-size').textContent='';return;}
  selectedMaterials=o.material;
  o.material=(Array.isArray(selectedMaterials)?selectedMaterials:[selectedMaterials]).map(m=>{const c=m.clone();c.emissive=new THREE.Color(0x7c3f13);c.emissiveIntensity=.32;return c;});
  selectionBox.box.setFromObject(o);selectionBox.visible=true;
  const size=selectionBox.box.getSize(new THREE.Vector3()).multiplyScalar(1000);
  $('part-name').textContent=friendly(o.name);$('part-id').textContent=o.name;
  $('part-size').textContent=`${size.x.toFixed(1)} × ${size.y.toFixed(1)} × ${size.z.toFixed(1)} mm`;
}
function applyVisibility(){
  const shell=$('shells').checked,flow=$('flows').checked;
  for(const o of meshList)o.visible=isFlow(o)?flow:o.name==='Centrifugal_impeller_backplate_D140'?$('backplate').checked:!isShell(o)||shell;
  airPathGroup.visible=$('airpaths').checked;
  $('air-note').hidden=!airPathGroup.visible;
  grid.visible=$('grid').checked;
  axes.visible=$('dimensions').checked;
  $('dimension-label').hidden=!axes.visible;
  if(selected&&!selected.visible)setSelected(null);
}
function view(name){
  currentView=name;
  const fullDistance=Math.max(1.10,.65/(2*Math.tan(THREE.MathUtils.degToRad(camera.fov)/2)*camera.aspect)*1.24);
  const airDistance=Math.max(.62,.35/(2*Math.tan(THREE.MathUtils.degToRad(camera.fov)/2)*camera.aspect)*1.32);
  const presets={full:{p:[.39,.40,fullDistance],t:[.325,.09,0]},repair:{p:[.248,.221,.145],t:[.214,.174,0]},inlet:{p:[-.30,.20,.25],t:[.115,.09,0]},airpath:{p:[.23,.32,airDistance],t:[.23,.092,0]}};
  const v=presets[name];move={start:performance.now(),fromP:camera.position.clone(),fromT:controls.target.clone(),toP:new THREE.Vector3(...v.p),toT:new THREE.Vector3(...v.t)};
  document.querySelectorAll('[data-view]').forEach(b=>{b.classList.toggle('active',b.dataset.view===name);b.setAttribute('aria-pressed',String(b.dataset.view===name));});
  $('view-caption').textContent={full:'전체 절개 모델',repair:'연료 입구 · 국부 수정 부위',inlet:'압축기 흡입구',airpath:'원판 둘레를 돌아가는 공기 경로'}[name];
  if(name==='airpath'){$('airpaths').checked=true;$('shells').checked=false;$('flows').checked=false;$('backplate').checked=true;applyVisibility();}
  $('repair-note').hidden=name!=='repair';
  if(name==='repair'&&model)setSelected(model.getObjectByName('Radial_diffuser_return_path_outer'));
  else setSelected(null);
}
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>view(b.dataset.view)));
for(const id of ['shells','flows','grid','dimensions','airpaths','backplate'])$(id).addEventListener('change',applyVisibility);
$('reset').addEventListener('click',()=>{for(const id of ['shells','grid','backplate'])$(id).checked=true;for(const id of ['flows','dimensions','airpaths'])$(id).checked=false;applyVisibility();view('full');});
$('clear-selection').addEventListener('click',()=>setSelected(null));
$('fullscreen').addEventListener('click',async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('app').requestFullscreen();}catch{$('status-text').textContent='이 브라우저에서는 전체 화면을 지원하지 않습니다.';}});
controls.addEventListener('start',()=>move=null);
const raycaster = new THREE.Raycaster(),pointer=new THREE.Vector2();let down=null;
renderer.domElement.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY];});
renderer.domElement.addEventListener('pointerup',e=>{
  if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
  const r=renderer.domElement.getBoundingClientRect();pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);raycaster.setFromCamera(pointer,camera);
  const hit=raycaster.intersectObjects(meshList.filter(m=>m.visible&&!isFlow(m)),false)[0];setSelected(hit?.object||null);
});
function resize(){const w=container.clientWidth,h=container.clientHeight;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
new ResizeObserver(resize).observe(container);resize();
camera.position.set(.39,.40,1.10);controls.update();
let frames=0;
function animate(now){requestAnimationFrame(animate);if(move){const t=Math.min(1,(now-move.start)/650),s=t*t*(3-2*t);camera.position.lerpVectors(move.fromP,move.toP,s);controls.target.lerpVectors(move.fromT,move.toT,s);if(t===1)move=null;}controls.update();ring.quaternion.copy(camera.quaternion);const pixel=2*camera.position.distanceTo(repairPoint)*Math.tan(THREE.MathUtils.degToRad(camera.fov)/2)/container.clientHeight;ring.scale.setScalar(pixel*10/.008);pin.scale.setScalar(pixel*2/.0017);renderer.render(scene,camera);frames++;updateOverlay();}
const projected=new THREE.Vector3();
function updateOverlay(){
  projected.copy(repairPoint).project(camera);const w=container.clientWidth,h=container.clientHeight;
  const tag=$('repair-tag');tag.style.left=`${(projected.x*.5+.5)*w}px`;tag.style.top=`${(-projected.y*.5+.5)*h}px`;tag.hidden=projected.z>1||Math.abs(projected.x)>1||Math.abs(projected.y)>1||!model;
}
requestAnimationFrame(animate);
function download(name,bytes,type){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([bytes],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);}
let rawBytes;
$('download-glb').addEventListener('click',()=>rawBytes&&download('C3_local_fuel_clearance.glb',rawBytes,'model/gltf-binary'));
$('download-html').addEventListener('click',()=>{const doc=document.documentElement.cloneNode(true);doc.querySelectorAll('canvas').forEach(c=>c.remove());doc.querySelector('#loading').hidden=false;doc.querySelector('#loading').innerHTML='<span class="loading-dot"></span>수정한 Blender 모델을 불러오는 중입니다.';const html='<!doctype html>\n'+doc.outerHTML;download('Turbojet_C3_ThreeJS.html',html,'text/html;charset=utf-8');});
async function load(){
  const encoded=document.getElementById('model-data').textContent.trim();
  rawBytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
  const gltf=await new GLTFLoader().parseAsync(rawBytes.buffer,'');model=gltf.scene;scene.add(model);
  model.traverse(o=>{if(!o.isMesh)return;meshList.push(o);const ms=Array.isArray(o.material)?o.material:[o.material];for(const m of ms){m.side=THREE.DoubleSide;m.roughness=Math.max(m.roughness,.38);m.envMapIntensity=.8;} });
  model.updateMatrixWorld(true);
  const physical=meshList.filter(o=>!isFlow(o));const box=new THREE.Box3();physical.forEach(o=>box.union(new THREE.Box3().setFromObject(o)));const size=box.getSize(new THREE.Vector3());
  const sizeMM=size.clone().multiplyScalar(1000);
  if(Math.abs(size.x-.65)>.002||Math.abs(size.y-.198)>.002||Math.abs(size.z-.18)>.002)throw new Error(`변환 치수 불일치: ${size.toArray()}`);
  $('status-text').textContent=`${physical.length}개 부품 · 실제 메시 변환`;
  $('loading').hidden=true;$('download-glb').disabled=false;$('download-html').disabled=false;
  applyVisibility();view(new URLSearchParams(location.search).get('view')==='airpath'?'airpath':'full');
  window.__viewer={ready:true,source:'C3_local_fuel_clearance.blend',meshCount:meshList.length,physicalCount:physical.length,boundsMeters:size.toArray(),repairPoint:repairPoint.toArray(),reviewedRouteCount:routeCount,reviewedSourceHash:reviewedPaths.sourceBlendSha256,getState:()=>({view:currentView,shells:$('shells').checked,flows:$('flows').checked,airpaths:airPathGroup.visible,backplate:$('backplate').checked,visibleMeshes:meshList.filter(o=>o.visible).length,selected:selected?.name||null,camera:camera.position.toArray(),target:controls.target.toArray(),frames}),projectPart:(name)=>{const o=model.getObjectByName(name);if(!o)return null;const p=new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()).project(camera),r=renderer.domElement.getBoundingClientRect();return{x:r.left+(p.x*.5+.5)*r.width,y:r.top+(-p.y*.5+.5)*r.height};}};
}
load().catch(e=>{console.error(e);$('loading').innerHTML='모델을 불러오지 못했습니다.<br>'+e.message;$('status-text').textContent='모델 로드 실패';window.__viewer={ready:false,error:e.message};});
