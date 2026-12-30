(() => {
  const windows = [...document.querySelectorAll('[data-window]')];
  if (!windows.length) return;
  const ist = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric',
    hour: 'numeric', minute: '2-digit', hour12: true
  });
  const format = date => ist.format(new Date(date)) + ' IST';
  let timer;
  async function refresh() {
    if (document.hidden) return;
    clearTimeout(timer);
    let next = 20000;
    try {
      const response = await fetch('/availability?states=1', {signal: AbortSignal.timeout(8000)});
      if (!response.ok) return;
      const states = await response.json();
      for (const panel of windows) {
        const id = panel.dataset.window;
        const state = states[id];
        if (!state) continue;
        const open = state.status === 'Open';
        const opening = state.status === 'Opening soon';
        const boundary = Date.parse(opening ? state.opening : state.deadline) - Date.now();
        if (boundary > 0) next = Math.min(next, boundary + 200);
        panel.querySelector('[data-status]').textContent = 'Registration · ' + state.status;
        panel.querySelector('[data-dates]').textContent =
          (opening ? 'Opens ' + format(state.opening) + ' · ' : '') + 'Deadline ' + format(state.deadline);
        const clock = panel.querySelector('[data-deadline]');
        if (clock) clock.dataset.deadline = open ? state.deadline : '';
        const link = document.querySelector('[data-join="' + id + '"]');
        if (link) {
          link.hidden = !open;
          if (open) link.href = link.dataset.url;
          else link.removeAttribute('href');
        }
        const card = panel.closest('[data-event], .event-page');
        const left = card?.querySelector('[data-left], [data-capacity]');
        if (left) left.textContent = state.slots;
        const meter = card?.querySelector('progress');
        if (meter) {
          meter.hidden = !state.limit;
          meter.max = state.limit || 1;
          meter.value = state.allocated;
        }
        const form = panel.closest('.squad-entry')?.querySelector('form');
        if (form && !form.dataset.submitting) form.querySelector('[type=submit]').disabled = !open;
      }
    } catch {
      // Preserve the server-rendered state offline. POST always rechecks under lock.
    } finally {
      timer = setTimeout(refresh, next);
    }
  }
  function tick() {
    for (const label of document.querySelectorAll('[data-deadline]')) {
      const seconds = Math.ceil((Date.parse(label.dataset.deadline) - Date.now()) / 1000);
      const parts = [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60];
      label.textContent = seconds > 0 ? Math.floor(seconds / 86400) + 'd ' +
        parts.map(n => String(n).padStart(2, '0')).join(':') + ' left' : '';
    }
  }
  document.addEventListener('visibilitychange', refresh);
  window.addEventListener('pageshow', refresh);
  tick();
  setInterval(tick, 1000);
})();
