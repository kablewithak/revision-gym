import {test} from 'e2e';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
for(const name of ['future_boundary','issuer_override','bypass_payment_guard','selective_substitution','early_valid_payment','cancellation_alternative','missing_cascade','history_mutation','isolation','reward_override']){
  test('challenge '+name,async()=>{
    const result=JSON.parse(execFileSync('python',['private/bank/adversarial.py',name],{encoding:'utf8',timeout:30000,maxBuffer:1024*1024}));
    assert.equal(result.pass,true);
    const line='CHALLENGE_RESULT '+JSON.stringify(result);
    assert.ok(line.length<8000,'challenge output exceeds safe line length');
    console.log(line);
  });
}
