document.querySelectorAll('[data-copy-pass]').forEach((button) => {
  if (!navigator.clipboard?.writeText) return;
  button.hidden = false;
  button.addEventListener('click', async () => {
    const feedback = button.nextElementSibling;
    try {
      await navigator.clipboard.writeText(button.dataset.copyPass);
      feedback.textContent = 'Copied';
    } catch {
      feedback.textContent = 'Copy unavailable';
    }
  });
});

if (/^#player-\d+$/.test(location.hash)) {
  const row = document.getElementById(location.hash.slice(1));
  const roster = row?.closest('.my-roster');
  if (roster) {
    roster.open = true;
    row.scrollIntoView({ block: 'center', behavior: 'instant' });
  }
}
