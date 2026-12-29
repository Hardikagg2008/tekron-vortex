document.querySelectorAll('.roster').forEach((form) => {
  const slots = [...form.querySelectorAll('fieldset')];
  const preview = form.closest('.squad-builder')?.querySelector('.squad-poster');
  const names = preview?.querySelectorAll('[data-preview-player]');
  function update() {
    if (preview) {
      preview.querySelector('[data-preview-team]').textContent =
        form.elements.team.value.trim() || form.elements.name0.value.trim() || 'Your squad';
    }
    const ids = slots.map((slot) => slot.querySelector('[name^="uid"]').value);
    let count = 0;
    slots.forEach((slot, i) => {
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
  form.addEventListener('input', update);
  window.addEventListener('pageshow', update);
  update();
});
