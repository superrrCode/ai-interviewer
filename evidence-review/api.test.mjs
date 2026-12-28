import test from 'node:test';
import assert from 'node:assert/strict';
import {createApp} from './server.mjs';
test('HTTP entry point: synthetic fixture, invalid input, create, read, delete',async()=>{
  const {app,close}=await createApp('');
  const server=app.listen(0,'127.0.0.1');
  await new Promise(resolve=>server.once('listening',resolve));
  const endpoint='http://127.0.0.1:'+server.address().port+'/api/reviews';
  const request=(body)=>fetch(endpoint,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
  try{
    let result=await (await fetch(endpoint)).json();assert.equal(result.mode,'demo');assert.equal(result.summary.total,3);
    assert.equal((await request({prompt:{$ne:null}})).status,400);
    const response=await request({prompt:'Test',claim:'Observed behavior',evidence:'Fixture result',rating:'supported',nextStep:'Repeat'});
    assert.equal(response.status,201);const row=await response.json();
    result=await (await fetch(endpoint)).json();assert.equal(result.summary.total,4);assert.equal(result.items[0].id,row.id);
    assert.equal((await fetch(endpoint+'/'+row.id,{method:'DELETE'})).status,204);
    assert.equal((await fetch(endpoint+'/'+row.id,{method:'DELETE'})).status,404);
    assert.equal((await (await fetch(endpoint)).json()).summary.total,3);
  }finally{await new Promise(resolve=>server.close(resolve));await close()}
});