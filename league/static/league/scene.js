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
 const daylight=new T.DirectionalLight(0xffe6bc,3.05);
 daylight.position.set(5,7,3);
 world.add(daylight,new T.HemisphereLight(0xdce9ff,0xb49477,1.4));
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
 const label=new T.MeshStandardMaterial({map:mark,roughness:.87});
 mesh(load,new T.PlaneGeometry(.83,.55),label,0,.84,.962);
 mesh(load,new T.PlaneGeometry(.8,.52),label,1.145,.85,0).rotation.y=Math.PI/2;
 // Scuffed paint and mud accumulate around plank edges, straps and fasteners.
 const chipped=texture(c=>{
   c.fillStyle='#e6ddcc';c.fillRect(0,0,512,512);
   for(let i=0;i<14000;i++){
     const x=rand()*512,y=rand()*512;
     c.fillStyle=rand()<.5?'#21160730':'#fff9d331';
     c.fillRect(x,y,rand()*4,rand()*13);
   }
   for(let i=0;i<1800;i++){
     const x=rand()*512,y=rand()**3*130;
     c.fillStyle=rand()>.7?'#fef2d1':'#3e2d2090';
     c.fillRect(x,rand()>.5?y:512-y,rand()*9,rand()*15);
   }
   for(let i=0;i<52;i++){
     const x=rand()*512,y=rand()*512;
     c.strokeStyle=i%3?'#472d2088':'#fff6d69a';
     c.beginPath();c.moveTo(x,y);c.lineTo(x+rand()*36,y-100*rand());c.stroke();
   }
 });
 orange.map=chipped;
 orange.bumpMap=chipped;orange.bumpScale=.009;
 const weave=texture(c=>{
   c.fillStyle='#c7c4b7';c.fillRect(0,0,512,512);
   for(let i=0;i<512;i+=4){
     c.fillStyle='#31291a50';c.fillRect(i,0,1,512);c.fillRect(0,i,512,1);
     c.fillStyle='#ffffff55';c.fillRect(i+1,0,1,512);
   }
   for(let i=0;i<850;i++){
     c.fillStyle='#3d2d175a';c.fillRect(rand()*512,rand()*512,rand()*3,rand()*8);
   }
 });
 tarp.map=weave;tarp.bumpMap=weave;tarp.bumpScale=.007;
 webbing.map=weave;
 const bolt=new T.CylinderGeometry(.033,.033,.025,6);
 for(const side of [-1,1]){
   for(const x of [-1.09,1.09]){
     for(const y of [.29,.41,1.1,1.2])mesh(load,bolt,silver,x,y,side*.958).rotation.x=Math.PI/2;
   }
   for(const x of [-.53,.53]){
     box(load,steel,.18,.06,.085,x,1.16,side*1.008);
     box(load,silver,.143,.018,.094,x,1.164,side*1.01);
   }
 }
 // One batch of wind-bent grass blades gives the dolly a real foreground.
 const positions=[],colors=[];
 for(let i=0;i<(weak?55:120);i++){
   const angle=rand()*Math.PI*2, r=1.85+rand()*2.6;
   const x=Math.sin(angle)*r,z=Math.cos(angle)*r;
   if(x*.58+z*.81>2.6)continue;
   const tint=new T.Color([0xc59d52,0xd6b572,0x897134,0x55441f][i%4]);
   for(let j=0;j<13;j++){
     const bx=x+rand()*.19,bz=z+rand()*.14,h=.045+rand()**2*.24;
     positions.push(bx-.012,0,bz,bx+.012,0,bz,bx+rand()*.15-.047,h,bz+.045);
     for(const f of [.36,.54,1.2])colors.push(tint.r*f,tint.g*f,tint.b*f);
   }
 }
 const grassGeo=new T.BufferGeometry();
 grassGeo.setAttribute('position',new T.Float32BufferAttribute(positions,3));
 grassGeo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
 const grass=mesh(world,grassGeo,new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,transparent:true}));
 // Local +X points toward the nose. Each station sets x, centre height,
 // vertical radius and half-width of the transport's cross-section.
 const plane=group(world), rotors=[];
 if(intro){
   const skin=mat(0x747973,.25),trim=mat(0x424944,.3),glass=mat(0x18262f,.42);
   const spinner=mat(0xa2a499,.35);
   const loft=(parent,stations,material)=>{
     const vertices=[],indices=[],n=24;
     stations.forEach(([x,y,h,w],i)=>{
       for(let j=0;j<n;j++){
         const a=j*2*Math.PI/n;
         vertices.push(x,y+h*Math.cos(a),w*Math.sin(a));
         if(i){
           const k=(i-1)*n+j,l=(i-1)*n+(j+1)%n;
           indices.push(k,l,k+n,l,l+n,k+n);
         }
       }
     });
     const g=new T.BufferGeometry();
     g.setAttribute('position',new T.Float32BufferAttribute(vertices,3));
     g.setIndex(indices);g.computeVertexNormals();return mesh(parent,g,material);
   };
   loft(plane,[[-5.15,.89,.035,.04],[-4.7,.79,.24,.24],[-3.85,.53,.46,.5],
     [-2.85,.18,.77,.81],[-1.9,0,.98,.94],[1.95,0,.98,.94],[2.8,.01,.94,.9],
     [3.28,-.045,.84,.82],[3.76,-.16,.64,.67],[4.31,-.19,.5,.52],[4.6,-.21,.3,.34],[4.73,-.2,0,0]],skin);
   // Tapered wings, stabilizers and tail fin with rounded leading edges.
   function aerofoil(stations,side,vertical=false){
     const points=[],idx=[];
     const profile=[[.5,0],[.39,.78],[.12,1],[-.5,.06],[-.5,-.06],[.12,-.55],[.39,-.48]];
     for(const [span,x,y,chord,thick] of stations){
       const base=points.length/3;
       profile.forEach(([u,v],i)=>{
         points.push(x+u*chord,vertical?span:y+v*thick,vertical?v*thick:side*span);
         if(base){
           const a=base+i,b=base+(i+1)%profile.length;
           idx.push(a-7,b-7,a,b-7,b,a);
         }
       });
     }
     const g=new T.BufferGeometry();
     g.setAttribute('position',new T.Float32BufferAttribute(points,3));
     g.setIndex(idx);g.computeVertexNormals();mesh(plane,g,skin);
   }
   aerofoil([[.46,-3.87,0,2.22,.16],[2.88,-4.73,0,.88,.045],[2.95,-4.77,0,.8,0]],1,true);
   const engineGeo=new T.CylinderGeometry(.16,.16,.045,18);
   const bladeGeo=new T.PlaneGeometry(.105,.69);
   const blur=new T.MeshBasicMaterial({color:0x18232a,opacity:.19,transparent:true,side:T.DoubleSide,depthWrite:false});
   const disk=new T.CircleGeometry(.89,44);
   for(const side of [-1,1]){
     aerofoil([[0,.08,.67,2.38,.22],[2.75,.04,.66,2.16,.16],[5.92,-.39,.77,1.21,.086],[6.55,-.5,.82,.87,.04],[6.62,-.51,.83,.78,0]],side);
     aerofoil([[0,-4.1,.95,1.19,.11],[2.43,-4.53,1.17,.66,.046],[2.5,-4.53,1.19,.54,0]],side);
     for(let i=0;i<4;i++){
       const a=.15+i*.36;
       const pane=box(plane,glass,.083,.305,.268,3.11+.63*Math.cos(a),.446,.751*Math.sin(a)*side);
       pane.rotation.order='YXZ';pane.rotation.y=-side*a;pane.rotation.z=.43;
     }
     box(plane,trim,2.65,.37,.32,-.56,-.46,side*.88);
     for(let j=0;j<5;j++)box(plane,glass,.17,.195,.037,1.85-j*.69,.06,side*.945);
     const lamp=new T.MeshBasicMaterial({color:side>0?0xff381a:0x4dffb3});
     mesh(plane,new T.SphereGeometry(.055,8,6),lamp,-.31,.84,side*6.55);
     for(const z of [2.02,4.13]){
       const pod=group(plane);
       pod.position.set(z>3?-.2:.1,.36,z*side);
       loft(pod,[[-1,.13,.05,.04],[-.55,.11,.3,.26],[.64,.01,.36,.33],[1.32,0,.31,.28],[1.44,0,.23,.23]],trim);
       mesh(pod,engineGeo,webbing,1.44,-.12,0).rotation.z=Math.PI/2;
       const rotor=group(pod);rotor.position.set(1.6,.03,0);rotors.push(rotor);
       mesh(rotor,disk,blur).rotation.y=Math.PI/2;
       const hub=mesh(rotor,new T.SphereGeometry(.14,12,8),spinner);
       hub.scale.x=1.8;
       for(let i=0;i<4;i++){
         const spoke=group(rotor);spoke.rotation.x=i*Math.PI/2;
         mesh(spoke,bladeGeo,blur,.01,.5,0).rotation.y=1.34;
       }
     }
   }
 }
 const cords=new T.LineBasicMaterial({color:0x30281d});
 const panels=24, fabrics=[mat(0x606035),mat(0x737343),mat(0x3f452d)];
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
   const duration=11.8, release=2.35, impact=8.45;
   const p=intro?Math.min(1,time/duration):1;
   const elapsed=intro ? time-release : duration-release;
   const age=intro ? time-impact : time+6;
   const fall=Math.max(0,-age);
   const opening=smooth((elapsed-.52)/.83);
   const wind=1-smooth(age/1.82);
   const heading=.62;
   const swing=Math.sin(elapsed*2.25)*Math.min(1,fall)*opening;
   const travel=intro ? Math.exp(-Math.max(0,elapsed)*1.13) : 0;
   // The bundle clears the rear ramp with forward momentum, then slows under canopy.
   const height=elapsed<1.15 ? 17.6-3.75*Math.max(0,elapsed)**2 : fall*(17.6-3.75*1.15**2)/(impact-release-1.15);
   rig.visible=!intro||elapsed>=0;
   rig.position.set(-4.15*travel+swing*.46, intro?height:0, 2.96*travel+swing*.13);
   if(age>0)rig.position.y=.115*Math.exp(-age*8)*Math.abs(Math.sin(age*17));
   rig.rotation.z=swing*.094+(age>0?.052*Math.sin(age*24)*Math.exp(-age*6):-.12*(1-opening));
   rig.rotation.y=.42*(1-opening)+.12*Math.sin(elapsed*1.55)*Math.min(1,fall);
   chute.position.set((1-wind)*3.95,1.8+opening*4.5-(1-wind)*6.09,-(1-wind)*5.3);
   const width=(.055+.945*opening+.065*Math.sin(opening*Math.PI))*(.68+.32*wind);
   chute.scale.set(width,(.14+.86*opening)*(.05+.95*wind),width);
   chute.rotation.z=(1-wind)*.13;
   chute.visible=intro&&elapsed>.52&&wind>.005;
   rig.children.forEach(l=>{
     if(!l.isLine)return;
     l.visible=chute.visible&&wind>.38;
     if(!l.visible)return;
     const tip=l.userData.tip,g=l.geometry.attributes.position;
     g.setXYZ(1,tip.x*width+chute.position.x,chute.position.y+tip.x*width*Math.sin(chute.rotation.z),tip.z*width+chute.position.z);
     g.needsUpdate=true;
   });
   plane.visible=intro&&time<8.5;
   if(plane.visible){
     const distance=elapsed*7.8;
     plane.position.set(distance*Math.cos(heading),18.72+elapsed*.17,-distance*Math.sin(heading));
     plane.rotation.order='YXZ';
     plane.rotation.set(-.105+.055*Math.sin(time*1.4),heading,.022);
     rotors.forEach((rotor,i)=>rotor.rotation.x=time*65+i*.63);
   }
   const track=smooth((time-1.42)/2.22);
   const zoom=intro?1-smooth((time-5.15)/4.6):0;
   const tilt=intro?1-smooth((time-4.02)/4.43):0;
   plate.style.transformOrigin='50% 0%';
   plate.style.transform='scale('+(1.025+tilt*1.2)+')';
   const narrow=Math.max(0,1/cam.aspect-1);
   const pullback=intro?(10+narrow*7.2)*(1-smooth((time-.35)/3.05)):0;
   const dist=pullback+(intro?6.1:innerWidth>600?Math.max(6.35,10.8/cam.aspect):5.95)+zoom*11.5+narrow*(3.9+zoom*6);
   const orbit=intro ? .64*smooth((time-2.75)/5.7):.56+.055*Math.sin(time*.75);
   const shake=age>0 ? Math.sin(age*56)*.17*Math.exp(-age*9):0;
   const targetX=intro?T.MathUtils.lerp(-11+3.75*time-6.8*Math.min(1,narrow)*(1-smooth((time-.6)/1.8)),rig.position.x,track):0;
   const targetY=intro?T.MathUtils.lerp(18.9,rig.position.y+1.14+zoom*3.25,track):1.14;
   const eyeY=intro?T.MathUtils.lerp(10.6,targetY+1.3-zoom*3.7,track):2.44;
   cam.position.set(targetX*.54+Math.sin(orbit)*dist,eyeY+shake,Math.cos(orbit)*dist);
   cam.lookAt(targetX,targetY,intro?(1-track)*3.5:0);
   footprint.material.opacity=.97*Math.exp(-fall*3);
   shadow.material.opacity=.91*Math.exp(-fall*.92);
   shadow.position.x=-.61-fall*.8;
   shadow.scale.set(1.21+fall*.24,1+fall*.15,1);
   grass.visible=age>-.93;
   grass.material.opacity=.84*smooth((age+.93)/.81);
   grass.rotation.z=.008*Math.sin(time*2.1);
   particles.forEach((o,i)=>{
     const dust=i<12,a=i*2.4;
     const f=dust?age/1.65:((age-(i-12)*2.7/(particles.length-12))%2.7)/2.7;
     o.visible=f>=0&&f<1;if(!o.visible)return;
     const drift=.88+f*3.5;
     o.position.set(dust?Math.cos(a)*drift:-.58-f*2.6+Math.sin(a+f*7)*f*1.5, dust?.08+f*.76:.42+f*6,dust?Math.sin(a)*drift:-.68+Math.cos(a)*f);
     o.scale.setScalar(dust?1+2*f:1.1+f*(3.5+.58*Math.sin(a)));o.material.opacity=dust?Math.sin(f*Math.PI)*.58:Math.min(.41,(1-f)*1.18)*smooth(f*13);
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
