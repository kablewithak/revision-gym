import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const directory = await mkdtemp(join(tmpdir(), 'revision-g0-'));
const database = join(directory, 'state.sqlite3');
const mutant = process.env.MUTANT === '1';
const args = ['service.py', '--database', database];
if (mutant) args.push('--mutant');
const service = spawn('python', args, { stdio: 'inherit' });
let serviceError;
service.on('error', (error) => { serviceError = error; });
const serviceClosed = new Promise((resolve) => service.once('close', resolve));

try {
  const deadline = Date.now() + 10000;
  let ready = false;
  while (Date.now() < deadline) {
    if (serviceError || service.exitCode !== null || service.signalCode !== null) {
      throw new Error('Python service exited before readiness');
    }
    try {
      const response = await fetch('http://127.0.0.1:8765/health', {
        signal: AbortSignal.timeout(500)
      });
      if (response.ok && (await response.json()).status === 'ready') {
        ready = true;
        break;
      }
    } catch (error) {
      if (!(error instanceof TypeError) && error.name !== 'TimeoutError') throw error;
    }
    await delay(100);
  }
  if (!ready) throw new Error('Python service readiness deadline exceeded');
  console.log('SERVICE_READY');
  console.log('G0_MODE=' + (mutant ? 'persistence_mutant' : 'healthy'));
  const code = await new Promise((resolve, reject) => {
    const child = spawn('./node_modules/.bin/e2e', ['run'], {
      stdio: 'inherit',
      env: { ...process.env, G0_DATABASE: database }
    });
    child.once('error', reject);
    child.once('close', (exitCode) => resolve(exitCode ?? 2));
  });
  console.log('G0_E2E_EXIT=' + code);
  process.exitCode = code;
} catch (error) {
  console.error('G0_INFRASTRUCTURE_FAILURE', error);
  process.exitCode = 2;
} finally {
  service.kill();
  await serviceClosed;
  await rm(directory, { recursive: true, force: true });
}
