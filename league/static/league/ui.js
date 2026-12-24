(() => {
  document.documentElement.classList.add("js");
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.querySelector('#site-nav');
  toggle?.addEventListener('click', () => {
    const open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('open', open);
  });
  const timer = document.querySelector('[data-start]');
  if (timer) {
    const tick = () => {
      const remaining = Math.max(0, new Date(timer.dataset.start).getTime() - Date.now());
      if (!Number.isFinite(remaining)) return;
      const seconds = Math.floor(remaining / 1000);
      timer.querySelector('.timer').textContent = remaining ? Math.floor(seconds / 86400) + 'd ' + String(Math.floor(seconds / 3600) % 24).padStart(2,'0') + 'h ' + String(Math.floor(seconds / 60) % 60).padStart(2,'0') + 'm' : 'Starting now';
    };
    tick(); setInterval(tick, 1000);
  }
  document.querySelectorAll('form[method="post"]').forEach(form => {
    form.addEventListener('submit', event => {
      if (form.dataset.submitting) { event.preventDefault(); return; }
      form.dataset.submitting = '1';
      form.querySelectorAll('button:not([type="button"])').forEach(button => { button.disabled = true; });
    });
  });
  window.addEventListener('pageshow', () => document.querySelectorAll('form[data-submitting]').forEach(form => {
    delete form.dataset.submitting;
    form.querySelectorAll('button:disabled').forEach(button => { button.disabled = false; });
  }));
})();
