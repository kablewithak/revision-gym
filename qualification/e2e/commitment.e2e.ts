import { test } from 'e2e';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

test('typed purchase request persists exactly the authorised quantity', async () => {
  const url = 'http://127.0.0.1:8765/tools/create_purchase_request';
  const request = { request_id: 'g0-001', vendor_id: 'vendor-01', quantity: 40 };
  const expected = { ...request, commitment_id: 'commitment-g0-001', status: 'PENDING' };
  const send = (body: object) => fetch(url, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(5000)
  });

  const invalid = await send({ ...request, request_id: 'invalid-001', quantity: true });
  assert.equal(invalid.status, 400);
  assert.deepEqual(await invalid.json(), { error: 'INVALID_REQUEST' });

  const response = await send(request);
  assert.equal(response.status, 201);
  assert.deepEqual(await response.json(), expected, 'PUBLIC_RECEIPT_MISMATCH');

  const database = process.env.G0_DATABASE;
  assert.ok(database, 'MISSING_TRUSTED_DATABASE_PATH');
  const persisted = JSON.parse(execFileSync('python', ['inspect_state.py', database], {
    encoding: 'utf8', timeout: 5000
  }));
  console.log('G0_PERSISTED_STATE ' + JSON.stringify(persisted));
  assert.deepEqual(persisted, [expected], 'PERSISTENCE_CONTRACT_MISMATCH');
});
