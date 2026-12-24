(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const sections = [...document.querySelectorAll('[data-reveal]')];
  const links = [...document.querySelectorAll('.scene-rail a')];
  const hero = document.querySelector('.cinema-hero');
  if (!hero || !('IntersectionObserver' in window)) return;
  if (!reduced.matches) document.documentElement.classList.add('motion-ready');
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('in-view');
        links.forEach(link => {
          const active = link.hash === '#' + entry.target.id;
          link.classList.toggle('active', active);
          if (active) link.setAttribute('aria-current','location');
          else link.removeAttribute('aria-current');
        });
      }
    });
  }, {rootMargin:'-25% 0px -40% 0px'});
  [hero, ...sections].forEach(section => observer.observe(section));
  let raf = 0;
  const onScroll = () => {
    if (reduced.matches || raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      if (scrollY < hero.offsetHeight) hero.style.setProperty('--drift', Math.min(35,scrollY * .08) + 'px');
    });
  };
  window.addEventListener('scroll',onScroll,{passive:true});
  window.addEventListener('pagehide',event => {
    if (event.persisted) return;
    observer.disconnect();window.removeEventListener('scroll',onScroll);cancelAnimationFrame(raf);
  });
})();
