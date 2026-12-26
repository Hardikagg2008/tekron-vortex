import { setupVideo } from './media.js';

const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let introScene, introAudio, watchdog, exitTimer, generation = 0;
const saveSeen = () => { try { sessionStorage.setItem('vortex-intro-seen','1'); } catch {} };
const seen = () => { try { return sessionStorage.getItem('vortex-intro-seen') === '1'; } catch { return true; } };

const media = setupVideo(() => {});
// Never hold up the visuals while waiting for autoplay permission.
function createIntroAudio() {
  const button = dialog.querySelector('#intro-sound');
  let context, enabled = true, disposed = false;
  try { enabled = localStorage.getItem('vortex-muted') !== '1'; } catch {}
  const audio = {
    get activeContext() {
      return enabled && context?.state === 'running' ? context : null;
    },
    sync: null,
    dispose() {
      disposed = true;
      button.hidden = true;
      button.removeEventListener('click', toggle);
      context?.removeEventListener('statechange', update);
      context?.close().catch(() => {});
    }
  };
  function update() {
    if (disposed) return;
    const playing = Boolean(audio.activeContext);
    button.setAttribute('aria-pressed', String(playing));
    button.title = playing ? 'Mute intro' : 'Enable intro sound';
    audio.sync?.();
  }
  function start() {
    try {
      if (!context) {
        context = new AudioContext();
        context.addEventListener('statechange', update);
      }
      if (context.state !== 'running') context.resume().catch(update);
    } catch { button.hidden = true; }
  }
  function toggle() {
    enabled = !audio.activeContext;
    if (enabled) start();
    try { localStorage.setItem('vortex-muted', enabled ? '0' : '1'); } catch {}
    update();
  }
  button.hidden = !window.AudioContext;
  button.addEventListener('click', toggle);
  if (enabled && !button.hidden) start();
  update();
  return audio;
}

function closeIntro(immediate = false) {
  if (!dialog.open || dialog.classList.contains('leaving')) return;
  generation++;
  introAudio?.dispose(); introAudio = null;
  clearTimeout(watchdog);
  saveSeen();
  dialog.classList.add('leaving');
  const finish = () => {
    introScene?.dispose(); introScene = null;
    dialog.querySelector('.intro-scene').classList.remove('ready');
    dialog.classList.remove('reveal','leaving');
    dialog.close();

    media.resume();
  };
  if (immediate || reduced.matches) finish();
  else exitTimer = setTimeout(finish, 260);
}

async function playIntro() {
  if (dialog.open) return;
  saveSeen();
  const current = ++generation;
  dialog.querySelector('#intro-stage').textContent = '';
  dialog.querySelector('.intro-logo').innerHTML='TEKRON <i>×</i> <span>VORTEX</span>';

  dialog.showModal();

  media.pause();
  if (reduced.matches) {
    dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron Vortex';
    watchdog = setTimeout(() => closeIntro(true), 2200);
    return;
  }
  introAudio = createIntroAudio();
  const fail=()=>{
    if (current !== generation || !dialog.open) return;
    clearTimeout(watchdog);
    dialog.classList.add('reveal');
    dialog.querySelector('#intro-stage').textContent = 'Tekron × Vortex';
    watchdog = setTimeout(() => closeIntro(), 2200);
  };
  // Only time out loading. A background tab must not skip the remaining shots.
  watchdog = setTimeout(() => closeIntro(), 14000);
  try {
    const { playStory } = await import('./story.js?v=36');
    if (current !== generation || !dialog.open) return;
    const story=await playStory(dialog.querySelector('.intro-scene'),{
      weak, audio: introAudio, onComplete:()=>closeIntro(),onFailure:fail,
      active:()=>current===generation && dialog.open
    });
    if (!story) return;
    introScene=story;
    clearTimeout(watchdog);
  } catch (error) {
    console.error(error);
    fail();
  }
}
document.querySelector('#intro')?.addEventListener('click', playIntro);
document.querySelector('#skip')?.addEventListener('click', () => closeIntro(true));
dialog?.addEventListener('cancel', event => { event.preventDefault(); closeIntro(true); });
if (hero) {
  if (!location.hash && !seen() && !reduced.matches) {
    const start = () => { if (!seen()) playIntro(); };
    if ('requestIdleCallback' in window) requestIdleCallback(start, {timeout:1500});
    else setTimeout(start, 500);
  }
}
const motionChanged = () => {
  if (reduced.matches) {
    if (dialog.open) closeIntro(true);
  }
};
reduced.addEventListener('change', motionChanged);
window.addEventListener('pagehide', event => {
  if (event.persisted) return;
  clearTimeout(watchdog); clearTimeout(exitTimer);
  introScene?.dispose(); introAudio?.dispose(); media.dispose();
  reduced.removeEventListener('change', motionChanged);
});
