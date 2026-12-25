(() => {
  document.documentElement.classList.add("js");
  document.querySelectorAll('.site-header nav a, .admin-nav a').forEach(link => {
    if (link.getAttribute('href') === location.pathname) link.setAttribute('aria-current','page');
  });
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.querySelector('#site-nav');
  toggle?.addEventListener('click', () => {
    const open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('open', open);
    if (open) nav.querySelector('.drawer-close')?.focus();
    else toggle.focus();
  });
  document.querySelector('.drawer-close')?.addEventListener('click', () => { toggle.click(); toggle.focus(); });
  document.addEventListener('keydown', event => {
    if (event.key === 'Tab' && toggle?.getAttribute('aria-expanded') === 'true') {
      const items = [...nav.querySelectorAll('a,button')].filter(el => el.getClientRects().length);
      if (event.shiftKey && document.activeElement === items[0]) { event.preventDefault(); items.at(-1)?.focus(); }
      else if (!event.shiftKey && document.activeElement === items.at(-1)) { event.preventDefault(); items[0]?.focus(); }
    }
    if (event.key === 'Escape' && toggle?.getAttribute('aria-expanded') === 'true') {
      toggle.click(); toggle.focus();
    }
  });
  nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    if (toggle?.getAttribute('aria-expanded') === 'true') toggle.click();
  }));
  const desktop = matchMedia('(min-width: 851px)');
  desktop.addEventListener('change', () => {
    if (desktop.matches && toggle?.getAttribute('aria-expanded') === 'true') toggle.click();
  });
  const timer = document.querySelector('[data-start]');
  if (timer) {
    const tick = () => {
      const remaining = Math.max(0, new Date(timer.dataset.start).getTime() - Date.now());
      if (!Number.isFinite(remaining)) return;
      const seconds = Math.floor(remaining / 1000);
      const display = timer.querySelector('.timer');
      if (!remaining) { display.textContent = 'Starting now'; return; }
      const values = [Math.floor(seconds/86400),Math.floor(seconds/3600)%24,Math.floor(seconds/60)%60,seconds%60];
      if (!display.children.length) {
        display.replaceChildren(...['d','h','m','s'].map(unit=>{
          const part=document.createElement('span');
          part.dataset.unit=unit;
          return part;
        }));
      }
      values.forEach((v,i)=>display.children[i].textContent=String(v).padStart(2,'0')+display.children[i].dataset.unit);
    };
    tick();
    const interval = setInterval(tick, 1000);
    window.addEventListener('pagehide', event => { if (!event.persisted) clearInterval(interval); });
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
