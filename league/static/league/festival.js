(() => {
  const motion = matchMedia('(prefers-reduced-motion: no-preference)');
  function reveal(node, delay = 0) {
    if (!motion.matches || !node.animate || node.matches(':focus-within')) return;
    node.animate([{opacity:.25, translate:'0 14px'}, {opacity:1, translate:'0 0'}],
      {duration:460, delay, easing:'cubic-bezier(.18,.72,.22,1)', fill:'backwards'});
  }

  // Keep every date visible until its controls have been wired up.
  document.querySelectorAll('.event-plan').forEach(plan => {
    const track = plan.querySelector('.date-track');
    const buttons = [...track.querySelectorAll('button')];
    const panels = buttons.map(button => document.getElementById(button.getAttribute('aria-controls')));
    function select(index) {
      buttons.forEach((button, i) => {
        button.setAttribute('aria-pressed', String(i === index));
        panels[i].hidden = i !== index;
      });
      if (plan.open) reveal(panels[index]);
    }
    buttons.forEach((button, i) => {
      button.addEventListener('click', () => select(i));
      button.addEventListener('keydown', event => {
        const next = {ArrowRight:(i+1)%buttons.length, ArrowLeft:(i+buttons.length-1)%buttons.length,
          Home:0, End:buttons.length-1}[event.key];
        if (!Number.isInteger(next)) return;
        event.preventDefault();
        buttons[next].focus();
        select(next);
      });
    });
    const upcoming = panels.findIndex(panel => [...panel.querySelectorAll('.match-slot')]
      .some(slot => Date.parse(slot.dataset.endTime) > Date.now()));
    const first = panels.findIndex(panel => panel.querySelector('.match-slot'));
    select(upcoming >= 0 ? upcoming : Math.max(0, first));
    track.hidden = false;
    plan.classList.add('interactive');
    plan.addEventListener('toggle', () => {
      if (plan.open) reveal(plan.querySelector('.plan-body'));
    });
  });

  const matches = document.querySelectorAll('.match-slot');
  function updateTimes() {
    const now = Date.now();
    for (const slot of matches) {
      const past = now >= Date.parse(slot.dataset.endTime);
      const status = past ? 'Past' : now < Date.parse(slot.dataset.startTime) ? 'Upcoming' : 'Scheduled now';
      const label = slot.querySelector('.match-status');
      if (label.textContent !== status) label.textContent = status;
      slot.querySelector('a').hidden = past;
    }
  }
  if (matches.length) {
    updateTimes();
    setInterval(updateTimes, 30000);
    document.addEventListener('visibilitychange', updateTimes);
  }

  if ('IntersectionObserver' in window && motion.matches) {
    const observer = new IntersectionObserver(entries => {
      let delay = 0;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        if (entry.boundingClientRect.top < 60) continue;
        reveal(entry.target, delay);
        delay = Math.min(delay + 65, 195);
      }
    }, {rootMargin:'0px 0px -4% 0px'});
    document.querySelectorAll('.zone > h2,.lineup .formation,.game-schedule > details,.partner-wall,.rule-grid article,.editorial-section,.scoreboard,.squad-pass,.season-grid article').forEach(node => observer.observe(node));
  }

  const home = document.querySelector('.cinema-home');
  if (!home) return;
  const links = [...document.querySelectorAll('#site-nav > a[href^="/#"]')];
  const sections = links.map(link => document.getElementById(link.hash.slice(1)));
  let frame = 0;
  function highlight() {
    frame = 0;
    const line = Math.min(innerHeight * .32, 260);
    links.forEach((link, index) => {
      const box = sections[index]?.getBoundingClientRect();
      const current = box && box.top <= line && box.bottom > line;
      if (current) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(highlight);
  }
  window.addEventListener('scroll', schedule, {passive:true});
  window.addEventListener('resize', schedule);
  window.addEventListener('pageshow', schedule);
  schedule();
})();
