(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const sections = [...document.querySelectorAll('[data-reveal]')];
  const links = [...document.querySelectorAll('.scene-rail a')];
  const hero = document.querySelector('.cinema-hero');
  if (!hero || !('IntersectionObserver' in window)) return;
  const visible = new Set();
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) visible.add(entry.target);
      else visible.delete(entry.target);
      if (!entry.isIntersecting) return;
      entry.target.classList.add('in-view');
      links.forEach(link => {
        const active = link.hash === '#' + entry.target.id;
        link.classList.toggle('active', active);
        if (active) link.setAttribute('aria-current','location');
        else link.removeAttribute('aria-current');
      });
    });
    schedule();
  }, {rootMargin:'-15% 0px -15% 0px'});
  let raf = 0;
  function schedule() {
    if (reduced.matches || raf || document.hidden) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      // Read all positions before writing styles.
      const offsets = [...visible].map(section => {
        const rect = section.getBoundingClientRect();
        const depth = Math.max(-1, Math.min(1, (rect.top + rect.height/2 - innerHeight/2) / innerHeight));
        return [section, depth];
      });
      offsets.forEach(([section,depth]) => {
        section.style.setProperty('--parallax', (depth * 28).toFixed(1) + 'px');
        section.style.setProperty('--art-scale', String(1 + Math.abs(depth)*.025));
      });
    });
  }
  const motion = () => {
    document.documentElement.classList.toggle('motion-ready', !reduced.matches);
    if (reduced.matches) {
      cancelAnimationFrame(raf); raf = 0;
      [hero,...sections].forEach(section => {
        section.style.removeProperty('--parallax'); section.style.removeProperty('--art-scale');
      });
    } else schedule();
  };
  [hero, ...sections].forEach(section => observer.observe(section));
  motion();
  window.addEventListener('scroll',schedule,{passive:true});
  window.addEventListener('resize',schedule,{passive:true});
  document.addEventListener('visibilitychange',schedule);
  reduced.addEventListener('change',motion);
  window.addEventListener('pagehide',event => {
    if (event.persisted) return;
    observer.disconnect();window.removeEventListener('scroll',schedule);
    window.removeEventListener('resize',schedule);document.removeEventListener('visibilitychange',schedule);
    reduced.removeEventListener('change',motion);cancelAnimationFrame(raf);
  });
})();
