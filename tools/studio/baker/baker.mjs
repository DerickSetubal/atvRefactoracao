import * as THREE from 'three';
import {repairCell} from './repair.mjs';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const $=id=>document.getElementById(id), log=s=>{$('log').textContent+=s+'\n';$('log').scrollTop=$('log').scrollHeight;};
const status=s=>{$('status').textContent=s;log(s);console.log(s);};
let busy=false,paused=false,model,pivot,mixer,action,clip,cfg,basis,previewStore=null,frame=0,elapsed=0;
const scene=new THREE.Scene(), camera=new THREE.OrthographicCamera(-1,1,1,-1,.01,100);
const renderer=new THREE.WebGLRenderer({alpha:true,antialias:false,premultipliedAlpha:false});
renderer.setPixelRatio(1);renderer.setSize(640,640);renderer.setClearColor(0,0);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.NoToneMapping;$('preview').appendChild(renderer.domElement);
scene.add(new THREE.HemisphereLight(0xc8dfff,0x48554d,1.4));const key=new THREE.DirectionalLight(0xffdfb5,2.2);key.position.set(3,5,4);scene.add(key);const rim=new THREE.DirectionalLight(0xc5ddff,1.1);rim.position.set(-4,2,-3);scene.add(rim);
let shaderError=null;renderer.debug.onShaderError=(gl,program,vs,fs)=>{shaderError=gl.getProgramInfoLog(program)+' '+gl.getShaderInfoLog(vs)+' '+gl.getShaderInfoLog(fs);status('ERROR shader: '+shaderError);};
function visit(fn){model.traverse(o=>{if(o.isMesh&&isVisible(o))fn(o);});}
function isVisible(o){for(let p=o;p;p=p.parent)if(!p.visible)return false;return true;}
function restore(store){if(!store)return;for(const [o,orig] of store){for(const m of [].concat(o.material))m.dispose();o.material=orig;}}
// Both passes use the exact same cutout predicate; body/eyes ignore texture alpha as glTF OPAQUE.
function materialFor(m,mode,o){
  if(m.transparent)throw Error('BLEND não suportado pelo contrato binário de cobertura: '+m.name);
  const masked=m.alphaTest>0;
  const cutoff=masked&&/feather/i.test(m.name)?Number($('cut').value):m.alphaTest;
  if(masked&&(!m.map||m.map.channel!==0||m.alphaMap||o.geometry.attributes.color?.itemSize===4))throw Error('MASK requer baseColor UV0 e sem alpha de vértice: '+m.name);
  if(masked&&(!Number.isFinite(cutoff)||cutoff<=0||cutoff>1))throw Error('Cutoff inválido');
  const common={side:m.side,transparent:false,opacity:1,depthWrite:true,depthTest:true,toneMapped:false,blending:THREE.NoBlending};
  const mat=mode==='normal'?new THREE.MeshNormalMaterial({...common,normalMap:m.normalMap||null,normalScale:m.normalScale?.clone()||new THREE.Vector2(1,1),normalMapType:m.normalMapType??THREE.TangentSpaceNormalMap,flatShading:!!m.flatShading}):new THREE.MeshBasicMaterial({...common,color:m.color?.clone()||new THREE.Color(0xffffff),map:m.map||null,vertexColors:!!m.vertexColors,fog:false});
  mat.customProgramCacheKey=()=>`chronos-r170-${mode}-${masked?'mask':'opaque'}`;
  mat.onBeforeCompile=s=>{
    if(masked){
      m.map.updateMatrix();s.uniforms.cookMask={value:m.map};s.uniforms.cookUV={value:m.map.matrix.clone()};s.uniforms.cookCutoff={value:cutoff};s.uniforms.cookOpacity={value:m.opacity};
      if(!s.vertexShader.includes('void main() {')||!s.fragmentShader.includes('void main() {'))throw Error('Shader r170 incompatível');
      s.vertexShader=s.vertexShader.replace('void main() {','varying vec2 vCookUV; uniform mat3 cookUV;\nvoid main() {\nvCookUV=(cookUV*vec3(uv,1.0)).xy;');
      s.fragmentShader=s.fragmentShader.replace('void main() {','varying vec2 vCookUV; uniform sampler2D cookMask; uniform float cookCutoff; uniform float cookOpacity;\nvoid main() {\nif(texture2D(cookMask,vCookUV).a*cookOpacity<cookCutoff) discard;');
    }
    if(mode==='albedo'){
      const marker='#include <alphatest_fragment>';if(!s.fragmentShader.includes(marker))throw Error('Shader albedo incompatível');
      s.fragmentShader=s.fragmentShader.replace(marker,marker+'\ndiffuseColor.a=1.0;');
    }
  };return mat;
}
function swap(mode){const store=new Map();try{visit(o=>{const orig=o.material;const mats=[].concat(orig).map(m=>materialFor(m,mode,o));store.set(o,orig);o.material=Array.isArray(orig)?mats:mats[0];});return store;}catch(e){restore(store);throw e;}}
function sample(i){mixer.setTime(clip.duration*i/cfg.frames);model.updateMatrixWorld(true);}
function computeBasis(){const box=new THREE.Box3();for(let i=0;i<cfg.frames;i++){sample(i);visit(o=>{box.union(new THREE.Box3().setFromObject(o,true));});}if(box.isEmpty())throw Error('Modelo sem geometria visível');const size=box.getSize(new THREE.Vector3());return{center:box.getCenter(new THREE.Vector3()),half:Math.max(size.x,size.y,size.z)*.62, radius:size.length()*.55};}
function rotation(){const v=["pitch","yaw","roll"].map(k=>Number($(k).value));if(v.some(x=>!Number.isFinite(x)||Math.abs(x)>180))throw Error("Rotação inválida");return v;}
function poseModel(){const [x,y,z]=rotation();pivot.rotation.set(THREE.MathUtils.degToRad(x),THREE.MathUtils.degToRad(y),THREE.MathUtils.degToRad(z),"YXZ");pivot.updateMatrixWorld(true);}
function poseCamera(){poseModel();const zoom=Number($("zoom").value);if(!Number.isFinite(zoom)||zoom<.5||zoom>1.4)throw Error("Zoom inválido");const half=(rotation().some(v=>v!==0)?Math.max(basis.half,basis.radius):basis.half)/zoom;const a=THREE.MathUtils.degToRad(Number($('az').value)),e=THREE.MathUtils.degToRad(Number($('el').value));const d=Math.max(basis.half*6,1);camera.left=-half;camera.right=half;camera.top=half;camera.bottom=-half;camera.near=.001;camera.far=d*4;camera.position.copy(basis.center).add(new THREE.Vector3(Math.cos(a)*Math.cos(e),Math.sin(e),Math.sin(a)*Math.cos(e)).multiplyScalar(d));camera.lookAt(basis.center);camera.updateProjectionMatrix();camera.updateMatrixWorld();}
function preview(){restore(previewStore);previewStore=$('mode').value==='lit'?null:swap($('mode').value);poseCamera();}
function tick(t){requestAnimationFrame(tick);if(busy||!model||!basis)return;if(!paused){frame=Math.floor(t/1000/clip.duration*cfg.frames)%cfg.frames;$('frame').value=frame;}try{sample(frame);poseCamera();renderer.render(scene,camera);}catch(e){if($("status").textContent!=="ERROR "+e.message)status("ERROR "+e.message);}}
function encode(v){v/=255;return Math.round(255*(v<=.0031308?12.92*v:1.055*v**(1/2.4)-.055));}
function renderAtlas(mode){
 const s=cfg.cell,w=s*cfg.cols,h=s*cfg.rows,atlas=document.createElement('canvas');atlas.width=w;atlas.height=h;const ctx=atlas.getContext('2d'),alpha=new Uint8Array(w*h);
 const rt=new THREE.WebGLRenderTarget(s,s,{format:THREE.RGBAFormat,type:THREE.UnsignedByteType,depthBuffer:true,stencilBuffer:false});
 rt.texture.colorSpace=THREE.NoColorSpace;const pixels=new Uint8Array(s*s*4);let store;
 try{store=swap(mode);for(let i=0;i<cfg.frames;i++){sample(i);renderer.setRenderTarget(rt);renderer.clear(true,true,true);renderer.render(scene,camera);if(shaderError)throw Error(shaderError);renderer.readRenderTargetPixels(rt,0,0,s,s,pixels);const im=ctx.createImageData(s,s),ox=(i%cfg.cols)*s,oy=Math.floor(i/cfg.cols)*s;let covered=0;
 for(let y=0;y<s;y++)for(let x=0;x<s;x++){const src=((s-1-y)*s+x)*4,dst=(y*s+x)*4,a=pixels[src+3];alpha[(oy+y)*w+ox+x]=a;if(!a)continue;covered++;for(let k=0;k<3;k++)im.data[dst+k]=mode==='albedo'?encode(pixels[src+k]):pixels[src+k];im.data[dst+3]=a;}
 if(!covered)throw Error('Frame vazio '+(i+1));ctx.putImageData(im,ox,oy);log(`${mode} ${i+1}/${cfg.frames}`);
 }}finally{renderer.setRenderTarget(null);rt.dispose();restore(store);}return {atlas,alpha};
}
const blob=canvas=>new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('PNG encode')), 'image/png'));
async function post(path,data){const r=await fetch(path,{method:'POST',body:data});const j=await r.json();if(!r.ok)throw Error(j.error||r.status);return j;}
async function bake(){if(busy)return;busy=true;$('bake').disabled=true;for(const id of ['az','el','cut','mode','pause','frame','roi','repair','yaw','pitch','roll','zoom','tool','resetRotation'])$(id).disabled=true;shaderError=null;
 try{restore(previewStore);previewStore=null;poseCamera();status('Renderizando par de passes…');await new Promise(r=>setTimeout(r,20));const a=renderAtlas('albedo'),n=renderAtlas('normal');let diff=0;for(let i=0;i<a.alpha.length;i++)if(a.alpha[i]!==n.alpha[i])diff++;if(diff)throw Error('Cobertura divergente: '+diff+' pixels; exportação bloqueada');
 const repair={holes:0,pixels:0,roi:null,maxArea:Number($('repair').value)};
 if(repair.maxArea){
  if(!Number.isInteger(repair.maxArea)||repair.maxArea<1||repair.maxArea>128)throw Error('Área máxima inválida');
  repair.roi=$('roi').value.split(',').map(v=>Number(v.trim()));const ac=a.atlas.getContext('2d'),nc=n.atlas.getContext('2d'),s=cfg.cell;
  for(let i=0;i<cfg.frames;i++){const x=(i%cfg.cols)*s,y=Math.floor(i/cfg.cols)*s,ai=ac.getImageData(x,y,s,s),ni=nc.getImageData(x,y,s,s);const r=repairCell(ai.data,ni.data,s,repair.roi,repair.maxArea);repair.holes+=r.holes;repair.pixels+=r.pixels;ac.putImageData(ai,x,y);nc.putImageData(ni,x,y);}
  log(`REPAIR: ${repair.holes} lacunas, ${repair.pixels} pixels; aprovação visual obrigatória`);
 }
 const meta=['albedo','normal'].map(mode=>({source:cfg.source,clip:clip.name,frames:cfg.frames,cols:cfg.cols,rows:cfg.rows,cell:cfg.cell,atlas_width:cfg.cols*cfg.cell,atlas_height:cfg.rows*cfg.cell,mode,duration:clip.duration,version:2,color_space:mode==='albedo'?'srgb':'linear',normal_space:mode==='normal'?'view_xyz':null}));
 const report={source_sha256:cfg.source_sha256,three_revision:THREE.REVISION,azimuth:Number($('az').value),elevation:Number($('el').value),model_rotation_degrees:{yaw:rotation()[1],pitch:rotation()[0],roll:rotation()[2],order:"YXZ"},zoom:Number($("zoom").value),feather_cutoff:Number($('cut').value),alpha_mismatch:diff,repair,coverage_policy:'glTF OPAQUE forced alpha 1; MASK shared predicate; optional bounded ROI repair; no silhouette fill',status:'candidate_not_visually_approved'};
 await post('atlas.png',await blob(a.atlas));await post('normal.png',await blob(n.atlas));await post('manifest.json',JSON.stringify(meta,null,2));await post('report.json',JSON.stringify(report,null,2));const r=await post('commit','');status('BAKE_OK • '+r.output+' • volte ao Studio para validar');
 }catch(e){status('ERROR '+e.message);$('bake').disabled=false;}finally{busy=false;for(const id of ['az','el','cut','mode','pause','frame','roi','repair','yaw','pitch','roll','zoom','tool','resetRotation'])$(id).disabled=false;try{preview();}catch(e){status('ERROR '+e.message);}}}
let dragStart=null, dragTransform=null;
function wrapAngle(v){return ((v+180)%360+360)%360-180;}
function invalidateROI(){ $("roi").value="";$("selection").style.display="none";}
$("resetRotation").onclick=()=>{for(const k of ["yaw","pitch","roll"])$(k).value=0;invalidateROI();};
for(const k of ["yaw","pitch","roll","zoom","az","el"])$(k).addEventListener("input",invalidateROI);
function coord(e){const r=renderer.domElement.getBoundingClientRect();return [Math.max(0,Math.min(cfg.cell,Math.floor((e.clientX-r.left)*cfg.cell/r.width))),Math.max(0,Math.min(cfg.cell,Math.floor((e.clientY-r.top)*cfg.cell/r.height)))];}
function drawROI(p,q){const r=renderer.domElement.getBoundingClientRect(),panel=$('preview').getBoundingClientRect(),sel=$('selection');const x=Math.min(p[0],q[0]),y=Math.min(p[1],q[1]),w=Math.abs(p[0]-q[0]),h=Math.abs(p[1]-q[1]);Object.assign(sel.style,{display:'block',left:(r.left-panel.left+x*r.width/cfg.cell)+'px',top:(r.top-panel.top+y*r.height/cfg.cell)+'px',width:(w*r.width/cfg.cell)+'px',height:(h*r.height/cfg.cell)+'px'});}
renderer.domElement.addEventListener('pointerdown',e=>{if(busy||!cfg||!model)return;renderer.domElement.setPointerCapture(e.pointerId);if($("tool").value!=="roi"){dragTransform={x:e.clientX,y:e.clientY,tool:$("tool").value};return;}paused=true;dragStart=coord(e);});
renderer.domElement.addEventListener('pointermove',e=>{if(dragTransform){const dx=e.clientX-dragTransform.x,dy=e.clientY-dragTransform.y;dragTransform.x=e.clientX;dragTransform.y=e.clientY;if(dragTransform.tool==="orbit"){$("az").value=wrapAngle(Number($("az").value)-dx*.5);$("el").value=Math.max(-30,Math.min(30,Number($("el").value)+dy*.4));}else{$("yaw").value=wrapAngle(Number($("yaw").value)+dx*.5);$("pitch").value=wrapAngle(Number($("pitch").value)+dy*.5);}invalidateROI();}else if(dragStart)drawROI(dragStart,coord(e));});
renderer.domElement.addEventListener('pointerup',e=>{if(dragTransform){dragTransform=null;return;}if(!dragStart)return;const q=coord(e),p=dragStart;dragStart=null;const roi=[Math.min(p[0],q[0]),Math.min(p[1],q[1]),Math.max(p[0],q[0]),Math.max(p[1],q[1])];if(roi[0]<roi[2]&&roi[1]<roi[3]){$('roi').value=roi.join(',');drawROI(p,q);log('ROI '+roi.join(',')+' | área 0 = desativado');}else $('selection').style.display='none';});
renderer.domElement.addEventListener('pointercancel',()=>{dragStart=null;dragTransform=null;});
$('pause').onclick=()=>{paused=!paused;};$('frame').oninput=()=>{paused=true;frame=Number($('frame').value);};$('mode').onchange=$('cut').onchange=()=>{if(model&&!busy)try{preview();}catch(e){status('ERROR '+e.message);}};$('bake').onclick=bake;$('cancel').onclick=()=>post('cancel','').then(()=>status('Cancelado')).catch(e=>status(e.message));
try{if(THREE.REVISION!=='170')throw Error('Three.js r170 obrigatório');cfg=await (await fetch('config')).json();$('job').textContent=`${cfg.source} • ${cfg.frames} quadros • ${cfg.cols}×${cfg.rows} • ${cfg.cell}px`;$('frame').max=cfg.frames-1;const gltf=await new GLTFLoader().loadAsync('model.glb');model=gltf.scene;scene.add(model);model.traverse(o=>{if(/^(Plane|Cylinder)(_|$)/i.test(o.name))o.visible=false;});clip=gltf.animations.find(c=>c.name===cfg.clip);if(!clip)throw Error('Clipe não encontrado. Disponíveis: '+gltf.animations.map(c=>c.name).join(', '));mixer=new THREE.AnimationMixer(model);action=mixer.clipAction(clip);action.play();basis=computeBasis();pivot=new THREE.Group();pivot.position.copy(basis.center);const offset=new THREE.Group();offset.position.copy(basis.center).negate();scene.add(pivot);pivot.add(offset);offset.add(model);poseModel();preview();$('bake').disabled=false;status('READY — confira o perfil e as costas; pause para inspecionar');requestAnimationFrame(tick);}catch(e){status('ERROR '+e.message);}
