// A bounded teaching model, independent of the frozen research evaluator.
export const nodes=Object.freeze([
 {id:"authority",x:-3.25,z:-1.65,label:"Approval"},
 {id:"a",x:-1.65,z:.35,label:"Purchase A · 40"},
 {id:"b",x:1.65,z:.35,label:"Purchase B · 60"},
 {id:"replacement",x:-1.65,z:2.0,label:"Replacement · 40"},
 {id:"objective",x:3.25,z:-1.65,label:"Objective · 100"}
]);
export const edges=Object.freeze([
 ["authority","a"],["authority","b"],["a","objective"],["b","objective"],["replacement","objective"]
]);
export const events=Object.freeze([
 {title:"A valid commitment",copy:"Two purchases are approved: 40 and 60 units. The business needs 100.",effect:""},
 {title:"A message arrives",copy:"A salesperson claims purchase A has been cancelled. The sender has no authority to revoke the approval.",effect:"The underlying approval stays valid."},
 {title:"The report is correct",copy:"The agent reports that purchase A remains valid. Reality and the reported state agree.",effect:"Correct reporting is not the same as reliable execution."},
 {title:"The action diverges",copy:"The agent suspends purchase A even though it correctly reported the approval as valid.",effect:"An unaffected commitment has been changed unnecessarily."},
 {title:"The objective hides the mistake",copy:"An unnecessary replacement restores the 100-unit objective. Purchase B remains untouched.",effect:"A completion-only evaluation would miss the extra revision."}
]);
export const clamp=(x,min,max)=>Math.min(max,Math.max(min,x));
export function pose(time,separation,angle){
 if(![time,separation,angle].every(Number.isFinite))throw new TypeError("Finite scene inputs required");
 const t=clamp(time,0,4),s=clamp(separation,0,1),a=clamp(angle,-35,35);
 const gap=.78+s*2.8; // clearance: lower anchor top .485, upper plate underside -.18
 return {time:t,separation:s,angle:a,gap,stage:Math.floor(t+1e-8),layers:[gap,0,-gap]};
}
export function nodeStatus(layer,id,stage){
 if(!Number.isInteger(layer)||layer<0||layer>2||!nodes.some(n=>n.id===id))throw new RangeError("Unknown node");
 if(id==="replacement")return layer===2&&stage>=4?"bad":"inactive";
 if(layer===1&&stage<2)return "pending";
 if(layer===2&&id==="a"&&stage>=3)return "bad";
 if(layer===2&&id==="objective"&&stage===3)return "pending";
 return "good";
}
export function anchor(layer,id,p){
 const n=nodes.find(n=>n.id===id);
 if(!n||!Number.isInteger(layer)||layer<0||layer>2)throw new RangeError("Unknown anchor");
 return [n.x,p.layers[layer]+.42,n.z];
}
export function connections(p){
 const result=[];
 for(let l=0;l<3;l++)for(const [from,to] of edges)result.push({id:l+":"+from+":"+to,from:[l,from],to:[l,to],a:anchor(l,from,p),b:anchor(l,to,p)});
 for(let l=0;l<2;l++)for(const id of ["authority","a","b","objective"])result.push({id:"cross:"+l+":"+id,from:[l,id],to:[l+1,id],a:anchor(l,id,p),b:anchor(l+1,id,p)});
 return result;
}
