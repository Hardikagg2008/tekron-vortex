const sticky = document.querySelector('.mobile-join');
if (sticky && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver(([entry]) => {
    sticky.classList.toggle('visible', entry.boundingClientRect.bottom < 0);
  });
  observer.observe(document.querySelector('#showcase'));
}
const timer = document.querySelector('[data-start]');
if (timer) {
  const tick = () => {
    const remaining = Math.max(0, new Date(timer.dataset.start).getTime() - Date.now());
    if (!Number.isFinite(remaining)) return;
    const seconds = Math.floor(remaining / 1000);
    const display = timer.querySelector('.timer');
    if (!remaining) {
      display.textContent = 'Starting now';
      return;
    }
    const values = [
      Math.floor(seconds / 86400),
      Math.floor(seconds / 3600) % 24,
      Math.floor(seconds / 60) % 60,
      seconds % 60,
    ];
    if (!display.children.length) {
      display.replaceChildren(
        ...['d', 'h', 'm', 's'].map((unit) => {
          const part = document.createElement('span');
          part.dataset.unit = unit;
          return part;
        }),
      );
    }
    values.forEach(
      (v, i) =>
        (display.children[i].textContent = String(v).padStart(2, '0') + display.children[i].dataset.unit),
    );
  };
  tick();
  const interval = setInterval(tick, 1000);
  window.addEventListener('pagehide', (event) => {
    if (!event.persisted) clearInterval(interval);
  });
}

(() => {
  const cards = [...document.querySelectorAll('.formation')];
  cards.forEach((card) => {
    const portrait = card.querySelector('.portrait');
    card.addEventListener('click', (event) => {
      if (event.target.closest('a,button') || window.getSelection()?.toString()) return;
      (card.querySelector('[data-join]:not([hidden])') || card.querySelector('.event-title'))?.click();
    });
    const fine = matchMedia('(hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference)');
    portrait.addEventListener('pointermove', (event) => {
      if (!fine.matches) return;
      const rect = portrait.getBoundingClientRect();
      card.style.setProperty('--yaw', ((event.clientX - rect.left) / rect.width - 0.5) * 6 + 'deg');
      card.style.setProperty('--pitch', (0.5 - (event.clientY - rect.top) / rect.height) * 5 + 'deg');
      portrait.style.setProperty('--pan-x', (0.5 - (event.clientX - rect.left) / rect.width) * 18 + 'px');
      portrait.style.setProperty('--pan-y', (0.5 - (event.clientY - rect.top) / rect.height) * 12 + 'px');
    });
    portrait.addEventListener('pointerleave', () => {
      card.style.removeProperty('--yaw');
      card.style.removeProperty('--pitch');
      portrait.style.removeProperty('--pan-x');
      portrait.style.removeProperty('--pan-y');
    });
  });
})();

// Keep the ambient layer independent of the Three.js intro and video playback.
(() => {
  const layer = document.querySelector('.embers');
  if (!layer) return;
  const hero = layer.closest('.cinema-hero');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function populate() {
    layer.replaceChildren();
    if (reduced.matches) return;
    const count = matchMedia('(max-width:700px)').matches || navigator.connection?.saveData ? 10 : 26;
    for (let i = 0; i < count; i++) {
      const spark = document.createElement('i');
      spark.style.left = Math.random() * 97 + '%';
      spark.style.animationDuration = 5 + Math.random() * 7 + 's';
      spark.style.animationDelay = -Math.random() * 12 + 's';
      layer.append(spark);
    }
  }
  populate();
  reduced.addEventListener('change', populate);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      hero.classList.toggle('offscreen', !entry.isIntersecting);
    }).observe(hero);
  }
})();
