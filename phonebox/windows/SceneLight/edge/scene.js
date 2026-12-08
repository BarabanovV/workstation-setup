"use strict";
// Robust average in linear light. Ignore black bars and extremely bright overlays.
function palette(pixels) {
  const sums=[0,0,0]; let weights=0, n=0;
  for(let i=0;i<pixels.length;i+=4){
    const r=pixels[i], g=pixels[i+1], b=pixels[i+2];
    if(pixels[i+3]<200) continue;
    n++;
    const peak=Math.max(r,g,b);
    if(peak<10) continue;
    const w=peak>238 ? 0.4 : 1;
    weights+=w;
    sums[0]+=w*r*r; sums[1]+=w*g*g; sums[2]+=w*b*b;
  }
  if(!n) return null;
  const avg=sums.map(s=>Math.sqrt(s/Math.max(weights,0.55*n)));
  const scale=Math.min(0.42,68/Math.max(1,...avg));
  return avg.map((v,i)=>Math.round(v*scale*[1,.84,.64][i]));
}
function soften(current, target, elapsedMs){
  const k=1-Math.exp(-Math.max(0,elapsedMs)/1350);
  return current.map((v,i)=>v+(target[i]-v)*k);
}
if(typeof module!=='undefined') module.exports={palette,soften};
