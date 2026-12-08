const {palette,soften}=require('./edge/scene.js');
const assert=require('node:assert/strict');
assert.equal(palette([]),null);
assert.deepEqual(palette([0,0,0,255]),[0,0,0]);
assert.deepEqual(palette([255,0,0,255]),[68,0,0]);
assert.deepEqual(palette([0,0,0,0,0,0,200,255]),[0,0,44]);
let c=[0,0,0];
for(let i=0;i<60;i++){
 const a=soften(c,[68,32,12],100);
 assert.ok(a.every((x,j)=>x>=c[j] && x-c[j]<5));c=a;
}
assert.ok(c[0]>67);
assert.deepEqual(soften(c,[0,0,0],0),c);
console.log('PASS palette, transparency, black, brightness limit, 60 smoothing steps');

const {Scene,server}=require('./bridge.cjs');
(async()=>{
 let now=100000, log=[];
 const mock={begin:async()=>log.push("begin"),write:async c=>log.push(c),restore:async()=>log.push("restore")};
 const s=new Scene(mock,()=>now);
 s.input({rgb:[400,0,0]});await s.tick();assert.equal(log.length,0);
 s.input({rgb:[68,22,10]});
 for(let i=0;i<20;i++){await s.tick();now+=250}
 assert.equal(log[0],"begin");assert.match(log.at(-1),/^#4[0-4]/);
 now+=600;await s.tick();assert.equal(log.at(-1),"restore");
 s.input({rgb:[12,10,8]});await s.tick();s.input({stop:true});await s.tick();assert.equal(log.at(-1),"restore");
 // Simulate the same process regaining ownership after another player took focus.
 s.input({rgb:[32,24,16]});await s.tick();
 assert.equal(log.at(-2),"begin");assert.match(log.at(-1),/^#[A-F0-9]{6}$/);
 s.input({stop:true});await s.tick();await s.tick();
 assert.equal(log.filter(v=>v==="restore").length,3);
 const {extensionId}=require("./skydimo.cjs");
 assert.match(extensionId("C:\\SceneLight\\edge"),/^[a-p]{32}$/);
 assert.notEqual(extensionId("C:\\SceneLight\\edge"),extensionId("D:\\SceneLight\\edge"));
 console.log("PASS stop, restart, idempotent release, extension identity");
 const bad=new Scene({...mock,write:async()=>{throw Error("simulated failure")}},()=>now);
 bad.input({rgb:[1,2,3]});await assert.rejects(bad.tick());assert.equal(log.at(-1),"restore");assert.ok(bad.disabled);
 const origin='chrome-extension://'+'a'.repeat(32);
 const srv=server(s,origin);await new Promise(r=>srv.listen(0,'127.0.0.1',r));
 try{
 const post=o=>new Promise((resolve,reject)=>{const req=require('node:http').request({host:'127.0.0.1',port:srv.address().port,path:'/scene',method:'POST',headers:{Host:'127.0.0.1:37691',Origin:o,'Content-Type':'application/json'}},res=>{res.resume();resolve(res.statusCode)});req.on('error',reject);req.end(JSON.stringify({rgb:[10,20,30]}))});
 assert.equal(await post('https://www.netflix.com'),403);assert.equal(await post(origin),204);assert.deepEqual(s.target,[10,20,30]);
 }finally{srv.close()}
 console.log("PASS timeout, stop, write failure, local sender, RGB validation");
})().catch(e=>{console.error(e);process.exitCode=1});

// Exercise the actual content script with a minimal player and fake timers.
{
 const vm=require('node:vm'),fs=require('node:fs');
 const timers=new Map(),events={},messages=[];
 const video={currentTime:20,paused:false,ended:false,readyState:4,duration:200};
 const document={hidden:false,querySelectorAll:()=>[],querySelector:q=>q==='video'?video:null,
   createElement:()=>({remove(){},getContext:()=>({}),style:{}}),
   addEventListener:(k,fn)=>events[k]=fn,body:{append(){}}};
 let action;
 const context={document,location:{pathname:'/browse'},performance:{now:()=>100},
   addEventListener:(k,fn)=>events[k]=fn,setTimeout:()=>1,clearTimeout(){},
   setInterval:(fn,delay)=>{timers.set(delay,fn);return delay},clearInterval:k=>timers.delete(k),
   chrome:{runtime:{onMessage:{addListener:fn=>action=fn},sendMessage:async m=>messages.push(m)}}};
 vm.runInNewContext(fs.readFileSync(require.resolve('./edge/probe.js'),'utf8'),context);
 const reconcile=timers.get(500);
 reconcile();assert(!timers.has(100));
 context.location.pathname='/watch/1';reconcile();assert(timers.has(100));
 const first=timers.get(100);reconcile();assert.equal(timers.get(100),first);
 video.paused=true;reconcile();assert(timers.has(100));
 document.hidden=true;events.visibilitychange();assert(!timers.has(100));assert(messages.at(-1).stop);
 video.paused=false;document.hidden=false;events.visibilitychange();assert(timers.has(100));
 action({toggle:true});reconcile();assert(!timers.has(100));
 context.location.pathname='/watch/2';reconcile();assert(timers.has(100));
 video.ended=true;reconcile();assert(!timers.has(100));
 console.log('PASS browse, autoplay, pause, minimize, restore, manual stop, episode switch, end');
}
