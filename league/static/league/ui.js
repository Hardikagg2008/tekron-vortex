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

(() => {
  const cards = [...document.querySelectorAll('.formation')];
  function select(card) {
    for (const item of cards) {
      const active = item === card;
      item.classList.toggle('selected', active);
      item.querySelector('.portrait').setAttribute('aria-pressed', String(active));
      item.querySelector('.portrait span').textContent = active ? '✓ Selected' : 'Select';
    }
    const action = card.querySelector('[data-join]:not([hidden]),[data-full]:not([hidden])');
    if (action) {
      action.focus({preventScroll:true});
      action.scrollIntoView({block:'nearest'});
    }
  }
  cards.forEach(card => {
    card.querySelector('.portrait').addEventListener('click', () => select(card));
  });

  const sound = document.querySelector('#menu-audio');
  let audio;
  sound?.addEventListener('click', () => {
    if (!window.AudioContext) return;
    audio ??= new AudioContext();
    audio.resume();
    const on = sound.getAttribute('aria-pressed') !== 'true';
    sound.setAttribute('aria-pressed', String(on));
    sound.textContent = 'Menu sound · ' + (on ? 'On' : 'Off');
  });
  document.addEventListener('click', event => {
    if (!audio || sound.getAttribute('aria-pressed') !== 'true' ||
        !event.target.closest('a,button,summary') || event.target.closest('#intro-dialog')) return;
    const tone = audio.createOscillator(), gain = audio.createGain(), t = audio.currentTime;
    tone.frequency.setValueAtTime(850,t);
    tone.frequency.exponentialRampToValueAtTime(260,t+.06);
    gain.gain.setValueAtTime(.045,t);
    gain.gain.exponentialRampToValueAtTime(.0001,t+.08);
    tone.connect(gain).connect(audio.destination);
    tone.start(t);
    tone.stop(t+.08);
  });

  document.querySelectorAll('.roster').forEach(form => {
    function update() {
      const slots = [...form.querySelectorAll('fieldset')];
      const ids = slots.map(slot => slot.querySelector('[name^="uid"]').value);
      let count = 0;
      slots.forEach((slot,i) => {
        const uid = slot.querySelector('[name^="uid"]');
        const duplicate = ids[i] && ids.indexOf(ids[i]) !== i;
        uid.setCustomValidity(duplicate ? 'This UID is already on the roster.' : '');
        slot.classList.toggle('duplicate', !!duplicate);
        const complete = uid.validity.valid && slot.querySelector('input').validity.valid;
        slot.classList.toggle('complete', complete);
        if (complete) count++;
      });
      form.querySelector('output').textContent = count + ' / ' + slots.length + ' ready';
    }
    form.addEventListener('input',update);
    window.addEventListener('pageshow',update);
    update();
  });
})();
