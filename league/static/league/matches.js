const boards = document.querySelector('#boards');
if (boards) {
  const status = document.querySelector('#board-status');
  let pending = false;
  async function update() {
    if (document.hidden || pending) return;
    pending = true;
    try {
      const response = await fetch('/matches?fragment=1', {signal: AbortSignal.timeout(10000)});
      if (!response.ok || response.redirected) throw new Error();
      const html = await response.text();
      const template = document.createElement('template');
      template.innerHTML = html;
      if (!boards.contains(document.activeElement)) {
        if (boards.innerHTML !== template.innerHTML) boards.replaceChildren(template.content);
      }
      status.textContent = 'Updates every 30 seconds';
    } catch {
      status.textContent = 'Updates delayed · Retrying automatically';
    } finally {
      pending = false;
    }
  }
  setInterval(update, 30000);
  document.addEventListener('visibilitychange', update);
}

const deadlines = document.querySelectorAll('[data-deadline]');
function tick() {
  for (const label of deadlines) {
    const seconds = Math.ceil((Date.parse(label.dataset.deadline) - Date.now()) / 1000);
    if (seconds <= 0) {
      label.textContent = 'Registration closed';
      const card = label.closest('[data-event]');
      if (card) {
        card.querySelector('[data-join]').hidden = true;
        card.querySelector('[data-full]').hidden = false;
        card.querySelector('[data-full]').textContent = 'View details ↗';
        card.querySelector('[data-left]').textContent = 'Closed';
        card.querySelector('progress').hidden = true;
      }
      const banner = label.closest('.event-banner');
      if (banner) {
        banner.querySelector('a.accent')?.setAttribute('hidden', '');
        document.querySelector('[data-capacity]').textContent = 'Closed';
      }
      continue;
    }
    const clock = [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60];
    label.textContent = Math.floor(seconds / 86400) + 'd ' + clock.map(n => String(n).padStart(2,'0')).join(':') + ' left';
  }
}
if (deadlines.length) {
  tick();
  setInterval(tick, 1000);
}
