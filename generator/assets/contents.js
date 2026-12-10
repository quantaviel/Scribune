const narrow = window.matchMedia('(max-width: 700px)');
const contents = document.querySelector('[data-contents]');
function fitContents() {
  if (contents) contents.open = !narrow.matches;
}
fitContents();
narrow.addEventListener('change', fitContents);

for (const table of document.querySelectorAll('[data-article] table')) {
  const wrapper = document.createElement('div');
  wrapper.className = 'table-scroll';
  table.before(wrapper);
  wrapper.append(table);
}

for (const code of document.querySelectorAll('[data-article] pre > code')) {
  const pre = code.parentElement;
  const wrapper = document.createElement('div');
  wrapper.className = 'code-block';
  const button = document.createElement('button');
  button.className = 'copy-code';
  button.type = 'button';
  button.textContent = uiText('copy');
  button.setAttribute('aria-label', uiText('copy_code'));
  button.setAttribute('aria-live', 'polite');
  pre.before(wrapper);
  wrapper.append(button, pre);
  let reset;
  button.addEventListener('click', async () => {
    clearTimeout(reset);
    button.disabled = true;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = uiText('copied');
    } catch {
      button.textContent = uiText('copy_failed');
    } finally {
      button.disabled = false;
      reset = setTimeout(() => { button.textContent = uiText('copy'); }, 2000);
    }
  });
}
