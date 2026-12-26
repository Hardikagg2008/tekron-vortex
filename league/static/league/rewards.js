const trophy = document.querySelector('.trophy');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const amounts = [];
for (const label of document.querySelectorAll('[data-prize]')) {
  const text = label.textContent.trim();
  if (!/^₹\s*(?:\d+|\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)$/.test(text)) continue;
  const value = Number(text.replace(/\D/g, ''));
  if (!Number.isSafeInteger(value)) continue;
  label.classList.add('amount');
  amounts.push({label, text, value});
}

function reveal() {
  if (reduced.matches) return;
  trophy.closest('#prizes').classList.add('revealed');
  const format = new Intl.NumberFormat('en-IN');
  const start = performance.now();
  for (const {label, text} of amounts) label.setAttribute('aria-label', text);
  function step(now) {
    const t = reduced.matches ? 1 : Math.min(1, Math.max(0, now - start) / 1150);
    for (const {label, text, value} of amounts) {
      label.textContent = t === 1 ? text : '₹' + format.format(Math.round(value * (1 - (1-t)**4)));
    }
    if (t < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

if ('IntersectionObserver' in window) {
  const counter = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    counter.disconnect();
    reveal();
  });
  counter.observe(document.querySelector('#prizes > div'));

  let visible = false, loading = false, render;
  function update() {
    const active = visible && !document.hidden && !reduced.matches;
    if (render) return render(active);
    if (loading || !active || navigator.connection?.saveData || !window.WebGL2RenderingContext) return;
    loading = true;
    import('./vendor/three.module.min.js').then(THREE => {
      render = makeTrophy(THREE);
      update();
    }).catch(() => trophy.classList.remove('ready'));
  }
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(trophy);
  reduced.addEventListener('change', update);
  document.addEventListener('visibilitychange', update);
}

function makeTrophy(T) {
  const renderer = new T.WebGLRenderer({alpha:true, antialias:true});
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(30, 1.18, .1, 50);
  camera.position.set(0, 1.3, 8.9);
  camera.lookAt(0,0,0);
  const surface = renderer.domElement;
  surface.setAttribute('aria-hidden', 'true');
  const spin = trophy.querySelector('.spin-cup');
  function resize() {
    const width = Math.min(1000, Math.round(trophy.clientWidth * Math.min(devicePixelRatio, 2)));
    renderer.setSize(width, Math.round(width / 1.18), false);
  }
  resize();
  if ('ResizeObserver' in window) new ResizeObserver(resize).observe(trophy);
  const cup = new T.Group();
  scene.add(cup);

  // A studio reflection map gives the polished surfaces broad, moving highlights.
  const studio = document.createElement('canvas');
  studio.width = 512;
  studio.height = 256;
  const ctx = studio.getContext('2d');
  const sky = ctx.createLinearGradient(0,0,0,256);
  for (const [y,c] of [[0,'#fff4da'],[.42,'#443931'],[.52,'#171410'],[.7,'#d6b88a'],[1,'#100c08']]) sky.addColorStop(y,c);
  ctx.fillStyle = sky;
  ctx.fillRect(0,0,512,256);
  ctx.fillStyle = '#fff9ef';
  for (const [x,w] of [[24,52],[100,7],[168,34],[302,10],[368,74],[466,6]]) ctx.fillRect(x,24,w,139);
  const reflection = new T.CanvasTexture(studio);
  reflection.colorSpace = T.SRGBColorSpace;
  reflection.mapping = T.EquirectangularReflectionMapping;
  scene.environment = reflection;
  const gold = new T.MeshStandardMaterial({color:0xffba46,metalness:.89,roughness:.21,envMapIntensity:1.7,side:T.DoubleSide});
  const black = new T.MeshStandardMaterial({color:0x211d17,metalness:.72,roughness:.29});
  const trim = gold.clone();
  trim.color.set(0xffdc8c);
  function part(geometry, material, y=0) {
    const mesh = new T.Mesh(geometry,material);
    mesh.position.y = y;
    cup.add(mesh);
    return mesh;
  }
  const profile = [[0,-1.32],[.64,-1.32],[.64,-1.23],[.35,-1.12],[.17,-.91],[.14,-.62],
    [.19,-.49],[.42,-.38],[.72,-.1],[.92,.29],[1.04,.9],[1.08,1.47],[1.02,1.47],
    [.98,.9],[.86,.32],[.66,-.04],[.38,-.31],[0,-.4]];
  part(new T.LatheGeometry(profile.map(p=>new T.Vector2(...p)),96),gold);
  for (const [y,r,h,material] of [[-1.53,.85,.4,black],[-1.75,.93,.08,gold],[-1.34,.82,.06,trim],
    [-.67,.21,.08,trim],[1.48,1.11,.065,trim],[1.33,1.08,.11,black],[1.22,1.07,.035,trim]]) {
    part(new T.CylinderGeometry(r,r,h,80),material,y);
  }
  for (const sign of [-1,1]) {
    const path = [[1,1.09],[1.55,1.2],[1.48,.72],[1.12,.28],[.75,.03]];
    const curve = new T.CatmullRomCurve3(path.map(([x,y])=>new T.Vector3(sign*x,y,0)));
    part(new T.TubeGeometry(curve,48,.075,12,false),gold);
  }
  // Inlaid diamond echoes the festival header mark.
  for (const [size,z,material] of [[.52,1.012,black],[.40,1.034,trim],[.26,1.056,black]]) {
    const badge = part(new T.BoxGeometry(size,size,.04),material,.66);
    badge.rotation.set(.18,0,Math.PI/4);
    badge.position.z=z;
  }
  // Fine turning lines and a faceted plinth pick up the studio strips as the cup spins.
  for (const [y,radius] of [[-1.68,.85],[-1.41,.85],[1.12,1.055],[1.39,1.075]]) {
    const ring = part(new T.TorusGeometry(radius,.013,8,96),trim,y);
    ring.rotation.x = Math.PI/2;
  }
  const ribs = new T.InstancedMesh(new T.BoxGeometry(.018,.19,.015),trim,48);
  for (let i=0;i<48;i++) {
    const theta = i * Math.PI / 24;
    ribs.setMatrixAt(i, new T.Matrix4().makeRotationY(theta)
      .setPosition(.85*Math.sin(theta),-1.54,.85*Math.cos(theta)));
  }
  cup.add(ribs);
  const dust = new T.BufferGeometry();
  const points = [];
  for (let i = 0; i < 95; i++) points.push((Math.random()-.5)*6,(Math.random()-.5)*5,-.4-Math.random()*2);
  dust.setAttribute('position', new T.Float32BufferAttribute(points,3));
  const motes = new T.Points(dust,new T.PointsMaterial({color:0xffd38a,size:.022,transparent:true,opacity:.76}));
  scene.add(motes);
  const light = new T.DirectionalLight(0xffedd0,2.5);
  light.position.set(4,6,3);
  scene.add(light);
  trophy.append(surface);
  let frame, last=0, angle=0, target=0, drag=null, scrollTilt=0;
  function onScroll() {
    const rect = trophy.getBoundingClientRect();
    scrollTilt = Math.max(-1, Math.min(1, (innerHeight/2 - rect.top - rect.height/2) / innerHeight));
  }
  surface.addEventListener('pointerdown', e => {
    if (!e.isPrimary || e.button !== 0) return;
    surface.setPointerCapture(e.pointerId);
    drag = {id:e.pointerId, x:e.clientX, start:angle};
    target = angle;
  });
  surface.addEventListener('pointermove', e => {
    if (drag?.id !== e.pointerId) return;
    target = drag.start + (e.clientX - drag.x) * 2 * Math.PI / surface.clientWidth;
  });
  surface.addEventListener('lostpointercapture', () => { drag = null; });
  spin.addEventListener('click', () => { target += Math.PI * 2; });
  function draw(now) {
    frame = requestAnimationFrame(draw);
    if (now-last < 32) return;
    last = now;
    angle += (target - angle) * (drag ? .4 : .105);
    cup.rotation.y = angle + scrollTilt * 1.45 + Math.sin(now*.00065)*.21;
    cup.position.y = .08 + Math.sin(now*.0013)*.035;
    light.position.x = 4 * Math.cos(now*.0007);
    motes.rotation.z = now*.000055;
    renderer.render(scene,camera);
    if (!trophy.classList.contains('ready')) {
      trophy.classList.add('ready');
      spin.hidden = false;
    }
  }
  let lost = false;
  function run(active) {
    cancelAnimationFrame(frame);
    window.removeEventListener('scroll',onScroll);
    if (active && !lost) {
      onScroll();
      window.addEventListener('scroll',onScroll,{passive:true});
      frame = requestAnimationFrame(draw);
    } else if (lost || reduced.matches) {
      spin.hidden = true;
      trophy.classList.remove('ready');
    }
  }
  surface.addEventListener('webglcontextlost', () => {
    lost = true;
    run(false);
  });
  return run;
}
