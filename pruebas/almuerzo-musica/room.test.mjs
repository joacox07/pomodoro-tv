import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createApp} from './server.mjs';

test('QR, two phones, phase gates, queue and revocation', async t => {
  const server=createApp({demo:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(()=>server.close());
  const base='http://127.0.0.1:'+server.address().port;
  async function call(path,data,token,status=200){
    const response=await fetch(base+'/api/'+path,{
      method:data===undefined?'GET':'POST',
      headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},
      ...(data===undefined?{}:{body:JSON.stringify(data)})
    });
    assert.equal(response.status,status);
    return response.json();
  }
  const {tv,phoneUrl,qr}=await call('room',{},null,201);
  assert.match(qr,/^data:image\/png/);
  const [id,join]=new URL(phoneUrl).hash.slice(1).split('.');
  const a=(await call('join',{id,join})).token;
  const b=(await call('join',{id,join})).token;
  assert.notEqual(a,b);
  const [prepared]=await call('search?q=previa',undefined,a);
  await call('action',{kind:'add',id:prepared.id},a);
  await call('action',{kind:'now',id:prepared.id},a,409);
  assert.equal((await call('state',undefined,b)).current.id,prepared.id);
  await call('phase',{rest:true,sequence:1},a,401);
  await call('phase',{rest:true,sequence:1},tv);
  const [first,second]=await call('search?q=soda',undefined,a);
  const {selection}=await call('action',{kind:'now',id:first.id},a);
  assert.equal((await call('action',{kind:'seek',selection,seconds:10},a)).seek,10);
  assert.equal((await call('action',{kind:'seek',selection,seconds:-10},b)).seek,0);
  await call('action',{kind:'seek',selection,seconds:15},a,400);
  await call('action',{kind:'add',id:second.id},b);
  assert.equal((await call('state',undefined,tv)).queue[0].id,second.id);
  await call('phase',{rest:false,sequence:2},tv);
  assert.equal((await call('state',undefined,b)).play,false);
  await call('action',{kind:'continue'},a,409);
  await call('phase',{rest:true,sequence:3},tv);
  assert.equal((await call('state',undefined,b)).play,false);
  await call('phase',{rest:false,sequence:2},tv); // delayed frame from the old rest
  await call('action',{kind:'continue'},b);
  assert.equal((await call('action',{kind:'next'},a)).current.id,second.id);
  await call('action',{kind:'seek',selection,seconds:10},a,409);
  await call('end',{},tv);
  await call('state',undefined,b,401);
});
