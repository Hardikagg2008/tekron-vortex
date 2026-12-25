import { setupVideo } from './media.js';

const hero = document.querySelector('.hero-scene');
const dialog = document.querySelector('#intro-dialog');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
let introScene, watchdog, exitTimer, generation = 0;
const saveSeen = () => { try { sessionStorage.setItem('vortex-intro-seen','1'); } catch {} };
const seen = () => { try { return sessionStorage.getItem('vortex-intro-seen') === '1'; } catch { return true; } };

const media = setupVideo(() => {});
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

    media.resume();
  };
  if (immediate || reduced.matches) finish();
  else exitTimer = setTimeout(finish, 260);
}

async function playIntro(event) {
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
  // A deliberate replay is a user gesture. Automatic playback stays quiet.
  let audio=null;
  try{
    if(event?.isTrusted && localStorage.getItem('vortex-muted')!=='1'){
      audio=new AudioContext();audio.resume().catch(()=>{});
    }
  }catch{}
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
    const { playStory } = await import('./story.js');
    if (current !== generation || !dialog.open) return;
    const story=await playStory(dialog.querySelector('.intro-scene'),{
      weak, audio, onComplete:()=>closeIntro(),onFailure:fail,
      active:()=>current===generation && dialog.open
    });
    if (!story) return;
    introScene=story;audio=null;
    clearTimeout(watchdog);
  } catch (error) {
    console.error(error);
    fail();
  }finally{audio?.close().catch(()=>{})}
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
  introScene?.dispose(); media.dispose();
  reduced.removeEventListener('change', motionChanged);
});
