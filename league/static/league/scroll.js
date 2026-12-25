const cards = [...document.querySelectorAll('[data-event]')];
const sticky = document.querySelector('.mobile-join');
if (sticky && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver(([entry]) => {
    sticky.classList.toggle('visible', entry.boundingClientRect.bottom < 0);
  });
  observer.observe(document.querySelector('#showcase'));
}
async function refreshSlots() {
  if (document.hidden || !cards.length) return;
  try {
    const response = await fetch('/availability', {signal: AbortSignal.timeout(8000)});
    if (!response.ok) return;
    const slots = await response.json();
    for (const card of cards) {
      const left = slots[card.dataset.event];
      const meter = card.querySelector('progress');
      card.querySelector('[data-left]').textContent = left == null ? 'Closed' : left + (left === 1 ? ' slot left' : ' slots left');
      meter.hidden = left == null;
      if (left != null) meter.value = meter.max - left;
      card.querySelector('[data-join]').hidden = !left;
      const details = card.querySelector('[data-full]');
      details.hidden = !!left;
      details.textContent = (left == null ? 'Closed' : 'Full') + ' · View details ↗';
    }
  } catch { /* Retain the last server-rendered availability when offline. */ }
}
if (cards.length) {
  setInterval(refreshSlots, 30000);
  document.addEventListener('visibilitychange',refreshSlots);
}
