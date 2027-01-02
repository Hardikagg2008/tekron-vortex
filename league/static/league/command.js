(() => {
  const games = ['bgmi', 'free-fire', 'real-cricket'];
  function theme(game, remember = false) {
    if (!games.includes(game)) return;
    document.documentElement.dataset.theme = game;
    if (remember) {
      try { localStorage.setItem('tekron-theme', game); } catch {}
    }
  }
  let selected;
  try { selected = localStorage.getItem('tekron-theme'); } catch {}
  const active = games.find(game => document.body.classList.contains(game) ||
    location.pathname.startsWith('/register/' + game));
  theme(active || selected || 'bgmi');
  document.querySelectorAll('.scene-selector [data-game]').forEach(button => {
    button.addEventListener('click', () => theme(button.dataset.game, true));
  });

  const feed = document.querySelector('.live-feed');
  if (feed) {
    let busy = false, previous;
    async function refresh() {
      if (document.hidden || busy || !navigator.onLine) return;
      busy = true;
      try {
        const response = await fetch('/notices',
          {cache:'no-store', signal:AbortSignal.timeout(10000)});
        if (!response.ok) return;
        const data = await response.json();
        const next = JSON.stringify(data);
        if (next === previous) return;
        previous = next;
        feed.replaceChildren(...data.public.map(item => {
          const row = document.createElement('p');
          const label = document.createElement('strong');
          label.textContent = item.name;
          row.append(label, document.createTextNode(item.public_notice));
          return row;
        }));
        feed.hidden = !data.public.length;
      } catch { /* Keep the last received message until the next poll. */ }
      finally { busy = false; }
    }
    if (!feed.hasAttribute('data-prefilled')) refresh();
    setInterval(refresh,30000);
    document.addEventListener('visibilitychange',refresh);
    window.addEventListener('online',refresh);
  }

  const install = document.querySelector('[data-install]');
  if (install) {
    window.addEventListener('beforeinstallprompt', event => {
      event.preventDefault();
      install.hidden = false;
      install.onclick = () => { install.hidden = true; event.prompt(); };
    });
    window.addEventListener('appinstalled', () => { install.hidden = true; });
  }
  if ('serviceWorker' in navigator && window.isSecureContext) {
    navigator.serviceWorker.register('/worker.js').catch(() => {});
  }
})();
