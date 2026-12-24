const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const source=fs.readFileSync(require('node:path').join(__dirname,'../custom_components/switchbot_frame_control/frontend/frame-upload-card.js'),'utf8');let Card;
vm.runInNewContext(source,{HTMLElement:class{},customElements:{get(){},define(n,c){Card=c}},window:{customCards:[]},atob,console});
function el(){const attrs={};return {textContent:'',hidden:false,dataset:{},style:{},setAttribute(k,v){attrs[k]=v},removeAttribute(k){delete attrs[k]},getAttribute(k){return attrs[k]??null}}}
function state(stage='complete',id='new',error=null,stamp='2026-01-01T00:00:01Z'){return {state:'ready',last_updated:stamp,attributes:{error,library_transaction:id?{stage,operation_id:id,new_index:21,delivery:{phase:'waiting_storage'}}:{}}}}
function setup(s=state()){const c=Object.create(Card.prototype),nodes=new Map();c.shadowRoot={querySelector(q){if(!nodes.has(q))nodes.set(q,el());return nodes.get(q)}};c.frames=[{id:'a',name:'A',status_entity:'sensor.a'},{id:'b',name:'B',status_entity:'sensor.b'}];c.selectedFrame='a';c._hass={states:{'sensor.a':s,'sensor.b':state('complete','b')}};return {c,q:s=>c.shadowRoot.querySelector(s)}}
test('pending has animated indeterminate semantics, no fake percent',()=>{const {c,q}=setup(state('awaiting_delivery'));c.updateStatus();assert.equal(q('.send-progress-wrap').hidden,false);assert.equal(q('.send-progress').getAttribute('aria-valuenow'),null);assert.equal(q('.status').textContent,'');assert.equal(q('.send-error').textContent,'')});
test('verified stored/selected fills progress; cleanup error separate',()=>{const {c,q}=setup();c._hass.states['sensor.a'].attributes.library_cleanup_error='Deferred cleanup';c.updateStatus();assert.equal(q('.send-progress').getAttribute('aria-valuenow'),'100');assert.equal(q('.send-check').hidden,false);assert.match(q('.cleanup-error').textContent,/Deferred/);assert.equal(q('.send-error').textContent,'')});
test('durable terminal delivery error remains visible on open',()=>{const {c,q}=setup(state('delivery_exhausted'));c.updateStatus();assert.equal(q('.send-progress-wrap').hidden,true);assert.match(q('.send-error').textContent,/Delivery stopped/)});
test('new request cannot inherit prior completed operation',()=>{const {c,q}=setup(state('complete','old'));const op=c.beginSendFeedback(c.frames[0],'wifi');c.updateStatus();assert.equal(q('.send-progress').getAttribute('aria-valuenow'),null);op.submitting=false;op.id='new';c.updateStatus();assert.equal(q('.send-progress').getAttribute('aria-valuenow'),null);c._hass.states['sensor.a']=state('complete','new',null,'2026-01-01T00:00:02Z');c.updateStatus();assert.equal(q('.send-progress').getAttribute('aria-valuenow'),'100')});
test('generic historical error is collapsed, evidence preserved',()=>{const saved=state('complete',null,'Previous failure'),{c,q}=setup(saved);c.updateStatus();assert.equal(q('.status').textContent,'');assert.equal(q('.previous-operation').hidden,false);assert.match(q('.previous-operation-details').textContent,/Previous failure/);assert.equal(saved.attributes.error,'Previous failure')});
test('unrelated old-error republish does not look like new failure',()=>{const {c,q}=setup(state('complete',null,'Old'));c.beginFrameAction('a','Change layout');c._hass.states['sensor.a']=state('complete',null,'Old','2026-01-01T00:00:02Z');c.updateStatus();assert.equal(q('.status').textContent,'')});
test('fresh backend error after action stays visible',()=>{const {c,q}=setup(state('complete',null));c.beginFrameAction('a','Change mode');const next=state('complete',null,'New failure','2026-01-01T00:00:02Z');next.state='error';c._hass.states['sensor.a']=next;c.updateStatus();assert.match(q('.status').textContent,/New failure/)});
test('direct action failure is frame scoped, survives returning to frame',()=>{const {c,q}=setup();const action=c.beginFrameAction('a','Reconnect');c.failFrameAction(action,'Cannot reach frame');assert.match(q('.status').textContent,/Cannot reach/);c.selectedFrame='b';c.updateStatus();assert.equal(q('.status').textContent,'');c.selectedFrame='a';c.updateStatus();assert.match(q('.status').textContent,/Cannot reach/)});
test('same text may be a new failure after clear/working evidence',()=>{const {c,q}=setup(state('complete',null,'Old'));c.beginFrameAction('a','Reconnect');c._hass.states['sensor.a']=state('complete',null,null,'2026-01-01T00:00:02Z');c.updateStatus();const s=state('complete',null,'Old','2026-01-01T00:00:03Z');s.state='error';c._hass.states['sensor.a']=s;c.updateStatus();assert.match(q('.status').textContent,/Old/)});
test('source fingerprint works on insecure LAN without WebCrypto',async()=>{const {c}=setup();for(const raw of ['','abc','x'.repeat(1000)])assert.equal(await c.sourceFingerprint(Buffer.from(raw).toString('base64')),require('node:crypto').createHash('sha256').update(raw).digest('hex'))});
test('gallery/bins remain available alongside progress UI',()=>{assert.match(source,/<details class="gallery-section">/);assert.match(source,/class="gallery-import"/);assert.match(source,/class="bin-toggle"/);assert.match(source,/class="previous-operation" hidden/);assert.match(source,/prefers-reduced-motion/);assert.doesNotMatch(source,/class="toggle-notification"/)});

// Exercise the real send and retry methods with synthetic frame states.
const savedSource={operation_id:'one',stage:'delivery_error',error:'Frame did not reply.',retryable_source:true};
const bound={operation_id:'one',stage:'delivery_exhausted',new_index:52,new_gallery_id:'saved',requires_reconciliation:false};
const retryState=(tx,second=1)=>({state:tx.stage,last_updated:'2026-01-01T00:00:0'+second+'Z',
  attributes:{connection_mode:'wifi',library_transaction:tx}});
function retryFixture(tx=savedSource){
  const c=new Card(),els={},calls=[];
  const q=s=>els[s]??={hidden:false,disabled:false,textContent:'',files:[],style:{},dataset:{},setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]}};
  c.shadowRoot={querySelector:q,querySelectorAll:()=>[]};
  c.selectedFrame='a';c.frames=['a','b'].map(id=>({id,status_entity:'sensor.'+id,name:id.toUpperCase(),model:'frame1'}));
  const states={'sensor.a':retryState(tx),'sensor.b':retryState({...savedSource,error:'Other frame.'})};
  c._hass={states,callService:async(...a)=>{calls.push(a)},callApi:async(...a)=>{calls.push(a);return {}}};
  c.sourceURL='photo';c.generatedData='photo';c.syncLayout=async()=>({orientation:'portrait',flipped:false});
  c.preparePicture=async()=>({preview:{},transport:{toDataURL:()=>'data:image/jpeg;base64,QQ=='}});
  c.sourceFingerprint=async()=>'one';c.updateStatus();
  return {c,q,states,calls,retry:q('.retry-delivery'),error:q('.send-error'),bar:q('.send-progress')};
}
test('both saved sources and registered pictures can resume without a fresh upload',async()=>{
  for(const tx of [savedSource,{...savedSource,new_gallery_id:'verified'},bound,{...savedSource,stage:'delivery_exhausted'},{...bound,stage:'delivery_error'}]){
    const {c,retry,error,calls,bar,states}=retryFixture(tx);
    assert.equal(retry.hidden,false);assert.match(error.textContent,/Retry saved picture/);
    const clicked=retry.onclick;await clicked();
    assert.deepEqual(JSON.parse(JSON.stringify(calls)),[['switchbot_frame_control','resume_library_delivery',{frame_id:'a'}]]);
    assert.equal(c.sendFeedback.get('a').id,'one');assert.equal(retry.hidden,true);
    assert.equal(bar['aria-valuenow'],undefined);assert.equal(error.textContent,'');
    await clicked();assert.equal(calls.length,1);
    states['sensor.a']=retryState({...bound,stage:'complete'},2);c.updateStatus();
    assert.equal(bar['aria-valuenow'],'100');assert.equal(retry.hidden,true);
  }
});
test('never offers a button or instructions for ambiguous registration, invalid binding or a non-terminal stage',()=>{
  for(const tx of [{...savedSource,registration_observation_only:true},{...bound,registration_observation_only:true},{...bound,requires_reconciliation:true},{...bound,requires_reconciliation:undefined},
      {...savedSource,retryable_source:'true'},{...savedSource,retryable_source:false},{...savedSource,operation_id:null},
      {...bound,new_gallery_id:null},{...bound,new_index:0},{...bound,new_index:256},{...savedSource,stage:'prepared'},
      {...bound,stage:'complete'},{...bound,stage:'awaiting_delivery'}]){
    const {retry,error}=retryFixture(tx);assert.equal(retry.hidden,true);assert.equal(retry.onclick,null);
    assert.doesNotMatch(error.textContent,/Retry saved picture/);
  }
});
test('only supporting controllers receive the exact expected operation ID, for either retry path',async()=>{
  for(const kind of [savedSource,bound])for(const flag of [true,false,'true',undefined]){
    const {retry,calls}=retryFixture({...kind,retry_identity_supported:flag});
    await retry.onclick();
    assert.deepEqual(JSON.parse(JSON.stringify(calls[0][2])),flag===true?{frame_id:'a',expected_operation_id:'one'}:{frame_id:'a'});
  }
});
test('a stale click cannot target another frame, another photo, or an ongoing transfer',async()=>{
  const {c,retry,states,calls}=retryFixture();const clicked=retry.onclick;
  c.selectedFrame='b';await clicked();c.selectedFrame='a';
  states['sensor.a']=retryState({...savedSource,operation_id:'two'},2);await clicked();
  states['sensor.a']=retryState({...savedSource,stage:'prepared'},3);await clicked();
  states['sensor.a']=retryState(savedSource,4);c.uploadTransport='wifi';await clicked();assert.equal(calls.length,0);
});
test('rapid clicks and an overlapping Send cannot initiate more work; late errors stay on their frame',async()=>{
  const {c,retry,calls,error}=retryFixture();let reject;
  c._hass.callService=(...params)=>{calls.push(params);return new Promise((_,r)=>{reject=r})};
  const clicked=retry.onclick,p=clicked();await clicked();await c.send();
  assert.equal(calls.length,1);assert.equal(retry.hidden,true);c.selectedFrame='b';c.updateStatus();
  reject({body:{message:'Original photo unavailable.'}});await p;
  assert.match(error.textContent,/Other frame/);assert.doesNotMatch(error.textContent,/Original photo/);
  c.selectedFrame='a';c.updateStatus();assert.match(error.textContent,/Original photo/);assert.equal(retry.disabled,false);
});
test('out-of-order or unrelated completion never marks this retry successful',async()=>{
  const {c,retry,states,bar}=retryFixture();await retry.onclick();
  states['sensor.a']=retryState({...bound,stage:'complete'},0);c.updateStatus();assert.equal(bar['aria-valuenow'],undefined);
  states['sensor.a']=retryState({...bound,stage:'complete',operation_id:'two'},2);c.updateStatus();c.updateStatus();
  assert.equal(bar['aria-valuenow'],undefined);
});
test('a stale local error cannot expose Retry for a different saved photo',async()=>{
  const {c,retry,error}=retryFixture();c.sourceFingerprint=async()=>'two';
  c._hass.callApi=async()=>{throw {body:{message:'A different picture is already queued.'}}};
  await c.send();assert.match(error.textContent,/different picture/);
  assert.equal(retry.hidden,true);assert.doesNotMatch(error.textContent,/Retry saved picture/);
});
test('an accepted but stopped submission reports its failure and offers matching recovery',async()=>{
  const {c,retry,error,bar}=retryFixture();
  c._hass.callApi=async()=>({accepted:true,pending:false,delivery:savedSource});
  await c.send();assert.match(error.textContent,/Frame did not reply/);assert.match(error.textContent,/Retry saved picture/);
  assert.equal(retry.hidden,false);assert.equal(bar['aria-valuenow'],undefined);
});
test('accepted with pending false and no verification does not spin forever',async()=>{
  const {c,retry,error}=retryFixture({});c._hass.callApi=async()=>({accepted:true,pending:false,local_storage_verified:false});
  await c.send();assert.match(error.textContent,/not confirmed/);assert.equal(retry.hidden,true);
});
test('input or destination changed while computing the fingerprint prevents upload',async()=>{
  for(const change of [{selectedFrame:'b'},{sourceURL:'other'}]){
    const {c,calls}=retryFixture();c.sourceFingerprint=async()=>{Object.assign(c,change);return 'one'};
    await c.send();assert.equal(calls.length,0);
  }
});

test('a direct send failure appears only once and names the intended frame',async()=>{
  const {c,q,error}=retryFixture({});
  c._hass.callApi=async()=>{throw {body:{message:'Frame could not be reached.'}}};
  await c.send();
  assert.equal(error.textContent,'Frame could not be reached.');
  assert.equal(q('.status').textContent,'');
  assert.equal(q('.send').textContent,'Send to A');
  c.selectedFrame='b';c.updateStatus();
  assert.equal(q('.send').textContent,'Send to B');
  assert.doesNotMatch(error.textContent,/could not be reached/);
  c.selectedFrame='a';c.clearSendFeedback();
  assert.equal(q('.status').textContent,'');
  assert.equal(error.textContent,'');
});
test('retrying a status read uses indeterminate progress and does not offer a second send',()=>{
  const {retry,bar,error}=retryFixture({...savedSource,stage:'prepared',delivery:{phase:'retrying_frame_read'}});
  assert.equal(retry.hidden,true);
  assert.match(bar['aria-valuetext'],/Retrying frame status/);
  assert.equal(bar['aria-valuenow'],undefined);
  assert.equal(error.textContent,'');
});
