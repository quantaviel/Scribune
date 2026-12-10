const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const script = fs.readFileSync(path.join(__dirname, '../assets/search.js'), 'utf8');
const i18n = fs.readFileSync(path.join(__dirname, '../assets/i18n.js'), 'utf8');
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
  addEventListener(name, callback) { this.listeners[name] = callback; }
  fire(name) { return this.listeners[name]({preventDefault() {}}); }
  scrollIntoView() {}
}

function start({url = 'https://example.com/journal/all-posts/', data = posts, fetcher, language = 'en'} = {}) {
  const messages = JSON.parse(fs.readFileSync(path.join(__dirname, `../locales/${language}.json`), 'utf8'));
  const fields = Object.fromEntries(['q', 'sort'].map(name => [name, new Element()]));
  fields.sort.value = 'default';
  const form = new Element();
  form.elements = {namedItem: name => fields[name]};
  const results = new Element();
  results.dataset = {pageSize: '2', indexUrl: '/journal/search.json'};
  results.children = data.map(post => Object.assign(new Element(), {dataset: {postUrl: post.url}}));
  const status = new Element();
  const pagination = new Element();
  const elements = {'#article-search': form, '#results': results, '#status': status,
    '#search-pagination': pagination, '#ui-messages': {textContent: JSON.stringify(messages)}};
  const requests = [];
  const context = {
    document: {documentElement: {lang: language}, querySelector: selector => elements[selector], createElement: () => new Element()},
    location: new URL(url), URL, URLSearchParams,
    history: {replaceState: (_, __, value) => { context.location = new URL(value); }},
    fetch: async value => {
      requests.push(value);
      return fetcher ? fetcher() : {ok: true, json: async () => data};
    },
  };
  const ready = vm.runInNewContext(i18n + '\n' + script, context);
  return {
    ready, fields, form, results, status, pagination, context, requests, messages,
    urls: () => results.children.map(element => element.dataset.postUrl),
    change: async changes => {
      for (const [name, value] of Object.entries(changes)) fields[name].value = value;
      await form.fire('input');
    },
  };
}

test('search and order changes sort before pagination and reset to page one', async () => {
  const view = start();
  await view.ready;
  assert.deepEqual(view.requests, ['/journal/search.json']);
  assert.deepEqual(view.urls(), posts.slice(0, 2).map(post => post.url));
  await view.change({q: ' ALPHA '});
  assert.deepEqual(view.urls(), [posts[0].url, posts[1].url]);
  assert.match(view.status.textContent, /3 posts/);
  view.pagination.children.find(button => button.attributes['aria-label'] === view.messages.next_page).fire('click');
  assert.deepEqual(view.urls(), [posts[3].url]);
  await view.change({sort: 'date-desc'});
  assert.deepEqual(view.urls(), [posts[1].url, posts[3].url]);
  assert.ok(view.status.textContent.includes(view.messages.sort_date_desc));
  await view.change({q: 'Omega'});
  assert.deepEqual(view.urls(), [posts[2].url]);
  assert.match(view.status.textContent, /^1 post · /);
  assert.equal(view.pagination.children.length, 0);
  await view.change({q: '', sort: 'default'});
  assert.deepEqual(view.urls(), posts.slice(0, 2).map(post => post.url));
  assert.equal(view.context.location.search, '');
  assert.equal(view.requests.length, 1);
});

test('publication date sorts keep ties stable; URLs retain only search and supported sort', async () => {
  const tied = {...posts[3], date: posts[1].date};
  const data = [posts[0], posts[1], tied, posts[2]];
  const view = start({data, url: 'https://example.com/journal/all-posts/?sort=date-desc&tag=JS&category=技术&date=created&from=2026-12-08&to=2026-12-08'});
  await view.ready;
  assert.deepEqual(view.urls(), [posts[2].url, posts[1].url]);
  assert.equal(view.context.location.search, '?sort=date-desc');
  view.pagination.children.find(button => button.attributes['aria-label'] === view.messages.next_page).fire('click');
  assert.deepEqual(view.urls(), [tied.url, posts[0].url]);
  await view.change({sort: 'date-asc'});
  assert.deepEqual(view.urls(), [posts[0].url, posts[1].url]);
  assert.ok(view.status.textContent.includes(view.messages.sort_date_asc));
  view.pagination.children.find(button => button.attributes['aria-label'] === view.messages.next_page).fire('click');
  assert.deepEqual(view.urls(), [tied.url, posts[2].url]);
  await view.change({q: 'ALPHA'});
  assert.equal(view.context.location.searchParams.get('q'), 'ALPHA');
  assert.equal(view.context.location.searchParams.get('sort'), 'date-asc');
  const invalid = start({url: 'https://example.com/journal/all-posts/?sort=__proto__&q=alpha&tag=Math'});
  await invalid.ready;
  assert.equal(invalid.fields.sort.value, 'default');
  assert.equal(invalid.context.location.search, '?q=alpha');
  assert.deepEqual(invalid.urls(), [posts[0].url, posts[1].url]);
});

test('title ordering uses Chinese collation, natural numbers and stable case-insensitive ties', async () => {
  const data = ['教程10', '资料1', '教程2', '笔记1', '教程1'].map((title, number) => ({
    ...posts[0], title, url: `/journal/posts/chinese-${number}/`,
  }));
  const view = start({data, language: 'zh-CN', url: 'https://example.com/journal/all-posts/?sort=title'});
  await view.ready;
  assert.deepEqual(view.urls(), [data[3].url, data[4].url]);
  assert.match(view.status.textContent, /5 篇文章/);
  assert.ok(view.status.textContent.includes(view.messages.sort_title));
  view.pagination.children.find(button => button.attributes['aria-label'] === view.messages.next_page).fire('click');
  assert.deepEqual(view.urls(), [data[2].url, data[0].url]);
  view.pagination.children.find(button => button.attributes['aria-label'] === view.messages.next_page).fire('click');
  assert.deepEqual(view.urls(), [data[1].url]);
  const letters = ['alpha10', 'ALPHA2', 'alpha2', 'Beta'].map((title, number) => ({
    ...posts[0], title, url: `/journal/posts/letter-${number}/`,
  }));
  const alphabetical = start({data: letters, url: 'https://example.com/journal/all-posts/?sort=title'});
  await alphabetical.ready;
  assert.deepEqual(alphabetical.urls(), [letters[1].url, letters[2].url]);
  alphabetical.pagination.children.find(button => button.attributes['aria-label'] === alphabetical.messages.next_page).fire('click');
  assert.deepEqual(alphabetical.urls(), [letters[0].url, letters[3].url]);
});

test('only the newest search and order render when index loading overlaps input', async () => {
  let finish;
  const response = new Promise(resolve => { finish = resolve; });
  const view = start({fetcher: () => response});
  const first = view.change({q: 'alpha', sort: 'date-asc'});
  const last = view.change({q: 'alpha', sort: 'title'});
  finish({ok: true, json: async () => posts});
  await Promise.all([view.ready, first, last]);
  assert.deepEqual(view.urls(), [posts[1].url, posts[0].url]);
  assert.ok(view.status.textContent.includes(view.messages.sort_title));
  assert.equal(view.requests.length, 1);
});

test('loading failure leaves server-rendered articles readable and can retry', async () => {
  let fail = true;
  const view = start({fetcher: async () => ({ok: !fail, json: async () => posts})});
  await view.ready;
  assert.deepEqual(view.urls(), posts.map(post => post.url));
  assert.equal(view.status.textContent, view.messages.load_error);
  fail = false;
  await view.change({q: 'omega'});
  assert.deepEqual(view.urls(), [posts[2].url]);
  assert.equal(view.requests.length, 2);
});

test('both languages show localized pagination and empty results', async () => {
  for (const language of ['en', 'zh-CN']) {
    const view = start({language});
    await view.ready;
    assert.equal(view.pagination.children[0].attributes['aria-label'], view.messages.first_page);
    assert.equal(view.pagination.children[1].attributes['aria-label'], view.messages.previous_page);
    assert.equal(view.pagination.children[2].attributes['aria-label'], language === 'en' ? 'Page 1' : '第 1 页');
    assert.equal(view.pagination.children.at(-1).attributes['aria-label'], view.messages.last_page);
    await view.change({q: 'omega'});
    assert.equal(view.status.textContent, language === 'en'
      ? '1 post · Recently updated' : '共 1 篇文章，按修改时间从新到旧排列');
    await view.change({q: 'no matching article'});
    assert.deepEqual(view.urls(), []);
    assert.equal(view.pagination.children.length, 0);
    assert.equal(view.status.textContent, view.messages.no_results);
    const empty = start({language, data: []});
    await empty.ready;
    assert.deepEqual(empty.urls(), []);
    assert.equal(empty.pagination.children.length, 0);
    assert.equal(empty.status.textContent, empty.messages.no_results);
  }
});
