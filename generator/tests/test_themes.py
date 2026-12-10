"""Check complete themes share routes/data and preserve functional DOM hooks."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from string import Formatter
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.scripts = {}
        self.script_id = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        if tag == 'script' and attrs.get('id'):
            self.script_id = attrs['id']
            self.scripts[self.script_id] = ''

    def handle_data(self, data):
        if self.script_id is not None:
            self.scripts[self.script_id] += data

    def handle_endtag(self, tag):
        if tag == 'script':
            self.script_id = None


class ThemesTest(unittest.TestCase):
    def test_routes_data_resources_and_markup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for number, slug in enumerate(('first', '无标题章节', 'third')):
                post = root / 'content' / 'posts' / slug
                post.mkdir(parents=True)
                (post / 'index.md').write_text(
                    '---\ntitle: "**标题** & &lt;测试&gt;"\n'
                    f'date: 2024-01-0{number + 1}\n'
                    'description: "说明 &lt;script&gt;alert(1)&lt;/script&gt;"\n'
                    'tags: ["C++/C#", "../"]\ncategories: 技术\n---\n\n'
                    + ('## 小节\n\n' if number != 1 else '')
                    + '唯一正文 $x^2$\n\n```python\nprint(1)\n```\n\n'
                    '| A | B |\n|---|---|\n| 1 | 2 |\n\n![配图](image.svg)',
                    encoding='utf-8')
                (post / 'image.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            config = json.loads((ROOT / 'examples/site.json').read_text())
            config.update(posts_per_page=2, title='站点 <unsafe>',
                          subtitle='副标题 & 说明', description='描述 "quoted"')
            custom = root / 'custom'
            custom.mkdir()
            (custom / 'style.css').write_text('body { font-size: 18px }')
            config_path = root / 'site.json'
            for base in ('', '/journal'):
                snapshots = []
                # Cover both languages and themes while also checking omitted defaults.
                for theme, language in ((None, None), ('default', 'zh-CN'),
                                        ('journal', 'en'), ('journal', 'zh-CN')):
                    with self.subTest(base=base, theme=theme, language=language):
                        if theme is None:
                            config.pop('theme', None)
                        else:
                            config['theme'] = theme
                        if language is None:
                            config.pop('language', None)
                        else:
                            config['language'] = language
                        language = language or 'en'
                        messages = json.loads((ROOT / 'locales' / f'{language}.json').read_text())
                        config_path.write_text(json.dumps(config))
                        output = root / 'output'
                        env = dict(os.environ, BLOG_CONTENT_DIR=str(root / 'content'),
                                   BLOG_OUTPUT_DIR=str(output), BLOG_CONFIG=str(config_path),
                                   BLOG_BASE_PATH=base, BLOG_ASSETS_DIR=str(custom))
                        result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                                env=env, text=True, capture_output=True)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        routes = {p.relative_to(output).as_posix() for p in output.rglob('index.html')}
                        index = json.loads((output / 'search.json').read_text())
                        snapshots.append((routes, index))
                        self.assertTrue({'index.html', 'page/2/index.html', 'all-posts/index.html',
                                         'posts/无标题章节/index.html'} <= routes)
                        self.assertEqual(index[0]['title'], '标题 & <测试>')
                        for post in index:
                            self.assertIn('唯一正文', post['body'])
                            self.assertNotIn(messages['previous_post'], post['body'])
                            self.assertNotIn(messages['contents'], post['body'])
                            self.assertNotIn(messages['tags_label'], post['body'])
                            self.assertEqual(post['description'], '说明 <script>alert(1)</script>')
                            self.assertEqual(post['tags'], ['C++/C#', '../'])
                            self.assertEqual(post['category'], '技术')
                        home = (output / 'index.html').read_text()
                        self.assertIn(f'<html lang="{language}">', home)
                        self.assertIn(f'data-theme="{theme or "default"}"', home)
                        self.assertIn('站点 &lt;unsafe&gt;', home)
                        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', home)
                        self.assertLess(home.index(f'{base}/theme/style.css'),
                                        home.index(f'{base}/assets/style.css'))
                        self.assertIn(f'<h1 id="listing-title">{messages["recent"]}</h1>', home)
                        self.assertIn(f'aria-label="{messages["site_navigation"]}"', home)
                        self.assertIn(f'aria-label="{messages["pagination"]}"', home)
                        self.assertIn(f'aria-label="{messages["next_page"]}"', home)
                        self.assertIn(f'aria-label="{messages["page_number"].format(number=2)}"', home)
                        article = (output / 'posts/third/index.html').read_text()
                        self.assertIn('<strong>标题</strong>', article)
                        self.assertIn('唯一正文', article)
                        self.assertIn('>小节</', article)
                        self.assertIn('>技术</a>', article)
                        self.assertIn('>C++/C#</a>', article)
                        self.assertIn('data-contents', article)
                        self.assertIn('data-article', article)
                        self.assertIn('numberSource', article)
                        self.assertIn('class="math inline"', article)
                        self.assertIn('tables-full-width images-centered', article)
                        self.assertIn('rel="prev"', article)
                        self.assertIn(f'<summary>{messages["contents"]}</summary>', article)
                        self.assertIn(f'{messages["published_label"]}<time', article)
                        self.assertIn(f'aria-label="{messages["adjacent_posts"]}"', article)
                        self.assertNotIn(f' · {messages["updated_label"]}<time', article)
                        no_heading = (output / 'posts/无标题章节/index.html').read_text()
                        self.assertNotIn('data-contents', no_heading)
                        search = (output / 'all-posts/index.html').read_text()
                        self.assertIn('data-search-input', search)
                        self.assertIn('data-page-size="2"', search)
                        self.assertEqual(search.count('data-post-url='), 3)
                        self.assertIn(f'href="{base}/all-posts/">{messages["all_posts"]}</a>', home)
                        self.assertIn(f'<h1 id="all-posts-title">{messages["all_posts"]}</h1>', search)
                        self.assertIn(f'placeholder="{messages["search_placeholder"]}"', search)
                        self.assertIn(f'<option value="title">{messages["sort_title_label"]}</option>', search)
                        self.assertIn('3 posts' if language == 'en' else '3 篇文章', search)
                        self.assertIn(messages['sort_updated'], search)
                        self.assertEqual(index[0]['updated'], index[0]['date'])
                        self.assertEqual(index[0]['category'], '技术')
                        self.assertIn(f'content="0;url={base}/all-posts/"', (output / 'search/index.html').read_text())
                        self.assertFalse((output / 'archive').exists())
                        tag_detail = next((output / 'tags').glob('*/index.html')).read_text()
                        category_detail = next((output / 'categories').glob('*/index.html')).read_text()
                        self.assertIn(messages['all_tags'], tag_detail)
                        self.assertIn(messages['all_categories'], category_detail)
                        self.assertIn(messages['category_title'].format(name='技术'), category_detail)
                        categories = (output / 'categories/index.html').read_text()
                        self.assertIn('>技术</a>', categories)
                        # Every generated local link, image and script must resolve.
                        for path in output.rglob('*.html'):
                            parser = Elements()
                            parser.feed(path.read_text())
                            if path != output / 'search/index.html':
                                self.assertIn('ui-messages', parser.scripts)
                            if 'ui-messages' in parser.scripts:
                                self.assertEqual(json.loads(parser.scripts['ui-messages']), messages)
                                scripts = [attrs['src'] for tag, attrs in parser.elements
                                           if tag == 'script' and 'src' in attrs]
                                self.assertIn(f'{base}/assets/i18n.js', scripts)
                                for dependent in ('contents.js', 'search.js'):
                                    script = f'{base}/assets/{dependent}'
                                    if script in scripts:
                                        self.assertLess(scripts.index(f'{base}/assets/i18n.js'),
                                                        scripts.index(script))
                            for tag, attrs in parser.elements:
                                value = attrs.get('href') or attrs.get('src')
                                if not value or value.startswith('#') or urlsplit(value).scheme:
                                    continue
                                url = unquote(urlsplit(value).path)
                                if url.startswith('/'):
                                    self.assertTrue(url.startswith(base + '/'), value)
                                    target = output / url[len(base):].lstrip('/')
                                else:
                                    target = path.parent / url
                                if url.endswith('/'):
                                    target /= 'index.html'
                                self.assertTrue(target.is_file(), f'{path}: {value}')
                for snapshot in snapshots[1:]:
                    self.assertEqual(snapshot, snapshots[0])
            # An invalid selection must leave the previously built output intact.
            for invalid in ('missing', '../default', '', None, ['default']):
                config['theme'] = invalid
                config_path.write_text(json.dumps(config))
                previous = (output / 'index.html').read_bytes()
                result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                        env=env, text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('theme' if invalid != 'missing' else '主题不存在', result.stderr)
                self.assertEqual((output / 'index.html').read_bytes(), previous)
            config['theme'] = 'default'
            for invalid in ('fr', 'zh', '', None, ['en'], {}, True):
                with self.subTest(invalid_language=invalid):
                    config['language'] = invalid
                    config_path.write_text(json.dumps(config))
                    previous = (output / 'index.html').read_bytes()
                    result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                            env=env, text=True, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('language', result.stderr)
                    self.assertEqual((output / 'index.html').read_bytes(), previous)

    def test_empty_site(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'content/posts').mkdir(parents=True)
            config = json.loads((ROOT / 'examples/site.json').read_text())
            for theme, language in (('default', 'en'), ('journal', 'zh-CN')):
                config['theme'] = theme
                config['language'] = language
                (root / 'site.json').write_text(json.dumps(config))
                env = dict(os.environ, BLOG_CONTENT_DIR=str(root / 'content'),
                           BLOG_OUTPUT_DIR=str(root / 'output'),
                           BLOG_CONFIG=str(root / 'site.json'), BLOG_BASE_PATH='')
                env.pop('BLOG_ASSETS_DIR', None)
                result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                        env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads((root / 'output/search.json').read_text()), [])
                self.assertIn('No tags yet.' if language == 'en' else '暂无标签',
                              (root / 'output/tags/index.html').read_text())
                self.assertIn('No categories yet.' if language == 'en' else '暂无分类',
                              (root / 'output/categories/index.html').read_text())
                self.assertIn('0 posts' if language == 'en' else '0 篇文章',
                              (root / 'output/all-posts/index.html').read_text())

    def test_translation_keys_and_format_parameters_match(self):
        catalogs = {language: json.loads((ROOT / 'locales' / f'{language}.json').read_text())
                    for language in ('en', 'zh-CN')}
        self.assertEqual(set(catalogs['en']), set(catalogs['zh-CN']))
        formatter = Formatter()
        for key, english in catalogs['en'].items():
            with self.subTest(key=key):
                chinese = catalogs['zh-CN'][key]
                self.assertEqual(type(english), type(chinese))
                variants = [english, chinese]
                if isinstance(english, dict):
                    self.assertIn('other', english)
                    self.assertIn('other', chinese)
                    variants = [*english.values(), *chinese.values()]
                parameters = []
                for value in variants:
                    self.assertIsInstance(value, str)
                    self.assertTrue(value.strip())
                    parameters.append({field for _, field, _, _ in formatter.parse(value)
                                       if field is not None})
                self.assertTrue(all(fields == parameters[0] for fields in parameters[1:]))


if __name__ == '__main__':
    unittest.main()
