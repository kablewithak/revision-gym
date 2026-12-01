import test from "node:test";
import assert from "node:assert/strict";
import {pose,anchor,connections,nodeStatus} from "../scene-model.js";
test("every connection remains attached across forward and reverse transforms",()=>{
 for(const s of [0,.25,.5,.75,1,.5,0])for(const t of [0,1.4,2,3.6,4,0])for(const a of [-35,0,35]){
  const p=pose(t,s,a);
  for(const e of connections(p)){assert.deepEqual(e.a,anchor(...e.from,p));assert.deepEqual(e.b,anchor(...e.to,p));assert(e.a.every(Number.isFinite));assert(e.b.every(Number.isFinite))}
  assert(p.layers[0]-p.layers[1]>.665&&p.layers[1]-p.layers[2]>.665);
 }
});
test("preservation failure only affects executed layer",()=>{
 for(const l of [0,1])assert.equal(nodeStatus(l,"a",4),"good");
 assert.equal(nodeStatus(2,"a",3),"bad");assert.equal(nodeStatus(2,"b",4),"good");
 assert.equal(nodeStatus(2,"replacement",3),"inactive");assert.equal(nodeStatus(2,"replacement",4),"bad");
});
test("reject invalid state and clamp extremes",()=>{assert.throws(()=>pose(NaN,1,0));assert.throws(()=>anchor(4,"a",pose(0,1,0)));assert.equal(pose(100,5,90).time,4);assert.equal(pose(-1,-1,-90).separation,0)});
