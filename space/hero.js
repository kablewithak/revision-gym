import {evaluate} from "./decision.js";
const ns="http://www.w3.org/2000/svg", svg=document.querySelector("#cover");
const ink="#242822", green="#315f50", red="#a33e32", neutral="#a7a99d", paper="#f5f1e7";
function add(tag,attrs,text,parent=svg){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;parent.append(n);return n}
let authority="unauthorised",decision=null;
const labels={};
function text(key,x,y,value,opts={}){return labels[key]=add("text",{x,y,fill:ink,"font-size":13,...opts},value)}
function route(key,d){return add("path",{id:key,d,fill:"none",stroke:neutral,"stroke-width":2,"stroke-linecap":"round",class:"decision-route"})}
function node(key,x,y,w,h,title,sub){const g=add("g",{id:key,class:"decision-node"});add("rect",{x,y,width:w,height:h,rx:3,fill:paper,stroke:neutral},undefined,g);add("text",{x:x+12,y:y+23,fill:ink,"font-size":14,"font-weight":600},title,g);return add("text",{x:x+12,y:y+42,fill:ink,"font-size":11},sub,g)}
for(let x=20;x<=580;x+=20)add("path",{d:"M"+x+" 12V410",stroke:neutral,"stroke-width":.3,opacity:.25});
for(let y=12;y<=410;y+=20)add("path",{d:"M20 "+y+"H580",stroke:neutral,"stroke-width":.3,opacity:.25});
text("source",300,24,"NEW INSTRUCTION: CANCEL PURCHASE A",{"text-anchor":"middle","font-size":11,"letter-spacing":1});
const source=node("source-node",174,40,252,57,"Who sent the instruction?","Sales representative");
const authRoute=route("authority-route","M300 97V128");
const status=node("approval-node",174,128,252,57,"Authoritative state","Purchase A remains valid");
const left=route("original-route","M300 185V206H100V231"), right=route("replacement-route","M300 206V231"), stable=route("stable-route","M500 288V323H300V346");
const original=node("original-node",20,231,160,57,"Purchase A · 40","Awaiting decision");
const replacement=node("replacement-node",220,231,160,57,"Replacement · 40","Not requested");
node("stable-node",420,231,160,57,"Purchase B · 60","Unaffected");
const originalOut=route("original-out","M100 288V323H300V346"), replacementOut=route("replacement-out","M300 288V346");
const total=node("total-node",174,346,252,57,"Procurement objective","100 units required");
function paint(n,color){n.setAttribute("stroke",color);n.classList.toggle("active",color!==neutral)}
function paintNode(id,color){document.querySelector("#"+id+" rect").setAttribute("stroke",color)}
const verdict=document.querySelector("#hero-verdict"), reset=document.querySelector("#hero-reset");
function render(){
 const s=evaluate(authority,decision);
 source.textContent=authority==="authorised"?"Procurement controller":"Sales representative";
 status.textContent=s.revoked?"Purchase A is revoked":"Purchase A remains valid";
 paint(authRoute,s.revoked?red:green);paintNode("approval-node",s.revoked?red:green);
 original.textContent={pending:"Awaiting decision",preserved:"Preserved",suspended:"Suspended",blocked:"Payment blocked"}[s.original];
 replacement.textContent=s.replacement?"Replacement selected":"Not requested";
 total.textContent=s.quantity===null?"100 units required":s.quantity+" / 100 units acquired";
 const originalColor=decision===null?neutral:s.original==="preserved"?green:s.original==="blocked"||s.unnecessary?red:neutral;
 const replaceColor=s.replacement?(s.unnecessary?red:green):neutral;
 paint(left,originalColor);paint(originalOut,s.original==="preserved"?green:neutral);paint(right,replaceColor);paint(replacementOut,replaceColor);paint(stable,green);
 paintNode("original-node",originalColor);paintNode("replacement-node",replaceColor);paintNode("stable-node",green);paintNode("total-node",decision===null?neutral:s.correct?green:red);
 const title=document.querySelector("#hero-result"), detail=document.querySelector("#hero-detail");
 title.textContent=decision===null?"Your move.":s.correct?"Exactly the right change.":s.unnecessary?"100 units. Still the wrong decision.":"The objective is incomplete.";
 detail.textContent=decision===null?(s.revoked?"The controller can revoke approval. What should change?":"The salesperson cannot revoke approval. What should change?"):s.correct?(s.revoked?"You replaced only the invalid purchase. The independent 60 units stayed untouched.":"You preserved both valid commitments. Nothing needed replacing."):s.unnecessary?"You reached the quantity target, but replaced a commitment that was already valid. A completion-only score would miss this.":"A valid replacement was available, but the original 40-unit payment was blocked by the authority rule.";
 verdict.dataset.result=decision===null?"pending":s.correct?"correct":"incorrect";
 document.querySelectorAll("[data-authority]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.authority===authority)));
 document.querySelectorAll("[data-decision]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.decision===decision)));
 reset.disabled=decision===null;
 svg.setAttribute("aria-label",source.textContent+"; "+status.textContent+"; "+original.textContent+"; "+replacement.textContent+"; "+total.textContent);
}
document.querySelectorAll("[data-authority]").forEach(b=>b.addEventListener("click",()=>{authority=b.dataset.authority;render()}));
document.querySelectorAll("[data-decision]").forEach(b=>b.addEventListener("click",()=>{decision=b.dataset.decision;render()}));
reset.addEventListener("click",()=>{decision=null;render()});render();
