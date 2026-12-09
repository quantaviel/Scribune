const form = document.querySelector('#article-search');
const results = document.querySelector('#results');
const statusLine = document.querySelector('#status');
const pagination = document.querySelector('#search-pagination');
const pageSize = Number(results.dataset.pageSize);
const cards = new Map(
  [...results.querySelectorAll('[data-post-url]')]
    .map(item => [item.dataset.postUrl, item])
);
const fields = Object.fromEntries(['q', 'sort'].map(name => [name, form.elements.namedItem(name)]));
const orders = {
  default: '按修改时间从新到旧排列',
  title: '按标题排列',
  'date-asc': '按发布日期从旧到新排列',
  'date-desc': '按发布日期从新到旧排列',
};
const titleOrder = new Intl.Collator('zh-CN', {numeric: true, sensitivity: 'base'});
const params = new URLSearchParams(location.search);
fields.q.value = params.get('q') || '';
fields.sort.value = Object.keys(orders).includes(params.get('sort')) ? params.get('sort') : 'default';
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
  const query = fields.q.value.trim().toLowerCase();
  const order = Object.keys(orders).includes(fields.sort.value) ? fields.sort.value : 'default';
  fields.sort.value = order;
  const url = new URL(location.href);
  url.search = '';
  if (fields.q.value.trim()) url.searchParams.set('q', fields.q.value.trim());
  if (order !== 'default') url.searchParams.set('sort', order);
  history.replaceState(null, '', url);
  statusLine.textContent = '正在加载文章…';
  try {
    index ??= fetch(results.dataset.indexUrl).then(response => {
      if (!response.ok) throw Error();
      return response.json();
    });
    const posts = await index;
    if (current !== request) return;
    matches = posts.filter(post => !query || post.title.toLowerCase().includes(query)
      || post.body.toLowerCase().includes(query));
    if (order === 'title') matches.sort((a, b) => titleOrder.compare(a.title, b.title));
    if (order === 'date-asc') matches.sort((a, b) => a.date.localeCompare(b.date));
    if (order === 'date-desc') matches.sort((a, b) => b.date.localeCompare(a.date));
    showPage(1);
    statusLine.textContent = matches.length
      ? `共 ${matches.length} 篇文章，${orders[order]}`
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
search();
