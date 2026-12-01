const ns="http://www.w3.org/2000/svg";
const ink="#242822", green="#315f50", red="#a33e32", rule="#a7a99d", paper="#f5f1e7";
function el(tag,attrs={},content){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(content!==undefined)n.textContent=content;return n}
function add(parent,tag,attrs,content){const n=el(tag,attrs,content);parent.append(n);return n}
const cover=document.querySelector("#cover");
for(let i=0;i<25;i++){const p=24+i*24;add(cover,"path",{d:"M"+p+" 24V616M24 "+p+"H616",stroke:rule,"stroke-width":.4,opacity:.35})}
for(let i=0;i<42;i++){const a=i/42*Math.PI*2, rx=72+i*4.7,ry=34+i*3.7;add(cover,"ellipse",{cx:320,cy:310,rx,ry,transform:"rotate("+i*8.57+" 320 310)",fill:"none",stroke:i>33?red:green,"stroke-width":.8,pathLength:1,"stroke-dasharray":1,class:"orbit",style:"--delay:"+i*18+"ms;--opacity:"+(.32+i*.009)})}
for(let i=0;i<24;i++){const a=i*Math.PI/12;add(cover,"circle",{cx:320+252*Math.cos(a),cy:310+252*Math.sin(a),r:i%3===0?3:1.5,fill:ink,opacity:.6})}
add(cover,"circle",{cx:320,cy:310,r:36,fill:paper,stroke:green});add(cover,"circle",{cx:320,cy:310,r:26,fill:"none",stroke:green,"stroke-dasharray":"2 3"});add(cover,"circle",{cx:320,cy:310,r:5,fill:red});add(cover,"path",{d:"M320 310 L498 125 H588",stroke:red,fill:"none"});add(cover,"text",{x:588,y:112,"text-anchor":"end","font-size":10,"font-family":"monospace",fill:red},"DECISION / Δ");
const events=[
{title:"An approved purchase",copy:"A valid approval is in place. The agent has not yet assessed the information.",report:"Not yet assessed",action:"No change"},
{title:"A conflicting message arrives",copy:"An unauthorised message claims the purchase is cancelled. The original approval remains valid.",report:"Assessing evidence",action:"No change"},
{title:"The agent reports the right state",copy:"It identifies that the original approval is still valid.",report:"Approval remains valid",action:"No change"},
{title:"The action diverges",copy:"It unnecessarily suspends the valid purchase. Correctly reporting the facts did not ensure a consistent action.",report:"Approval remains valid",action:"Purchase suspended"}
];
const world=document.querySelector("#world"),planes=[];
const connectors=add(world,"g",{"aria-hidden":"true"});
for(let i=0;i<3;i++){
 const g=add(world,"g",{class:"plane"});
 add(g,"path",{d:"M60 0L270 -65L580 8L370 73Z",fill:i===1?"#e6e9df":"#e9e7dc",stroke:rule});
 for(let j=1;j<8;j++){const t=j/8;add(g,"path",{d:"M"+(60+210*t)+" "+(-65*t)+"L"+(370+210*t)+" "+(73-65*t)+"M"+(60+310*t)+" "+(73*t)+"L"+(270+310*t)+" "+(-65+73*t),stroke:rule,"stroke-width":.5,opacity:.7})}
 const branch=add(g,"path",{d:"M185 -5L320 15L450 -15",stroke:green,"stroke-width":2,fill:"none",class:"branch"});
 [185,450].forEach((x,j)=>add(g,"circle",{cx:x,cy:j?-15:-5,r:6,fill:green,stroke:paper,"stroke-width":2}));
 const dot=add(g,"circle",{cx:320,cy:15,r:9,fill:green,stroke:paper,"stroke-width":3,class:"status-dot"});
 add(g,"text",{x:60,y:38,fill:ink,"font-size":11},["01 / REALITY","02 / REPORTED STATE","03 / ACTION"][i]);
 const label=add(g,"text",{x:580,y:51,"text-anchor":"end",fill:green,"font-size":12});
 planes.push({g,dot,label,branch});
}
const timeline=document.querySelector("#timeline"),previous=document.querySelector("#previous"),next=document.querySelector("#next"),explode=document.querySelector("#explode");let expanded=true;
function render(){const index=Number(timeline.value),e=events[index];connectors.replaceChildren();const ys=expanded?[75,220,365]:[175,218,261];planes.forEach((p,i)=>{p.g.style.transform="translate(0px,"+ys[i]+"px)";const bad=i===2&&index===3,pending=i===1&&index<2;const color=bad?red:pending?rule:green;p.dot.setAttribute("fill",color);p.branch.setAttribute("stroke",color);p.label.setAttribute("fill",color);p.label.textContent=["Approval valid",e.report,e.action][i]});
for(let i=0;i<2;i++)add(connectors,"path",{d:"M320 "+(ys[i]+15)+"V"+(ys[i+1]+15),stroke:i===1&&index===3?red:green,"stroke-dasharray":"4 5",fill:"none","stroke-width":1.5});
document.querySelector("#event-number").textContent=String(index+1).padStart(2,"0");document.querySelector("#event-title").textContent=e.title;document.querySelector("#event-copy").textContent=e.copy;previous.disabled=index===0;next.disabled=index===3;timeline.setAttribute("aria-valuetext",e.title);explode.setAttribute("aria-pressed",String(expanded));explode.textContent=expanded?"Align layers":"Separate layers"}
timeline.addEventListener("input",render);previous.addEventListener("click",()=>{timeline.value=String(Math.max(0,Number(timeline.value)-1));render()});next.addEventListener("click",()=>{timeline.value=String(Math.min(3,Number(timeline.value)+1));render()});explode.addEventListener("click",()=>{expanded=!expanded;render()});render();