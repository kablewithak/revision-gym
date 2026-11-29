import { test } from 'e2e';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const manifest=JSON.parse(readFileSync('private/bank/manifest.json','utf8'));
assert.equal(manifest.length,24);
assert.equal(new Set(manifest.map((r:any)=>r.id)).size,24);
assert.equal(manifest.filter((r:any)=>r.split==='development').length,18);
assert.equal(manifest.filter((r:any)=>r.split==='sealed').length,6);
for(const entry of manifest){
  test('qualify '+entry.id,async()=>{
    const result=JSON.parse(execFileSync('python',['private/bank/qualify.py',entry.id],{
      encoding:'utf8',timeout:30000,maxBuffer:1024*1024
    }));
    console.log('BANK_RESULT '+JSON.stringify(result));
    assert.equal(result.pass,true,entry.id+' '+JSON.stringify(result));
  });
}
