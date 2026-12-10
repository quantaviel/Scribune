const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const script = ['i18n.js', 'contents.js'].map(name =>
  fs.readFileSync(path.join(__dirname, '../assets', name), 'utf8')).join('\n');

test('both languages show copy, copied, failure and reset messages', async () => {
  for (const language of ['en', 'zh-CN']) {
    const messages = fs.readFileSync(path.join(__dirname, `../locales/${language}.json`), 'utf8');
    const expected = language === 'en'
      ? ['Copy', 'Copy code', 'Copied', 'Copy failed. Try again.']
      : ['复制', '复制代码', '已复制', '复制失败，请重试'];
    const pre = {before(wrapper) { this.wrapper = wrapper; }};
    const code = {textContent: 'const title = "测试";\nconsole.log(title);\n', parentElement: pre};
    const timers = new Map();
    const copied = [];
    let fail = false;
    const context = {
      document: {
        documentElement: {lang: language},
        querySelector: selector => selector === '#ui-messages' ? {textContent: messages} : null,
        querySelectorAll: selector => selector === '[data-article] pre > code' ? [code] : [],
        createElement: () => ({
          attributes: {}, listeners: {},
          setAttribute(name, value) { this.attributes[name] = value; },
          append(...children) { this.children = children; },
          addEventListener(name, callback) { this.listeners[name] = callback; },
        }),
      },
      window: {matchMedia: () => ({matches: false, addEventListener() {}})},
      navigator: {clipboard: {writeText: async text => {
        if (fail) throw new Error('Clipboard denied');
        copied.push(text);
      }}},
      setTimeout: callback => { timers.set(1, callback); return 1; },
      clearTimeout: id => timers.delete(id),
    };
    vm.runInNewContext(script, context);
    const button = pre.wrapper.children[0];
    assert.equal(button.textContent, expected[0]);
    assert.equal(button.attributes['aria-label'], expected[1]);
    assert.equal(button.attributes['aria-live'], 'polite');
    await button.listeners.click();
    assert.deepEqual(copied, [code.textContent]);
    assert.equal(button.textContent, expected[2]);
    assert.equal(button.disabled, false);
    timers.get(1)();
    assert.equal(button.textContent, expected[0]);
    fail = true;
    await button.listeners.click();
    assert.equal(button.textContent, expected[3]);
    assert.equal(button.disabled, false);
    timers.get(1)();
    assert.equal(button.textContent, expected[0]);
  }
});
