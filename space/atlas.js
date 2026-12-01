import {atlasData} from "./atlas-data.js";
const canvas=document.querySelector("#atlas-canvas"),ctx=canvas.getContext("2d"),slider=document.querySelector("#atlas-time"),play=document.querySelector("#atlas-play"),mode=document.querySelector("#atlas-mode"),select=document.querySelector("#atlas-episode");
const rows=atlasData.episodes, groups=["E1","E3","E1-P"], scenarios=[...new Set(rows.map(e=>e.scenario))], reduced=matchMedia("(prefers-reduced-motion: reduce)");
const palette={perfect:"#b5e8c6",partial:"#f3b878",zero:"#ee7969",line:"#638d7b"};
let width=1,height=1,ratio=1,phase=0,playing=false,last=0,frame=0,layout="branch",focus="",visible=true;
const points=rows.map(e=>({e,x:0,y:0,z:0}));let initialized=false;
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), smooth=t=>t*t*(3-2*t);
function position(p){const e=p.e,i=scenarios.indexOf(e.scenario),j=groups.indexOf(e.condition),rep=Number(e.id.at(-1))-1;const a=-Math.PI/2+i*Math.PI*2/scenarios.length;const spread=(j-1)*.12+(rep-.5)*.045;
if(layout==="score"){const siblings=rows.filter(r=>r.split===e.split&&r.condition===e.condition),n=siblings.indexOf(e);return{x:.16+e.reward*.68,y:.17+(e.split==="Held-out"?3:0)*.125+j*.125+(n-(siblings.length-1)/2)*.011,z:0}}
const radius=.34+(j%2)*.035;return{x:.5+Math.cos(a+spread)*radius,y:.5+Math.sin(a+spread)*radius,z:Math.sin(a+spread)*.2}}
function xy(p){const scale=Math.min(width,height);return{x:width/2+(p.x-.5)*scale,y:height/2+(p.y-.5)*scale}}
function scoreXY(p){return{x:p.x*width,y:p.y*height}}
function coords(p){return layout==="score"?scoreXY(p):xy(p)}
function line(a,b,color,alpha=1,w=1){ctx.globalAlpha=alpha;ctx.strokeStyle=color;ctx.lineWidth=w;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()}
function dot(p,r,color,alpha=1){ctx.globalAlpha=alpha;ctx.fillStyle=color;ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);ctx.fill()}
function label(t,x,y,align="center"){ctx.globalAlpha=.9;ctx.font="11px monospace";ctx.textAlign=align;ctx.fillStyle="#c2d1c5";ctx.fillText(t,x,y)}
function draw(t){frame=0;const dt=last?Math.min(50,t-last):0;last=t;if(playing){phase=clamp(phase+dt/9500);slider.value=String(Math.round(phase*1000));update();if(phase===1){playing=false;play.textContent="Replay"}}ctx.clearRect(0,0,width,height);ctx.fillStyle="#0c1715";ctx.fillRect(0,0,width,height);
const root={x:width*.5,y:height*.5},scale=Math.min(width,height);
if(layout==="branch"){
for(let k=1;k<=5;k++){ctx.globalAlpha=.12;ctx.strokeStyle=palette.line;ctx.lineWidth=.6;ctx.beginPath();ctx.arc(root.x,root.y,scale*.082*k,0,Math.PI*2);ctx.stroke()}
dot(root,5,"#e9e4ce");label("42 EPISODES",root.x,root.y+22);
scenarios.forEach((s,i)=>{const a=-Math.PI/2+i*Math.PI*2/scenarios.length,p={x:root.x+Math.cos(a)*scale*.19,y:root.y+Math.sin(a)*scale*.19};line(root,p,palette.line,.7,.8);dot(p,3,palette.line);label(s.toUpperCase(),root.x+Math.cos(a)*scale*.46,root.y+Math.sin(a)*scale*.46+4)});
}else{for(let k=0;k<=4;k++){const x=width*(.16+k*.17);line({x,y:height*.1},{x,y:height*.91},palette.line,.25,.7);label((k/4).toFixed(2),x,height*.96)}groups.forEach((c,i)=>{label(c,12,height*(.17+i*.125)+4,"left");label(c,12,height*(.545+i*.125)+4,"left")});label("DEVELOPMENT",width*.5,height*.065);label("HELD-OUT",width*.5,height*.46)}
for(let i=0;i<points.length;i++){const p=points[i],target=position(p),e=p.e;const easing=reduced.matches||!initialized?1:.14;p.x+=(target.x-p.x)*easing;p.y+=(target.y-p.y)*easing;const q=coords(p),reveal=smooth(clamp((phase-i/points.length*.72)/.22)),col=e.reward===1?palette.perfect:e.reward===0?palette.zero:palette.partial,selected=e.id===focus;
if(layout==="branch"){const a=-Math.PI/2+scenarios.indexOf(e.scenario)*Math.PI*2/scenarios.length,hub={x:root.x+Math.cos(a)*scale*.19,y:root.y+Math.sin(a)*scale*.19};const end={x:hub.x+(q.x-hub.x)*reveal,y:hub.y+(q.y-hub.y)*reveal};line(hub,end,col,selected?1:.32,selected?2:1);if(reveal>0&&reveal<1)dot(end,2.6,col)}
if(reveal>.98||layout==="score"){if(selected){dot(q,11,col,.12);dot(q,7,col,.32)}dot(q,selected?4.8:3.2,col,1)}
}
initialized=true;ctx.globalAlpha=1;const moving=points.some(p=>{const q=position(p);return Math.abs(p.x-q.x)+Math.abs(p.y-q.y)>.0002});if(visible&&(playing||moving))schedule()}
function schedule(){if(!frame)frame=requestAnimationFrame(draw)}
function update(){document.querySelector("#atlas-progress").textContent=Math.round(phase*100)+"% revealed";slider.setAttribute("aria-valuetext",Math.round(phase*100)+" percent revealed")}
function stop(){playing=false;play.textContent=phase===1?"Replay":"Play"}
function choose(id){focus=id;select.value=id;const e=rows.find(x=>x.id===id);document.querySelector("#atlas-detail").textContent=e?e.id.toUpperCase()+" · "+e.split+" · reward "+e.reward.toFixed(3)+(e.note?" · "+e.note:""):"Select an episode to inspect its recorded summary.";schedule()}
rows.forEach(e=>{const o=document.createElement("option");o.value=e.id;o.textContent=e.id.toUpperCase()+" · "+e.reward.toFixed(3);select.append(o)});
select.addEventListener("change",()=>choose(select.value));mode.addEventListener("change",()=>{layout=mode.value;phase=1;slider.value="1000";stop();update();schedule()});
slider.addEventListener("input",()=>{stop();phase=Number(slider.value)/1000;update();schedule()});
play.addEventListener("click",()=>{if(playing){stop();return}if(phase===1)phase=0;if(reduced.matches){phase=1;slider.value="1000";update();schedule();return}playing=true;last=0;play.textContent="Pause";schedule()});
canvas.addEventListener("click",ev=>{const b=canvas.getBoundingClientRect(),x=ev.clientX-b.left,y=ev.clientY-b.top;const candidates=points.map((p,i)=>({p,i,d:Math.hypot(coords(p).x-x,coords(p).y-y)})).filter(o=>layout==="score"||phase-o.i/points.length*.72>=.22);candidates.sort((a,b)=>a.d-b.d);if(candidates[0]?.d<18)choose(candidates[0].p.e.id)});
new ResizeObserver(()=>{const b=canvas.getBoundingClientRect();width=b.width;height=b.height;ratio=Math.min(devicePixelRatio||1,2);canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);ctx.setTransform(ratio,0,0,ratio,0,0);schedule()}).observe(canvas);
new IntersectionObserver(([e])=>{visible=e.isIntersecting;if(!visible)stop();else schedule()}).observe(canvas);
reduced.addEventListener("change",()=>{if(reduced.matches){stop();phase=1;slider.value="1000";update();schedule()}});
slider.addEventListener("change",update);phase=reduced.matches?1:0;slider.value=String(Math.round(phase*1000));play.textContent=phase===1?"Replay":"Play";update();schedule();
