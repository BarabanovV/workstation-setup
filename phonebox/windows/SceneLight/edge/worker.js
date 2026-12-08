let active;
async function toggle(tab){
  await chrome.tabs.sendMessage(tab.id,{toggle:true}).catch(()=>chrome.action.setTitle({tabId:tab.id,title:"Обновите страницу Netflix"}));
}
chrome.action.onClicked.addListener(toggle);
chrome.runtime.onMessage.addListener((m,who)=>{
  const tabId=who.tab?.id;
  if(m.hotkey && who.origin==="https://www.netflix.com" && who.frameId===0){toggle(who.tab);return}
  if(who.origin!=="https://www.netflix.com" || who.frameId!==0)return;
  const valid=Array.isArray(m.rgb)&&m.rgb.length===3&&m.rgb.every(x=>Number.isInteger(x)&&x>=0&&x<=68);
  if(m.stop && active!=null && tabId!==active)return;
  if(!m.stop)active=tabId;
  const title=String(m.status||"").slice(0,100);
  chrome.action.setBadgeText({tabId,text:valid?"RGB":m.stop?"":"?"});
  chrome.action.setBadgeBackgroundColor({tabId,color:valid?m.rgb.map(x=>Math.min(x*3,255)).concat(255):"#6a4b29"});
  chrome.action.setTitle({tabId,title});
  const data={rgb:valid?m.rgb:null,stop:!!m.stop,position:Math.max(0,Math.round(Number(m.position)||0)),paused:!!m.paused};
  fetch("http://127.0.0.1:37691/scene",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),credentials:"omit",redirect:"error",signal:AbortSignal.timeout(700)}).catch(()=>{});
  if(m.stop)active=undefined;
});
