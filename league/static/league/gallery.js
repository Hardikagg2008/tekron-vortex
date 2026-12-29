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
    viewer.querySelector('span').textContent = index + 1 + ' / ' + photos.length + ' · ' + image.alt;
  }
  photos.forEach((link, i) =>
    link.addEventListener('click', (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      show(i);
      viewer.showModal();
    }),
  );
  viewer.querySelectorAll('[data-step]').forEach((button) => {
    button.hidden = photos.length < 2;
    button.addEventListener('click', () => show(index + Number(button.dataset.step)));
  });
  let start;
  image.addEventListener(
    'touchstart',
    (event) => {
      start = event.touches.length === 1 ? event.touches[0] : null;
    },
    { passive: true },
  );
  image.addEventListener(
    'touchend',
    (event) => {
      if (!start || event.touches.length) return;
      const dx = event.changedTouches[0].clientX - start.clientX;
      const dy = event.changedTouches[0].clientY - start.clientY;
      start = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > 1.6 * Math.abs(dy)) show(index + (dx < 0 ? 1 : -1));
    },
    { passive: true },
  );
  viewer.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowRight') show(index + 1);
    if (event.key === 'ArrowLeft') show(index - 1);
  });
})();
