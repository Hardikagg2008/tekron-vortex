document.querySelectorAll('.squad-builder .roster').forEach(form => {
  const steps = [...form.querySelectorAll('[data-step]')];
  const last = steps.length - 1;
  const team = form.elements.team;
  const players = [...form.querySelectorAll('[data-player]')];
  const sub = players.at(-1);
  const poster = form.closest('.squad-builder').querySelector('.squad-poster');
  const slots = poster.querySelectorAll('[data-preview-player]');
  const back = form.querySelector('[data-back]');
  const skip = form.querySelector('[data-skip]');
  const next = form.querySelector('[data-next]');
  const submit = form.querySelector('[type=submit]');
  const review = form.querySelector('[data-review]');
  const fields = page => [...page.querySelectorAll('input:not([type=hidden])')];
  const filled = page => fields(page).some(input => input.value.trim());
  let current = 0;

  function update() {
    poster.querySelector('[data-preview-team]').textContent = team.value.trim() || 'Your squad';
    team.setCustomValidity(team.value.trim() ? '' : 'Enter a team name.');
    const seen = new Set();
    const hasSub = filled(sub);
    fields(sub).forEach(input => { input.required = hasSub; });
    players.forEach((page, i) => {
      const uid = page.querySelector('[name$="-uid"]');
      uid.setCustomValidity(uid.value && seen.has(uid.value) ? 'This UID is already on the team.' : '');
      seen.add(uid.value);
      const name = page.querySelector('[name$="-name"]').value.trim();
      slots[i].textContent = name || ['Captain', 'Player 2', 'Player 3', 'Player 4', 'Optional substitute'][i];
      const ready = filled(page) && fields(page).every(input => input.validity.valid && input.value.trim());
      slots[i].parentElement.classList.toggle('ready', Boolean(ready));
    });
    skip.hidden = steps[current] !== sub || hasSub;
    next.hidden = current === last || (steps[current] === sub && !hasSub);
  }

  function show(index, focus = true) {
    current = index;
    steps.forEach((page, i) => { page.hidden = i !== index; });
    form.querySelector('output').textContent = 'Step ' + (index + 1) + ' of ' + steps.length;
    form.querySelector('progress').value = index + 1;
    back.hidden = index === 0;
    submit.hidden = index !== last;
    update();
    if (index === last) {
      review.replaceChildren();
      steps.slice(0, last).forEach((page, i) => {
        const edit = document.createElement('button');
        edit.type = 'button';
        const values = fields(page).map(input => input.value.trim()).filter(Boolean);
        edit.textContent = page.querySelector('h2').textContent + ' · ' + (values.join(' · ') || 'Not included') + ' · Edit';
        edit.addEventListener('click', () => show(i));
        review.append(edit);
      });
    }
    if (focus) {
      steps[index].querySelector('h2').focus({preventScroll: true});
      form.scrollIntoView({block: 'start'});
    }
  }

  function validate(index) {
    const invalid = fields(steps[index]).find(input => !input.validity.valid);
    if (!invalid) return true;
    if (index !== current) show(index);
    invalid.reportValidity();
    return false;
  }
  function advance() {
    update();
    if (current < last && validate(current)) show(current + 1);
  }
  form.noValidate = true;
  form.querySelector('.wizard-meter').hidden = false;
  form.addEventListener('input', update);
  back.addEventListener('click', () => show(current - 1));
  next.addEventListener('click', advance);
  skip.addEventListener('click', advance);
  form.addEventListener('submit', event => {
    update();
    if (current < last) {
      event.preventDefault();
      advance();
      return;
    }
    for (let i = 0; i <= last; i++) {
      if (!validate(i)) {
        event.preventDefault();
        return;
      }
    }
  }, true);
  const errorStep = steps.findIndex(page => page.querySelector('.errorlist'));
  show(errorStep >= 0 ? errorStep : (team.value && filled(players[3]) ? last : 0), false);
});
