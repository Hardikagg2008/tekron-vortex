// One preference and one context for the intro and lobby.
export function setupSound() {
  const intro = document.querySelector('#intro-sound');
  const menu = document.querySelector('#menu-audio');
  const controls = [intro, menu].filter(Boolean);
  let enabled = true, context, noise;
  try { enabled = localStorage.getItem('vortex-muted') !== '1'; } catch {}
  const audio = {
    get activeContext() {
      return enabled && context?.state === 'running' ? context : null;
    },
    start,
    sync: null,
    dispose() {
      context?.removeEventListener('statechange', update);
      context?.close().catch(() => {});
    }
  };
  function update() {
    for (const button of controls) {
      button.setAttribute('aria-pressed', String(enabled));
      button.title = enabled ? 'Mute sound' : 'Enable sound';
    }
    audio.sync?.();
  }
  function start() {
    if (!enabled || audio.activeContext || !window.AudioContext) return;
    try {
      if (!context) {
        context = new AudioContext();
        context.addEventListener('statechange', update);
      }
      if (context.state !== 'running') return context.resume().catch(update);
    } catch { update(); }
  }
  for (const button of controls) {
    button.hidden = button === intro || !window.AudioContext;
    button.addEventListener('click', () => {
      enabled = button.getAttribute('aria-pressed') !== 'true';
      try { localStorage.setItem('vortex-muted', enabled ? '0' : '1'); } catch {}
      start();
      update();
    });
  }
  update();

  function clickSound(frequency, offset = 0) {
    if (!noise) {
      noise = context.createBuffer(1, Math.ceil(context.sampleRate * .08), context.sampleRate);
      const samples = noise.getChannelData(0);
      for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
    }
    const source = context.createBufferSource();
    const filter = context.createBiquadFilter();
    const gain = context.createGain();
    const start = context.currentTime + offset;
    source.buffer = noise;
    filter.type = 'bandpass';
    filter.frequency.value = frequency;
    gain.gain.setValueAtTime(.13, start);
    gain.gain.exponentialRampToValueAtTime(.0001, start + .07);
    source.connect(filter).connect(gain).connect(context.destination);
    source.start(start);
  }
  document.addEventListener('click', event => {
    const control = event.target.closest('a,button,summary');
    if (!control || !enabled || control.closest('#intro-dialog')) return;
    start();
    if (!context) return;
    if (control.matches('.portrait')) {
      clickSound(620);
      clickSound(1700, .055);
    } else if (control.matches('summary')) {
      clickSound(control.parentElement.open ? 700 : 2200);
    } else clickSound(1300);
  });
  return audio;
}
