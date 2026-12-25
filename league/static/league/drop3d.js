import * as T from './vendor/three.module.min.js';

// Opaque geometry is rendered together so the rig, lines and lid share depth.
export function createDrop(weak){
 const renderer=new T.WebGLRenderer({alpha:true,antialias:!weak,powerPreference:'low-power'});
 renderer.setSize(weak?960:1344,weak?540:756,false);
 const world=new T.Scene(),cam=new T.PerspectiveCamera(49,16/9,.06,165);
 world.fog=new T.FogExp2(0x89939e,.013);
 const daylight=new T.DirectionalLight(0xffe2b1,3.1);
 daylight.position.set(6,5,2);
 world.add(daylight,new T.HemisphereLight(0xdbe9ff,0xafa698,1.85));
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
 const steel=mat(0x383833,.45), webbing=mat(0x262728), orange=mat(0xe74b22), edge=mat(0xfe6a34), silver=mat(0xafa896,.6), tarp=mat(0x285b96);
 function mesh(parent,geo,m,x=0,y=0,z=0){
   const a=new T.Mesh(geo,m);parent.add(a);a.position.set(x,y,z);return a;
 }
 const cube=new T.BoxGeometry();
 const box=(p,m,w,h,d,...pos)=>{const a=mesh(p,cube,m,...pos);a.scale.set(w,h,d);return a};

 const hinge=group(load);
 hinge.position.set(0,1.43,-.94);
 const lid=group(hinge);lid.position.set(0,-1.43,.94);
 const lining=mat(0x371818),rim=mat(0x57473c,.55);
 orange.color.setHex(0xa72e20);
 box(load,lining,2.22,.16,1.86,0,.09,0);
 for(const sign of [-1,1]){
   box(load,orange,2.22,1.36,.085,0,.76,sign*.91);
   box(load,orange,.085,1.36,1.81,sign*1.073,.76,0);
   for(let i=-4;i<=4;i++)box(load,orange,.108,1.18,.068,i*.23,.76,sign*.96);
   for(let i=-3;i<=3;i++)box(load,orange,.065,1.19,.121,sign*1.125,.76,i*.237);
   for(const y of [.17,1.39]){
     box(load,rim,2.31,.126,.11,0,y,sign*.961);
     box(load,rim,.112,.126,1.9,sign*1.108,y,0);
   }
   for(const x of [-1.08,1.08])box(load,steel,.12,1.34,.122,x,.78,sign*.933);
   for(const pos of [-.53,.53]){
     box(load,webbing,.113,1.42,.055,pos,.74,sign*1.014);
     box(load,webbing,.054,1.42,.115,sign*1.172,.74,pos);
   }
 }
 box(lid,rim,2.28,.12,1.92,0,1.48,0);
 const glow=new T.PointLight(0xff320d,0,4);
 glow.position.set(0,1.15,.25);load.add(glow);
 const core=mesh(load,new T.PlaneGeometry(2,1.67),new T.MeshBasicMaterial({color:0xff5e23}),0,.36,0);
 core.rotation.x=-Math.PI/2;
 const cover=new T.BoxGeometry(2.32,.38,1.96,48,9,42),v=cover.attributes.position;
 for(let i=0;i<v.count;i++){
   const x=v.getX(i),z=v.getZ(i),y=v.getY(i);
   const fold=.028*Math.sin(23*x+14*z+3*y)+.013*Math.cos(31*z-17*x);
   v.setXYZ(i,x*(1+fold),y+fold+Math.min(0,y)*(.18*Math.cos(6*x+z*4)),z*(1+fold));
 }
 cover.computeVertexNormals();mesh(lid,cover,tarp,0,1.55,0);
 for(const x of [-.53,.53])box(lid,webbing,.115,.42,2.04,x,1.59,0);
 for(const z of [-.52,.52])box(lid,webbing,2.41,.42,.105,0,1.59,z);
 for(const sign of [-1,1]){
   for(const z of [-.52,.52]){
     box(load,silver,.055,.19,.16,sign*1.19,.71,z);
     box(load,webbing,.06,.11,.09,sign*1.194,.71,z);
   }
   for(const x of [-.99,.99]){
     box(lid,webbing,.118,.44,2.01,x,1.595,0);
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
 mesh(load,new T.PlaneGeometry(.83,.55),label,0,.84,1.004);
 mesh(load,new T.PlaneGeometry(.8,.52),label,1.166,.85,0).rotation.y=Math.PI/2;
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
     for(const y of [.29,.41,1.1,1.2])mesh(load,bolt,silver,x,y,side*1.003).rotation.x=Math.PI/2;
   }
   for(const x of [-.53,.53]){
     box(load,steel,.18,.06,.085,x,1.16,side*1.008);
     box(load,silver,.143,.018,.094,x,1.164,side*1.01);
   }
 }
 // Sun-faded cloth, edge wear and vertical streaks under the fasteners.
 const weather=texture((c,n)=>{
   c.drawImage(chipped.image,0,0,n,n);
   const shade=c.createLinearGradient(0,0,0,n);
   for(const [at,col] of [[0,'#291908ad'],[.15,'#61381418'],[.55,'#dd9a5314'],[1,'#20170ea3']])shade.addColorStop(at,col);
   c.fillStyle=shade;c.fillRect(0,0,n,n);
   for(let j=0;j<420;j++){
     const x=rand()*n,y=rand()*n;
     c.fillStyle=j%4?'#37180630':'#f9c79447';
     c.fillRect(x,y,.6+rand()*2,rand()*65);
   }
   for(let j=0;j<800;j++){
     c.fillStyle=j%3?'#2f1d14bd':'#ffe8bead';
     c.fillRect((j%2?n:0)+(j%2?-1:1)*rand()**4*18,rand()*n,1+rand()*3,1+rand()*8);
   }
 });
 orange.map=weather;orange.bumpMap=weather;orange.roughness=.67;
 rim.map=chipped;rim.bumpMap=chipped;rim.bumpScale=.012;
 steel.map=chipped;steel.roughness=.59;
 tarp.color.setHex(0x3769a6);tarp.roughness=.84;
 webbing.bumpMap=weave;webbing.bumpScale=.006;
 for(const x of [-.53,.53]){
   for(const s of [-1,1]){
     box(load,silver,.018,.15,.044,x+.071*s,1.09,1.056);
     box(load,silver,.158,.018,.044,x,1.09+.067*s,1.056);
     box(load,webbing,.004,1.22,.006,x+s*.041,.77,1.043);
   }
   box(load,steel,.145,.022,.043,x,1.105,1.064);
   box(lid,steel,.26,.115,.072,x,1.48,-1.009);
 }
 // Local +X points toward the nose. Each station sets x, centre height,
 // vertical radius and half-width of the transport's cross-section.
 const plane=group(world), rotors=[];
 {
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
   // Fuselage seams, service hatches, engine intakes and wing-tip paint.
   const paint=texture((c,n)=>{
     c.drawImage(grain.image,0,0,n,n);
     for(let j=0;j<8;j++){
       c.fillStyle='#342f2548';c.fillRect(j*64,0,1,n);c.fillRect(0,j*64,n,1);
       c.fillStyle='#ffefbe45';c.fillRect(j*64+1,0,1,n);
       for(let k=0;k<n;k+=8)c.fillRect(j*64+4,k,2,2);
     }
   });
   skin.color.setHex(0x666e65);skin.roughness=.76;
   const fuselage=plane.children[0].geometry;
   const uv=[];
   for(let i=0;i<fuselage.attributes.position.count;i++)uv.push(Math.floor(i/24)/11,(i%24)/23);
   fuselage.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
   const hull=skin.clone();hull.map=paint;plane.children[0].material=hull;
   const black=mat(0x192020,.42),stripe=mat(0xb39759);
   for(const side of [-1,1]){
     box(plane,trim,.58,1.04,.034,-1.47,.01,side*.948);
     box(plane,skin,.5,.96,.036,-1.47,.01,side*.952);
     box(plane,glass,.21,.21,.042,-1.47,.255,side*.965);
     box(plane,stripe,.8,.045,.035,-4.56,2.15,side*.073);
     for(const z of [2.02,4.13]){
       const x=(z>3?-.2:.1)+1.42;
       mesh(plane,new T.CylinderGeometry(.19,.19,.085,18),black,x,.24,z*side).rotation.z=Math.PI/2;
       mesh(plane,new T.TorusGeometry(.196,.028,6,20),spinner,x+.045,.24,z*side).rotation.y=Math.PI/2;
     }
   }
 }
 const cords=new T.LineBasicMaterial({color:0x30281d});
 const panels=24, fabrics=[mat(0xc3af91),mat(0xe0ccae),mat(0xbca584)];
 const radius=1.25;
 // Each fabric gore is inflated between two radial seams.
 for(let i=0;i<panels;i++){
   const a=(i+.5)*Math.PI*2/panels;
   const geo=new T.PlaneGeometry(1,1,8,14),attr=geo.attributes.position;
   for(let j=0;j<attr.count;j++){
     const u=attr.getX(j)+.5, angle=a+u*Math.PI*2/panels, lat=(.5-attr.getY(j))*1.47+.1;
     const b=Math.sin(Math.PI*u),r=(radius+.045*b)*Math.sin(lat);
     attr.setXYZ(j,r*Math.cos(angle),.96*Math.cos(lat)+.053*b,r*Math.sin(angle));
   }
   geo.computeVertexNormals();mesh(chute,geo,fabrics[i%3]);
 }
 for(const fabric of fabrics){
   fabric.map=weave;fabric.roughness=.93;fabric.bumpMap=weave;fabric.bumpScale=.002;
 }
 const canopies=[chute,chute.clone(),chute.clone()];
 rig.add(canopies[1],canopies[2]);
 const lineGeo=new T.BufferGeometry();
 const lines=new T.BufferAttribute(new Float32Array(3*12*6),3);
 lineGeo.setAttribute('position',lines);
 const cables=new T.LineSegments(lineGeo,cords);rig.add(cables);
 cables.frustumCulled=false;cords.transparent=true;
 const shadowMap=texture((c,n)=>{
   const g=c.createRadialGradient(n/2,n/2,0,n/2,n/2,n/2);
   g.addColorStop(0,'#130c06');g.addColorStop(.43,'#130c06cf');g.addColorStop(1,'#130c0600');
   c.fillStyle=g;c.fillRect(0,0,n,n);
 },128);
 const shadow=mesh(world,new T.PlaneGeometry(5,3.6),new T.MeshBasicMaterial({map:shadowMap,transparent:true,depthWrite:false}),-.35,0,0);
 shadow.rotation.x=-Math.PI/2;
 const clamp=x=>Math.max(0,Math.min(1,x));
 const ease=(a,b,t)=>{const f=clamp((t-a)/(b-a));return f*f*(3-2*f)};
 const clothShadows=canopies.map(()=>{
   const patch=mesh(world,new T.PlaneGeometry(3.42,2.97),shadow.material.clone());
   patch.rotation.x=-Math.PI/2;
   return patch;
 });
 // Each parachute has its own mass and drag. Integrate at 120 Hz so slow
 // devices see the same touchdown and secondary bounce as fast devices.
 const landings=[
   {x:1.28,z:-2.88,h:1.29,yaw:.32,drag:.36},
   {x:2.05,z:-1.56,h:1.48,yaw:.06,drag:.24},
   {x:3.24,z:-2.44,h:1.12,yaw:-.32,drag:.46}
 ];
 const cloth=canopies.map((dome,i)=>{
   const target=landings[i],dt=1/120;
   const path=[];
   let altitude=i===1?4.02:4.43,vy=-1.35,fold=0,rate=0;
   for(let k=0;k<=288;k++){
     path.push({altitude,fold});
     vy+=(-9.81-target.drag*vy)*dt;
     altitude+=vy*dt;
     if(altitude<0){altitude=0;vy=Math.abs(vy)>.8?-vy*.115:0}
     const pressure=1-ease(0,3.6,altitude);
     rate+=(105*(pressure-fold)-13*rate)*dt;
     fold+=rate*dt;
   }
   const panels=dome.children.map(panel=>{
     if(i)panel.geometry=panel.geometry.clone();
     const geometry=panel.geometry,attr=geometry.attributes.position;
     const orig=attr.array.slice(),rest=new Float32Array(orig.length);
     for(let j=0;j<attr.count;j++){
       const x=attr.getX(j),y=attr.getY(j),z=attr.getZ(j);
       const angle=Math.atan2(z,x),radial=Math.hypot(x,z)/radius;
       const pleat=Math.sin(12*angle+i*.7)*radial;
       const hem=Math.pow(Math.min(1,radial),5);
       // Gather the skirt on the ground, leaving the ribs bowed over pockets of air.
       rest[3*j]=x*(.91+.043*pleat)+.13*y*Math.sin(i+1);
       rest[3*j+1]=Math.max(.012,y*.68*target.h*(1+.088*pleat)+hem*(.05+.045*Math.cos(24*angle))+.035*Math.sin(x*8)*radial);
       rest[3*j+2]=z*(.53+.056*pleat)+.12*y*Math.sin(10*x+i)+.065*hem*pleat;
     }
     return {geometry,attr,orig,rest};
   });
   return {path,panels};
 });
 const inverse=new T.Quaternion();
 const ground=new T.Vector3();
 // Integrate density through a wind-blown plume. A small repeating 3D noise
 // texture keeps the cost independent of the height of the column.
 const noiseSize=32;
 const voxels=Uint8Array.from({length:noiseSize**3},()=>rand()*256);
 const volume=new T.Data3DTexture(voxels,noiseSize,noiseSize,noiseSize);
 volume.format=T.RedFormat;
 volume.minFilter=volume.magFilter=T.LinearFilter;
 volume.wrapS=volume.wrapT=volume.wrapR=T.RepeatWrapping;
 volume.needsUpdate=true;
 const plumeMat=new T.ShaderMaterial({
   transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true,
   uniforms:{field:{value:volume},age:{value:0},opening:{value:0}},
   vertexShader:`
     varying vec2 coord;
     void main(){
       coord=uv;
       gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
     }`,
   fragmentShader:`
     precision highp sampler3D;
     uniform sampler3D field;
     uniform float age,opening;
     varying vec2 coord;
     float density(vec3 p){
       return .55*texture(field,p).r+.3*texture(field,p*2.17).r+.15*texture(field,p*4.5).r;
     }
     void main(){
       float y=coord.y*5.;
       float head=smoothstep(-.7,.1,age*3.6-y);
       float width=.14+.17*y+.43*opening;
       float x=(coord.x-.5)*3.8-.13*y-.09*sin(3.*y-4.*age)*min(1.,y);
       if(abs(x)>width*1.62||head<.005)discard;
       vec3 color=vec3(0.);
       float alpha=0.;
       for(int i=0;i<${weak?9:17};i++){
         float z=width*(float(i)*2.6/${weak?'8.0':'16.0'}-1.3);
         vec3 p=vec3(x-.24*age,y-2.6*age,z)*.088;
         float d=density(p+vec3(.047*density(p*1.54)));
         float radius=length(vec2(x,z))/width;
         float weight=smoothstep(.08,.53,d+.25-radius*.65)*head;
         float opacity=(1.-alpha)*weight*${weak?'.45':'.28'};
         float sun=clamp(.43+.37*x/width+.82*(d-.5)-.23*alpha+.23*opening,0.,1.);
         color+=opacity*mix(vec3(.096,.002,.004),vec3(1.,.086,.032),sun);
         alpha+=opacity;
       }
       if(alpha<.005)discard;
       gl_FragColor=vec4(color/alpha,alpha*smoothstep(0.,.12,age)*(1.-smoothstep(.82,1.,coord.y)));
       #include <colorspace_fragment>
     }`
 });
 const plume=mesh(world,new T.PlaneGeometry(3.8,5),plumeMat,0,4.22,0);
 plume.renderOrder=3;
 const point=new T.Vector3();
 const project=(obj,x,y,z)=>{
   point.set(x,y,z).applyMatrix4(obj.matrixWorld).project(cam);
   return {x:672*(1+point.x),y:378*(1-point.y)};
 };
 function draw(ctx,t,narrow){
   if(renderer.getContext().isContextLost())throw Error('WebGL context lost');
   const r=t-4.96,age=t-9.1,run=ease(10.1,11.35,t),lean=ease(11.55,13.55,t);
   const open=ease(11.74,13.22,t),p=clamp(r/4.14);
   const speed=Math.sin(Math.PI*run),step=(t-10.1)*10.8;
   const shake=age>0?Math.exp(-age*7)*Math.sin(age*54):0;
   // Move sideways on the approach to reveal the front face and the hinges.
   cam.position.set(2.4*(1-run)+.34*run+.047*speed*Math.sin(step),
     1.63+.09*speed*Math.cos(2*step)+.38*run+.48*lean+.081*shake,
     9.1-6*run-.36*lean);
   const pitch=.19+.004*Math.sin(2.2*t)*(1-run)+.102*ease(4.98,6.3,t)-.275*ease(6.34,9.1,t)-.272*run-.19*lean;
   const frameRight=(narrow ? .088 : .048)*ease(8.9,10.06,t)*(1-run);
   cam.rotation.order='YXZ';
   cam.rotation.set(pitch,-frameRight+Math.atan2(cam.position.x,cam.position.z+34*(1-p)),-.019*speed*Math.sin(step)+.006*shake);
   plane.visible=t<8.6;
   const span=narrow ? .94 : 1.29;
   plane.scale.setScalar(span);
   plane.rotation.set(.14+.043*Math.sin(t),-.405,.055,'YXZ');
   plane.position.set(3.82*span+r*(narrow?10.3:14.4),16.1+.28*r,-33.1+r*3.5);
   for(const rotor of rotors)rotor.rotation.x=t*37;
   rig.visible=r>=0;
   const inflate=ease(.24,1.31,r);
   // The load keeps forward momentum until the lines are taut.
   rig.position.set((1-p)*(2.2*(1-Math.exp(-5*Math.max(0,r)))+.58*Math.sin(3*r)),
      Math.max(0,14.3-3.05*p-11.25*p*p-2.75*inflate*(1-p)), -34*(1-p));
   rig.rotation.y=-.27-.3*Math.sin(Math.PI*p)+.35*run;
   rig.rotation.z=.105*Math.sin(4*r)*(1-p)+.021*shake;
   load.scale.setScalar(.04+.96*ease(-.04,.16,r));
   hinge.rotation.x=-1.34*open;
   glow.intensity=open*(13+Math.sin(t*14)*2);
   shadow.material.opacity=.88*ease(8.42,9.1,t);
   cords.opacity=.75*inflate*(1-ease(.05,.73,age));
   cables.visible=cords.opacity>.01;
   inverse.copy(rig.quaternion).invert();
   for(let i=0;i<3;i++){
     const side=i-1,dome=canopies[i],target=landings[i];
     const elapsed=Math.max(0,age-.05*i),step=Math.min(287,Math.floor(elapsed*120));
     const {path,panels}=cloth[i],a=path[step],b=path[step+1];
     const u=clamp(elapsed*120-step);
     const altitude=T.MathUtils.lerp(a.altitude,b.altitude,u);
     const fold=T.MathUtils.lerp(a.fold,b.fold,u);
     const drift=ease(0,.83+i*.035,elapsed);
     // Crosswind rolls the crown away from the player. The near lip catches
     // first, then the far side rocks down under the weight of the nylon.
     const tip=ease(.025,.92+.045*i,elapsed);
     const rock=Math.max(0,elapsed-.88);
     const roll=tip*(1.43+.1*side+.18*Math.sin(rock*11)*Math.exp(-rock*5));
     dome.visible=inflate>0;
     // Hold the fabric in world space once it is clear of the falling rig.
     ground.set(target.x,altitude,target.z).applyQuaternion(inverse);
     dome.position.set((side*1.49+.28*Math.sin(2*r))*inflate,
       age<0?1.9+inflate*(side?2.53:2.12):altitude,(side?-.94:1.51)*inflate);
     dome.position.lerp(ground,drift);
     dome.scale.setScalar(inflate);
     dome.rotation.set(-roll,drift*(target.yaw+.32-rig.rotation.y),
       side*.095*(1-drift)-tip*(.23+.13*side),'YXZ');
     dome.updateMatrix();
     if(fold>0&&cloth[i].last!==fold){
       for(const {attr,geometry,orig,rest} of panels){
         for(let j=0;j<orig.length;j++)attr.array[j]=orig[j]+fold*(rest[j]-orig[j]);
         attr.needsUpdate=true;geometry.computeVertexNormals();
       }
       cloth[i].last=fold;
     }
     if(tip>0){
       // Compute the actual lowest vertex of each rotated skirt. The mesh
       // stays in contact with the grass as it pitches and loses pressure.
       const m=dome.matrix.elements;
       let low=Infinity;
       for(const {attr} of panels){
         const v=attr.array;
         for(let j=0;j<v.length;j+=3)low=Math.min(low,m[1]*v[j]+m[5]*v[j+1]+m[9]*v[j+2]);
       }
       dome.position.y+=Math.max(0,-low)*ease(0,.54,elapsed);
       dome.updateMatrix();
     }
     const patch=clothShadows[i];
     patch.visible=age>0&&altitude<1.7;
     if(patch.visible){
       patch.position.copy(dome.position).applyQuaternion(rig.quaternion);
       patch.position.y=0;patch.position.z-=.36*tip;
       patch.material.opacity=.86*(1-ease(0,1.7,altitude));
     }
     for(let j=0;j<12;j++){
       const a=j*Math.PI/6,k=(12*i+j)*2;
       point.set(radius*Math.cos(a),0,radius*Math.sin(a)).applyMatrix4(dome.matrix);
       lines.setXYZ(k,Math.cos(a)>0?1:-1,1.75,Math.sin(a)>0?.86:-.86);
       lines.setXYZ(k+1,point.x,point.y,point.z);
     }
   }
   lines.needsUpdate=true;
   plume.visible=age>0&&t<15;
   plume.rotation.y=cam.rotation.y;
   plume.position.set(0,4.22-.37*open,.47*open);
   plumeMat.uniforms.age.value=age;
   plumeMat.uniforms.opening.value=open;
   renderer.render(world,cam);
   ctx.drawImage(renderer.domElement,0,0,1344,756);
   const top=project(lid,0,1.72,0),base=project(load,0,0,0);
   return {top,base,rim:project(load,0,1.43,.96),hands:[-.58,.58].map(x=>project(lid,x,1.55,.99))};
 }
 function dispose(){
   const resources=new Set([volume]);
   world.traverse(obj=>{
     if(obj.geometry)resources.add(obj.geometry);
     if(obj.material){resources.add(obj.material);for(const tex of [obj.material.map,obj.material.bumpMap])if(tex)resources.add(tex)}
   });
   for(const resource of resources)resource.dispose();
   renderer.dispose();renderer.forceContextLoss();
 }
 return {draw,dispose};
}
