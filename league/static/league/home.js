import { setupVideo } from './media.js';

const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let heroScene, introScene, watchdog, exitTimer, generation = 0, videoActive = false;
let modulePromise, mounting = false;
const renderer = () => modulePromise ||= import('./scene.js');
const saveSeen = () => { try { sessionStorage.setItem('vortex-intro-seen','1'); } catch {} };
const seen = () => { try { return sessionStorage.getItem('vortex-intro-seen') === '1'; } catch { return true; } };

async function mountHero() {
  if (!hero || reduced.matches || heroScene || mounting || videoActive) return;
  mounting = true;
  try {
    const { createScene } = await renderer();
    if (reduced.matches || !hero.isConnected || videoActive) return;
    heroScene = createScene(hero, {weak, onReady: () => hero.classList.add('ready'),
      onFailure: () => { hero.classList.remove('ready'); heroScene = null; }});
    if (dialog.open) heroScene.pause();
  } catch {
    hero.classList.remove('ready');
  } finally { mounting = false; }
}
const media = setupVideo(active => {
  videoActive = active;
  if (active) heroScene?.pause();
  else if (!dialog.open) { heroScene?.resume(); if (!heroScene) mountHero(); }
});

function closeIntro(immediate = false) {
  if (!dialog.open || dialog.classList.contains('leaving')) return;
  generation++;
  clearTimeout(watchdog);
  saveSeen();
  dialog.classList.add('leaving');
  const finish = () => {
    introScene?.dispose(); introScene = null;
    dialog.querySelector('.intro-scene').classList.remove('ready');
    dialog.classList.remove('reveal','leaving');
    dialog.close();
    if (!videoActive) heroScene?.resume();
    media.resume();
  };
  if (immediate || reduced.matches) finish();
  else exitTimer = setTimeout(finish, 260);
}

async function playIntro() {
  if (dialog.open) return;
  saveSeen();
  const current = ++generation;
  dialog.querySelector('#intro-stage').textContent = 'Battlefield approach';
  dialog.showModal();
  heroScene?.pause();
  media.pause();
  if (reduced.matches) {
    dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
    watchdog = setTimeout(() => closeIntro(true), 2200);
    return;
  }
  // Recover if the GPU or module never becomes available.
  watchdog = setTimeout(() => closeIntro(), 18000);
  try {
    const { createScene } = await renderer();
    if (current !== generation || !dialog.open) return;
    const surface = dialog.querySelector('.intro-scene');
    introScene = createScene(surface, {intro:true, weak,
      onReady: () => surface.classList.add('ready'),
      onComplete: () => closeIntro(),
      onFailure: () => {
        dialog.classList.add('reveal');
        dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
        clearTimeout(watchdog); watchdog = setTimeout(() => closeIntro(), 2200);
      },
      stage: progress => {
        if (progress > .8) {
          dialog.classList.add('reveal');
          dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex presents';
        } else if (progress > .54) dialog.querySelector('#intro-stage').textContent = 'Supply crate opening';
        else if (progress > .12) dialog.querySelector('#intro-stage').textContent = 'Supply drop incoming';
      }
    });
  } catch {
    if (current !== generation) return;
    clearTimeout(watchdog);
    dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
    watchdog = setTimeout(() => closeIntro(), 2200);
  }
}
document.querySelector('#intro')?.addEventListener('click', playIntro);
document.querySelector('#skip')?.addEventListener('click', () => closeIntro(true));
dialog?.addEventListener('cancel', event => { event.preventDefault(); closeIntro(true); });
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
const motionChanged = () => {
  if (reduced.matches) {
    if (dialog.open) closeIntro(true);
    heroScene?.dispose(); heroScene = null; hero.classList.remove('ready');
  } else if (!videoActive) mountHero();
};
reduced.addEventListener('change', motionChanged);
window.addEventListener('pagehide', event => {
  if (event.persisted) return;
  clearTimeout(watchdog); clearTimeout(exitTimer);
  heroScene?.dispose(); introScene?.dispose(); media.dispose();
  reduced.removeEventListener('change', motionChanged);
});
