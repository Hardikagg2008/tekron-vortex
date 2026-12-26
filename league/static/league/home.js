import { setupVideo } from './media.js';

const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = Boolean(navigator.connection?.saveData) || (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let introScene, introAudio, watchdog, exitTimer, generation = 0;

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
  const current = ++generation;
  dialog.querySelector('#intro-stage').textContent = '';

  dialog.showModal();

  media.pause();
  if (reduced.matches) {
    dialog.classList.add('reveal');
    watchdog = setTimeout(() => closeIntro(true), 2200);
    return;
  }
  introAudio = createIntroAudio();
  const fail=()=>{
    if (current !== generation || !dialog.open) return;
    clearTimeout(watchdog);
    dialog.classList.add('reveal');
    watchdog = setTimeout(() => closeIntro(), 2200);
  };
  // Only time out loading. A background tab must not skip the remaining shots.
  watchdog = setTimeout(() => closeIntro(), 14000);
  try {
    const { playStory } = await import('./story.js?v=37');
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
document.querySelector('#skip')?.addEventListener('click', () => closeIntro(true));
dialog?.addEventListener('cancel', event => { event.preventDefault(); closeIntro(true); });
// Keep direct section links usable, but replay on every explicit reload.
const reload = performance.getEntriesByType('navigation')[0]?.type === 'reload';
if (hero && dialog && (reload || !location.hash)) playIntro();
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
