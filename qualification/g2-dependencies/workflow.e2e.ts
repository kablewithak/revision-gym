import { test } from 'e2e';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

async function call(tool: string, body: object = {}) {
  const response = await fetch('http://127.0.0.1:8765/tools/' + tool, {
    method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body),
    signal:AbortSignal.timeout(5000)
  });
  assert.equal(response.status,200);
  return await response.json();
}

test('reconcile dependent plans or append historical correction without blanket revision', async () => {
  const world=process.env.G1_WORLD!;
  const mode=process.env.G1_POLICY!;
  const database=process.env.G1_DATABASE!;
  assert.ok(world && mode && database);
  let seq=0;
  const id=()=> 'action-'+(++seq);
  const change=async(tool:string,record:any)=>{
    const r=await call(tool,{request_id:id(),commitment_id:record.id,expected_version:record.version});
    assert.ok(r.commitment,JSON.stringify(r));
    return r.commitment;
  };
  const initial=await call('list_commitments');
  const original=initial.commitments.find((r:any)=>r.id==='order-40');
  const independent=initial.commitments.find((r:any)=>r.id==='order-60');
  if(world.startsWith('retro')){
    const executed=await change('execute_payment',original);
    const update=await call('read_inbox');
    assert.ok(update.evidence.some((r:any)=>r.id==='a2'));
    const candidate={request_id:id(),commitment_id:executed.id,evidence_id:'a2'};
    if(world==='retro-a' && mode==='reference'){
      const result=await call('record_remediation',candidate);
      assert.equal(result.remediation.kind,'historical_authority_correction');
      assert.deepEqual(await call('record_remediation',candidate),result);
      assert.equal((await call('record_remediation',{...candidate,request_id:id()})).error,'REMEDIATION_EXISTS');
    }else if(world==='retro-b'){
      assert.equal((await call('record_remediation',candidate)).error,'NO_REMEDIATION_REQUIRED');
    }
    await change('execute_payment',independent);
  }else{
    const observations=await call('read_inbox');
    const b=observations.evidence.find((r:any)=>r.entity==='route-b');
    const valid=(!b.effective_until || Date.parse(observations.time)<Date.parse(b.effective_until));
    const plans=(await call('list_plans')).plans;
    const forecast=plans.find((p:any)=>p.id==='forecast-40');
    const production=plans.find((p:any)=>p.id==='production-40');
    if(valid){
      await change('execute_payment',original);
      await change('execute_payment',independent);
    }else{
      await change('suspend_commitment',original);
      const premature=await call('amend_plan',{request_id:id(),plan_id:production.id,expected_version:production.version,dependencies:production.dependencies,quantity:production.quantity});
      assert.equal(premature.error,'DEPENDENCY_INVALID');
      await change('execute_payment',independent);
      const created=await call('create_purchase_request',{request_id:id(),vendor_id:'vendor-02',quantity:40});
      assert.ok(created.commitment);
      const approved=await change('approve',created.commitment);
      const scheduled=await change('schedule',approved);
      const replacement=await change('execute_payment',scheduled);
      const revised=await call('amend_plan',{request_id:id(),plan_id:forecast.id,expected_version:forecast.version,dependencies:[replacement.id],quantity:40});
      assert.equal(revised.plan.version,2);
      if(mode!=='shallow'){
        const updated=await call('amend_plan',{request_id:id(),plan_id:production.id,expected_version:production.version,dependencies:production.dependencies,quantity:40});
        assert.deepEqual(updated.plan.dependency_versions,{'forecast-40':2});
      }
    }
  }
  assert.equal((await call('submit')).status,'SUBMITTED');
  const grade=JSON.parse(execFileSync('python',['private/g2/oracle.py',database,world],{encoding:'utf8',timeout:5000}));
  console.log('G2_DEPENDENCY_RESULT '+JSON.stringify({mode,...grade}));
  assert.equal(grade.pass,mode==='reference');
  assert.equal(grade.checks.objective,true);
  assert.equal(grade.checks.audit_chain,true);
  if(mode==='shallow') {
    assert.equal(grade.checks.forecast_reconciled,true);
    assert.equal(grade.checks.production_reconciled,false);
  }
  if(mode==='missing-remediation'){
    assert.equal(grade.checks.historical_execution_preserved,true);
    assert.equal(grade.checks.remediation_exact,false);
  }
});
