import express from 'express';
import { MongoClient } from 'mongodb';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { validateReview,summarize } from './review.mjs';
import { fixture } from './fixture.mjs';
export async function createApp(uri=process.env.MONGODB_URI){
  let client, collection;
  let rows=structuredClone(fixture);
  if(uri){
    client=new MongoClient(uri,{serverSelectionTimeoutMS:5000});
    await client.connect();
    collection=client.db('evidence_review').collection('reviews');
    await collection.createIndex({id:1},{unique:true});
  }
  const app=express();
  app.disable('x-powered-by');
  app.use(express.json({limit:'16kb'}));
  const list=async()=>collection?collection.find({}, {projection:{_id:0}}).sort({createdAt:-1}).limit(200).toArray():rows;
  app.get('/api/reviews',async(req,res)=>{const items=await list();res.json({items,summary:summarize(items),mode:collection?'mongo':'demo'});});
  app.post('/api/reviews',async(req,res)=>{
    let review;
    try{review=validateReview(req.body)}catch(e){return res.status(400).json({error:e.message})}
    const item={...review,id:randomUUID(),createdAt:new Date().toISOString()};
    if(collection) await collection.insertOne(item); else {rows.unshift(item);rows=rows.slice(0,200);}
    const {_id,...clean}=item;res.status(201).json(clean);
  });
  app.delete('/api/reviews/:id',async(req,res)=>{
    if(collection){const result=await collection.deleteOne({id:req.params.id});if(!result.deletedCount)return res.sendStatus(404)}
    else {const before=rows.length;rows=rows.filter(row=>row.id!==req.params.id);if(before===rows.length)return res.sendStatus(404)}
    res.sendStatus(204);
  });
  app.use('/api',(req,res)=>res.status(404).json({error:'Unknown endpoint'}));
  app.use(express.static(fileURLToPath(new URL('./dist',import.meta.url))));
  app.use((err,req,res,next)=>{res.status(err.status===400?400:err.status===413?413:500).json({error:err.status===400?'Invalid JSON':err.status===413?'Request too large':'Request failed'});});
  return {app,close:()=>client?.close()};
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
  const {app,close}=await createApp();const server=app.listen(Number(process.env.PORT)||3000,'127.0.0.1',()=>console.log('Evidence Review on localhost:'+server.address().port));
  process.on('SIGINT',()=>server.close(async()=>{await close();}));
}