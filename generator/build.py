"""Build a Scribune site using Pandoc and Python 3.9+."""
import json
import os
import re
import shutil
import subprocess
from collections import defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
CONTENT = Path(os.environ.get('BLOG_CONTENT_DIR', ROOT / 'examples' / 'content')).resolve()
OUTPUT = Path(os.environ.get('BLOG_OUTPUT_DIR', ROOT / 'public')).resolve()
CONFIG = json.loads(Path(os.environ.get('BLOG_CONFIG', ROOT / 'examples' / 'site.json')).read_text(encoding='utf-8'))
LANGUAGE = CONFIG.get('language', 'en')
if LANGUAGE not in ('en', 'zh-CN'):
    raise ValueError('language must be en or zh-CN')
MESSAGES = json.loads((ROOT / 'locales' / f'{LANGUAGE}.json').read_text(encoding='utf-8'))
STATEMENT_LABELS = [f'--metadata={key}:{value}' for key, value in MESSAGES.items()
                    if key.startswith('statement_')]


def t(key, **values):
    message = MESSAGES[key]
    if isinstance(message, dict):
        plural = 'one' if LANGUAGE == 'en' and values['count'] == 1 else 'other'
        message = message[plural]
    return message.format(**values)


PAGE_SIZE = CONFIG.get('posts_per_page', 10)
if type(PAGE_SIZE) is not int or PAGE_SIZE < 1:
    raise ValueError('posts_per_page 应为正整数')
TIMEZONE = ZoneInfo(CONFIG.get('timezone', 'Asia/Shanghai'))
UPDATED_DATES = (json.loads(Path(os.environ['BLOG_UPDATED_DATES']).read_text(encoding='utf-8'))
                 if os.environ.get('BLOG_UPDATED_DATES') else {})
CODE_OPTIONS = ('--lua-filter', str(ROOT / 'line-numbers.lua')) if CONFIG.get('code_line_numbers', False) else ()
ARTICLE_CLASSES = []
if CONFIG.get('table_full_width', False):
    ARTICLE_CLASSES.append('tables-full-width')
if CONFIG.get('images_centered', True):
    ARTICLE_CLASSES.append('images-centered')
BASE = os.environ.get('BLOG_BASE_PATH', CONFIG['base_path']).rstrip('/')
if BASE and (not BASE.startswith('/') or any(part in ('', '.', '..') for part in BASE[1:].split('/'))):
    raise ValueError('base_path 应为空字符串或以 / 开头的站点路径')
BASE = quote(BASE)
CUSTOM_ASSETS = Path(os.environ['BLOG_ASSETS_DIR']).resolve() if os.environ.get('BLOG_ASSETS_DIR') else ROOT / 'assets'
icon = Path(CONFIG.get('favicon', 'favicon.svg'))
if icon.is_absolute() or '..' in icon.parts or not any((directory / icon).is_file() for directory in (CUSTOM_ASSETS, ROOT / 'assets')):
    raise ValueError('favicon 应指向 assets 目录内的图标文件')
ICON_URL = f'{BASE}/assets/{quote(icon.as_posix())}'
THEME = CONFIG.get('theme', 'default')
if not isinstance(THEME, str) or not re.fullmatch(r'[a-z][a-z0-9-]*', THEME):
    raise ValueError('theme 应为 themes/ 下的主题名称')
THEME_DIR = ROOT / 'themes' / THEME
if not THEME_DIR.is_dir():
    raise ValueError(f'主题不存在：{THEME}')
TEMPLATES = Environment(
    loader=FileSystemLoader(THEME_DIR / 'templates'), autoescape=True,
    undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
)
# Complete themes are required; no cross-theme template fallback.
for name in ('base.html', 'post.html', 'listing.html', 'terms.html',
             'all-posts.html', 'cards.html', 'pagination.html'):
    TEMPLATES.get_template(name)
if not (THEME_DIR / 'assets' / 'style.css').is_file():
    raise ValueError(f'主题缺少 assets/style.css：{THEME}')
TEMPLATES.globals.update(
    site=CONFIG, base=BASE, icon_url=ICON_URL, theme=THEME,
    language=LANGUAGE, messages=MESSAGES, t=t,
    custom_style=CUSTOM_ASSETS != ROOT / 'assets' and (CUSTOM_ASSETS / 'style.css').is_file(),
    theme_url=f'{BASE}/theme', article_classes=' '.join(ARTICLE_CLASSES),
    navigation=[dict(url=f'{BASE}/{path}', label=label)
                for path, label in [('', t('recent')), ('tags/', t('tags')),
                                    ('categories/', t('categories')), ('all-posts/', t('all_posts'))]],
)


class ArticleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_endtag(self, tag):
        if tag in ('p', 'li', 'div', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.parts.append(' ')

    def handle_data(self, data):
        self.parts.append(data)


def creation_date(src):
    shallow = subprocess.check_output(
        ['git', 'rev-parse', '--is-shallow-repository'], cwd=CONTENT, text=True
    ).strip()
    if shallow == 'true':
        raise ValueError('推导文章日期需要完整 Git 历史，请拉取完整历史')
    timestamps = subprocess.check_output(
        ['git', 'log', '--follow', '--diff-filter=A', '--format=%aI', '--',
         src.relative_to(CONTENT).as_posix()],
        cwd=CONTENT, text=True,
    ).splitlines()
    if not timestamps:
        raise ValueError(f'{src}: 缺少 date 且尚未提交到 Git')
    return datetime.fromisoformat(timestamps[-1]).astimezone(TIMEZONE).date().isoformat()


def page(out, path, title, template, **data):
    target = out / path / 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(TEMPLATES.get_template(template).render(
        title=title, **data), encoding='utf-8')


def term_slug(name):
    return sha256(name.encode('utf-8')).hexdigest()


def term_link(key, name):
    return dict(name=name, url=f'{BASE}/{key}/{term_slug(name)}/')


def pagination(path, number, total):
    def href(target):
        location = path if target == 1 else path / 'page' / str(target)
        relative = location.as_posix()
        return BASE + '/' + (relative + '/' if relative != '.' else '')
    controls = []
    def control(label, text, target, enabled=True, rel=''):
        controls.append(dict(label=label, text=text,
                             url=href(target) if enabled else None,
                             rel=rel, current=target == number and text == str(target),
                             gap=False))
    if total > 1:
        control(t('first_page'), '<<', 1, number > 1)
        control(t('previous_page'), '<', number - 1, number > 1, 'prev')
        first, last = max(1, number - 3), min(total, number + 3)
        if first > 1:
            controls.append(dict(gap=True))
        for target in range(first, last + 1):
            control(t('page_number', number=target), str(target), target)
        if last < total:
            controls.append(dict(gap=True))
        control(t('next_page'), '>', number + 1, number < total, 'next')
        control(t('last_page'), '>>', total, number < total)
    return controls


def paginated_listing(out, path, title, posts, back=None):
    path = Path(path)
    total = max(1, (len(posts) + PAGE_SIZE - 1) // PAGE_SIZE)
    for number in range(1, total + 1):
        visible = posts[(number - 1) * PAGE_SIZE:number * PAGE_SIZE]
        page(out, path if number == 1 else path / 'page' / str(number),
             title, 'listing.html', posts=visible, back=back,
             pagination=pagination(path, number, total))


def build(out, temp):
    if not (CONTENT / 'posts').is_dir():
        raise ValueError(f'{CONTENT}: 内容仓库缺少 posts/ 目录')
    shutil.copytree(ROOT / 'assets', out / 'assets')
    if CUSTOM_ASSETS != ROOT / 'assets':
        shutil.copytree(CUSTOM_ASSETS, out / 'assets', dirs_exist_ok=True)
    shutil.copytree(THEME_DIR / 'assets', out / 'theme')
    # NUL separates title, TOC and body in a single Pandoc conversion.
    template = temp / 'fragments.html'
    template.write_text('$title$\0$table-of-contents$\0$body$', encoding='utf-8')
    posts = []
    articles = {}
    groups = {key: defaultdict(list) for key in ('tags', 'categories')}
    for src in sorted((CONTENT / 'posts').glob('*/index.md')):
        def convert(*args):
            return subprocess.check_output(['pandoc', str(src), '--from=markdown', *args], text=True)
        doc = json.loads(convert('--to=json'))
        meta = doc['meta']
        # Ask Pandoc to stringify metadata so formatted titles retain their text.
        def plain(value):
            data = {'pandoc-api-version': doc['pandoc-api-version'], 'meta': {},
                    'blocks': [{'t': 'Plain', 'c': value['c']}]}
            return subprocess.check_output(['pandoc', '-f', 'json', '-t', 'plain', '--wrap=none'],
                                           input=json.dumps(data), text=True).strip()
        title = plain(meta['title'])
        created = date.fromisoformat(plain(meta['date'])).isoformat() if 'date' in meta else creation_date(src)
        updated = UPDATED_DATES.get(src.relative_to(CONTENT).as_posix()) or created
        updated_time = datetime.fromisoformat(updated)
        if updated != created and updated_time.tzinfo is None:
            raise ValueError(f'{src}: 修改时间必须包含时区')
        updated_time = (updated_time.replace(tzinfo=TIMEZONE) if updated_time.tzinfo is None
                        else updated_time.astimezone(TIMEZONE))
        dest = Path('posts') / src.parent.name
        description = plain(meta['description']) if 'description' in meta else ''
        post = dict(title=title, date=created, updated=updated,
                    updated_date=updated_time.date().isoformat(),
                    updated_display=created if updated == created else updated_time.strftime('%Y-%m-%d %H:%M:%S'),
                    updated_sort=updated_time.timestamp(),
                    url=BASE + '/' + quote(dest.as_posix()) + '/',
                    body='', description=description, tags=[], category='')
        posts.append(post)
        terms = {}
        for key in ('tags', 'categories'):
            if key == 'categories':
                value = meta.get(key)
                if value is None:
                    names = []
                else:
                    if value['t'] not in ('MetaInlines', 'MetaString'):
                        raise ValueError(f'{src}: categories 应为单个字符串，例如 categories: 数学；不支持列表')
                    category = (value['c'] if value['t'] == 'MetaString' else plain(value)).strip()
                    names = [category] if category else []
            else:
                values = meta.get(key, {'t': 'MetaList', 'c': []})
                if values['t'] != 'MetaList':
                    raise ValueError(f'{src}: {key} 应为列表')
                names = list(dict.fromkeys(map(plain, values['c'])))
            if key == 'tags':
                post['tags'] = names
            else:
                post['category'] = names[0] if names else ''
            for name in names:
                groups[key][name].append(post)
            terms[key] = [term_link(key, name) for name in names]
        fragments = convert('--to=html5', '--katex', '--toc', '--toc-depth=6', '--template', str(template),
                            '--lua-filter', str(ROOT / 'math.lua'), *CODE_OPTIONS,
                            '--lua-filter', str(ROOT / 'theorem.lua'), *STATEMENT_LABELS,
                            f'--metadata=site_language:{LANGUAGE}')
        rendered_title, toc, body = fragments.split('\0', 2)
        article = ArticleText()
        article.feed(body)
        post["body"] = " ".join("".join(article.parts).split())
        shutil.copytree(src.parent, out / dest, ignore=lambda path, files: ['index.md'] if Path(path) == src.parent else [])
        articles[post["url"]] = dict(dest=dest, body=Markup(body), toc=Markup(toc),
                                     rendered_title=Markup(rendered_title), terms=terms)
    posts.sort(key=lambda p: (p['updated_sort'], p['date']), reverse=True)
    # Public card data remains separate from search text and article HTML.
    cards = [dict(post, tag_links=[term_link('tags', name) for name in post['tags']])
             for post in posts]
    for i, post in enumerate(cards):
        article = articles.pop(post['url'])
        neighbors = []
        for j, rel, label in [(i + 1, 'prev', t('previous_post')), (i - 1, 'next', t('next_post'))]:
            if 0 <= j < len(cards):
                neighbors.append(dict(cards[j], rel=rel, label=label))
        page(out, article.pop('dest'), post['title'], 'post.html',
             post=post, neighbors=neighbors, **article)
    paginated_listing(out, '', t('recent'), cards)
    cards_by_url = {post['url']: post for post in cards}
    for key, title_key in [('tags', 'tag_title'), ('categories', 'category_title')]:
        terms = []
        largest = max((len(items) for items in groups[key].values()), default=1)
        ordered = sorted(groups[key].items(),
                         key=(lambda term: (-len(term[1]), term[0]))
                         if key == 'tags' else (lambda term: term[0]))
        for name, items in ordered:
            terms.append(dict(term_link(key, name), count=len(items),
                              size=f'{1 + 1.4 * len(items) / largest:.2f}'))
            selected = [cards_by_url[item['url']] for item in
                        sorted(items, key=lambda post: (post['updated_sort'], post['date']), reverse=True)]
            paginated_listing(out, Path(key) / term_slug(name), t(title_key, name=name),
                              selected, back=dict(url=f'{BASE}/{key}/', label=t(f'all_{key}')))
        page(out, key, t(key), 'terms.html', terms=terms, kind=key)
    page(out, 'all-posts', t('all_posts'), 'all-posts.html', posts=cards, page_size=PAGE_SIZE)
    # Keep the existing search shortcut pointed at the article browser.
    redirect = out / 'search' / 'index.html'
    redirect.parent.mkdir(parents=True)
    redirect.write_text(f'<!doctype html><html lang="{LANGUAGE}"><meta charset="utf-8">'
                        f'<meta http-equiv="refresh" content="0;url={BASE}/all-posts/">'
                        f'<title>{t("all_posts")}</title><a href="{BASE}/all-posts/">{t("all_posts")}</a></html>',
                        encoding='utf-8')
    (out / 'search.json').write_text(json.dumps(posts, ensure_ascii=False))


if __name__ == '__main__':
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        temp = Path(directory)
        build(temp / 'site', temp)
        output = OUTPUT
        if output.exists():
            shutil.rmtree(output)
        (temp / 'site').rename(output)
