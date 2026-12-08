"use strict";
const http=require("node:http");
const {soften}=require("./edge/scene.js");
const hex=rgb=>"#"+rgb.map(v=>Math.max(0,Math.min(68,Math.round(v))).toString(16).padStart(2,"0")).join("").toUpperCase();
class Scene {
 constructor(api,clock=Date.now){this.api=api;this.clock=clock;this.t=0;this.current=[0,0,0];this.last="";this.started=false;this.lock=false;this.disabled=false}
 input(m){
   if(m.stop){this.target=null;return}
   if(!Array.isArray(m.rgb)||m.rgb.length!==3||!m.rgb.every(x=>Number.isInteger(x)&&x>=0&&x<=68))return;
   this.t=this.clock();this.target=m.rgb.slice();
 }
 async tick(){
   if(this.lock||this.disabled)return;
   this.lock=true;
   try{
     const now=this.clock();
     if(!this.target||now-this.t>5500){
       if(this.started){await this.api.restore();this.started=false;this.current=[0,0,0];this.last=""}
       this.target=null;return;
     }
     if(!this.started){await this.api.begin();this.started=true;this.prev=now-250}
     this.current=soften(this.current,this.target,Math.min(500,now-this.prev));this.prev=now;
     const c=hex(this.current);
     if(c!==this.last){await this.api.write(c);this.last=c}
   }catch(e){
     this.disabled=true;
     try{await this.api.restore()}catch(err){console.error("Restore failed:",err.message)}
     throw e
   }finally{this.lock=false}
 }
}
function server(scene,origin){
 if(!/^chrome-extension:\/\/[a-p]{32}$/.test(origin))throw Error("Specify the installed Edge extension origin");
 return http.createServer((req,res)=>{
   const end=n=>{res.writeHead(n);res.end()};
   if(req.method!=="POST"||req.url!=="/scene"||req.headers.host!=="127.0.0.1:37691"||
     req.headers.origin!==origin||req.headers["content-type"]!=="application/json")return end(403);
   let body="";req.on("data",b=>{body+=b;if(body.length>256)req.destroy()});
   req.on("end",()=>{try{const m=JSON.parse(body);scene.input(m);end(204)}catch{end(400)}});
 });
}
module.exports={Scene,server,hex};
