"use strict";
const {Scene,server}=require('./bridge.cjs');
const {execFileSync}=require('node:child_process');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
function port(){
 const q="$p=Get-Process skydimo-core|Where-Object Path -eq (Join-Path $env:ProgramFiles 'Skydimo\\skydimo-core.exe')|Select-Object -First 1;if($p){Get-NetTCPConnection -OwningProcess $p.Id -State Listen -LocalAddress 127.0.0.1|Where-Object LocalPort -ne 38967|Select-Object -First 1 -ExpandProperty LocalPort}";
 const p=Number(execFileSync('powershell.exe',['-NoProfile','-NonInteractive','-Command',q],{windowsHide:true,encoding:'utf8',timeout:8500}).trim());
 if(!p||p>65535)throw Error('SkyDimo is unavailable');return p;
}
async function connect(){
 const w=new WebSocket('ws://127.0.0.1:'+port());
 let previous,seq=0,frame=null,owned=false,prior=null,last=null;
 const pending=new Map(),scope={port:'COM3',outputId:'out1'};
 w.onmessage=e=>{
   const m=JSON.parse(e.data);
   if(!m.id){const d=m.params?.data;if(d?.port==='COM3'&&d.count===96&&d.rgb)frame=Buffer.from(d.rgb,'base64').subarray(0,3).toString('hex');return}
   pending.get(m.id)?.(m);
 };
 await new Promise((ok,no)=>{w.onopen=ok;w.onerror=()=>no(Error('SkyDimo socket failed'))});
 const call=(method,params={})=>new Promise((ok,no)=>{
   const id=++seq,t=setTimeout(()=>{pending.delete(id);no(Error('Timeout '+method))},1800);
   pending.set(id,m=>{clearTimeout(t);pending.delete(id);m.error?no(Error(m.error.message)):ok(m.result)});
   w.send(JSON.stringify({jsonrpc:'2.0',method,params,id}));
 });
 async function state(){
   const d=(await call('get_devices')).find(d=>d.id.includes('SK0L27')&&d.port===scope.port);
   const o=d?.outputs.find(o=>o.id===scope.outputId&&o.leds_count===96);
   if(!o)throw Error('Expected SK0L27, COM3, out1, 96 LEDs');
   return {mode:o.mode.effective_effect_id,color:o.mode.effective_params?.color,off:o.power?.effective_is_off||d.power?.effective_is_off,paused:o.mode.effective_is_paused};
 }
 const select=effectId=>call('set_scope_effect',{...scope,effectId});
 const color=c=>call('update_scope_effect_params',{...scope,effectId:'SingleColor',params:{color:c}});
 return {state,close:()=>w.close(),frame:()=>frame,
   async begin(){
     const s=await state();
     if(!['ScreenMirror','AudioVisualizer','AudioSync'].includes(s.mode)||s.off||s.paused)throw Error('Leaving inactive or custom lighting untouched');
     previous=s.mode;prior=null;
     owned=true;await select('SingleColor');
     const c=await state();prior=c.color;
     if(c.mode!=='SingleColor'||!/^#[0-9a-f]{6}$/i.test(prior))throw Error('Invalid SingleColor state '+JSON.stringify(c));
   },
   async write(c){
     const current=await state();
     if(current.mode!=='SingleColor'||current.off||current.paused||(last&&last!==current.color?.toUpperCase())){owned=false;throw Error('Manual change, stopping')}
     await color(c);
     const read=await state();if(read.color?.toUpperCase()!==c)throw Error('Color not confirmed '+JSON.stringify(read));
     last=c;
   },
   async restore(){
     if(!owned)return;
     const s=await state();
     if(s.mode==='SingleColor'&&(!last||last===s.color?.toUpperCase())){
       try{if(prior)await color(prior)}finally{await select(previous)}
       if((await state()).mode!==previous)throw Error('Previous mode not restored');
     }
     owned=false;last=null;
   }
 };
}
function extensionId(dir){
 return require('node:crypto').createHash('sha256').update(dir,'utf16le').digest('hex').slice(0,32)
   .replace(/./g,x=>String.fromCharCode(97+parseInt(x,16)));
}
module.exports={extensionId};
async function main(){
 const arg=process.argv[2]==='auto'?extensionId(require('node:path').join(__dirname,'edge')):process.argv[2];if(arg!=='test'&&!/^[a-p]{32}$/.test(arg||''))throw Error('Expected test or extension ID');
 const api=await connect();
 if(arg==='test'){
   try{
     console.log('before',await api.state());await api.begin();
     for(const c of ['#261407','#17251B','#0D1929']){await api.write(c);await wait(850);console.log(c,await api.state(),api.frame())}
   }finally{try{await api.restore();console.log('after',await api.state())}finally{api.close()}}return;
 }
 const s=new Scene(api), srv=server(s,'chrome-extension://'+arg);
 let closing=false;
 async function close(){
   if(closing)return;closing=true;clearInterval(timer);srv.close();
   while(s.lock)await wait(50);
   try{await api.restore();console.log('Final',await api.state())}finally{api.close()}
 }
 if(process.argv[3]==='verify'){
   const input=s.input.bind(s);
   s.input=m=>{console.log(m.position,m.stop?'stop':m.rgb,api.frame());input(m)};
   setTimeout(close,100000).unref();
 }
 const timer=setInterval(()=>s.tick().catch(e=>{console.error(e.message);close()}),300);
 if(process.argv[2]==='auto' && /^[1-9]\d*$/.test(process.argv[3])){
   const owner=Number(process.argv[3]);
   const marker=require('node:path').join(__dirname,'focus-'+owner+'.tmp');
   const focused=()=>require('node:fs').existsSync(marker);
   const input=s.input.bind(s);
   s.input=m=>input(focused()?m:{stop:true});
   const gate=setInterval(()=>{if(!focused())input({stop:true})},250);
   gate.unref();
   setInterval(()=>{try{process.kill(owner,0)}catch{close()}},650).unref();
 }
 for(const sig of ['SIGINT','SIGTERM'])process.on(sig,close);
 srv.on('error',e=>{console.error(e.message);close()});
 srv.listen(37691,'127.0.0.1',()=>console.log('Ready. Ctrl+C to stop.'));
}
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1});
