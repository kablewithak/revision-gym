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
    const {results,replay,...summary}=result;
    console.log('BANK_SUMMARY '+JSON.stringify(summary));
    for(const [mode,trajectory] of Object.entries({...results,replay})){
      const line='BANK_TRAJECTORY '+JSON.stringify({case:entry.id,mode,trajectory});
      assert.ok(line.length<8000,'trajectory output exceeds safe line length');
      console.log(line);
    }
    assert.equal(result.pass,true,entry.id+' '+JSON.stringify(summary));
  });
}
