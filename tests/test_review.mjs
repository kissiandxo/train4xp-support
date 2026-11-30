import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

function browser() {
  const controls=new Map();
  function get(id) {
    if (!controls.has(id)) controls.set(id,{value:'',listeners:{},addEventListener(k,fn){this.listeners[k]=fn;}});
    return controls.get(id);
  }
  vm.runInNewContext(fs.readFileSync(new URL('../moderation/review.js',import.meta.url),'utf8'),
    {document:{getElementById:get}, crypto:webcrypto, TextEncoder, window:{addEventListener(){}}});
  return {get, submit:()=>get('review').listeners.submit({preventDefault(){}})};
}
const receipt={version:1,submissionID:'fe314fa2-143a-4b29-9586-97c59730e140',
  claimantID:'cc974216-9b4d-42ce-8498-cd9dfbae0d85',alias:'River_17',lift:'bench_press',kg:82.5,reps:1,consent:true};

test('the same private submission maps to a separate reproducible public ID',async()=>{
  const {get, submit}=browser();
  get('action').value='approve';
  get('athlete').value='ab342117-8e5b-41e4-b1d1-81bf85a9d64e';
  get('receipt').value=JSON.stringify({...receipt,email:'never-publish@example.invalid'});
  await submit();
  const first=get('output').value, change=JSON.parse(first);
  assert.equal(change.recordID[14],'8');
  assert.deepEqual(Object.keys(change).sort(),['action','alias','athleteID','kg','lift','recordID'].sort());
  assert(!first.includes(receipt.submissionID)&&!first.includes(receipt.claimantID)&&!first.includes('never-publish'));
  await submit();
  assert.equal(get('output').value,first);
  get('athlete').value=receipt.claimantID;
  await submit();
  assert.equal(get('output').value,'');
});
test('correction/removal do not copy intake or emit nonpublic fields',async()=>{
  const {get,submit}=browser();
  get('action').value='remove';get('revision').value='2';
  get('record').value='253a5ed7-2748-8e27-94dd-d5097de5b56d';
  await submit();
  assert.deepEqual(JSON.parse(get('output').value),{action:'remove',recordID:get('record').value,expectedRevision:2});
  get('action').value='approve';get('athlete').value=webcrypto.randomUUID();
  for (const delta of [{reps:2},{consent:false},{kg:120.001},{alias:'@contact'}]) {
    get('receipt').value=JSON.stringify({...receipt,...delta});await submit();assert.equal(get('output').value,'');
  }
});
