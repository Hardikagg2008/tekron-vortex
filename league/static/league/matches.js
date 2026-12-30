const boards = document.querySelector('#boards');
if (boards) {
  const status = document.querySelector('#board-status');
  function filter(bracket) {
    const query = bracket.querySelector('input')?.value.trim().toLowerCase() || '';
    let found = false;
    for (const stage of bracket.querySelectorAll('.bracket-stage')) {
      const stageMatch = stage.querySelector('h4').textContent.toLowerCase().includes(query);
      for (const match of stage.querySelectorAll('details')) {
        match.hidden = !stageMatch && !match.textContent.toLowerCase().includes(query);
        if (!match.hidden) found = true;
      }
    }
    bracket.querySelector('[role=status]').hidden = !query || found;
  }
  function restoreBrackets(previous) {
    for (const bracket of boards.querySelectorAll('.bracket')) {
      const input = bracket.querySelector('input');
      if (!input) continue;
      input.closest('label').hidden = false;
      const saved = previous.get(bracket.closest('article').id);
      if (!saved) continue;
      input.value = saved.query;
      bracket.querySelector('.bracket-track').scrollLeft = saved.left;
      for (const detail of bracket.querySelectorAll('details')) {
        detail.open = saved.expanded.has(fixtureName(detail));
      }
      filter(bracket);
    }
  }
  function fixtureName(detail) {
    return JSON.stringify([detail.parentElement.querySelector('h4').textContent, detail.querySelector('summary').textContent]);
  }
  boards.addEventListener('input', event => {
    if (event.target.matches('.bracket input')) filter(event.target.closest('.bracket'));
  });
  let lastMarkup = boards.innerHTML.trim();
  restoreBrackets(new Map());
  let pending = false;
  async function update() {
    if (document.hidden || pending) return;
    pending = true;
    try {
      const response = await fetch('/matches?fragment=1', {signal: AbortSignal.timeout(10000)});
      if (!response.ok || response.redirected) throw new Error();
      const html = await response.text();
      const template = document.createElement('template');
      template.innerHTML = html;
      if (lastMarkup !== template.innerHTML.trim() && !boards.contains(document.activeElement)) {
        const previous = new Map();
        for (const bracket of boards.querySelectorAll('.bracket')) {
          previous.set(bracket.closest('article').id, {
            query: bracket.querySelector('input')?.value || '',
            left: bracket.querySelector('.bracket-track').scrollLeft,
            expanded: new Set([...bracket.querySelectorAll('details[open]')].map(fixtureName))
          });
        }
        lastMarkup = template.innerHTML.trim();
        boards.replaceChildren(template.content);
        restoreBrackets(previous);
      }
      status.textContent = 'Updates every 30 seconds';
    } catch {
      status.textContent = 'Updates delayed · Retrying automatically';
    } finally {
      pending = false;
    }
  }
  setInterval(update, 30000);
  document.addEventListener('visibilitychange', update);
}
