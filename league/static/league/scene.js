import * as THREE from './vendor/three.module.min.js';

// All geometry is generated locally. No model or texture downloads are required.
export function createScene(container, {intro=false, weak=false, stage=()=>{}, onReady=()=>{}, onComplete=()=>{}, onFailure=()=>{}}={}) {
  const renderer = new THREE.WebGLRenderer({alpha:true, antialias:!weak, powerPreference:'low-power'});
  const gl=renderer.getContext(), debug=gl.getExtension('WEBGL_debug_renderer_info');
  if(debug && /swiftshader|llvmpipe|software/i.test(gl.getParameter(debug.UNMASKED_RENDERER_WEBGL))) weak=true;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, weak ? 1 : 1.5));
  renderer.shadowMap.enabled = !weak;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  container.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x160d24,.032);
  const camera = new THREE.PerspectiveCamera(40,1,.1,80);
  const sky = new THREE.HemisphereLight(0xd9c8ff,0x1c102b,2.1);
  scene.add(sky);
  const key = new THREE.DirectionalLight(0xf0e6ff,3.4);
  key.position.set(2,8,5); scene.add(key);
  key.castShadow = !weak;
  key.shadow.mapSize.set(1024,1024);
  key.shadow.camera.left=-6;key.shadow.camera.right=6;
  key.shadow.camera.top=6;key.shadow.camera.bottom=-6;
  key.shadow.bias=-.0005;
  const rim = new THREE.PointLight(0xa855f7,55,14,2);
  rim.position.set(-2,3,-2); scene.add(rim);
  const fill = new THREE.PointLight(0x7c3aed,25,12,2);
  fill.position.set(4,1,-3); scene.add(fill);
  const mat = (color, roughness=.7, metalness=.1) => new THREE.MeshStandardMaterial({color,roughness,metalness});
  // Seeded surface grain gives metal and ground a restrained worn finish.
  const grainCanvas=document.createElement('canvas');grainCanvas.width=grainCanvas.height=128;
  const grainCtx=grainCanvas.getContext('2d'), pixels=grainCtx.createImageData(128,128);
  let grainSeed=17;
  for(let i=0;i<pixels.data.length;i+=4){
    grainSeed=(grainSeed*16807)%2147483647;
    const v=205+Math.floor((grainSeed/2147483647)*50);
    pixels.data.set([v,v,v,255],i);
  }
  grainCtx.putImageData(pixels,0,0);
  const grain=new THREE.CanvasTexture(grainCanvas);
  grain.wrapS=grain.wrapT=THREE.RepeatWrapping;
  const bodyMat=mat(0x332b42,.8,.3), edgeMat=mat(0x17121f,.56,.55);
  const strapMat=mat(0x695d79,.6,.48), lidMat=mat(0x43345c,.6,.3);
  bodyMat.map=grain; lidMat.map=grain; strapMat.map=grain;
  const glowMat=new THREE.MeshStandardMaterial({color:0xa855f7,emissive:0x7c3aed,emissiveIntensity:2});
  function mesh(geo, material, parent, x=0,y=0,z=0) {
    const m=new THREE.Mesh(geo,material); m.castShadow=true;m.receiveShadow=true;parent.add(m); m.position.set(x,y,z); return m;
  }
  const box=(w,h,d,m,p,x,y,z)=>mesh(new THREE.BoxGeometry(w,h,d),m,p,x,y,z);
  const crate=new THREE.Group(); scene.add(crate);
  box(2.35,1.32,1.55,bodyMat,crate,0,.7,0);
  box(2.5,.15,1.68,edgeMat,crate,0,.09,0);
  box(2.4,.09,1.61,glowMat,crate,0,1.34,0);
  for (const x of [-1.03,1.03]) {
    for (const z of [-.79,.79]) {
      box(.17,1.3,.1,strapMat,crate,x,.73,z);
      for (const y of [.22,1.18]) {
        const bolt=mesh(new THREE.CylinderGeometry(.045,.045,.045,8),edgeMat,crate,x,y,z*1.07);
        bolt.rotation.x=Math.PI/2;
      }
    }
  }
  for (const z of [-.79,.79]) {
    for (const y of [.4,.95]) box(2.2,.07,.06,edgeMat,crate,0,y,z);
    box(.32,.24,.1,strapMat,crate,0,.78,z);
  }
  // Recessed front ribs and a printed equipment plate.
  for(let i=-3;i<=3;i++) {
    if(i!==0) box(.07,.62,.07,strapMat,crate,i*.25,.72,.81);
  }
  const labelCanvas=document.createElement('canvas');labelCanvas.width=256;labelCanvas.height=96;
  const labelCtx=labelCanvas.getContext('2d');
  labelCtx.fillStyle='#21182e';labelCtx.fillRect(0,0,256,96);
  labelCtx.strokeStyle='#a89ac0';labelCtx.strokeRect(5,5,246,86);
  labelCtx.fillStyle='#e6dfff';labelCtx.font='bold 27px sans-serif';labelCtx.fillText('TEKRON',17,39);
  labelCtx.font='14px monospace';labelCtx.fillText('VX / SUPPLY 01',17,68);
  const labelTex=new THREE.CanvasTexture(labelCanvas);labelTex.colorSpace=THREE.SRGBColorSpace;
  mesh(new THREE.PlaneGeometry(.72,.27),new THREE.MeshStandardMaterial({map:labelTex,roughness:.8}),crate,0,.76,.87);
  const lid=new THREE.Group(); crate.add(lid); lid.position.set(0,1.38,-.78);
  box(2.52,.22,1.72,lidMat,lid,0,.12,.78);
  for (const x of [-1.03,1.03]) box(.17,.07,1.75,strapMat,lid,x,.26,.78);
  const interior=mesh(new THREE.PlaneGeometry(2.16,1.38),glowMat,crate,0,1.395,0);
  interior.rotation.x=-Math.PI/2;
  const light=new THREE.PointLight(0xa855f7,0,8,2); crate.add(light); light.position.set(0,1.8,0);
  const canopy=new THREE.Group(); crate.add(canopy);
  canopy.position.y=4.1;
  const canopyMat=mat(0x70528c,.9,.02);
  canopyMat.side=THREE.DoubleSide;
  let weave;
  if(intro){
    const fabric=document.createElement('canvas');fabric.width=fabric.height=64;
    const ctx=fabric.getContext('2d');
    ctx.fillStyle='#c6bed3';ctx.fillRect(0,0,64,64);
    for(let i=0;i<64;i+=4){
      ctx.fillStyle='#a49bb4';ctx.fillRect(i,0,1,64);ctx.fillRect(0,i,64,1);
    }
    weave=new THREE.CanvasTexture(fabric);
    weave.wrapS=weave.wrapT=THREE.RepeatWrapping;weave.repeat.set(8,4);
    weave.colorSpace=THREE.SRGBColorSpace;canopyMat.map=weave;
  }
  const dome=mesh(new THREE.SphereGeometry(2.1,24,10,0,Math.PI*2,0,Math.PI/2),canopyMat,canopy);
  dome.scale.y=.48;
  for (let i=0;i<8;i++) {
    const a=i*Math.PI/4;
    const curve=new THREE.CatmullRomCurve3([
      new THREE.Vector3(Math.cos(a)*.15,-2.7,Math.sin(a)*.15),
      new THREE.Vector3(Math.cos(a)*1.5,.02,Math.sin(a)*1.5)
    ]);
    mesh(new THREE.TubeGeometry(curve,1,.012,4,false),strapMat,canopy);
  }
  // Independent atmospheric layers, generated once and shared by the sprites.
  const hazeCanvas=document.createElement('canvas');
  hazeCanvas.width=256;hazeCanvas.height=128;
  const hazeCtx=hazeCanvas.getContext('2d'), hazePixels=hazeCtx.createImageData(256,128);
  for(let y=0;y<128;y++)for(let x=0;x<256;x++){
    const dx=(x-128)/128,dy=(y-64)/64;
    const edge=Math.max(0,1-dx*dx-dy*dy);
    const noise=.62+.15*Math.sin(x*.055+y*.08)+.13*Math.sin(x*.13-y*.095)+.1*Math.cos(x*.026+y*.19);
    const i=(y*256+x)*4;
    hazePixels.data.set([174,150,205,Math.round(255*edge*edge*noise)],i);
  }
  hazeCtx.putImageData(hazePixels,0,0);
  const hazeTex=new THREE.CanvasTexture(hazeCanvas);
  hazeTex.colorSpace=THREE.SRGBColorSpace;
  const haze=[];
  for(let i=0;i<(weak?4:8);i++){
    const layer=new THREE.Sprite(new THREE.SpriteMaterial({map:hazeTex,transparent:true,opacity:.13,depthWrite:false}));
    layer.position.set(-15+i*3,1.2+(i%3)*1.4,-5-(i%4)*3);
    layer.scale.set(13,2.3,1);scene.add(layer);haze.push(layer);
  }
  const cameraTrack=new THREE.CatmullRomCurve3([
    new THREE.Vector3(6,7,15),new THREE.Vector3(5,6,13),
    new THREE.Vector3(4,3.7,9),new THREE.Vector3(3.8,2.9,7.2),
    new THREE.Vector3(2.8,2.7,5.7),new THREE.Vector3(2.2,2.5,5.3)
  ]);
  const targetTrack=new THREE.CatmullRomCurve3([
    new THREE.Vector3(0,5.7,0),new THREE.Vector3(0,5,0),
    new THREE.Vector3(0,2.5,0),new THREE.Vector3(0,1,0),
    new THREE.Vector3(0,1.4,0),new THREE.Vector3(0,1.5,0)
  ]);
  const smooth=(a,b,x)=>{const v=Math.max(0,Math.min(1,(x-a)/(b-a)));return v*v*(3-2*v);};
  const cameraTarget=new THREE.Vector3();
  const smoke=[];
  if(intro){
    const cloudCanvas=document.createElement('canvas');cloudCanvas.width=cloudCanvas.height=128;
    const c=cloudCanvas.getContext('2d'),g=c.createRadialGradient(64,64,0,64,64,64);
    g.addColorStop(0,'rgba(168,85,247,.65)');g.addColorStop(.45,'rgba(124,58,237,.22)');g.addColorStop(1,'rgba(124,58,237,0)');
    c.fillStyle=g;c.fillRect(0,0,128,128);
    const cloudTex=new THREE.CanvasTexture(cloudCanvas);
    cloudTex.colorSpace=THREE.SRGBColorSpace;
    for(let i=0;i<12;i++){
      const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:cloudTex,transparent:true,opacity:0,depthWrite:false}));
      scene.add(sprite);smoke.push(sprite);
    }
  }
  const landingDust=[];
  if(intro){
    const dustCanvas=document.createElement('canvas');dustCanvas.width=dustCanvas.height=64;
    const c=dustCanvas.getContext('2d'),g=c.createRadialGradient(32,32,0,32,32,32);
    g.addColorStop(0,'rgba(190,170,210,.48)');g.addColorStop(1,'rgba(190,170,210,0)');
    c.fillStyle=g;c.fillRect(0,0,64,64);
    const tex=new THREE.CanvasTexture(dustCanvas);
    for(let i=0;i<8;i++){
      const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,transparent:true,opacity:0,depthWrite:false}));
      scene.add(sprite);landingDust.push(sprite);
    }
  }
  const ground=mesh(new THREE.PlaneGeometry(100,100),mat(0x21172c,1,0),scene,0,-.03,0);
  ground.rotation.x=-Math.PI/2;
  // Soft contact shadow uses a procedural radial texture.
  const canvas=document.createElement('canvas'); canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d');
  const gradient=ctx.createRadialGradient(64,64,8,64,64,64);
  gradient.addColorStop(0,'rgba(0,0,0,.85)'); gradient.addColorStop(1,'rgba(0,0,0,0)');
  ctx.fillStyle=gradient;ctx.fillRect(0,0,128,128);
  const shadowTex=new THREE.CanvasTexture(canvas);
  const shadow=mesh(new THREE.PlaneGeometry(5,3.6),new THREE.MeshBasicMaterial({map:shadowTex,transparent:true,depthWrite:false}),scene,0,.005,0);
  shadow.rotation.x=-Math.PI/2;
  let seed=31;
  const random=()=>{seed=(seed*16807)%2147483647;return (seed-1)/2147483646;};
  // Distant city and broken structures share instanced geometry.
  const architecture=mat(0x282133,.92,.18);
  const units=[],windows=[];
  const unit=(x,y,z,w,h,d)=>units.push([x,y,z,w,h,d]);
  for(let i=0;i<32;i++){
    const x=-36+i*1.5, z=-14-random()*10, h=2+random()*5, w=.7+random()*1.1;
    unit(x,h/2,z,w,h,1.3);
    unit(x-w*.22,h+.18,z,w*.4,.36,1.1);
    if(i%4===0) unit(x,h+.65,z,.045,1.3,.045);
    for(let y=1;y<h-.3;y+=.52){
      if(random()>.35) windows.push([x+w*.15,y,z+.66,w*.34,.045,.015]);
    }
  }
  for(let i=0;i<9;i++){
    const x=-14+i*1.5,z=-6-random()*3,h=.6+random()*2;
    unit(x,h/2,z,.27,h,.32);
    if(i%3!==0)unit(x+.55,h-.12,z,1.25,.22,.32);
  }
  function instances(items,material){
    const geo=new THREE.BoxGeometry(1,1,1);
    const obj=new THREE.InstancedMesh(geo,material,items.length);
    const transform=new THREE.Object3D();
    items.forEach(([x,y,z,w,h,d],i)=>{
      transform.position.set(x,y,z);transform.scale.set(w,h,d);transform.updateMatrix();
      obj.setMatrixAt(i,transform.matrix);
    });
    scene.add(obj);
  }
  instances(units,architecture);
  instances(windows,new THREE.MeshBasicMaterial({color:0x8c70b4}));
  ground.material.map=grain.clone();
  ground.material.map.repeat.set(45,45);
  ground.material.map.needsUpdate=true;
  const count=weak?45:130, positions=new Float32Array(count*3);
  for(let i=0;i<count;i++){
    positions[i*3]=(random()-.5)*15;
    positions[i*3+1]=random()*7;
    positions[i*3+2]=(random()-.5)*12;
  }
  const dustGeo=new THREE.BufferGeometry();
  dustGeo.setAttribute('position',new THREE.BufferAttribute(positions,3));
  const dustMat=new THREE.PointsMaterial({color:0xc4b5fd,size:.022,transparent:true,opacity:.55,depthWrite:false});
  const dust=new THREE.Points(dustGeo,dustMat); scene.add(dust);
  const resize=()=>{
    const w=container.clientWidth,h=container.clientHeight;
    if(!w||!h)return;
    renderer.setSize(w,h,false); camera.aspect=w/h;camera.updateProjectionMatrix();
  };
  const observer=new ResizeObserver(resize);observer.observe(container);resize();
  let raf=0,visible=true,paused=false,disposed=false,start=performance.now(),last=0;
  let elapsed=0,previous=0,completed=false;
  const syncLoop=()=>{
    if(disposed)return;
    if(visible && !paused && !document.hidden && !raf) raf=requestAnimationFrame(frame);
    else if(!visible || paused || document.hidden){if(raf)cancelAnimationFrame(raf);raf=0;previous=0;}
  };
  const intersection=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;syncLoop();});
  intersection.observe(container);
  document.addEventListener('visibilitychange',syncLoop);
  const pointer={x:0,y:0};
  const cameraGoal=new THREE.Vector3();
  let cameraInitialized=false;
  const move=e=>{pointer.x=(e.clientX/innerWidth-.5)*.45;pointer.y=(e.clientY/innerHeight-.5)*.22;};
  if(!intro&&!weak) window.addEventListener('pointermove',move,{passive:true});
  let firstFrame=true;
  function frame(now){
    raf=0;
    if(disposed||!visible||paused||document.hidden)return;
    raf=requestAnimationFrame(frame);
    if(now-last<(weak?33:16))return;
    last=now;
    if(previous) elapsed+=Math.min(now-previous,250);
    previous=now;
    const t=(now-start)/1000, progress=Math.min(elapsed/6000,1);
    if(intro){
      // Sky, descent, impact, lid opening, then the illuminated reveal.
      const descent=smooth(.12,.53,progress);
      const fall=1-descent;
      crate.position.set(Math.sin(progress*8)*fall*.28,fall*5,0);
      crate.rotation.z=Math.sin(progress*12)*fall*.035;
      const release=smooth(.51,.72,progress);
      canopy.position.y=4.1+release*7;
      canopy.visible=progress<.72;
      const opening=smooth(.54,.78,progress);
      lid.rotation.x=-opening*1.7;
      light.intensity=opening*32;
      dustMat.opacity=.25+progress*.6;
      landingDust.forEach((sprite,i)=>{
        const age=Math.max(0,Math.min(1,(progress-.51)/.28)),a=i*Math.PI/4;
        sprite.position.set(Math.cos(a)*(1+age*2.8),.12+age*.3,Math.sin(a)*(1+age*2.8));
        sprite.scale.set(1+age*1.8,.3+age*.55,1);
        sprite.material.opacity=progress<.51?0:Math.sin(age*Math.PI)*.7;
      });
      smoke.forEach((sprite,i)=>{
        const bloom=smooth(.62,1,progress),a=i*2.4;
        sprite.material.opacity=Math.min(.65,bloom*1.3);
        sprite.position.set(Math.cos(a)*bloom*(1+i*.11),1.5+bloom*(.5+i*.16),Math.sin(a)*bloom*1.5);
        sprite.scale.setScalar(.3+bloom*(1.6+i*.06));
      });
      const track=smooth(0,1,progress);
      cameraTrack.getPoint(track,camera.position);
      targetTrack.getPoint(track,cameraTarget);
      const impact=progress>.51 ? Math.exp(-(progress-.51)*45)*Math.sin((progress-.51)*110)*.07 : 0;
      camera.position.y+=impact;
      camera.lookAt(cameraTarget);
      stage(progress);
    } else {
      canopy.visible=false;
      crate.rotation.y=-.28+Math.sin(t*.4)*.035;
      cameraGoal.set(4.5+pointer.x,3.15+pointer.y,6.2+Math.sin(t*.19)*.06);
      if (!cameraInitialized) { camera.position.copy(cameraGoal); cameraInitialized=true; }
      else camera.position.lerp(cameraGoal,.08);
      camera.lookAt(0,1,0);
    }
    haze.forEach((layer,i)=>{
      layer.material.rotation=Math.sin(t*.08+i)*.015;
      layer.position.x=-15+i*3+Math.sin(t*.12+i)*.7;
    });
    dust.rotation.y=Math.sin(t*.13)*.07;
    dust.position.y=Math.sin(t*.3)*.08;
    try { renderer.render(scene,camera); }
    catch { fail(); return; }
    if(firstFrame){firstFrame=false;previous=0;onReady();}
    if(intro && progress>=1 && !completed){completed=true;onComplete();}
  }
  raf=requestAnimationFrame(frame);
  function fail(event){
    event?.preventDefault();
    dispose(); onFailure();
  }
  renderer.domElement.addEventListener('webglcontextlost',fail);
  function dispose(){
    if(disposed)return;
    renderer.domElement.removeEventListener('webglcontextlost',fail);
    disposed=true;cancelAnimationFrame(raf);observer.disconnect();intersection.disconnect();
    window.removeEventListener('pointermove',move);
    document.removeEventListener('visibilitychange',syncLoop);
    const materials=new Set(),geometries=new Set();
    scene.traverse(o=>{if(o.geometry)geometries.add(o.geometry);if(o.material)materials.add(o.material);});
    geometries.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());shadowTex.dispose();
    if(smoke.length) smoke[0].material.map.dispose();
    if(landingDust.length) landingDust[0].material.map.dispose();
    weave?.dispose();key.shadow.map?.dispose();hazeTex.dispose();ground.material.map.dispose();grain.dispose();labelTex.dispose();renderer.dispose();renderer.forceContextLoss();renderer.domElement.remove();
  }
  return {dispose, pause(){paused=true;syncLoop();}, resume(){paused=false;syncLoop();}};
}
