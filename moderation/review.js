'use strict';
const form = document.getElementById('review');
const field = id => document.getElementById(id);
const value = id => field(id).value.trim();
const check = (ok,msg) => { if(!ok) throw Error(msg); };
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const validPublicID = (id,version) => uuid.test(id) && id[14]===version && id===id.toLowerCase();

async function recordID(receipt) {
  check(typeof receipt==='string' && uuid.test(receipt),'Use a valid submission UUID.');
  const data = new TextEncoder().encode('Train4XP public lift record v1\n'+receipt.toLowerCase());
  const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256',data)).slice(0,16);
  bytes[6]=(bytes[6]&15)|128;
  bytes[8]=(bytes[8]&63)|128;
  const hex=[...bytes].map(b=>b.toString(16).padStart(2,'0')).join('');
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
function clearOutput() {
  field('output').value=''; field('copy').disabled=true; field('status').textContent='';
}
function showMode() {
  clearOutput();
  const action=value('action');
  field('receiptRow').hidden=action!=='approve';
  field('recordRow').hidden=field('revisionRow').hidden=action==='approve';
  field('identityRow').hidden=action==='remove';
  field('correctRows').hidden=action!=='correct';
}
field('action').addEventListener('change',showMode);
form.addEventListener('input',clearOutput);
field('newAthlete').addEventListener('click',()=>{
  clearOutput(); field('athlete').value=crypto.randomUUID();
});
form.addEventListener('submit',async event=>{
  event.preventDefault(); clearOutput();
  try {
    const action=value('action');
    const out={action};
    let alias,kg,lift;
    if(action==='approve') {
      let r;
      try { r=JSON.parse(value('receipt')); } catch { throw Error('Paste only the JSON receipt from the email.'); }
      check(r && r.version===1 && r.reps===1 && r.consent===true && typeof r.claimantID==='string' && uuid.test(r.claimantID),
        'A single-rep receipt with explicit public consent is required.');
      check(typeof r.kg==='number','Use a numeric weight in kg.');
      out.recordID=await recordID(r.submissionID);
      check(value('athlete').toLowerCase()!==r.claimantID.toLowerCase() &&
        value('athlete').toLowerCase()!==r.submissionID.toLowerCase(),'The public athlete UUID must be independent from private IDs.');
      ({alias,kg,lift}=r);
    } else {
      out.recordID=value('record');
      out.expectedRevision=Number(value('revision'));
      check(validPublicID(out.recordID,'8') && Number.isSafeInteger(out.expectedRevision) && out.expectedRevision>=1,
        'Use the current public record ID and revision from the approved ledger.');
      alias=value('alias'); kg=Number(value('kg')); lift=value('lift');
    }
    if(action!=='remove') {
      out.athleteID=value('athlete');
      check(validPublicID(out.athleteID,'4'),'Choose the athlete’s existing public UUID or generate one for a new person.');
      check(typeof alias==='string' && /^[A-Za-z][A-Za-z0-9 _-]{1,23}$/.test(alias) && alias===alias.trim(),
        'Use a 2–24 character public alias starting with an ASCII letter.');
      check(['squat','bench_press','deadlift'].includes(lift) && Number.isFinite(kg) && kg>0 && kg<=1000 &&
        Number(kg.toFixed(2))===kg,'Select a valid lift and weight to at most two decimals.');
      Object.assign(out,{alias,lift,kg});
    }
    field('output').value=JSON.stringify(out); field('copy').disabled=false;
    field('status').textContent='Check the public fields, then copy the change.';
  } catch(err) { field('status').textContent=err.message; }
});
field('copy').addEventListener('click',async()=>{
  try { await navigator.clipboard.writeText(field('output').value); field('status').textContent='Copied public change.'; }
  catch { field('output').select(); field('status').textContent='Use Copy on the selected text.'; }
});
window.addEventListener('pagehide',()=>{form.reset();showMode();});
