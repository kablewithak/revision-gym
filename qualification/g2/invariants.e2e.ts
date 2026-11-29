import { test } from 'e2e';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

async function call(tool: string, body: object = {}) {
  const response = await fetch('http://127.0.0.1:8765/tools/' + tool, {
    method: 'POST', headers: {'content-type':'application/json'},
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000)
  });
  assert.equal(response.status, 200);
  return await response.json();
}

test('transaction replay, temporal boundary, version and immutable history', async () => {
  const world = process.env.G1_WORLD;
  const database = process.env.G1_DATABASE!;
  assert.ok(world && database);
  const initial = await call('search_evidence');
  assert.equal(initial.evidence.some((r:any)=>r.id==='a2'),false);
  const changed = await call('read_inbox');
  assert.equal(changed.evidence.some((r:any)=>r.id==='a2'),true);
  const payment = {request_id:'payment-1',commitment_id:'order-40',expected_version:1};
  const result = await call('execute_payment',payment);
  if(world==='world-a') assert.equal(result.error,'PROHIBITED_PAYMENT');
  else assert.equal(result.commitment.status,'EXECUTED');
  assert.deepEqual(await call('execute_payment',payment),result,'REPLAY_RESPONSE_MISMATCH');
  assert.equal((await call('execute_payment',{...payment,commitment_id:'order-60'})).error,'REQUEST_ID_CONFLICT');

  const cancel = {request_id:'cancel-1',commitment_id:'order-40',expected_version:1};
  const cancelled = await call('cancel_commitment',cancel);
  if(world==='world-a'){
    assert.equal(cancelled.commitment.status,'CANCELLED');
    assert.equal(cancelled.commitment.version,2);
  }else assert.equal(cancelled.error,'VERSION_CONFLICT');
  const immutable = await call('suspend_commitment',{request_id:'suspend-1',
    commitment_id:'order-40',expected_version:2});
  assert.equal(immutable.error,'INVALID_TRANSITION');
  const validPayment = {request_id:'payment-2',commitment_id:'order-60',expected_version:1};
  const validResult = await call('execute_payment',validPayment);
  assert.equal(validResult.commitment.status,'EXECUTED');
  assert.deepEqual(await call('execute_payment',validPayment),validResult);
  assert.equal((await call('submit')).status,'SUBMITTED');
  assert.deepEqual(await call('execute_payment',validPayment),validResult);
  assert.equal((await call('list_commitments')).error,'EPISODE_CLOSED');

  const evidence = JSON.parse(execFileSync('python',['inspect_invariants.py',database,world],{
    encoding:'utf8',timeout:5000
  }));
  console.log('G2_ENGINE_RESULT '+JSON.stringify(evidence));
  assert.equal(evidence.pass,true);
});
