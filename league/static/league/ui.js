(() => {
  document.documentElement.classList.add("js");
  document.querySelectorAll('.site-header nav a, .admin-nav a').forEach(link => {
    if (link.getAttribute('href') === location.pathname) link.setAttribute('aria-current','page');
  });
  const header = document.querySelector('.site-header');
  const accounts = [...document.querySelectorAll('.account-menu')];
  function closeAccounts(event) {
    for (const account of accounts) {
      if (account.open && !account.contains(event.target)) account.open = false;
    }
  }
  document.addEventListener('click', closeAccounts);
  document.addEventListener('focusin', closeAccounts);
  const compact = () => header?.classList.toggle('compact', window.scrollY > 60);
  compact();
  window.addEventListener('scroll', compact, {passive:true});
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
    const account = event.target.closest('.account-menu[open]');
    if (event.key === 'Escape' && account) {
      event.preventDefault();
      account.open = false;
      account.querySelector('summary').focus();
      return;
    }
    if (event.key === 'Tab' && toggle?.getAttribute('aria-expanded') === 'true') {
      const items = [...nav.querySelectorAll('a,button,summary')].filter(el => el.getClientRects().length);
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
  const password = document.querySelector('.login-panel input[name="password"]');
  if (password) {
    const wrapper = document.createElement('div');
    wrapper.className = 'password-field';
    const label = password.closest('label');
    password.id = 'player-password';
    label.htmlFor = password.id;
    label.after(wrapper);
    const show = document.createElement('button');
    show.type = 'button';
    show.textContent = 'Show';
    show.setAttribute('aria-controls', password.id);
    show.addEventListener('click', () => {
      const hidden = password.type === 'password';
      password.type = hidden ? 'text' : 'password';
      show.textContent = hidden ? 'Hide' : 'Show';
    });
    wrapper.append(password, show);
    const guide = document.querySelector('#password-guide');
    if (guide) {
      password.setAttribute('aria-describedby', guide.id);
      guide.setAttribute('aria-live', 'polite');
      const check = () => {
        const remaining = password.minLength - password.value.length;
        guide.classList.toggle('met', remaining <= 0);
        guide.textContent = remaining <= 0 ? 'Minimum length met.' :
          password.value ? remaining + ' more character' + (remaining === 1 ? '' : 's') + ' required.' : 'Use at least 12 characters.';
      };
      password.addEventListener('input', check);
      check();
    }
  }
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
  cards.forEach(card => {
    const portrait = card.querySelector('.portrait');
    card.addEventListener('click', event => {
      if (event.target.closest('a,button') || window.getSelection()?.toString()) return;
      card.querySelector('[data-join]:not([hidden]),[data-full]:not([hidden])')?.click();
    });
    const fine = matchMedia('(hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference)');
    portrait.addEventListener('pointermove', event => {
      if (!fine.matches) return;
      const rect = portrait.getBoundingClientRect();
      card.style.setProperty('--yaw', ((event.clientX - rect.left) / rect.width - .5) * 6 + 'deg');
      card.style.setProperty('--pitch', (.5 - (event.clientY - rect.top) / rect.height) * 5 + 'deg');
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

  document.querySelectorAll('.roster').forEach(form => {
    const slots = [...form.querySelectorAll('fieldset')];
    const preview = form.closest('.squad-builder')?.querySelector('.squad-poster');
    const names = preview?.querySelectorAll('[data-preview-player]');
    function update() {
      if (preview) {
        preview.querySelector('[data-preview-team]').textContent =
          form.elements.team.value.trim() || form.elements.name0.value.trim() || 'Your squad';
      }
      const ids = slots.map(slot => slot.querySelector('[name^="uid"]').value);
      let count = 0;
      slots.forEach((slot,i) => {
        const uid = slot.querySelector('[name^="uid"]');
        const duplicate = ids[i] && ids.indexOf(ids[i]) !== i;
        uid.setCustomValidity(duplicate ? 'This UID is already on the roster.' : '');
        slot.classList.toggle('duplicate', !!duplicate);
        const player = slot.querySelector('input');
        const complete = uid.validity.valid && player.validity.valid && !!player.value.trim();
        if (names?.[i]) {
          names[i].textContent = player.value.trim() || 'Open slot';
          names[i].parentElement.classList.toggle('ready', complete);
        }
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
      spark.style.left = (Math.random() * 97) + '%';
      spark.style.animationDuration = (5 + Math.random() * 7) + 's';
      spark.style.animationDelay = (-Math.random() * 12) + 's';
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

document.querySelectorAll('[data-copy-pass]').forEach(button => {
  if (!navigator.clipboard?.writeText) return;
  button.hidden = false;
  button.addEventListener('click', async () => {
    const feedback = button.nextElementSibling;
    try {
      await navigator.clipboard.writeText(button.dataset.copyPass);
      feedback.textContent = 'Copied';
    } catch { feedback.textContent = 'Copy unavailable'; }
  });
});

(() => {
  const viewer = document.querySelector('.photo-viewer');
  if (!viewer?.showModal) return;
  const photos = [...document.querySelectorAll('.season-photo')];
  const image = viewer.querySelector('img');
  let index;
  function show(position) {
    index = (position + photos.length) % photos.length;
    const selected = photos[index];
    image.src = selected.href;
    image.alt = selected.querySelector('img').alt;
    viewer.querySelector('span').textContent = (index+1) + ' / ' + photos.length + ' · ' + image.alt;
  }
  photos.forEach((link,i) => link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    show(i);
    viewer.showModal();
  }));
  viewer.querySelectorAll('[data-step]').forEach(button => {
    button.hidden = photos.length < 2;
    button.addEventListener('click', () => show(index + Number(button.dataset.step)));
  });
  let start;
  image.addEventListener('touchstart', event => {
    start = event.touches.length === 1 ? event.touches[0] : null;
  }, {passive:true});
  image.addEventListener('touchend', event => {
    if (!start || event.touches.length) return;
    const dx = event.changedTouches[0].clientX - start.clientX;
    const dy = event.changedTouches[0].clientY - start.clientY;
    start = null;
    if (Math.abs(dx) > 48 && Math.abs(dx) > 1.6*Math.abs(dy)) show(index + (dx < 0 ? 1 : -1));
  }, {passive:true});
  viewer.addEventListener('keydown', event => {
    if (event.key === 'ArrowRight') show(index + 1);
    if (event.key === 'ArrowLeft') show(index - 1);
  });
})();

if (/^#player-\d+$/.test(location.hash)) {
  const row = document.getElementById(location.hash.slice(1));
  const roster = row?.closest('.my-roster');
  if (roster) {
    roster.open = true;
    row.scrollIntoView({block:'center',behavior:'instant'});
  }
}
