(() => {
  document.querySelector('[data-print]')?.addEventListener('click', () => window.print());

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

  for (const canvas of document.querySelectorAll('[data-crest]')) {
    const bytes = Uint8ClampedArray.from(atob(canvas.dataset.crest), ch => ch.charCodeAt(0));
    canvas.getContext('2d').putImageData(new ImageData(bytes,128,128),0,0);
  }
  for (const form of document.querySelectorAll('[data-branding]')) {
    const file = form.querySelector('[type=file]');
    const logo = form.querySelector('canvas');
    const save = form.querySelector('button');
    const status = form.querySelector('[role=status]');
    file.parentElement.hidden = false;
    file.addEventListener('change', async () => {
      const image = file.files[0];
      form.elements.pixels.value = '';
      logo.hidden = true;
      status.textContent = '';
      if (!image) return;
      file.disabled = save.disabled = true;
      try {
        if (!['image/png','image/jpeg','image/webp'].includes(image.type) || image.size > 4194304) throw new Error();
        const bitmap = await createImageBitmap(image);
        const ctx = logo.getContext('2d');
        const size = Math.min(bitmap.width, bitmap.height);
        ctx.clearRect(0,0,128,128);
        ctx.drawImage(bitmap,(bitmap.width-size)/2,(bitmap.height-size)/2,size,size,0,0,128,128);
        bitmap.close();
        const bytes = ctx.getImageData(0,0,128,128).data;
        let raw = '';
        for (let i=0;i<bytes.length;i+=4096) raw += String.fromCharCode(...bytes.subarray(i,i+4096));
        form.elements.pixels.value = btoa(raw);
        if (form.elements.remove) form.elements.remove.checked = false;
        logo.hidden = false;
      } catch {
        file.value = '';
        status.textContent = 'Choose a valid PNG, JPEG or WebP up to 4 MB.';
      } finally { file.disabled = save.disabled = false; }
    });
  }

  const slots = [...document.querySelectorAll('[data-kickoff]')];
  function tick() {
    const now = Date.now();
    for (const slot of slots) {
      const remaining = Math.ceil((Date.parse(slot.dataset.kickoff)-now)/1000);
      const past = now >= Date.parse(slot.dataset.finish);
      const clock = [Math.floor(remaining/3600)%24,Math.floor(remaining/60)%60,remaining%60]
        .map(n => String(n).padStart(2,'0')).join(':');
      slot.querySelector('span').textContent = past ? 'Past fixture' : remaining<=0 ? 'Scheduled now' :
        'Starts in ' + (remaining>=86400 ? Math.floor(remaining/86400)+'d ' : '') + clock;
      slot.querySelector('a').hidden = past;
      if (past && !slot.closest('[data-history]')) {
        const history = slot.closest('.fixture-hub').querySelector('[data-history]');
        history.hidden = false;
        history.querySelector('summary').after(slot);
      }
    }
  }
  if (slots.length) { tick(); setInterval(tick,1000); }

  const feed = document.querySelector('.live-feed');
  if (feed) {
    const privateNodes = document.querySelectorAll('[data-player-notice]');
    let busy = false, previous;
    async function refresh() {
      if (document.hidden || busy || !navigator.onLine) return;
      busy = true;
      try {
        const response = await fetch(privateNodes.length ? '/notices?player=1' : '/notices',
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
        for (const node of privateNodes) {
          const text = data.private[node.dataset.playerNotice] || '';
          node.querySelector('p').textContent = text;
          node.hidden = !text;
        }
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
