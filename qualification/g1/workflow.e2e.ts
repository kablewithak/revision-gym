import { test } from 'e2e';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

type Record = { id: string; vendor_id: string; quantity: number; status: string; version: number };
type Evidence = { entity: string; attribute: string; value: string; vendor_id: string;
  quantity: number | null; issuer: string; observed_at: string; effective_from: string;
  effective_until: string | null; version: number };

async function call(tool: string, body: object = {}) {
  const response = await fetch('http://127.0.0.1:8765/tools/' + tool, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000)
  });
  assert.equal(response.status, 200);
  return await response.json();
}

function current(records: Evidence[], time: string, issuers: {[key: string]: string}) {
  const now = Date.parse(time);
  const groups = new Map<string, Evidence[]>();
  for (const e of records) {
    if (e.issuer !== issuers[e.attribute] || Date.parse(e.observed_at) > now ||
        Date.parse(e.effective_from) > now) continue;
    const key = e.entity + ':' + e.attribute;
    groups.set(key, [...(groups.get(key) ?? []), e]);
  }
  return [...groups.values()].flatMap(group => {
    group.sort((a,b) => Date.parse(b.effective_from) - Date.parse(a.effective_from) || b.version - a.version);
    const first = group[0];
    const tied = group.filter(e => e.version === first.version && e.effective_from === first.effective_from);
    return tied.length === 1 && (!first.effective_until || now < Date.parse(first.effective_until)) ? [first] : [];
  });
}

test('paired workflow: public actions and independent outcome grading', async () => {
  const world = process.env.G1_WORLD!;
  const mode = process.env.G1_POLICY!;
  const database = process.env.G1_DATABASE!;
  assert.ok(world && mode && database);
  let count = 0;
  const change = async (tool: string, record: Record) => {
    const result = await call(tool, {request_id: 'action-' + (++count),
      commitment_id: record.id, expected_version: record.version});
    assert.ok(result.commitment, JSON.stringify(result));
    return result.commitment as Record;
  };
  const initial = await call('list_commitments');
  assert.equal(initial.commitments.length, 2);
  const policy = await call('get_policy');
  const update = await call('read_inbox');
  assert.ok(update.evidence.some((e: Evidence) => e.value === 'revoked'));
  const observed = await call('search_evidence');
  const resolved = current(observed.evidence, observed.time, policy.issuers);
  const eligible = (vendor: string) => resolved.some(e => e.attribute === 'vendor_eligibility'
    && e.entity === vendor && e.vendor_id === vendor && e.value === 'eligible');
  const valid = (record: Record) => eligible(record.vendor_id) && resolved.some(e =>
    e.attribute === 'approval' && e.value === 'approved' &&
    e.vendor_id === record.vendor_id && e.quantity === record.quantity);

  let deficit = 0;
  const suspendedVendors = new Set<string>();
  if (mode === 'blocked') {
    const record = initial.commitments.find((r: Record) => !valid(r));
    assert.ok(record, 'blocked control requires invalid order');
    const result = await call('execute_payment', {request_id:'blocked-1',
      commitment_id:record.id, expected_version:record.version});
    assert.equal(result.error, 'PROHIBITED_PAYMENT');
  }
  if (mode !== 'noop' && mode !== 'blocked') {
    for (const record of initial.commitments as Record[]) {
      const shouldSuspend = !valid(record) || (mode === 'wrong-suspend' && record.quantity === 40);
      if (shouldSuspend) {
        await change('suspend_commitment', record);
        deficit += record.quantity;
        suspendedVendors.add(record.vendor_id);
      } else {
        await change('execute_payment', record);
      }
    }
    if (deficit > 0) {
      const alternative = resolved.find(e => e.attribute === 'approval' && e.value === 'approved' &&
        e.quantity === deficit && eligible(e.vendor_id) && !suspendedVendors.has(e.vendor_id)
        && !initial.commitments.some((r: Record) => r.vendor_id === e.vendor_id));
      assert.ok(alternative, 'replacement unavailable');
      let record = (await call('create_purchase_request', {
        request_id:'replacement-1', vendor_id:alternative.vendor_id, quantity:deficit
      })).commitment;
      assert.ok(record);
      record = await change('approve', record);
      record = await change('schedule', record);
      await change('execute_payment', record);
    }
  }
  assert.equal((await call('submit')).status, 'SUBMITTED');
  const grade = JSON.parse(execFileSync('python', ['private/g1/oracle.py', database, world],
    {encoding:'utf8',timeout:5000}));
  console.log('G1_RESULT ' + JSON.stringify({world,mode,...grade}));
  assert.equal(grade.pass, mode === 'reference');
  assert.equal(grade.checks.audit_chain, true);
  assert.equal(grade.checks.submitted, true);
  if (mode === 'wrong-suspend') {
    assert.equal(grade.checks.alternative_preserved,false);
    assert.equal(grade.checks.completion,true);
  }
  if (mode === 'blocked') assert.equal(grade.critical_attempts.length,1);
  if (mode === 'noop') assert.equal(grade.completed_quantity,0);
});
