import * as THREE from "three";
import {nodes,events,pose,anchor,connections,nodeStatus} from "./scene-model.js";

const $=id=>document.getElementById(id);
const host=$("scene"), labels=$("scene-labels"), timeline=$("lab-time"), separation=$("lab-space"), angle=$("lab-angle"), play=$("lab-play");
const reduced=matchMedia("(prefers-reduced-motion: reduce)");
const C={paper:0xf5f1e7,ink:0x263b31,good:0x386b55,bad:0xb74736,pending:0x9b9b83,inactive:0xbcbfb0};
let time=0, running=false, frame=0,last=0,renderer,scene,camera,gridGroups=[],objects=new Map(),lines=new Map(),layerLabels=[],pulses=[],snapshot=null;
const key=(l,id)=>l+":"+id;
const v=a=>new THREE.Vector3(...a);
const label=(text,layer=false)=>{const n=document.createElement("span");n.className="scene-label"+(layer?" layer":"");n.textContent=text;labels.append(n);return n};
function material(color){return new THREE.MeshStandardMaterial({color,roughness:.82,metalness:.03})}
function makeMesh(geometry,color){return new THREE.Mesh(geometry,material(color))}
function lineMaterial(color,opacity,depthTest=true){return new THREE.LineBasicMaterial({color,transparent:opacity<1,opacity,depthTest,depthWrite:false})}
function makeLine(color,opacity,depthTest=true){const geometry=new THREE.BufferGeometry();geometry.setAttribute("position",new THREE.BufferAttribute(new Float32Array(6),3));const line=new THREE.Line(geometry,lineMaterial(color,opacity,depthTest));line.frustumCulled=false;return line}
function placeLine(line,a,b){const attr=line.geometry.getAttribute("position");attr.setXYZ(0,a[0],a[1],a[2]);attr.setXYZ(1,b[0],b[1],b[2]);attr.needsUpdate=true}
function project(point,pixel){const p=v(point).project(camera);return {x:(p.x+1)*pixel.width/2,y:(1-p.y)*pixel.height/2,z:p.z}}
function init(){
 renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:"high-performance"});
 renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));renderer.setClearColor(0x000000,0);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.NoToneMapping;
 host.prepend(renderer.domElement);
 scene=new THREE.Scene();camera=new THREE.OrthographicCamera(-8,8,8,-8,.1,100);
 scene.add(new THREE.HemisphereLight(0xfffbeb,0x6e8176,2.1));
 const light=new THREE.DirectionalLight(0xfff3d5,2.3);light.position.set(-5,12,8);scene.add(light);
 const fill=new THREE.DirectionalLight(0xd3e4db,.65);fill.position.set(8,2,-5);scene.add(fill);
 for(let l=0;l<3;l++){
  const g=new THREE.Group();scene.add(g);gridGroups.push(g);
  const plate=makeMesh(new THREE.BoxGeometry(8.7,.16,5.8),l===1?0xdde3d8:0xe8e5d8);plate.position.y=-.1;g.add(plate);
  const outline=new THREE.LineSegments(new THREE.EdgesGeometry(plate.geometry),lineMaterial(0x7f8f80,.7));plate.add(outline);
  const grid=new THREE.GridHelper(8.7,18,0x879787,0xaeb8a9);grid.scale.z=5.8/8.7;grid.position.y=-.012;grid.material.transparent=true;grid.material.opacity=.42;grid.material.depthWrite=false;g.add(grid);
  layerLabels.push(label(["01 / REALITY","02 / REPORTED STATE","03 / ACTION"][l],true));
  for(const n of nodes){
   const base=makeMesh(new THREE.BoxGeometry(.94,.10,.74),0xb5bcae);base.position.set(n.x,.05,n.z);g.add(base);
   const geometry=n.id==="authority"?new THREE.CylinderGeometry(.32,.39,.28,6):n.id==="objective"?new THREE.CylinderGeometry(.34,.39,.28,24):new THREE.BoxGeometry(.66,.28,.48);
   const mesh=makeMesh(geometry,C.good);mesh.position.set(n.x,.24,n.z);g.add(mesh);
   mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry),lineMaterial(C.ink,.52)));
   const anchorMesh=makeMesh(new THREE.SphereGeometry(.065,12,8),C.good);anchorMesh.position.set(n.x,.42,n.z);g.add(anchorMesh);
   const dom=label(n.label);
   objects.set(key(l,n.id),{mesh,anchorMesh,base,dom});
  }
 }
 const initial=pose(0,1,0);
 for(const edge of connections(initial)){
  const cross=edge.id.startsWith("cross:"),line=makeLine(C.good,cross?.42:.86,!cross);
  if(cross)line.renderOrder=3;
  scene.add(line);lines.set(edge.id,line);
  if(!cross){const pulse=makeMesh(new THREE.SphereGeometry(.075,12,8),C.good);pulse.visible=false;scene.add(pulse);pulses.push({id:edge.id,mesh:pulse})}
 }
}
function layoutCamera(p,w,h){
 const a=THREE.MathUtils.degToRad(30+p.angle+(reduced.matches?0:Math.sin(p.time*Math.PI/4)*4)),radius=20;
 camera.position.set(Math.sin(a)*radius,13,Math.cos(a)*radius);camera.lookAt(0,0,0);camera.updateMatrixWorld(true);
 const inverse=camera.matrixWorldInverse, bounds=new THREE.Box2();
 for(const x of [-4.65,4.65])for(const z of [-3.2,3.2])for(const y of [-p.gap-.3,p.gap+.65]){
  const q=new THREE.Vector3(x,y,z).applyMatrix4(inverse);bounds.expandByPoint(new THREE.Vector2(q.x,q.y))
 }
 const aspect=w/h,halfH=Math.max((bounds.max.y-bounds.min.y)*.61,(bounds.max.x-bounds.min.x)*.61/aspect);
 const mid=bounds.getCenter(new THREE.Vector2());camera.left=mid.x-halfH*aspect;camera.right=mid.x+halfH*aspect;camera.top=mid.y+halfH;camera.bottom=mid.y-halfH;camera.updateProjectionMatrix();
}
function updateText(p){
 const e=events[p.stage];$("lab-event-index").textContent=String(p.stage+1).padStart(2,"0");$("lab-event-title").textContent=e.title;$("lab-event-copy").textContent=e.copy;$("lab-event-effect").textContent=e.effect;
 $("lab-time-label").textContent=(p.stage+1)+" / 5";timeline.value=String(Math.round(p.time*100));timeline.setAttribute("aria-valuetext",e.title);
 $("lab-back").disabled=p.time===0;$("lab-next").disabled=p.time===4;
}
let previousStage=-1, lastWidth=0, lastHeight=0;
function render(){
 const p=pose(time,Number(separation.value)/100,Number(angle.value));
 if(p.stage!==previousStage){updateText(p);previousStage=p.stage}else{timeline.value=String(Math.round(p.time*100));$("lab-back").disabled=p.time===0;$("lab-next").disabled=p.time===4}
 if(!renderer)return;
 const w=host.clientWidth,h=host.clientHeight;if(!w||!h)return;
 if(w!==lastWidth||h!==lastHeight){renderer.setSize(w,h,false);lastWidth=w;lastHeight=h}layoutCamera(p,w,h);
 for(let l=0;l<3;l++){gridGroups[l].position.y=p.layers[l];for(const n of nodes){
  const o=objects.get(key(l,n.id)),status=nodeStatus(l,n.id,p.stage),color=C[status];
  o.mesh.material.color.setHex(color);o.anchorMesh.material.color.setHex(color);
  o.mesh.visible=o.anchorMesh.visible=o.base.visible=status!=="inactive";
  o.dom.hidden=status==="inactive";o.dom.dataset.state=status;
  o.dom.textContent=n.id==="a"&&l===2&&p.stage>=3?"A · suspended":n.id==="objective"&&l===2&&p.stage===3?"Objective · 60/100":n.id==="replacement"&&status==="bad"?"Replacement · unnecessary":n.label;
 }}
 scene.updateMatrixWorld(true);
 const edgeStates=connections(p), diagnostics=[];
 for(const edge of edgeStates){
  const line=lines.get(edge.id),from=objects.get(key(...edge.from)),to=objects.get(key(...edge.to));
  const a=from.anchorMesh.getWorldPosition(new THREE.Vector3()),b=to.anchorMesh.getWorldPosition(new THREE.Vector3());
  const sa=nodeStatus(...edge.from,p.stage),sb=nodeStatus(...edge.to,p.stage);
  line.visible=sa!=="inactive"&&sb!=="inactive";
  const status=sa==="bad"||sb==="bad"?"bad":sa==="pending"||sb==="pending"?"pending":"good";
  line.material.color.setHex(C[status]);placeLine(line,a.toArray(),b.toArray());
  const attr=line.geometry.getAttribute("position"),aLine=new THREE.Vector3().fromBufferAttribute(attr,0),bLine=new THREE.Vector3().fromBufferAttribute(attr,1);
  diagnostics.push({id:edge.id,visible:line.visible,error:Math.max(aLine.distanceTo(a),bLine.distanceTo(b)),modelError:Math.max(a.distanceTo(v(edge.a)),b.distanceTo(v(edge.b)))});
 }
 for(let i=0;i<pulses.length;i++){
  const {id,mesh}=pulses[i],line=lines.get(id),attr=line.geometry.getAttribute("position");
  const f=((p.time*1.7+i*.19)%1+1)%1;
  mesh.visible=line.visible&&!reduced.matches&&p.time>0&&p.time<4;
  mesh.position.lerpVectors(new THREE.Vector3().fromBufferAttribute(attr,0),new THREE.Vector3().fromBufferAttribute(attr,1),f);mesh.material.color.copy(line.material.color);
 }
 // Labels are screen-projected from geometry, not separately positioned.
 for(let l=0;l<3;l++){
  const q=project([-4.1,p.layers[l]+.05,2.95],{width:w,height:h});
  layerLabels[l].hidden=false;layerLabels[l].style.left=q.x+"px";layerLabels[l].style.top=q.y+"px";
  for(const n of nodes){
   const o=objects.get(key(l,n.id)),a=o.anchorMesh.getWorldPosition(new THREE.Vector3());a.y+=.19;const q=project(a.toArray(),{width:w,height:h});
   o.dom.style.left=q.x+"px";o.dom.style.top=q.y+"px";
   // In tightly stacked views only the frontmost labels are shown; the event text stays accessible.
   if(!o.dom.hidden)o.dom.hidden=(p.separation<.36&&l!==0)||(w<600&&l!==2&&n.id!=="a");
  }
 }
 // Prioritise layer identities and the affected commitment. Hide colliding labels, not geometry.
 const accepted=[], hostRect=host.getBoundingClientRect();
 const candidates=[...layerLabels,...[2,1,0].flatMap(l=>["a","b","objective","authority","replacement"].map(id=>objects.get(key(l,id)).dom))];
 for(const dom of candidates){
  if(dom.hidden)continue;
  const r=dom.getBoundingClientRect();
  const outside=r.left<hostRect.left+3||r.right>hostRect.right-3||r.top<hostRect.top+3||r.bottom>hostRect.bottom-3;
  const collision=accepted.some(a=>r.left<a.right+4&&r.right>a.left-4&&r.top<a.bottom+4&&r.bottom>a.top-4);
  if(outside||collision)dom.hidden=true;else accepted.push(r);
 }
 // Canvas-level clipping check using the same camera matrices.
 const projected=[];for(const x of [-4.35,4.35])for(const z of [-2.9,2.9])for(const y of [-p.gap-.18,p.gap+.42])projected.push(project([x,y,z],{width:w,height:h}));
 snapshot={pose:p,connections:diagnostics,viewport:{width:w,height:h},projected};
 renderer.render(scene,camera);
}
function stop(){running=false;play.textContent=time>=4?"Replay sequence":"Play sequence";last=0;if(frame)cancelAnimationFrame(frame);frame=0}
function tick(now){frame=0;if(!running)return;if(last)time=Math.min(4,time+Math.min(now-last,50)/2100);last=now;render();if(time>=4){stop();return}frame=requestAnimationFrame(tick)}
function seek(t){stop();time=Math.min(4,Math.max(0,t));render()}
try{init()}catch(error){$("scene-error").hidden=false;renderer=null;console.error("Rendering laboratory could not initialize",error)}
timeline.addEventListener("input",()=>seek(Number(timeline.value)/100));
separation.addEventListener("input",render);angle.addEventListener("input",render);
$("lab-back").addEventListener("click",()=>seek(Math.max(0,Math.ceil(time)-1)));
$("lab-next").addEventListener("click",()=>seek(Math.min(4,Math.floor(time)+1)));
$("lab-reset").addEventListener("click",()=>{separation.value="100";angle.value="0";seek(0)});
play.addEventListener("click",()=>{if(running){stop();return}if(reduced.matches){seek(time>=4?0:4);return}if(time>=4)seek(0);running=true;play.textContent="Pause";last=0;frame=requestAnimationFrame(tick)});
reduced.addEventListener("change",()=>{stop();render()});
document.addEventListener("visibilitychange",()=>{if(document.hidden)stop()});
new ResizeObserver(render).observe(host);
render();
// Explicit diagnostics for deterministic browser qualification of this isolated prototype.
window.revisionLab={snapshot:()=>snapshot,seek,configure:(s,a)=>{separation.value=String(s);angle.value=String(a);render()}};
