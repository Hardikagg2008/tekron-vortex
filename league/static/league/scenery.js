// Selecting a scene starts a fresh eight-second turn without stopping the loop.
const hero = document.querySelector('#introduction');
const controls = hero.querySelector('.scene-selector');
const buttons = [...controls.querySelectorAll('[data-game]')];
const light = hero.querySelector('.scene-light');
const motion = matchMedia('(prefers-reduced-motion: no-preference)');
const pointer = matchMedia('(hover: hover) and (pointer: fine)');
const duration = 8000;
const ring = hero.querySelector('.time-shift');
let timer, sweep, progress, warp;

function select(index) {
  clearTimeout(timer);
  const next = buttons[index];
  const changed = hero.dataset.scene !== next.dataset.game;
  hero.dataset.scene = next.dataset.game;
  buttons.forEach(button => button.setAttribute('aria-pressed', String(button === next)));
  if (motion.matches) timer = setTimeout(() => select((index + 1) % buttons.length), duration);
  progress?.cancel();
  sweep?.cancel();
  if (!motion.matches || !light.animate) return;
  if (changed && !hero.classList.contains('offscreen')) {
    warp?.cancel();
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

function depth(x, y) {
  hero.style.setProperty('--depth-x', x + 'px');
  hero.style.setProperty('--depth-y', y + 'px');
}
hero.addEventListener('pointermove', event => {
  if (!motion.matches || !pointer.matches) return;
  const rect = hero.getBoundingClientRect();
  depth((.5 - (event.clientX - rect.left) / rect.width) * 18,
        (.5 - (event.clientY - rect.top) / rect.height) * 12);
});
hero.addEventListener('pointerleave', () => depth(0, 0));
motion.addEventListener('change', () => {
  depth(0, 0);
  warp?.cancel();
  select(buttons.findIndex(button => button.getAttribute('aria-pressed') === 'true'));
});
buttons.forEach((button, index) => {
  button.append(document.createElement('i'));
  button.addEventListener('click', () => select(index));
});
controls.hidden = false;
select(0);
