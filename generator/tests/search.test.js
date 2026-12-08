const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const script = fs.readFileSync(path.join(__dirname, '../assets/search.js'), 'utf8');
const posts = [
  {url: '/journal/posts/new/', title: 'Newest', body: 'Alpha body', tags: ['JS'], category: '技术', date: '2020-01-01', updated_date: '2026-12-08'},
  {url: '/journal/posts/title/', title: 'ALPHA title', body: 'body', tags: ['Math'], category: '技术', date: '2024-01-02', updated_date: '2026-12-07'},
  {url: '/journal/posts/life/', title: 'Life', body: 'Omega', tags: ['JS'], category: '生活', date: '2026-12-07', updated_date: '2026-12-07'},
  {url: '/journal/posts/old/', title: 'Old', body: 'alpha', tags: ['Math'], category: '技术', date: '2021-01-01', updated_date: '2025-01-01'},
];

class Element {
  constructor() {
    this.children = [];
    this.listeners = {};
    this.attributes = {};
    this.dataset = {};
    this.value = '';
    this.textContent = '';
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  querySelectorAll() { return this.children; }
  setAttribute(name, value) { this.attributes[name] = value; }
  setCustomValidity(message) { this.validationMessage = message; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  fire(name) { return this.listeners[name]({preventDefault() {}}); }
  scrollIntoView() {}
}

function start({url = 'https://example.com/journal/archive/', data = posts, fetcher} = {}) {
  const fields = Object.fromEntries(['q', 'tag', 'category', 'date', 'from', 'to'].map(name => [name, new Element()]));
  fields.date.value = 'updated';
  const form = new Element();
  form.elements = {namedItem: name => fields[name]};
  const results = new Element();
  results.dataset = {pageSize: '2', indexUrl: '/journal/search.json'};
  results.children = data.map(post => Object.assign(new Element(), {dataset: {postUrl: post.url}}));
  const status = new Element();
  const pagination = new Element();
  const filterOptions = Object.assign(new Element(), {open: false});
  const filterCount = Object.assign(new Element(), {hidden: true});
  const elements = {'#article-filters': form, '#results': results, '#status': status,
    '#search-pagination': pagination, '#filter-options': filterOptions, '#filter-count': filterCount};
  const requests = [];
  const context = {
    document: {querySelector: selector => elements[selector], createElement: () => new Element()},
    location: new URL(url), URL, URLSearchParams, setTimeout,
    history: {replaceState: (_, __, value) => { context.location = new URL(value); }},
    fetch: async value => {
      requests.push(value);
      return fetcher ? fetcher() : {ok: true, json: async () => data};
    },
  };
  const ready = vm.runInNewContext(script, context);
  return {
    ready, fields, form, results, status, pagination, filterOptions, filterCount, context, requests,
    urls: () => results.children.map(element => element.dataset.postUrl),
    change: async changes => {
      for (const [name, value] of Object.entries(changes)) fields[name].value = value;
      await form.fire('input');
    },
  };
}

test('initial list paginates; search preserves modification order and resets page', async () => {
  const view = start();
  await view.ready;
  assert.deepEqual(view.requests, ['/journal/search.json']);
  assert.deepEqual(view.urls(), posts.slice(0, 2).map(post => post.url));
  await view.change({q: ' ALPHA '});
  assert.deepEqual(view.urls(), [posts[0].url, posts[1].url]);
  assert.match(view.status.textContent, /3 篇/);
  view.pagination.children.find(button => button.attributes['aria-label'] === '下一页').fire('click');
  assert.deepEqual(view.urls(), [posts[3].url]);
  await view.change({tag: 'Math'});
  assert.deepEqual(view.urls(), [posts[1].url, posts[3].url]);
  assert.equal(view.pagination.children.length, 0);
  assert.equal(view.requests.length, 1);
});

test('URL filters intersect tags, categories and inclusive dates', async () => {
  const view = start({url: 'https://example.com/journal/archive/?tag=JS&category=%E6%8A%80%E6%9C%AF&from=2026-12-08&to=2026-12-08'});
  await view.ready;
  assert.deepEqual(view.urls(), [posts[0].url]);
  assert.equal(view.filterOptions.open, true);
  assert.equal(view.filterCount.textContent, '3');
  await view.change({tag: '', category: '', from: '2026-12-07', to: '2026-12-07'});
  assert.deepEqual(view.urls(), [posts[1].url, posts[2].url]);
  await view.change({date: 'created'});
  assert.deepEqual(view.urls(), [posts[2].url]);
  assert.equal(view.context.location.searchParams.get('date'), 'created');
  assert.equal(view.context.location.searchParams.has('tag'), false);
  await view.change({category: '技术'});
  assert.deepEqual(view.urls(), []);
  assert.equal(view.status.textContent, '没有找到匹配的文章');
});

test('invalid ranges are explained and reset returns to all articles', async () => {
  const view = start();
  await view.ready;
  await view.change({from: '2026-12-08', to: '2026-12-07'});
  assert.deepEqual(view.urls(), []);
  assert.equal(view.fields.to.validationMessage, '结束日期不能早于开始日期');
  assert.equal(view.status.textContent, view.fields.to.validationMessage);
  view.form.fire('reset');
  for (const [name, field] of Object.entries(view.fields)) field.value = name === 'date' ? 'updated' : '';
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.deepEqual(view.urls(), posts.slice(0, 2).map(post => post.url));
  assert.equal(view.fields.to.validationMessage, '');
  assert.equal(view.context.location.search, '');
  assert.equal(view.filterCount.hidden, true);
});

test('only the newest filter state renders when index loading overlaps input', async () => {
  let finish;
  const response = new Promise(resolve => { finish = resolve; });
  const view = start({fetcher: () => response});
  const first = view.change({q: 'alpha'});
  const last = view.change({q: 'omega'});
  finish({ok: true, json: async () => posts});
  await Promise.all([view.ready, first, last]);
  assert.deepEqual(view.urls(), [posts[2].url]);
  assert.equal(view.requests.length, 1);
});

test('loading failure leaves server-rendered articles readable and can retry', async () => {
  let fail = true;
  const view = start({fetcher: async () => ({ok: !fail, json: async () => posts})});
  await view.ready;
  assert.deepEqual(view.urls(), posts.map(post => post.url));
  assert.equal(view.status.textContent, '文章加载失败，请刷新页面重试');
  fail = false;
  await view.change({q: 'omega'});
  assert.deepEqual(view.urls(), [posts[2].url]);
  assert.equal(view.requests.length, 2);
});

test('empty site has no pagination and reports no results', async () => {
  const view = start({data: []});
  await view.ready;
  assert.deepEqual(view.urls(), []);
  assert.equal(view.pagination.children.length, 0);
  assert.equal(view.status.textContent, '没有找到匹配的文章');
});
