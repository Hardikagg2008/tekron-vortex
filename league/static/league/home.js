const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let heroScene, introScene, timer, generation = 0;
let modulePromise;
const renderer = () => modulePromise ||= import('./scene.js');
const saveSeen = () => { try { sessionStorage.setItem('vortex-intro-seen','1'); } catch {} };
const seen = () => { try { return sessionStorage.getItem('vortex-intro-seen') === '1'; } catch { return true; } };
async function mountHero() {
  if (!hero || reduced.matches || heroScene) return;
  try {
    const { createScene } = await renderer();
    if (reduced.matches || !hero.isConnected) return;
    heroScene = createScene(hero, {weak, onReady: () => hero.classList.add('ready')});
    if (dialog.open) heroScene.pause();
  } catch { hero.classList.remove('ready'); }
}
function closeIntro() {
  generation++;
  clearTimeout(timer);
  introScene?.dispose(); introScene = null;
  heroScene?.resume();
  dialog.querySelector('.intro-scene').classList.remove('ready');
  dialog.classList.remove('reveal');
  dialog.classList.remove('leaving');
  if (dialog.open) dialog.close();
  saveSeen();
}
async function playIntro() {
  if (dialog.open) return;
  if (reduced.matches) {
    dialog.showModal(); dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
    timer = setTimeout(closeIntro, 2500); saveSeen(); return;
  }
  const current = ++generation;
  dialog.querySelector('#intro-stage').textContent = 'Supply drop incoming';
  dialog.showModal();
  heroScene?.pause();
  timer = setTimeout(closeIntro, 5000);
  try {
    const { createScene } = await renderer();
    if (current !== generation || !dialog.open) return;
    clearTimeout(timer); timer = setTimeout(closeIntro, 4200);
    const surface = dialog.querySelector('.intro-scene');
    introScene = createScene(surface, {intro:true, weak, stage: progress => {
      if (progress > .65) {
        dialog.classList.add('reveal');
        dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex presents';
      } else if (progress > .48) dialog.querySelector('#intro-stage').textContent = 'Crate deployment';
    }});
    surface.classList.add('ready');
  } catch {
    if (current !== generation) return;
    dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
  }
}
document.querySelector('#intro')?.addEventListener('click', playIntro);
document.querySelector('#skip')?.addEventListener('click', closeIntro);
dialog?.addEventListener('cancel', event => { event.preventDefault(); closeIntro(); });
if (hero) {
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) { mountHero(); observer.disconnect(); }
    }, {rootMargin:'120px'});
    observer.observe(hero);
  } else mountHero();
  if (!seen() && !reduced.matches) {
    const start = () => { if (!seen()) playIntro(); };
    if ('requestIdleCallback' in window) requestIdleCallback(start, {timeout:1500});
    else setTimeout(start, 500);
  }
}
window.addEventListener('pagehide', event => { if (!event.persisted) { heroScene?.dispose(); introScene?.dispose(); } });
