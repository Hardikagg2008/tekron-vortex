import * as T from './vendor/three.module.min.js';

export function createScene(container,{intro=false,weak=false,onReady=()=>{},onFailure=()=>{},stage=()=>{},onComplete=()=>{}}={}){

 const renderer=new T.WebGLRenderer({alpha:true,antialias:!weak,powerPreference:'low-power'});
 renderer.setPixelRatio(Math.min(devicePixelRatio,weak?1:1.5));
 const canvas=renderer.domElement;
 const plate=document.createElement("div");
 plate.style.cssText="position:absolute;inset:0;background:center center / cover no-repeat;pointer-events:none";
 plate.style.backgroundImage='url("'+new URL('./valley.jpg',import.meta.url).href+'")';
 container.append(plate,canvas);
 const world=new T.Scene(),cam=new T.PerspectiveCamera(39,1,.1,120);
 const daylight=new T.DirectionalLight(0xffefd3,3.1);
 daylight.position.set(5,7,3);
 world.add(daylight,new T.HemisphereLight(0xe6f0ff,0xe0ac88,1.65));
 const group=(parent)=>{const g=new T.Group();parent.add(g);return g};
 const rig=group(world),load=group(rig),chute=group(rig);
 let seed=134;
 const rand=()=> (seed=seed*16807%2147483647)/2147483647;
 const texture=(paint,size=512)=>{
   const c=document.createElement('canvas');c.width=c.height=size;paint(c.getContext('2d'),size);
   const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;return map;
 };
 const grain=texture(c=>{
   c.fillStyle='#dedede';c.fillRect(0,0,512,512);
   for(let i=0;i<32000;i++){
     c.fillStyle=i%2?'#ffffff50':'#160d0a33';c.fillRect(rand()*512,rand()*512,rand()*4,rand()*3);
   }
   for(let i=0;i<650;i++){
     c.fillStyle='#251c1644';c.fillRect(rand()*512,rand()*512,rand()*32,1);
   }
 });
 const mat=(color,metalness=.1)=>new T.MeshStandardMaterial({map:grain,color,metalness,roughness:.69,side:T.DoubleSide});
 const steel=mat(0x383833,.45), webbing=mat(0x262728), orange=mat(0xe74b22), edge=mat(0xfe6a34), silver=mat(0xafa896,.6), tarp=mat(0x204473);
 function mesh(parent,geo,m,x=0,y=0,z=0){
   const a=new T.Mesh(geo,m);parent.add(a);a.position.set(x,y,z);return a;
 }
 const cube=new T.BoxGeometry();
 const box=(p,m,w,h,d,...pos)=>{const a=mesh(p,cube,m,...pos);a.scale.set(w,h,d);return a};
 box(load,steel,2.24,1.58,1.86,0,.87,0);
 for(let i=0;i<7;i++)box(load,orange,2.27,.166,1.89,0,.24+.175*i,0);
 for(const x of [-.98,-.53,.53,.98])box(load,webbing,.115,1.75,1.99,x,.93,0);
 for(const x of [-1,1]){
   box(load,steel,.17,.16,1.95,x*.83,.08,0);
   for(const z of [-.52,.52])box(load,webbing,2.37,1.77,.105,0,.93,z);
   for(const y of [.18,1.29])box(load,edge,2.31,.08,1.91,0,y,0);
   for(const z of [-1,1]){
     box(load,steel,.12,1.27,.12,x*1.09,.79,z*.89);
     box(load,silver,.164,.18,.04,x*.53,.61,z*1.01);
     box(load,webbing,.11,.09,.05,x*.53,.61,z*1.02);
   }
 }
 const cover=new T.BoxGeometry(2.32,.38,1.96,48,9,42),v=cover.attributes.position;
 for(let i=0;i<v.count;i++){
   const x=v.getX(i),z=v.getZ(i),y=v.getY(i);
   const fold=.028*Math.sin(23*x+14*z+3*y)+.013*Math.cos(31*z-17*x);
   v.setXYZ(i,x*(1+fold),y+fold+Math.min(0,y)*(.34*Math.cos(6*x+z*4)),z*(1+fold));
 }
 cover.computeVertexNormals();mesh(load,cover,tarp,0,1.575,0);
 for(const x of [-.53,.53])box(load,webbing,.115,.42,2.04,x,1.59,0);
 for(const z of [-.52,.52])box(load,webbing,2.41,.42,.105,0,1.59,z);
 for(const sign of [-1,1]){
   for(const z of [-.52,.52]){
     box(load,silver,.055,.19,.16,sign*1.19,.71,z);
     box(load,webbing,.06,.11,.09,sign*1.194,.71,z);
   }
   for(const x of [-.99,.99]){
     box(load,webbing,.118,.44,2.01,x,1.595,0);
     box(load,steel,.21,.15,.13,x,.23,sign*.96);
   }
 }
 const mark=texture(c=>{
   c.fillStyle='#292821';c.fillRect(0,0,512,512);c.strokeStyle='#ece5c9';c.lineWidth=9;c.strokeRect(14,14,484,484);
   c.fillStyle='#ffdb57';c.font='900 104px Arial';c.fillText('VX / 07',70,206);
   c.fillStyle='#eee7d9';c.font='bold 78px Arial';c.fillText('TEKRON',67,332);
   for(let i=0;i<80;i++)c.fillRect(65+i*4.8,377,rand()*4,53);
 });
 const label=new T.MeshBasicMaterial({map:mark});
 mesh(load,new T.PlaneGeometry(.83,.55),label,0,.84,.962);
 mesh(load,new T.PlaneGeometry(.8,.52),label,1.145,.85,0).rotation.y=Math.PI/2;
 // High-wing transport, with four nacelles and a raised tail.
 const plane=group(world);
 const alloy=mat(0x494b46,.23);
 const hull=mesh(plane,new T.SphereGeometry(1,18,12),alloy);
 hull.scale.set(2.6,.38,.42);
 box(plane,alloy,1,.11,6.8,.14,.15,0);
 box(plane,alloy,.58,.085,2.45,-2.18,.41,0);
 box(plane,alloy,.56,1.05,.095,-2.15,.55,0).rotation.z=.24;
 for(const z of [-2.35,-1,1,2.35]){
   const engine=mesh(plane,new T.CylinderGeometry(.18,.16,1.31,12),alloy,.39,-.02,z);
   engine.rotation.z=Math.PI/2;
   box(plane,webbing,.04,.86,.055,1.1,0,z);
 }
 plane.rotation.x=.38;
 const cords=new T.LineBasicMaterial({color:0x30281d});
 const panels=24, fabrics=[mat(0x606035),mat(0x858050),mat(0x3f452d)];
 const radius=3.15;
 // Each fabric gore is inflated between two radial seams.
 for(let i=0;i<panels;i++){
   const a=(i+.5)*Math.PI*2/panels;
   const geo=new T.PlaneGeometry(1,1,8,14),attr=geo.attributes.position;
   for(let j=0;j<attr.count;j++){
     const u=attr.getX(j)+.5, angle=a+u*Math.PI*2/panels, lat=(.5-attr.getY(j))*1.47+.1;
     const b=Math.sin(Math.PI*u),r=(radius+.115*b)*Math.sin(lat);
     attr.setXYZ(j,r*Math.cos(angle),2.33*Math.cos(lat)+.12*b,r*Math.sin(angle));
   }
   geo.computeVertexNormals();mesh(chute,geo,fabrics[i%3]);
   const start=new T.Vector3(1.03*Math.sign(Math.cos(a)),1.78,.86*Math.sign(Math.sin(a)||1));
   const end=new T.Vector3(radius*Math.cos(a),0,radius*Math.sin(a));
   const line=new T.Line(new T.BufferGeometry().setFromPoints([start,end]),cords);
   line.frustumCulled=false;rig.add(line);
   line.userData.tip=end;
 }
 const puff=texture((c,n)=>{
   for(let i=0;i<230;i++){
     const a=rand()*6.28,r=rand()*n*.32,x=n/2+r*Math.cos(a),y=n/2+r*Math.sin(a);
     const f=c.createRadialGradient(x,y,0,x,y,8+rand()*31);
     f.addColorStop(0,'rgba(255,255,255,.23)');f.addColorStop(1,'rgba(255,255,255,0)');
     c.fillStyle=f;c.fillRect(0,0,n,n);
   }
 },192);
 // Drifting flare smoke and a short dust ring use one shared texture.
 const particles=Array.from({length:weak?28:48},(_,i)=>{
   const m=new T.SpriteMaterial({map:puff,color:i<12?0xeac591:[0xf7140d,0xcd0b09,0xb90904,0xff3d22][i%4],transparent:true,depthWrite:false});
   const sprite=new T.Sprite(m);world.add(sprite);return sprite;
 });
 const soft=texture(c=>{const g=c.createRadialGradient(256,256,0,256,256,256);g.addColorStop(0,'#100900');g.addColorStop(.5,'#100900b0');g.addColorStop(1,'#10090000');c.fillStyle=g;c.fillRect(0,0,512,512)});
 const footprint=mesh(world,new T.PlaneGeometry(3.38,2.84),new T.MeshBasicMaterial({map:soft,transparent:true,depthWrite:false}),0,.01,0);
 footprint.rotation.x=-Math.PI/2;
 const shadow=mesh(world,new T.PlaneGeometry(5,4),new T.MeshBasicMaterial({map:soft,transparent:true,depthWrite:false}),-.36,0,.12);
 shadow.rotation.x=-Math.PI/2;
 const smooth=x=>{x=Math.min(1,Math.max(0,x));return x*x*(3-2*x)};
 let last=0,time=0,raf=0,paused=false,visible=true,disposed=false,ready=false;
 function resize(){const w=container.clientWidth,h=container.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);cam.clearViewOffset();
   cam.aspect=w/h;
   // Keep the drop beside the headline on desktop and centred above it on phones.
   if(!intro && innerWidth>600) cam.setViewOffset(w,h,-w*.235,-h*.014,w,h);
   cam.updateProjectionMatrix()}
 const size=new ResizeObserver(resize);size.observe(container);resize();
 const exposure=new IntersectionObserver(([e])=>{visible=e.isIntersecting;sync()});exposure.observe(container);
 function frame(now){
   raf=0;if(disposed||paused||!visible||document.hidden)return;
   raf=requestAnimationFrame(frame);
   if(last&&now-last<(intro && !weak?15:32))return;
   time+=last?Math.min(.12,(now-last)/1000):0;last=now;
   const p=intro?Math.min(1,time/6.5):1,touch=.62,age=intro?(p-touch)*6.5:time+6;
   const wind=1-smooth((p-touch)/.19),fall=Math.max(0,-age),swing=Math.sin(time*2.1)*Math.min(1,fall);
   rig.position.set(swing*.46,fall*2.6+(age>0?.08*Math.exp(-age*10)*Math.abs(Math.sin(age*18)):0),0);
   rig.rotation.z=swing*.074+(age>0?.042*Math.sin(age*24)*Math.exp(-age*6):0);rig.rotation.y=.09*Math.sin(time*1.55)*Math.min(1,fall);
   chute.position.set((1-wind)*2.7,6.2*wind+.1,-(1-wind)*6);
   chute.scale.set(.6+.4*wind,.06+.94*wind,.6+.4*wind);
   chute.rotation.z=(1-wind)*.16;
   chute.visible=wind>.01;
   rig.children.forEach(l=>{if(!l.isLine)return;l.visible=wind>.45;const tip=l.userData.tip,g=l.geometry.attributes.position;g.setXYZ(1,tip.x+chute.position.x,chute.position.y,tip.z+chute.position.z);g.needsUpdate=true});
   const push=smooth((p-.34)/.44),zoom=1-push;
   const tilt=intro ? 1-smooth((p-.25)/.37) : 0;
   plate.style.transformOrigin='50% 0%';
   plate.style.transform='scale('+(1.025+tilt*1.05)+')';
   const dist=(intro?6.1:innerWidth>600?Math.max(6.35,10.8/cam.aspect):5.95)+zoom*11+Math.max(0,1/cam.aspect-1)* (3.9+zoom*6);
   const orbit=.38*zoom+.56+.055*Math.sin(time*.75);
   const y=rig.position.y+1.14+zoom*3.25;
   const shake=age>0?Math.sin(age*56)*.17*Math.exp(-age*9):0;
   cam.position.set(Math.sin(orbit)*dist,y+1.3-zoom*3.7+shake,Math.cos(orbit)*dist);cam.lookAt(0,y,0);
   plane.visible=intro&&p<.53;
   if(plane.visible){
     plane.position.set(0,0,-38).applyQuaternion(cam.quaternion).add(cam.position);
     const offset=new T.Vector3((p*4.4-.68)*Math.min(cam.aspect,1.9)*13,8-p*6,0);
     plane.position.add(offset.applyQuaternion(cam.quaternion));
     plane.rotation.y=-.45+orbit;plane.rotation.z=.075;
   }
   footprint.material.opacity=shadow.material.opacity=.97*Math.exp(-fall*2);
   particles.forEach((o,i)=>{
     const dust=i<12,a=i*2.4;
     const f=dust?age/1.2:((age-(i-12)*2.7/(particles.length-12))%2.7)/2.7;
     o.visible=f>=0&&f<1;if(!o.visible)return;
     const drift=1+f*3;
     o.position.set(dust?Math.cos(a)*drift:-.58-f*2.6+Math.sin(a+f*7)*f*1.5, dust?.1+f*.54:.52+f*6,dust?Math.sin(a)*drift:-.68+Math.cos(a)*f);
     o.scale.setScalar(dust?1+2*f:1.1+f*3.4);o.material.opacity=dust?Math.sin(f*Math.PI)*.58:Math.min(.52,(1-f)*1.2);
     o.material.rotation=a+f;
   });
   try {renderer.render(world,cam)} catch {dispose();onFailure();return}
   if(!ready){ready=true;onReady()}
   if(intro){stage(p);if(p>=1){paused=true;onComplete()}}
 }
 function sync(){cancelAnimationFrame(raf);last=0;if(visible&&!paused&&!document.hidden&&!disposed)raf=requestAnimationFrame(frame)}
 function fail(e){e.preventDefault();dispose();onFailure()}
 function dispose(){if(disposed)return;disposed=true;cancelAnimationFrame(raf);size.disconnect();exposure.disconnect();document.removeEventListener('visibilitychange',sync);canvas.removeEventListener('webglcontextlost',fail);const resources=new Set();world.traverse(o=>{if(o.geometry)resources.add(o.geometry);if(o.material){resources.add(o.material);if(o.material.map)resources.add(o.material.map)}});resources.forEach(r=>r.dispose());renderer.dispose();renderer.forceContextLoss();canvas.remove();plate.remove()}
 canvas.addEventListener('webglcontextlost',fail);document.addEventListener('visibilitychange',sync);sync();
 return {pause(){paused=true;sync()},resume(){paused=false;sync()},dispose};
}
