const lines = JSON.parse(document.getElementById('trial-data').textContent);
const next = document.getElementById('trial-next');
const previous = document.getElementById('trial-previous');
const portrait = document.getElementById('trial-portrait');
const portraits = {judge: portrait.dataset.judgeSrc, prosecutor: portrait.dataset.prosecutorSrc, defense: portrait.dataset.defenseSrc};
const nextArrow = next.querySelector('svg');
const resultLabel = document.createElement('span');
resultLabel.textContent = '결과지 보기';
const dialogue = document.getElementById('trial-dialogue');
const speech = document.querySelector('.trial-speech');
const controls = document.querySelector('.trial-controls');
let position = 0;

function dialogueTextRects(root = speech) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const rects = [];
  while (walker.nextNode()) {
    if (!walker.currentNode.textContent.trim()) continue;
    const range = document.createRange();
    range.selectNodeContents(walker.currentNode);
    rects.push(...range.getClientRects());
  }
  return rects;
}

function centerDialogue() {
  const paragraph = document.getElementById('trial-text');
  paragraph.querySelector('[data-dialogue-wrap]')?.remove();
  paragraph.style.blockSize = '';
  paragraph.style.display = '';
  speech.style.translate = 'none';
  portrait.style.translate = 'none';
  const box = dialogue.getBoundingClientRect();
  const center = (box.top + box.bottom) / 2;
  const buttons = controls.getBoundingClientRect();
  let offset = 0;
  function centerText() {
    const rects = dialogueTextRects();
    offset += center - (Math.min(...rects.map(r => r.top)) + Math.max(...rects.map(r => r.bottom))) / 2;
    speech.style.translate = `0 ${offset}px`;
  }
  centerText();
  const overlapsControls = () => dialogueTextRects().some(r =>
    r.right > buttons.left - 8 && r.left < buttons.right + 8 && r.bottom > buttons.top - 8);
  if (overlapsControls()) {
    // Wrap only the lines beside the controls; retain the original layout height.
    const original = paragraph.getBoundingClientRect();
    paragraph.style.blockSize = `${original.height}px`;
    paragraph.style.display = 'flow-root';
    const wrap = document.createElement('span');
    wrap.dataset.dialogueWrap = '';
    wrap.setAttribute('aria-hidden', 'true');
    wrap.style.cssFloat = 'right';
    wrap.style.pointerEvents = 'none';
    wrap.style.inlineSize = `${Math.max(0, original.right - buttons.left + 8)}px`;
    paragraph.prepend(wrap);
    for (let pass = 0; pass < 8; pass++) {
      centerText();
      const bounds = paragraph.getBoundingClientRect();
      const bottom = Math.max(...dialogueTextRects(paragraph).map(r => r.bottom));
      const height = Math.max(original.height, bottom - bounds.top);
      wrap.style.blockSize = `${height}px`;
      wrap.style.shapeOutside = `inset(${Math.max(0, Math.min(height, buttons.top - 8 - bounds.top))}px 0 0 0)`;
    }
    centerText();
  }
  const image = portrait.getBoundingClientRect();
  portrait.style.translate = `0 ${center - (image.top + image.bottom) / 2}px`;
}

function renderLine() {
  const line = lines[position];
  portrait.src = portraits[line.speaker];
  document.getElementById('trial-speaker').textContent = line.name;
  document.getElementById('trial-text').textContent = line.text;
  previous.disabled = position === 0;
  next.disabled = false;
  const finalLine = position === lines.length - 1;
  next.replaceChildren(finalLine ? resultLabel : nextArrow);
  next.setAttribute('aria-label', finalLine ? '결과지 보기' : '다음 대사');
  if (finalLine) next.removeAttribute('aria-keyshortcuts');
  else next.setAttribute('aria-keyshortcuts', 'Space');
  centerDialogue();
}

next.addEventListener('click', () => {
  if (position === lines.length - 1) {
    next.disabled = true;
    document.getElementById('trial-completion').requestSubmit();
  } else {
    position += 1;
    renderLine();
  }
});
previous.addEventListener('click', () => {
  position -= 1;
  renderLine();
});
renderLine();

// Scene shortcuts leave native controls and text editing alone.
let armedKey = null;
function shortcutAvailable(event) {
  return ['Space','ArrowLeft'].includes(event.code) && !event.isComposing && !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey &&
    !event.target.closest('input,textarea,select,button,a,[contenteditable]:not([contenteditable="false"]),summary,[role="button"],[role="textbox"],[role="combobox"],[role="slider"],[role="checkbox"],[role="radio"]') &&
    !document.querySelector('dialog[open],.account-toggle[aria-expanded="true"]') && !next.disabled;
}
function finalSpace(event) {
  const button = event.target.closest('button');
  return event.code === 'Space' && position === lines.length - 1 && !event.isComposing &&
    !event.altKey && !event.ctrlKey && !event.metaKey &&
    !event.target.closest('input,textarea,select,a,[contenteditable]:not([contenteditable="false"])') &&
    (!button || button === next || button === previous);
}

document.addEventListener('keydown', event => {
  if (finalSpace(event)) { event.preventDefault(); armedKey = null; return; }
  if (!shortcutAvailable(event)) return;
  event.preventDefault();
  if (!event.repeat) armedKey = event.code;
});
document.addEventListener('keyup', event => {
  if (finalSpace(event)) { event.preventDefault(); armedKey = null; return; }
  const activate = armedKey === event.code && shortcutAvailable(event);
  armedKey = null;
  if (activate) { event.preventDefault(); (event.code === 'ArrowLeft' ? previous : next).click(); }
});
window.addEventListener('blur', () => { armedKey = null; });

window.addEventListener('resize', () => requestAnimationFrame(centerDialogue));
