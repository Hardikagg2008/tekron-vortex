import { setupSound } from './sound.js?v=46';
import { setupVideo } from './media.js';

const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = Boolean(navigator.connection?.saveData) || (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let introScene, watchdog, exitTimer, generation = 0;

const media = setupVideo(() => {});
const audio = setupSound();
const enter = dialog.querySelector('#enter-arena');
const skip = dialog.querySelector('#skip');
const gate = dialog.querySelector('.arena-gate');
const loadStory = () => import('./story.js?v=37');

function closeIntro(immediate = false) {
  if (!dialog.open || dialog.classList.contains('leaving')) return;
  generation++;
  try { localStorage.setItem('tekron-3-intro', 'seen'); } catch {}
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
  if (!reduced.matches && !navigator.connection?.saveData) {
    loadStory().then(story => story.load()).catch(() => {});
  }
}

async function playIntro() {
  if (!dialog.open || enter.disabled || dialog.classList.contains('leaving')) return;
  const current = ++generation;
  // The browser needs this call inside the button gesture, before any await.
  const soundReady = audio.start();
  enter.disabled = true;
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
    skip.hidden = false;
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
const replay = document.querySelector('#replay');
replay.hidden = reduced.matches;
replay.addEventListener('click', () => {
  showEntry();
  playIntro();
});
let seen = false;
try { seen = localStorage.getItem('tekron-3-intro') === 'seen'; } catch {}
// Refresh always opens the gate, even on a section URL like /#showcase.
// Ordinary navigation to a section should still land there directly.
const reloaded = performance.getEntriesByType('navigation')[0]?.type === 'reload';
if (hero && (reloaded || (!seen && !location.hash))) showEntry();
const motionChanged = () => {
  replay.hidden = reduced.matches;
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
