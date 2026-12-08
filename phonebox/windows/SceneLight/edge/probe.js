(() => {
  let timer, busy=false, lastInput=0, run=0, lastSample=null, start=0, savedPath="";
  const send=m=>chrome.runtime.sendMessage(m).catch(()=>{});
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const canvas=document.createElement("canvas");
  canvas.width=32;canvas.height=18;
  const ctx=canvas.getContext("2d",{willReadFrequently:true});
  for(const k of ["mousemove","pointerdown","keydown"])addEventListener(k,e=>{
    if(e.isTrusted)lastInput=performance.now();
  },true);
  let notice,hide;
  function show(text){
    if(!notice){notice=document.createElement("div");notice.style.cssText="position:fixed;top:7%;left:5%;padding:12px;background:#111e;color:white;font:16px sans-serif;z-index:2147483647;pointer-events:none"}
    notice.textContent="SceneLight · "+text;
    (document.fullscreenElement||document.body).append(notice);
    clearTimeout(hide);hide=setTimeout(()=>notice.remove(),2500);
  }
  addEventListener("keydown",e=>{
    if(e.isTrusted&&e.altKey&&e.shiftKey&&e.code==="KeyL"&&!e.repeat)send({hotkey:true});
  });
  function stop(status){
    if(status!=="Остановлено")show(status);
    reveal();next=0;emitAt=0;run++;clearInterval(timer);timer=null;lastSample=null;
    send({stop:true,status});
  }
  function event(el,name,x,y){
    el.dispatchEvent(new (name.startsWith("pointer")?PointerEvent:MouseEvent)(name,{pointerType:"mouse",movementX:2,clientX:x,clientY:y,bubbles:!name.endsWith("enter")&&!name.endsWith("leave"),view:window}));
  }
  function nearby(bar,x){
    return [...document.querySelectorAll("img,canvas")].filter(el=>{
      const r=el.getBoundingClientRect();
      return r.width>=75&&r.width<=440&&r.height>=40&&r.height<=260&&
        r.bottom<=bar.top+10&&bar.top-r.bottom<100&&x>=r.left-10&&x<=r.right+10&&
        (el.tagName==="CANVAS"||el.naturalWidth>0);
    });
  }
  async function background(bar,x){
    const candidates=[...document.querySelectorAll("div,span")].filter(el=>{
      const r=el.getBoundingClientRect();
      return r.width>=70&&r.width<480&&r.height>38&&r.height<280&&
        r.bottom<=bar.top+18&&bar.top-r.bottom<145&&x>=r.left-55&&x<=r.right+55&&
        getComputedStyle(el).backgroundImage.startsWith("url(");
    });
    if(candidates.length!==1)throw Error("Превью · фон "+candidates.length+" · img/canvas "+nearby(bar,x).length);
    const el=candidates[0],style=getComputedStyle(el);
    const url=style.backgroundImage.match(/^url\("([^"]+)"\)$/)?.[1];
    if(!url||!(/^(blob:https:\/\/www\.netflix\.com\/|data:image\/)/.test(url)))throw Error("Внешний фон · "+style.backgroundSize);
    const img=new Image();img.src=url;await img.decode();
    const W=el.clientWidth,H=el.clientHeight;
    const px=(s,n,a)=>s.endsWith("%")?parseFloat(s)*n/100:s.endsWith("px")?parseFloat(s):a;
    const [sw,sh="auto"]=style.backgroundSize.split(" ");
    const w=px(sw,W,img.width),h=px(sh,H,w*img.height/img.width);
    const sx=-px(style.backgroundPositionX,W-w,0)*img.width/w,sy=-px(style.backgroundPositionY,H-h,0)*img.height/h;
    const dw=W*img.width/w,dh=H*img.height/h;
    if(sx<-.5||sy<-.5||sx+dw>img.width+1||sy+dh>img.height+1)throw Error("Превью за границей сетки");
    ctx.drawImage(img,sx,sy,dw,dh,0,0,32,18);
  }
  const cache=new Map();
  let next=0,emitAt=0;
  // Netflix remounts the controls when the timeline times out. Match new
  // controls before the next paint without changing video or subtitle opacity.
  const curtain=document.createElement("style");
  curtain.textContent=`
    [data-uia="controls-standard"], [data-uia="controls-standard"] *,
    [data-uia="controls-fullscreen"], [data-uia="controls-fullscreen"] *,
    [data-uia="timeline"], [data-uia="control-back"], [data-uia="control-flag"],
    [data-scenelight-panel] { opacity:0!important; transition:none!important }
  `;
  function reveal(){
    curtain.remove();
    document.querySelectorAll("[data-scenelight-panel]").forEach(el=>el.removeAttribute("data-scenelight-panel"));
  }
  function conceal(){
    if(!curtain.isConnected)document.documentElement.append(curtain);
  }
  for(const name of ["mousemove","pointerdown","keydown"])addEventListener(name,e=>{if(e.isTrusted)reveal()},true);
  async function sample(id){
    if(busy||id!==run)return;
    const v=document.querySelector("video");
    if(!eligible(v)||location.pathname!==savedPath)return stop("Остановлено");
    const now=v.currentTime,paused=v.paused;
    if(!Number.isFinite(v.duration)||v.duration<=0||v.seeking)return;
    const slot=Math.floor(now/5)*5;
    const emit=()=>{
      const rgb=cache.get(slot);
      if(!rgb||performance.now()-emitAt<750)return;
      emitAt=performance.now();

      lastSample={rgb,position:now,paused,status:"Цвет "+rgb.join(", ")+" · "+Math.round(now)+" с · "+cache.size};
      send(lastSample);
    };
    emit();
    if(performance.now()-lastInput<1650||performance.now()<next)return;
    let position=slot;
    while(cache.has(position))position+=5;
    if(position>=v.duration||position>slot+90)return;
    position=Math.min(position+2,v.duration-.1);
    busy=true;
    let bar,x,y;
    try{
      if(performance.now()-lastInput>1600)conceal();
      if(!document.querySelector('[role="slider"],[data-uia="timeline"]')){
        const x0=innerWidth*(.42+.16*Math.random()),y0=innerHeight*.45;
        const target=document.elementFromPoint(x0,y0)||v.parentElement;
        for(const n of ["pointerover","mouseover","pointermove","mousemove"])event(target,n,x0,y0);
        await sleep(220);
        if(id!==run||!eligible(v))return;
      }
      let slider=document.querySelector('[data-uia="timeline"],[role="slider"][aria-valuemax]:not([aria-valuemax="1"])');
      if(!slider)throw Error("Подвигайте мышью над плеером");
      while(slider.parentElement&&slider.getBoundingClientRect().width<200)slider=slider.parentElement;bar=slider.getBoundingClientRect();
      if(bar.width<200||bar.height<1)throw Error("Нет доступной шкалы");
      let panel=slider;
      while(panel.parentElement&&panel.parentElement.getBoundingClientRect().height<innerHeight*0.42)panel=panel.parentElement;
      if(panel.getBoundingClientRect().top>innerHeight*.55&&performance.now()-lastInput>1600){
        panel.setAttribute("data-scenelight-panel","");
      }
      x=bar.left+bar.width*position/v.duration;y=bar.top+bar.height/2;
      let el=document.elementFromPoint(x,y);
      if(!el||!(slider.contains(el)||el.contains(slider)))el=slider;
      const input=lastInput;
      try{
        for(const name of ["pointerover","pointermove","mouseover","mouseenter","mousemove"])event(el,name,x,y);
        await sleep(60);
        if(id!==run||lastInput!==input)return;
        event(el,"mousemove",x+0.2,y);
        await sleep(185);
        if(id!==run||lastInput!==input||Math.abs(v.currentTime-now)>1.5)return;
        const preview=nearby(bar,x);
        canvas.width=32;
        if(preview.length!==1)await background(bar,x);
        else{
        const src=preview[0];
        const w=src.naturalWidth||src.width,h=src.naturalHeight||src.height;
        if(!h||w/h<1.3||w/h>2.3||w>960)throw Error("Размер "+w+"×"+h);
        ctx.clearRect(0,0,32,18);
        ctx.drawImage(src,0,0,32,18);
        }
        if(id!==run||lastInput!==input)return;
        const rgb=palette(ctx.getImageData(0,0,32,18).data);
        if(!rgb)throw Error("Пустая миниатюра");
        start=performance.now();
        cache.set(Math.floor(position/5)*5,rgb);emit();
      }finally{
        if(lastInput===input){event(el,"mouseout",x,y);event(el,"mouseleave",x,y)}
      }
    }catch(e){
      if(id!==run)return;
      next=performance.now()+800;if(cache.has(slot))return;reveal();const status=e.name==="SecurityError"?"Браузер ограничил чтение миниатюры":e.message;
      if(performance.now()-start>35000||e.name==="SecurityError"){retryAfter=performance.now()+15000;stop(status)}
      else {send({status,position:now,paused})}
    }finally{busy=false}
  }
  let mutedPath="",retryAfter=0;
  function eligible(v){
    return v && !v.ended && !document.hidden && location.pathname.startsWith("/watch/");
  }
  function reconcile(){
    const v=document.querySelector("video");
    if(timer&&(!eligible(v)||savedPath!==location.pathname))stop("Остановлено");
    if(savedPath!==location.pathname){cache.clear();retryAfter=0}
    if(mutedPath!==location.pathname)mutedPath="";
    if(!timer&&!mutedPath&&eligible(v)&&(!v.paused||cache.has(Math.floor(v.currentTime/5)*5))&&v.readyState>=2&&performance.now()>retryAfter){
      savedPath=location.pathname;start=performance.now();const id=++run;
      timer=setInterval(()=>sample(id),100);sample(id);
    }
  }
  chrome.runtime.onMessage.addListener(m=>{
    if(!m.toggle)return;
    mutedPath=timer?location.pathname:"";
    if(timer)stop("Отключено вручную");
    else {retryAfter=0;reconcile()}
  });
  setInterval(reconcile,500);
  addEventListener("focus",reconcile);

  document.addEventListener("visibilitychange",reconcile);
  addEventListener("pagehide",()=>{if(timer)stop("Остановлено")});
})();
