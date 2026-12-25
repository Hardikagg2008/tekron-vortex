// First-person supply drop. Compositing space matches the supplied 16:9 camera.
const portrait=matchMedia('(max-aspect-ratio: 4/5)');
const W=1344,H=756, duration=14;
const clamp=x=>Math.max(0,Math.min(x,1));
function ease(a,b,t){const x=clamp((t-a)/(b-a));return x*x*(3-2*x)}
const mix=(a,b,t)=>a+(b-a)*t;
const tau=Math.PI*2;
const noise=i=>{const x=Math.sin(i*12.9898)*43758.5453;return x-Math.floor(x)};
const layer=(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h});
const sources=Array.from({length:7},(_,i)=>new URL('./drop-'+i+'.jpg',import.meta.url).href);
let cached;
export function load(){
  if(!cached) cached=Promise.all(sources.map(async url=>{
    const img=new Image();img.src=url;await img.decode();return img;
  })).catch(e=>{cached=null;throw e});
  return cached;
}

// Extract foreground objects once so there are no baked-in duplicates on the field.
function cut(img,outline,x,y,w,h){
  const tile=layer(w,h),c=tile.getContext('2d');
  c.save();c.translate(-x,-y);c.clip(new Path2D(outline));c.drawImage(img,0,0);c.restore();
  return {tile,x,y};
}
export function assets(images){
  const [field,shot,drop,land,run,reach,open]=images;
  const gun=cut(shot,'M385 756 L467 701 547 655 621 583 Q642 535 662 484 L721 416 Q742 384 757 414 L765 386 718 310 Q711 283 741 272 L849 355 874 365 891 406 Q920 399 924 422 L901 417 913 454 946 472 978 548 1013 607 1031 599 1104 665 1245 756 Z',380,267,875,489);
  const aircraft=cut(drop,'M452 80 Q473 41 501 39 L665 151 728 124 753 122 731 160 688 181 708 181 728 195 741 206 802 185 823 186 802 220 771 235 803 244 949 182 Q986 163 1023 192 L1054 192 Q1076 199 1061 219 L1000 264 Q995 292 972 285 L966 277 931 296 916 315 890 333 950 338 967 338 950 360 923 372 959 406 918 418 881 397 870 406 834 389 794 393 816 375 761 377 653 410 622 397 665 372 622 384 646 415 628 422 551 397 527 393 571 345 564 313 539 279 557 262 597 332 656 315 689 295 643 257 607 261 627 241 542 175 554 159 Z',448,34,626,395);
  const crate=cut(land,'M506 462 L525 412 672 390 813 414 834 464 825 486 818 466 808 607 665 650 524 616 520 468 515 489Z',500,385,340,270);
  const left=cut(run,'M0 655 L76 604 154 550 231 523 275 477 341 446 390 445 454 466 Q473 482 457 517 Q489 513 478 540 L434 556 379 587 310 592 262 606 213 689 151 756 0 756Z',0,440,485,316);
  const right=cut(run,'M1344 756 L1196 672 1105 638 1050 592 1000 585 969 532 917 510 Q876 499 854 526 Q848 542 869 540 L912 550 924 564 889 554 Q831 549 859 581 L914 605 949 636 1006 667 1058 756Z',840,496,504,260);
  const pushL=cut(reach,'M0 756 L0 652 124 558 245 466 283 427 316 330 347 278 356 287 399 246 415 259 446 243 463 248 453 294 494 271 505 285 462 343 438 423 476 416 Q541 370 526 425 L459 476 376 520 350 565 211 756Z',0,240,539,516);
  const pushR=cut(reach,'M1344 756 L1344 677 1197 579 1102 494 1059 438 1032 340 1000 281 987 295 954 250 938 269 901 245 895 261 920 315 863 274 852 283 896 348 910 427 883 421 Q810 372 823 427 L881 479 971 536 1021 599 1110 756Z',808,234,536,522);
  return {land,field,gun,aircraft,crate,left,right,pushL,pushR,open,reach,drop};
}

// Particle textures share the same fractal density field, with separate light and ash.
function cloud(rgb,seed){
  const img=layer(192,192),c=img.getContext('2d');
  for(let i=0;i<180;i++){
    const a=noise(i+seed)*tau,r=noise(i+seed+134)*62,x=96+Math.cos(a)*r,y=96+Math.sin(a)*r;
    const g=c.createRadialGradient(x,y,0,x,y,7+noise(i+157)*26);
    g.addColorStop(0,'rgba('+rgb+',.23)');g.addColorStop(1,'rgba('+rgb+',0)');
    c.fillStyle=g;c.fillRect(x-34,y-34,68,68);
  }
  return img;
}
export function sequence(c,art,weak,model=null){
  const smoke=['113,9,10','198,31,20','232,63,41','100,70,45','233,213,192'].map((rgb,i)=>cloud(rgb,i*377));
  function sprite(item,x,y,ox,oy,scale=1,angle=0,alpha=1){
    c.save();c.globalAlpha=clamp(alpha);c.translate(x,y);c.rotate(angle);c.scale(scale,scale);
    c.drawImage(item.tile,item.x-ox,item.y-oy);c.restore();
  }
  function puff(index,x,y,size,opacity,rot){
    if(opacity<=0)return;
    c.save();c.translate(x,y);c.rotate(rot);c.globalAlpha*=clamp(opacity);
    c.drawImage(smoke[index],-size/2,-size/2,size,size);c.restore();
  }
  function light(x,y,size,a,color='255,55,13'){
    if(a<=0)return;
    c.save();c.globalCompositeOperation='lighter';c.globalAlpha=clamp(a);
    const g=c.createRadialGradient(x,y,0,x,y,size);
    g.addColorStop(0,'#fff4c7');g.addColorStop(.12,'rgba('+color+',.94)');g.addColorStop(1,'rgba('+color+',0)');
    c.fillStyle=g;c.fillRect(x-size,y-size,size*2,size*2);c.restore();
  }
  function field(tilt,travel=0){
    const scale=1.04+.6*tilt+.14*travel;
    c.save();
    const blur=1.7*Math.sin(Math.PI*travel)+2.2*travel;
    if(blur>.1)c.filter='blur('+blur.toFixed(1)+'px)';
    c.drawImage(art.field,W*(1-scale)/2,-12-70*travel,W*scale,H*scale);c.restore();
  }
  function flare(t){
    const age=t-1.05,kick=age<0?0:Math.sin(age*18)*Math.exp(-age*6);
    const raise=1-ease(0,.88,t),exit=ease(1.67,2.95,t);
    const x=729+122*raise+4*Math.sin(3*t),y=292+431*raise+550*exit+5*Math.sin(4*t);

    sprite(art.gun,x,y-42*kick,729,292,1.08,.25*raise-.16*kick+.21*exit);
    if(age<0)return;
    for(let i=0;i<40;i++){
      const u=Math.max(0,age-i*.036);
      if(!u)continue;
      const delay=age-u;
      puff(i%4===0?2:4,726-326*u+delay*39+Math.sin(i)*delay*27,288-291*u+39*u*u-delay*56,24+delay*103,.63*(1-delay/1.5),delay+i);
    }
    const sx=726-326*age,sy=288-291*age+39*age*age;
    light(sx,sy,108,.88);light(sx,sy,32,1);
    light(724,286,295,1-age*3.4);
    c.fillStyle='#ffe4af';
    for(let i=0;i<66;i++){
      const v=noise(i+3)*330,theta=noise(i)*tau;
      const px=724+age*v*Math.cos(theta),py=287+age*v*Math.sin(theta)+164*age*age;
      if(age<noise(i+23)*.93)c.fillRect(px,py,1.8,3.7);
    }
  }
  // Project three domed canopies and their suspension lines from a shared load.
  function canopy(x,y,r,roll,inflate,side){
    c.save();c.translate(x,y);c.rotate(roll);
    c.scale(r*inflate,r*(.28+.72*inflate));
    const ring=(angle,lat)=>{
      const depth=Math.sin(angle)*Math.sin(lat);
      const k=1/(1-depth*.065);
      return [Math.cos(angle)*Math.sin(lat)*k,(-.92*Math.cos(lat)+.31*depth)*k];
    };
    const segments=20;
    for(let j=0;j<segments;j++){
      const a=(j+10)*tau/segments;
      const angle=Math.sin(a)<0?a:Math.PI-a;
      const az=j<10?angle:(j-10)*tau/segments;
      const g=c.createLinearGradient(0,-.98,0,.3);
      const shade=35*Math.cos(az)+side*4;
      g.addColorStop(0,'rgb('+(221+shade)+','+(207+shade)+','+(181+shade)+')');
      g.addColorStop(.82,'rgb('+(139+shade)+','+(118+shade)+','+(96+shade)+')');
      g.addColorStop(1,'#443a31');
      c.fillStyle=g;c.strokeStyle='#453b2c';c.lineWidth=.008;
      c.beginPath();
      for(let k=0;k<=10;k++)c.lineTo(...ring(az,.1+k*.147));
      const mid=ring(az+Math.PI/segments,1.57),end=ring(az+tau/segments,1.57);
      c.quadraticCurveTo(mid[0],mid[1]+.095,...end);
      for(let k=9;k>=0;k--)c.lineTo(...ring(az+tau/segments,.1+k*.147));
      c.closePath();c.fill();c.stroke();
    }
    c.restore();
  }
  // Bake the skylight into the hull once. Feather the silhouette at source
  // resolution so the wing tips do not shimmer as the plane crosses the sky.
  const hull=art.aircraft.tile, paint=hull.getContext('2d');
  paint.save();
  paint.globalCompositeOperation='source-atop';
  const sky=paint.createLinearGradient(0,0,hull.width,hull.height);
  sky.addColorStop(0,'#8192aa50');sky.addColorStop(.66,'#8a96a446');sky.addColorStop(1,'#f7d5a855');
  paint.fillStyle=sky;paint.fillRect(0,0,hull.width,hull.height);
  paint.restore();
  const plane=layer(hull.width,hull.height),pc=plane.getContext('2d');
  pc.filter='blur(1.3px)';pc.drawImage(hull,0,0);

  function flight(t){
    const r=t-4.96;
    // Perspective projection of a straight pass, with the ramp above the load.
    const perspective=1/(1-.047*r);
    const x=(portrait.matches?690:727)+(portrait.matches?212:281)*r*perspective;
    const y=(portrait.matches?248:232)-35*r*perspective;
    const scale=(portrait.matches?.31:.465)*perspective;
    c.save();c.translate(x,y);c.scale(scale,scale);c.translate(-782,-230);
    c.globalAlpha*=.98-.15*clamp(Math.abs(r)/3);
    c.drawImage(plane,448,34);
    for(const [px,py] of [[739,132],[809,196],[954,345],[921,317]]){
      c.save();c.translate(px,py);c.rotate(-.48);c.scale(.43,1);
      c.fillStyle='#c9d0d41e';c.beginPath();c.arc(0,0,44,0,tau);c.fill();
      c.rotate(t*24);c.strokeStyle='#323a4166';c.lineWidth=6;c.beginPath();
      for(let i=0;i<4;i++){c.rotate(Math.PI/2);c.moveTo(0,0);c.lineTo(0,42)}
      c.stroke();c.restore();
    }
    c.restore();
    // Uneven wisps of cirrus drift across the flight path.
    for(let i=0;i<9;i++)puff(4,95+i*163+t*7,230+Math.sin(i*3)*86,300+noise(i)*220,.075,i+.03*t);
  }

  // The lens, the load and both hands use a single timeline.
  function fieldDrop(t){
    const age=t-9.1,run=ease(10.1,11.35,t),r=t-4.96;
    const speed=ease(0,.18,run)*(1-ease(.85,1,run));
    const phase=(age-1)*10.8,sway=Math.sin(phase)*speed;
    const depth=1/(1-.77*run);
    const shake=age>0?Math.exp(-age*6)*Math.sin(age*54):0;
    const tilt=.62+.38*ease(1.65,3.7,t)-ease(6.25,9.1,t);
    c.save();c.translate(-6*sway,shake*21+Math.cos(phase*2)*speed*6);
    field(tilt,run);
    if(t<4.4)flare(t);
    if(t>1.3&&t<8.6){
      c.save();c.globalAlpha=ease(1.3,2,t)*(1-ease(7.1,8.6,t));flight(t);c.restore();
    }
    if(r<0){c.restore();return}
    const inflate=ease(.28,1.28,r),descent=clamp(r/4.14);
    const size=(.106+.604*descent)*depth*ease(-.04,.12,r);
    const drift=1-ease(1.5,4.14,r);
    const x=672+drift*(-62+63*(1-Math.exp(-r*3.8))+21*Math.sin(r*2.7))-13*sway;
    const foot=562+(depth-1)*107;
    // The lens follows the falling load, then tilts back to the horizon.
    const y=foot-130*size-267*(1-descent)+drift*(83*inflate-82*descent)+30*ease(0,.65,r)*(1-descent);
    const opening=ease(11.74,13.22,t);
    if(age>-.65){
      c.save();c.globalAlpha=ease(-.65,0,age);

      c.save();c.translate(x-12*size,foot-9);c.scale(1,.21);
      const dark=c.createRadialGradient(0,0,0,0,0,286*size);
      dark.addColorStop(0,'rgba(19,9,2,.87)');dark.addColorStop(1,'rgba(28,13,4,0)');
      c.fillStyle=dark;c.fillRect(-310*size,-310*size,620*size,620*size);c.restore();c.restore();
    }
    if(inflate>0&&age<3.1){
      for(const side of [-1,1,0]){
        const fall=ease(.02,.99+.11*side,age);
        const cx=x+size*(side*100*inflate+fall*(portrait.matches?164:208)+drift*36*Math.sin(r*2.7));
        const cy=mix(y-size*(110+inflate*(side?393:305)),foot-size*(112+side*9),fall);
        c.save();c.globalAlpha=inflate*(1-ease(.12,.81,age));
        for(let j=-5;j<=5;j++){
          c.strokeStyle='#3527199c';c.lineWidth=.75;c.beginPath();
          c.moveTo(cx+j*15*size*inflate,cy);
          c.quadraticCurveTo((cx+x)/2+j*14*size, (cy+y)/2-49*size+fall*220, x+Math.sign(j)*85*size,y-98*size);c.stroke();
        }
        c.restore();
        c.save();c.translate(cx,cy);c.scale(1+.09*fall,1-.06*fall);
        c.globalAlpha=1-ease(2.16,2.68,age);
        canopy(0,0,83*size,.1*side+1.44*fall+.17*Math.sin(fall*Math.PI),inflate,side);
        c.restore();
      }
    }
    const hinge=y-62*size;
    const rise=opening*265;
    const roll=.12*drift*Math.sin(r*2.7)+shake*.042;
    if(!opening)sprite(art.crate,x,y,670,520,size,roll,.74+.26*ease(0,3,r));
    else{
      // Both halves share the exact same tarp seam right up to the lift.
      const seam=new Path2D('M500 464L516 488 521 466 649 452 676 475 699 452 819 467 825 486 835 463');
      c.save();c.translate(x,y);c.scale(size,size);c.translate(-670,-520);
      const front=new Path2D(seam);front.lineTo(842,660);front.lineTo(490,660);front.closePath();
      const lid=new Path2D(seam);lid.lineTo(842,380);lid.lineTo(490,380);lid.closePath();
      c.save();c.clip(front);c.drawImage(art.crate.tile,500,385);c.restore();
      c.save();c.clip(lid);c.fillStyle='#23090a';
      c.fillRect(520,430,299,60);c.restore();
      c.restore();
      c.save();
      c.beginPath();c.moveTo(x-150*size,hinge+6);c.lineTo(x-144*size,hinge-rise-14);
      c.lineTo(x+144*size,hinge-rise-14);c.lineTo(x+150*size,hinge+6);c.clip();
      c.drawImage(art.open,430,207,480,201,x-151*size,hinge-286,302*size,300);
      c.restore();
      c.save();c.translate(x,y-rise);c.scale(size,size);c.translate(-670,-520);
      c.clip(lid);c.drawImage(art.crate.tile,500,385);c.restore();
      light(x,hinge-43,390,opening*.86);
    }
    if(age>0){
      for(let i=0;i<36;i++){
        const d=(age-i*.071)%(36*.071);if(d<0||d>2.45)continue;
        puff(i%3,x+(Math.sin(d*3+i)*26+47*d)*size,y-rise-(118+d*266)*size,(67+136*d)*size,.7*(1-d/2.5),i+d*.84);
      }
      // Impact grit follows ballistic arcs, finer dust travels farther in the wind.
      for(let i=0;i<110;i++){
        const vx=(noise(i+7)-.5)*760,vy=83+noise(i)*294;
        if(age<vy/478){
          c.fillStyle=i%2?'#463328':'#745139';
          c.fillRect(x+Math.sign(vx)*98+age*vx,foot+age*(478*age-vy),2+i%4,2+i%3);
        }
        if(i<25&&age<1.9)puff(3,x+Math.cos(i*2.4)*(89+age*145),foot-9-noise(i)*age*105,45+age*(70+noise(i)*108),.36*(1-age/1.9),i+age);
      }
    }
    c.restore();
    const lift=ease(.54,1.22,age)-ease(10.88,11.36,t);
    for(const side of [-1,1]){
      const left=side<0,dx=side*(19*Math.sin(phase)*speed-(portrait.matches?101:0));
      const py=(1-lift)*390+side*65*sway+11*Math.cos(phase*2)*speed;
      if(lift>0)sprite(left?art.left:art.right,left?388+dx:957+dx,538+py,left?388:957,538,1.22+.065*side*sway,.08*sway);
      const grip=ease(11.12,11.74,t)-ease(12.58,13.42,t);
      if(grip>0){
        const ox=left?424:943;
        sprite(left?art.pushL:art.pushR,672+side*(portrait.matches?152:249),hinge-47-rise*.78+590*(1-grip),ox,310,1.11+.42*opening);
      }
    }
    if(opening>0){
      for(let i=0;i<28;i++){
        const a=(t*.86+i*.071)%1;
        puff(i%3,672+Math.sin(i*4.2+a*3)*(75+130*a),hinge-30-a*360,132+210*a,opening*.66*(1-a),i+a);
      }
    }
  }

  function perspectiveDrop(t){
    const age=t-9.1,run=ease(10.1,11.35,t),opening=ease(11.74,13.22,t);
    const phase=(age-1)*10.8,speed=Math.sin(Math.PI*run),sway=Math.sin(phase)*speed;
    const shake=age>0?Math.exp(-age*7)*Math.sin(age*54):0;
    c.save();c.translate(-5*sway,10*shake+4*speed*Math.cos(phase*2));
    field(.62+.38*ease(1.65,3.7,t)-ease(6.25,9.1,t),run);
    c.restore();
    const {base,rim,hands}=model.draw(c,t,portrait.matches);
    if(t<4.4)flare(t);
    if(t<8.6){
      for(let i=0;i<9;i++)puff(4,90+i*163+t*7,230+Math.sin(i*3)*86,330,.087*(1-ease(7,8.6,t)),i+.03*t);
    }
    if(age<0)return;
    const x=base.x,foot=base.y;
    if(age<1.9){
      // Impact grit follows ballistic arcs, finer dust travels farther in the wind.
      for(let i=0;i<110;i++){
        const vx=(noise(i+7)-.5)*760,vy=83+noise(i)*294;
        if(age<vy/478){
          c.fillStyle=i%2?'#463328':'#745139';
          c.fillRect(x+Math.sign(vx)*98+age*vx,foot+age*(478*age-vy),2+i%4,2+i%3);
        }
        if(i<25&&age<1.9)puff(3,x+Math.cos(i*2.4)*(89+age*145),foot-9-noise(i)*age*105,45+age*(70+noise(i)*108),.36*(1-age/1.9),i+age);
      }
    }
    const lift=ease(.54,1.22,age)-ease(10.88,11.36,t);
    for(const side of [-1,1]){
      const left=side<0,dx=side*(19*Math.sin(phase)*speed-(portrait.matches?101:0));
      const py=(1-lift)*390+side*65*sway+11*Math.cos(phase*2)*speed;
      if(lift>0)sprite(left?art.left:art.right,left?388+dx:957+dx,538+py,left?388:957,538,1.22+.065*side*sway,.08*sway);
      const grip=ease(11.12,11.74,t)-ease(12.58,13.42,t);
      if(grip>0){
        const hand=hands[left?0:1],ox=left?424:943;
        const hx=portrait.matches?672+(hand.x-672)*.61:hand.x;
        sprite(left?art.pushL:art.pushR,hx,hand.y+620*(1-grip),ox,310,1.19+.52*opening);
      }
    }
    if(opening>0){
      const sourceY=rim.y-96*opening;
      light(rim.x,sourceY,322,.72*opening);
      for(let i=0;i<30;i++){
        const a=(t*.83+i*.071)%1;
        puff(i%3,rim.x+Math.sin(i*4.2+a*3)*(82+143*a),sourceY-a*364,143+265*a,opening*.66*(1-a),i+a);
      }
    }
  }

  // Low-resolution density simulation. Advect overlapping octaves in two wind
  // directions and sample them behind the title as the smoke blows clear.
  const fog=layer(weak?196:344,weak?110:194),fc=fog.getContext('2d');
  const pixels=fc.createImageData(fog.width,fog.height);
  const grid=Float32Array.from({length:65536},(_,i)=>noise(i+4));
  function value(x,y){
    const ix=Math.floor(x),iy=Math.floor(y);
    let u=x-ix,v=y-iy;u*=u*(3-2*u);v*=v*(3-2*v);
    const k=(ix+iy*256)&65535;
    return mix(mix(grid[k],grid[(k+1)&65535],u),mix(grid[(k+256)&65535],grid[(k+257)&65535],u),v);
  }
  function billow(x,y){
    return .54*value(x,y)+.255*value(x*2.12,y*2.12)+.132*value(x*4.27,y*4.27)+.073*value(x*8.4,y*8.4);
  }
  function fogFrame(t){
    const s=t-13.0,spread=ease(0,1.85,s),clear=ease(1.92,4.3,s);
    const data=pixels.data;
    for(let j=0,k=0;j<fog.height;j++){
      const y=j/fog.height;
      for(let i=0;i<fog.width;i++,k+=4){
        const x=i/fog.width-.5;
        const a=x*5-s*.52,b=y*3+s*.94;
        const swirl=billow(a+4,b);
        const n=billow(a+2.4*swirl,b+swirl*2.65);
        const distance=Math.hypot(x*1.46,y-.59+.18*spread);
        const opacity=ease(-.24,.06,spread*1.75-distance+.78*(n-.55)-.3);
        const density=clamp(1.6*n-.23);
        const l=(1-clear)*(.25+1.44*density);
        data[k]=19+178*l;data[k+1]=5+17*l*l;data[k+2]=9+13*l;
        data[k+3]=Math.round(255*opacity);
      }
    }
    fc.putImageData(pixels,0,0);
    c.drawImage(fog,0,0,W,H);
  }
  return t=>{
    c.save();
    const aim=ease(.15,1.01,t)*(1-ease(1.62,3.4,t));
    const recoil=t>1.05?Math.sin((t-1.05)*15)*Math.exp(-(t-1.05)*6):0;
    const zoom=1+.055*aim+.39*ease(12.2,14.6,t);
    c.translate(2*aim*Math.sin(3*t),aim*(3*Math.sin(4*t)+31*recoil));
    const sprint=ease(10.1,11.35,t);
    const velocity=Math.sin(Math.PI*sprint);
    c.save();c.translate(672,300);c.scale(zoom,zoom);c.translate(-672,-300);
    if(model){
      try{perspectiveDrop(t)}
      catch(error){console.warn('Switching to canvas playback',error);model=null;fieldDrop(t)}
    }else fieldDrop(t);
    c.restore();
    if(velocity>.01){
      c.save();c.globalAlpha=.17*velocity;
      c.drawImage(c.canvas,-8*velocity,-5*velocity,W+16*velocity,H+10*velocity);
      c.restore();
    }
    if(t>13.0)fogFrame(t);
    if(t<.42){c.fillStyle='rgba(0,0,0,'+(1-t/.42)+')';c.fillRect(0,0,W,H)}
    c.restore();
  };
}

// Smooth monotone time remapping preserves the original shot choreography.
const beats=[[0,0],[.75,1.05],[2,3.12],[5,4.96],[8,9.1],[8.55,10.1],[9.5,11.35],[11,13.12],[12.35,15.04],[14,17.5]];
function sceneTime(seconds){
  const slope=i=>(beats[i+1][1]-beats[i][1])/(beats[i+1][0]-beats[i][0]);
  const tangent=i=>i===0?slope(0):i===beats.length-1?slope(i-1):2/(1/slope(i-1)+1/slope(i));
  const i=beats.findIndex(([time])=>time>seconds)-1;
  if(i<0)return seconds<=0?0:17.5;
  const [start,a]=beats[i],[end,b]=beats[i+1],dt=end-start,u=(seconds-start)/dt;
  return mix(a,b,u*u*(3-2*u))+dt*u*(1-u)*((1-u)*tangent(i)-u*tangent(i+1));
}

// A deterministic stereo effects bed. It can start at any offset after unmute
// and has no network dependency. Timing is in playback seconds.
function makeEffects(ctx){
  const hz=24000,buffer=ctx.createBuffer(2,14*hz,hz);
  const left=buffer.getChannelData(0),right=buffer.getChannelData(1);
  let seed=7931;
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223|0)/2147483648);
  const sin=Math.sin,rad=2*Math.PI;
  function layer(start,length,pan,sample){
    const first=Math.round(start*hz),end=Math.min(left.length,first+Math.round(length*hz));
    for(let i=first;i<end;i++){
      const t=(i-first)/hz,u=t/length,p=typeof pan==='function'?pan(t,u):pan;
      const level=sample(t,u)*Math.min(1,t*600,(end-i)/240);
      left[i]+=level*Math.sqrt(.5-.5*p);right[i]+=level*Math.sqrt(.5+.5*p);
    }
  }
  function air(start,len,pan,low,high,envelope){
    let slow=0,fast=0;
    const a=1-Math.exp(-rad*low/hz),b=1-Math.exp(-rad*high/hz);
    layer(start,len,pan,(t,u)=>{
      const n=random();slow+=a*(n-slow);fast+=b*(n-fast);
      return (fast-slow)*envelope(t,u);
    });
  }
  function hit(at,pan,gain,base,decay){
    layer(at,decay*6,pan,t=>gain*Math.exp(-t/decay)*sin(rad*base*(t+.038*(1-Math.exp(-43*t)))));
    air(at,.45,pan,120,3600,t=>gain*.81*Math.exp(-39*t));
  }
  function metal(at,pan,level){
    for(const [f,d] of [[397,.16],[717,.11],[1373,.062],[2810,.03]]){
      layer(at,d*6,pan,t=>level*Math.exp(-t/d)*sin(rad*f*t));
    }
  }
  for(const side of [-1,1]){
    air(0,14,.74*side,68,610,(t,u)=>.23*(.7+.21*sin(2.4*t+side)+.09*sin(5*t))*Math.min(1,t*3,(1-u)*6));
    air(0,13,.8*side,1300,5400,(t,u)=>.026*(1+.5*sin(3*t+side))*Math.min(1,t*2,(1-u)*7));
  }
  hit(.75,.15,.78,92,.083);
  air(.75,.86,.14,340,8600,t=>.85*Math.exp(-24*t)+.12*Math.exp(-4*t));
  layer(.79,1.5,(t,u)=>.1-.72*u,(t,u)=>.074*sin(rad*(1440*t-273*t*t)+.81*sin(31*t))*sin(Math.PI*u)**.7);
  air(.81,1.42,-.32,1050,6800,t=>.19*Math.exp(-1.7*t));
  // Four engines with a Doppler shift and independent propeller phases.
  const pass=t=>Math.tanh((t-2.53)*1.17)*.89;
  const proximity=t=>1/(1+1.6*(t-2.53)**2);
  for(let j=0;j<4;j++){
    let phase=0;
    layer(1.48,5.63,pass,(t,u)=>{
      phase+=rad*(49+j*.73-9*pass(t)+.34*sin(9*t+j))/hz;
      return (.12*sin(phase)+.052*sin(phase*2)+.027*sin(phase*4))*proximity(t)*Math.min(1,u*6,(1-u)*6);
    });
  }
  air(1.48,5.63,pass,34,760,(t,u)=>1.36*proximity(t)*(.82+.18*sin(281*t))*Math.min(1,u*6,(1-u)*6));
  for(let k=0;k<15;k++){
    const at=5.1+k*.23+.04*random();
    air(at,.32,.53*random(),390,3650,(t,u)=>(k<3?.32:.145)*sin(Math.PI*u)**2*(.7+.3*sin(76*t)));
  }
  hit(8,0,.92,49,.245);metal(8.025,.13,.088);
  air(8,.85,0,46,720,t=>1.78*Math.exp(-5*t));
  for(let i=0;i<25;i++)hit(8.05+.45*random()**2,random()*.7,.06,160+80*random(),.023);
  for(const [i,at] of [8.6,8.91,9.23].entries()){
    const side=i%2?.31:-.31;
    hit(at,side,.37,83,.062);
    air(at-.03,.24,side,390,4600,(t,u)=>.27*sin(Math.PI*u)*Math.exp(-7*t));
  }
  for(const at of [9.58,9.68,10.89]){hit(at,0,.29,150,.045);metal(at,.12,.115)}
  layer(9.79,1.07,-.09,(t,u)=>.074*sin(Math.PI*u)*sin(rad*(284*t-52*t*t)+.84*sin(68*t)+.19*random()));
  air(9.82,1.12,-.13,420,2080,(t,u)=>.17*sin(Math.PI*u));
  for(const side of [-1,1])air(10.8,2.5,.65*side,160,4100,(t,u)=>.36*sin(Math.PI*u)**2);
  hit(12.35,0,.81,45,.41);
  layer(12.35,1.65,0,t=>.21*sin(rad*(92*t-8*t*t))*Math.exp(-2.4*t));
  for(const channel of [left,right])for(let i=0;i<channel.length;i++){
    channel[i]=.89*Math.tanh(channel[i])*Math.min(1,(channel.length-i)/3600);
  }
  return buffer;
}

function soundControl(dialog,initial,getTime){
  let ctx=initial,source,buffer,enabled=!!initial;
  const button=document.createElement('button');
  button.id='intro-sound';button.type='button';
  dialog.append(button);
  function label(){
    button.setAttribute('aria-pressed',String(enabled));
    button.textContent=enabled?'Sound on':'Sound off';
  }
  function stop(){
    if(source){source.stop();source.disconnect();source=null}
  }
  function sync(){
    stop();
    if(!enabled||document.hidden||getTime()>=14)return;
    buffer ||= makeEffects(ctx);
    source=ctx.createBufferSource();source.buffer=buffer;
    source.connect(ctx.destination);source.start(0,getTime());
  }
  function toggle(){
    enabled=!enabled;
    if(enabled){
      ctx ||= new AudioContext();
      ctx.resume().catch(()=>{enabled=false;stop();label()});
    }
    try{localStorage.setItem('vortex-muted',enabled?'0':'1')}catch{}
    label();sync();
  }
  button.addEventListener('click',toggle);
  label();
  return {sync,dispose(){stop();button.remove();ctx?.close().catch(()=>{})}};
}

export async function playStory(container,{weak,audio,onComplete,onFailure,active}){
  const [images,module]=await Promise.all([load(),import('./drop3d.js').catch(()=>null)]);
  if(!active())return null;
  const art=assets(images);
  const canvas=layer(W,H),c=canvas.getContext('2d',{alpha:false});
  let model=null;
  try{if(module)model=module.createDrop(weak)}
  catch(error){console.warn('WebGL unavailable, using canvas playback',error)}
  const draw=sequence(c,art,weak,model),dialog=container.closest('dialog');
  const overlay=dialog.querySelector('.intro-overlay');
  const logo=overlay.querySelector('h2');
  logo.setAttribute('aria-label','Tekron × Vortex');
  let raf=0,last=0,seconds=0,ended=false;
  const sound=soundControl(dialog,audio,()=>seconds);
  container.append(canvas);container.classList.add('ready');
  dialog.classList.add('story');
  function reset(){last=0;sound.sync()}
  document.addEventListener('visibilitychange',reset);
  function frame(now){
    if(ended)return;
    if(!document.hidden&&(!last||now-last>=(weak?30:0))){
      seconds+=last?(now-last)/1000:0;
      const clock=sceneTime(seconds);
      last=now;
      // Pan from the muzzle to the flare, then track the aircraft to release.
      if(portrait.matches){
        const focus=60-39*ease(1,2.45,clock)+33*ease(2.7,5,clock)-4*ease(5,6.5,clock);
        canvas.style.objectPosition=focus+'% 50%';
      }else canvas.style.objectPosition='';
      try{draw(clock)}catch(err){console.error(err);dispose();onFailure();return}
      dialog.classList.toggle('fogging',clock>=14.54);
      dialog.classList.toggle('reveal',clock>=15.04);
      dialog.style.setProperty('--clearing',ease(15.04,16.55,clock));
      if(seconds>=duration){onComplete();return}
    }
    raf=requestAnimationFrame(frame);
  }
  function dispose(){
    if(ended)return;ended=true;cancelAnimationFrame(raf);canvas.remove();sound.dispose();model?.dispose();
    dialog.classList.remove('story','fogging');dialog.style.removeProperty('--clearing');
    document.removeEventListener('visibilitychange',reset);
  }
  sound.sync();
  raf=requestAnimationFrame(frame);
  return {dispose};
}
