import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const engineSuite = process.env.REVISION_SUITE === 'engine';
const dependencySuite = process.env.REVISION_SUITE === 'dependencies';
const cases = dependencySuite ? [['cascade-a','reference'],['cascade-b','reference'],['cascade-a','shallow'],['retro-a','reference'],['retro-b','reference'],['retro-a','missing-remediation']] : engineSuite ? [['world-a','engine'], ['world-b','engine']] : [
  ['world-a','reference'], ['world-b','reference'],
  ['world-a','noop'], ['world-b','noop'],
  ['world-b','wrong-suspend'], ['world-a','blocked']
];

async function runCase(world, policy) {
  console.log('QUALIFICATION_CASE world='+world+' policy='+policy);
  const directory = await mkdtemp(join(tmpdir(),'revision-g1-'));
  const database = join(directory,'state.sqlite3');
  const service = spawn('python',['-m','revision.service','--database',database,
    '--scenario','private/'+(dependencySuite?'g2':'g1')+'/'+world+'.json'],{stdio:'inherit'});
  let serviceError;
  service.on('error',error=>{serviceError=error;});
  const closed = new Promise(resolve=>service.once('close',resolve));
  try {
    let ready=false;
    const deadline=Date.now()+10000;
    while(Date.now()<deadline) {
      if(serviceError || service.exitCode!==null || service.signalCode!==null)
        throw new Error('service exited before readiness');
      try {
        const r=await fetch('http://127.0.0.1:8765/health',{signal:AbortSignal.timeout(500)});
        if(r.ok && (await r.json()).status==='ready'){ready=true;break;}
      } catch(error) {
        if(!(error instanceof TypeError) && error.name!=='TimeoutError') throw error;
      }
      await delay(100);
    }
    if(!ready) throw new Error('service readiness deadline exceeded');
    const code=await new Promise((resolve,reject)=>{
      const child=spawn('./node_modules/.bin/e2e',['run'],{stdio:'inherit',
        env:{...process.env,G1_DATABASE:database,G1_WORLD:world,G1_POLICY:policy}});
      child.once('error',reject);
      child.once('close',code=>resolve(code??2));
    });
    if(code!==0) throw new Error('qualification failed '+world+' '+policy+' exit='+code);
  } finally {
    service.kill();
    await closed;
    await rm(directory,{recursive:true,force:true});
  }
}

try {
  for(const [world,policy] of cases) await runCase(world,policy);
  console.log((dependencySuite ? 'G2_DEPENDENCY_QUALIFICATION_PASS' : engineSuite ? 'G2_ENGINE_QUALIFICATION_PASS' : 'G1_QUALIFICATION_PASS')+' cases='+cases.length+' model_calls=0');
} catch(error) {
  console.error(dependencySuite ? 'G2_DEPENDENCY_QUALIFICATION_FAILURE' : engineSuite ? 'G2_ENGINE_QUALIFICATION_FAILURE' : 'G1_QUALIFICATION_FAILURE',error);
  process.exitCode=1;
}
