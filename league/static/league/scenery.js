// Selecting a scene starts a fresh eight-second turn without stopping the loop.
const hero = document.querySelector('#introduction');
const controls = hero.querySelector('.scene-selector');
const buttons = [...controls.querySelectorAll('[data-game]')];
const light = hero.querySelector('.scene-light');
const motion = matchMedia('(prefers-reduced-motion: no-preference)');
const pointer = matchMedia('(hover: hover) and (pointer: fine)');
const duration = 8000;
const ring = hero.querySelector('.time-shift');
const effect = document.createElement('div');
effect.className = 'scene-effect';
effect.setAttribute('aria-hidden', 'true');
light.after(effect);

const transitions = {
  bgmi: ['translate(-7%, 12%) scale(.8)', 'translate(5%, -12%) scale(1.18)', 1600],
  'free-fire': ['translate(-9%, 28%)', 'translate(8%, -38%)', 1050],
  'real-cricket': ['translateX(-14%) skewX(-22deg)', 'translateX(24%) skewX(-22deg)', 1200],
};
let timer, sweep, progress, warp, burst;

const intro = document.querySelector('#intro-dialog');
let visible = true, current = 0;
function running() {
  return visible && !intro.open && !document.hidden && motion.matches;
}
function select(index) {
  current = index;
  clearTimeout(timer);
  const next = buttons[index];
  const changed = hero.dataset.scene !== next.dataset.game;
  hero.dataset.scene = next.dataset.game;
  buttons.forEach(button => button.setAttribute('aria-pressed', String(button === next)));
  if (running()) timer = setTimeout(() => select((index + 1) % buttons.length), duration);
  progress?.cancel();
  sweep?.cancel();
  if (!running() || !light.animate) return;
  if (changed && !hero.classList.contains('offscreen')) {
    warp?.cancel();
    burst?.cancel();
    const [from, to, durationMs] = transitions[next.dataset.game];
    burst = effect.animate([
      {opacity:0, transform:from},
      {opacity:.8, offset:.35},
      {opacity:0, transform:to},
    ], {duration:durationMs, easing:'cubic-bezier(.24,.62,.4,1)'});
    warp = ring.animate([
      {opacity:0, transform:'scale(.24) rotate(-35deg)'},
      {opacity:.68, offset:.32},
      {opacity:0, transform:'scale(1.6) rotate(30deg)'}
    ], {duration:1050, easing:'cubic-bezier(.2,.65,.35,1)'});
    sweep = light.animate([
      {opacity:.36, transform:'translateX(-13%)'},
      {opacity:1, offset:.36},
      {opacity:.36, transform:'translateX(0)'}
    ], {duration:1350, easing:'ease-out'});
  }
  progress = next.querySelector('i').animate(
    [{transform:'scaleX(0)'},{transform:'scaleX(1)'}], {duration,fill:'forwards'});
}

// Pause rotation while the scene is covered or outside the viewport.
function syncScene() {
  if (running()) return select(current);
  clearTimeout(timer);
  for (const animation of [progress, sweep, warp, burst]) animation?.cancel();
}
new MutationObserver(syncScene).observe(intro, {attributes:true, attributeFilter:['open']});
document.addEventListener('visibilitychange', syncScene);
if ('IntersectionObserver' in window) {
  new IntersectionObserver(([entry]) => {
    if (visible === entry.isIntersecting) return;
    visible = entry.isIntersecting;
    syncScene();
  }).observe(hero);
}

let depthFrame;
function depth(x, y) {
  hero.style.setProperty('--depth-x', x + 'px');
  hero.style.setProperty('--depth-y', y + 'px');
}
hero.addEventListener('pointermove', event => {
  if (!running() || !pointer.matches) return;
  cancelAnimationFrame(depthFrame);
  depthFrame = requestAnimationFrame(() => {
    const rect = hero.getBoundingClientRect();
    depth((.5 - (event.clientX - rect.left) / rect.width) * 18,
          (.5 - (event.clientY - rect.top) / rect.height) * 12);
  });
});
hero.addEventListener('pointerleave', () => {
  cancelAnimationFrame(depthFrame);
  depth(0, 0);
});
motion.addEventListener('change', () => {
  depth(0, 0);
  warp?.cancel();
  burst?.cancel();
  select(buttons.findIndex(button => button.getAttribute('aria-pressed') === 'true'));
});
buttons.forEach((button, index) => {
  button.append(document.createElement('i'));
  button.addEventListener('click', () => select(index));
});
controls.hidden = false;
select(Math.max(0, buttons.findIndex(button => button.dataset.game === document.documentElement.dataset.theme)));

// Keep pointer motion on primary actions, away from form and menu controls.
const magnets = document.querySelectorAll('.cinema-copy .actions .accent, .lineup a.accent, .enlist a.accent');
function release(button) {
  button.style.removeProperty('--pull-x');
  button.style.removeProperty('--pull-y');
}
for (const button of magnets) {
  button.addEventListener('pointermove', event => {
    if (!pointer.matches || !motion.matches || event.pointerType !== 'mouse') return;
    const rect = button.getBoundingClientRect();
    const x = event.clientX - rect.left - rect.width / 2;
    const y = event.clientY - rect.top - rect.height / 2;
    button.style.setProperty('--pull-x', (x * .05) + 'px');
    button.style.setProperty('--pull-y', (y * .12) + 'px');
  });
  for (const name of ['pointerleave', 'pointercancel', 'blur']) {
    button.addEventListener(name, () => release(button));
  }
}
