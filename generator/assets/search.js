const form = document.querySelector('#article-filters');
const results = document.querySelector('#results');
const statusLine = document.querySelector('#status');
const pagination = document.querySelector('#search-pagination');
const filterOptions = document.querySelector('#filter-options');
const filterCount = document.querySelector('#filter-count');
const pageSize = Number(results.dataset.pageSize);
const cards = new Map(
  [...results.querySelectorAll('[data-post-url]')]
    .map(item => [item.dataset.postUrl, item])
);
const names = ['q', 'tag', 'category', 'date', 'from', 'to'];
const fields = Object.fromEntries(names.map(name => [name, form.elements.namedItem(name)]));
const params = new URLSearchParams(location.search);
for (const name of names) {
  if (params.has(name)) fields[name].value = params.get(name);
}
if (!fields.date.value) fields.date.value = 'updated';
filterOptions.open = names.slice(1).some(name => params.has(name));
let index;
let matches = [];
let request = 0;
function showPage(number) {
  const total = Math.ceil(matches.length / pageSize);
  results.replaceChildren(...matches.slice((number - 1) * pageSize, number * pageSize)
    .map(post => cards.get(post.url)));
  pagination.replaceChildren();
  if (total <= 1) return;
  function button(label, symbol, target, disabled = false) {
    const control = document.createElement('button');
    control.type = 'button';
    control.textContent = symbol;
    control.setAttribute('aria-label', label);
    control.disabled = disabled;
    if (target === number && symbol === String(target)) control.setAttribute('aria-current', 'page');
    control.addEventListener('click', () => {
      showPage(target);
      statusLine.scrollIntoView({block: 'start'});
    });
    return control;
  }
  pagination.append(button('第一页', '<<', 1, number === 1));
  pagination.append(button('上一页', '<', number - 1, number === 1));
  function gap() {
    const marker = document.createElement('span');
    marker.className = 'pagination-gap';
    marker.setAttribute('aria-label', '省略页码');
    marker.textContent = '…';
    pagination.append(marker);
  }
  const first = Math.max(1, number - 3);
  const last = Math.min(total, number + 3);
  if (first > 1) gap();
  for (let target = first; target <= last; target++) {
    pagination.append(button(`第 ${target} 页`, String(target), target));
  }
  if (last < total) gap();
  pagination.append(button('下一页', '>', number + 1, number === total));
  pagination.append(button('最后一页', '>>', total, number === total));
}
async function search() {
  const current = ++request;
  const filters = Object.fromEntries(names.map(name => [name, fields[name].value]));
  const query = filters.q.trim().toLowerCase();
  const count = Number(Boolean(filters.tag)) + Number(Boolean(filters.category))
    + Number(Boolean(filters.from || filters.to));
  filterCount.textContent = String(count);
  filterCount.hidden = count === 0;
  const url = new URL(location.href);
  for (const name of names) {
    if (filters[name] && !(name === 'date' && filters[name] === 'updated')) {
      url.searchParams.set(name, filters[name]);
    } else {
      url.searchParams.delete(name);
    }
  }
  history.replaceState(null, '', url);
  const invalidRange = filters.from && filters.to && filters.from > filters.to;
  fields.to.setCustomValidity(invalidRange ? '结束日期不能早于开始日期' : '');
  if (invalidRange) {
    results.replaceChildren();
    pagination.replaceChildren();
    statusLine.textContent = '结束日期不能早于开始日期';
    return;
  }
  statusLine.textContent = '正在加载文章…';
  try {
    index ??= fetch(results.dataset.indexUrl).then(response => {
      if (!response.ok) throw Error();
      return response.json();
    });
    const posts = await index;
    if (current !== request) return;
    matches = posts.filter(post => {
      const date = filters.date === 'created' ? post.date : post.updated_date;
      return (!query || post.title.toLowerCase().includes(query) || post.body.toLowerCase().includes(query))
        && (!filters.tag || post.tags.includes(filters.tag))
        && (!filters.category || post.category === filters.category)
        && (!filters.from || date >= filters.from)
        && (!filters.to || date <= filters.to);
    });
    showPage(1);
    statusLine.textContent = matches.length
      ? `共 ${matches.length} 篇文章，按修改时间从新到旧排列`
      : '没有找到匹配的文章';
  } catch {
    index = undefined;
    if (current === request) statusLine.textContent = '文章加载失败，请刷新页面重试';
  }
}
form.addEventListener('input', search);
form.addEventListener('submit', event => {
  event.preventDefault();
  search();
});
form.addEventListener('reset', () => setTimeout(search, 0));
search();
