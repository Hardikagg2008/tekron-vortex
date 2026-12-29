import { setupSound } from './sound.js?v=46';
import { setupVideo } from './media.js';

const hero = document.querySelector('.cinema-hero');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = Boolean(navigator.connection?.saveData) || (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let introScene, watchdog, exitTimer, generation = 0;

const media = setupVideo(() => {});
const audio = setupSound();
const enter = dialog.querySelector('#enter-arena');
const skip = dialog.querySelector('#skip');
const gate = dialog.querySelector('.arena-gate');
const loadStory = () => import('./story.js?v=60');

function closeIntro(immediate = false) {
  if (!dialog.open || dialog.classList.contains('leaving')) return;
  generation++;
  dialog.querySelector('#intro-sound').hidden = true;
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

function showEntry() {
  enter.disabled = false;
  skip.hidden = true;
  gate.hidden = false;
  gate.querySelector('.gate-status').textContent = '';
  media.pause();
  dialog.showModal();
  // Warm the image cache without starting the timeline or opening Web Audio.
  // Let the gate paint before the seven frames and 3D library compete for bandwidth.
  const connection = navigator.connection;
  if (reduced.matches || connection?.saveData || /^(slow-2g|2g|3g)$/.test(connection?.effectiveType)) return;
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (!dialog.open || enter.disabled || reduced.matches) return;
    loadStory().then(story => story.warm(weak)).catch(() => {});
  }));
}

async function playIntro() {
  if (!dialog.open || enter.disabled || dialog.classList.contains('leaving')) return;
  const current = ++generation;
  // The browser needs this call inside the button gesture, before any await.
  const soundReady = audio.start();
  enter.disabled = true;
  // Leave a way out even if the artwork is still downloading.
  skip.hidden = false;
  if (reduced.matches) {
    closeIntro(true);
    return;
  }
  gate.querySelector('.gate-status').textContent = 'Loading cinematic…';
  dialog.querySelector('#intro-stage').textContent = '';
  const fail=()=>{
    if (current !== generation || !dialog.open) return;
    clearTimeout(watchdog);
    gate.hidden = true;
    dialog.classList.add('reveal');
    watchdog = setTimeout(() => closeIntro(), 2200);
  };
  // Only time out loading. A background tab must not skip the remaining shots.
  watchdog = setTimeout(() => closeIntro(), 14000);
  try {
    // A blocked audio device must never trap the visitor on the entry screen.
    const [{ playStory }] = await Promise.all([
      loadStory(), Promise.race([soundReady, new Promise(resolve => setTimeout(resolve, 800))])
    ]);
    if (current !== generation || !dialog.open) return;
    const story=await playStory(dialog.querySelector('.intro-scene'),{
      weak, audio, onComplete:()=>closeIntro(),onFailure:fail,
      active:()=>current===generation && dialog.open
    });
    if (!story) return;
    if (current !== generation || !dialog.open) { story.dispose(); return; }
    introScene=story;
    dialog.querySelector('#intro-sound').hidden = !window.AudioContext;
    skip.focus({preventScroll: true});
    gate.querySelector('.gate-status').textContent = '';
    clearTimeout(watchdog);
  } catch (error) {
    console.error(error);
    fail();
  }
}
enter.addEventListener('click', playIntro);
skip.addEventListener('click', () => closeIntro(true));
dialog?.addEventListener('cancel', event => { event.preventDefault(); closeIntro(true); });
// Open on every homepage load. Only direct section links bypass the gate.
if (hero && (!location.hash || performance.getEntriesByType('navigation')[0]?.type === 'reload')) {
  showEntry();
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
  introScene?.dispose(); audio.dispose(); media.dispose();
  reduced.removeEventListener('change', motionChanged);
});
