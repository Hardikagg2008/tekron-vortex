(() => {
  document.documentElement.classList.add('js');
  document.querySelectorAll('.site-header nav a, .admin-nav a').forEach((link) => {
    if (link.getAttribute('href') === location.pathname) link.setAttribute('aria-current', 'page');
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
  window.addEventListener('scroll', compact, { passive: true });
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.querySelector('#site-nav');
  toggle?.addEventListener('click', () => {
    const open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('open', open);
    if (open) nav.querySelector('.drawer-close')?.focus();
    else toggle.focus();
  });
  document.querySelector('.drawer-close')?.addEventListener('click', () => {
    toggle.click();
    toggle.focus();
  });
  document.addEventListener('keydown', (event) => {
    const account = event.target.closest('.account-menu[open]');
    if (event.key === 'Escape' && account) {
      event.preventDefault();
      account.open = false;
      account.querySelector('summary').focus();
      return;
    }
    if (event.key === 'Tab' && toggle?.getAttribute('aria-expanded') === 'true') {
      const items = [...nav.querySelectorAll('a,button,summary')].filter((el) => el.getClientRects().length);
      if (event.shiftKey && document.activeElement === items[0]) {
        event.preventDefault();
        items.at(-1)?.focus();
      } else if (!event.shiftKey && document.activeElement === items.at(-1)) {
        event.preventDefault();
        items[0]?.focus();
      }
    }
    if (event.key === 'Escape' && toggle?.getAttribute('aria-expanded') === 'true') {
      toggle.click();
      toggle.focus();
    }
  });
  nav?.querySelectorAll('a').forEach((link) =>
    link.addEventListener('click', () => {
      if (toggle?.getAttribute('aria-expanded') === 'true') toggle.click();
    }),
  );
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
        guide.textContent =
          remaining <= 0
            ? 'Minimum length met.'
            : password.value
              ? remaining + ' more character' + (remaining === 1 ? '' : 's') + ' required.'
              : 'Use at least 12 characters.';
      };
      password.addEventListener('input', check);
      check();
    }
  }
  document.querySelectorAll('form[method="post"]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (event.defaultPrevented) return;
      if (form.dataset.submitting || (form.dataset.confirm && !window.confirm(form.dataset.confirm))) {
        event.preventDefault();
        return;
      }
      form.dataset.submitting = '1';
      form.querySelectorAll('button:not([type="button"])').forEach((button) => {
        button.disabled = true;
      });
    });
  });
  window.addEventListener('pageshow', () =>
    document.querySelectorAll('form[data-submitting]').forEach((form) => {
      delete form.dataset.submitting;
      form.querySelectorAll('button:disabled').forEach((button) => {
        button.disabled = false;
      });
    }),
  );
})();
