import {QRCode, QRErrorCorrectLevel} from './vendor/qr.js';

const preview = document.querySelector('#card-preview');
const status = preview.querySelector('[role=status]');
const image = preview.querySelector('img');
const save = preview.querySelector('a');
let current = 0;

function clearPreview() {
  current++;
  save.removeAttribute('href');
  image.removeAttribute('src');
  save.hidden = image.hidden = true;
}
preview.addEventListener('close', clearPreview);

function drawCode(ctx, url) {
  const code = new QRCode(0, QRErrorCorrectLevel.M);
  code.addData(url);
  code.make();
  const n = code.getModuleCount();
  const unit = Math.floor(480 / (n + 8));
  const x = Math.floor((1080 - unit * n) / 2);
  const y = 1320 + Math.floor((480 - unit * n) / 2);
  ctx.fillStyle = '#fff';
  ctx.fillRect(300, 1320, 480, 480);
  ctx.fillStyle = '#000';
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (code.isDark(r, c)) ctx.fillRect(x + c * unit, y + r * unit, unit, unit);
    }
  }
}

// Wrap even unbroken names. Game handles may contain emoji and mixed scripts.
function nameBlock(ctx, text, top, height, maxSize) {
  const letters = Array.from(text);
  let rows, size = maxSize;
  do {
    ctx.font = '900 ' + size + 'px system-ui, sans-serif';
    rows = [''];
    for (const char of letters) {
      if (ctx.measureText(rows.at(-1) + char).width > 916) rows.push('');
      rows[rows.length - 1] += char;
    }
    if (rows.length * size * 1.14 <= height || size <= 16) break;
    size -= 2;
  } while (size > 0);
  ctx.fillStyle = '#fff9e9';
  rows.forEach((line, i) => ctx.fillText(line.trim(), 540,
    top + height / 2 + (i - (rows.length - 1) / 2) * size * 1.14, 916));
}

async function renderCard(tools, button) {
  const {team, game, art, id} = tools.dataset;
  const pass = button.dataset.pass;
  const color = getComputedStyle(tools).getPropertyValue('--game-color').trim() || '#ffc466';
  const canvas = document.createElement('canvas');
  canvas.width = 1080;
  canvas.height = 1920;
  const ctx = canvas.getContext('2d');
  const poster = new Image();
  poster.src = art;
  await Promise.allSettled([poster.decode(), document.fonts.load('90px "Tekron Display"')]);
  ctx.fillStyle = '#0d0d0e';
  ctx.fillRect(0, 0, 1080, 1920);
  if (poster.naturalWidth) {
    const h = pass ? 1020 : 1420;
    const scale = Math.max(1080 / poster.naturalWidth, h / poster.naturalHeight);
    const w = poster.naturalWidth * scale;
    ctx.drawImage(poster, (1080 - w) / 2, 0, w, poster.naturalHeight * scale);
    const shade = ctx.createLinearGradient(0, 0, 0, h);
    shade.addColorStop(0, '#080808df');
    shade.addColorStop(.36, '#08080818');
    shade.addColorStop(.65, '#0d0d0e95');
    shade.addColorStop(1, '#0d0d0e');
    ctx.fillStyle = shade;
    ctx.fillRect(0, 0, 1080, 1920);
  }
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  const title = (text, y, size, ink = color) => {
    ctx.fillStyle = ink;
    ctx.font = size + 'px "Tekron Display", sans-serif';
    ctx.fillText(text, 540, y, 920);
  };
  const label = (text, y, size = 34) => {
    ctx.font = 'bold ' + size + 'px monospace';
    ctx.fillStyle = '#fff9e9';
    ctx.fillText(text, 540, y, 920);
  };
  ctx.strokeStyle = color;
  ctx.lineWidth = 4;
  ctx.strokeRect(36, 36, 1008, 1848);
  label('V O R T E X   C L U B', 115);
  title('TEKRON 3.0', 224, 116, '#fff9e9');
  if (pass) {
    title(game.toUpperCase() + '  /  PLAYER PASS', 710, 60);
    nameBlock(ctx, button.textContent.trim(), 760, 210, 102);
    nameBlock(ctx, team, 975, 170, 62);
    label('29–31 JAN 2027   /   PUNE', 1190);
    label('TEAM  ' + id, 1260, 28);
    drawCode(ctx, new URL(pass, location.origin).href);
    label('PRIVATE   /   SHOW AT CHECK-IN', 1842, 26);
  } else if (button.hasAttribute('data-story')) {
    const face = tools.closest('.pass-face');
    const crest = face.querySelector('[data-crest]');
    const motto = face.querySelector('.squad-heading p')?.textContent || '';
    const nickname = tools.querySelector('.story-name input').value.trim();
    if (crest) {
      ctx.fillStyle = '#100f0ee6';
      ctx.fillRect(450,738,180,180);
      ctx.drawImage(crest,460,748,160,160);
    }
    label(game.toUpperCase() + '   /   SQUAD', 981, 36);
    nameBlock(ctx, team, 1025, 286, 130);
    if (nickname) nameBlock(ctx, nickname, 1320, 130, 70);
    if (motto) nameBlock(ctx, motto, 1460, 100, 38);
    title('SEE YOU IN THE ARENA', 1625, 70);
    label('29–31 JAN 2027   /   PUNE', 1720, 36);
  } else {
    title(game.toUpperCase(), 980, 82);
    nameBlock(ctx, team, 1050, 340, 134);
    title('HAS ENTERED', 1490, 104);
    title('THE ARENA', 1620, 130);
    label('29–31 JAN 2027   /   PUNE', 1770, 42);
  }
  return canvas.toDataURL('image/png');
}

for (const tools of document.querySelectorAll('.card-tools')) {
  tools.hidden = false;
  tools.addEventListener('click', async event => {
    const button = event.target.closest('[data-reveal],[data-pass],[data-story]');
    if (!button) return;
    clearPreview();
    const task = current;
    const pass = button.dataset.pass;
    preview.querySelector('h2').textContent = pass ? 'Player pass' : button.hasAttribute('data-story') ? 'Instagram Story' : 'Squad reveal';
    status.textContent = 'Preparing your card…';
    preview.showModal();
    try {
      const png = await renderCard(tools, button);
      if (task !== current || !preview.open) return;
      image.src = save.href = png;
      image.alt = pass ? 'Private pass for ' + button.textContent : tools.dataset.team + ' squad reveal';
      save.download = 'tekron-' + tools.dataset.game.replaceAll(' ', '-') +
        (pass ? '-pass-' + pass.split('/').pop() : '-story') + '.png';
      save.hidden = image.hidden = false;
      status.textContent = pass ? 'Private QR code · Show only to event staff.' : 'Instagram Story · 1080 × 1920';
    } catch {
      if (task === current) status.textContent = 'Could not create this card. Close and try again.';
    }
  });
}
