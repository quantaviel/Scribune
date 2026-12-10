"""Verify page boundaries, complete coverage, and subpath navigation."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs))


class PaginationTest(unittest.TestCase):
    def test_boundaries_and_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for number in range(11):
                post = root / 'content' / 'posts' / f'post-{number:02}'
                post.mkdir(parents=True)
                (post / 'index.md').write_text(
                    f'---\ntitle: 文章{number}\ndate: 2024-01-{number + 1:02}\n'
                    'tags: [共同标签]\ncategories: 共同分类\n---\n正文', encoding='utf-8')
            for size, base in [(None, ''), (4, '/journal'), (11, ''), (1, '/journal')]:
                with self.subTest(size=size, base=base):
                    config = json.loads((ROOT / 'examples/site.json').read_text())
                    config.pop('posts_per_page', None)
                    if size is not None:
                        config['posts_per_page'] = size
                    config_path = root / 'site.json'
                    config_path.write_text(json.dumps(config))
                    output = root / 'output'
                    env = dict(os.environ, BLOG_CONTENT_DIR=str(root / 'content'),
                               BLOG_CONFIG=str(config_path), BLOG_OUTPUT_DIR=str(output),
                               BLOG_BASE_PATH=base)
                    env.pop('BLOG_ASSETS_DIR', None)
                    subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                   env=env, check=True, capture_output=True)
                    tag = next((output / 'tags').glob('*/index.html')).parent.relative_to(output)
                    category = next((output / 'categories').glob('*/index.html')).parent.relative_to(output)
                    for start in [Path('.'), tag, category]:
                        current = start
                        seen = []
                        previous = None
                        number = 1
                        while True:
                            parser = Links()
                            parser.feed((output / current / 'index.html').read_text())
                            total = (11 + (size or 10) - 1) // (size or 10)
                            numbered = [a for a in parser.links if a.get('aria-label', '').startswith('Page ')]
                            if total > 1:
                                self.assertEqual([a['aria-label'] for a in numbered],
                                                 [f'Page {n}' for n in range(max(1, number - 3), min(total, number + 3) + 1)])
                                html = (output / current / 'index.html').read_text()
                                self.assertEqual(html.count('class="pagination-gap"'),
                                                 int(number - 3 > 1) + int(number + 3 < total))
                                self.assertEqual([a['aria-label'] for a in numbered if a.get('aria-current') == 'page'],
                                                 [f'Page {number}'])
                                last = next((a for a in parser.links if a.get('aria-label') == 'Last page'), None)
                                first = next((a for a in parser.links if a.get('aria-label') == 'First page'), None)
                                self.assertEqual(first is not None, number > 1)
                                self.assertEqual(last is not None, number < total)
                                for n, link in zip(range(max(1, number - 3), min(total, number + 3) + 1), numbered):
                                    destination = start if n == 1 else start / 'page' / str(n)
                                    relative_path = destination.as_posix()
                                    expected = base + '/' + (relative_path + '/' if relative_path != '.' else '')
                                    self.assertEqual(link['href'], expected)
                            else:
                                self.assertFalse(numbered)
                            articles = [a['href'] for a in parser.links
                                        if a['href'].startswith(base + '/posts/')]
                            self.assertLessEqual(len(articles), size or 10)
                            self.assertGreater(len(articles), 0)
                            seen.extend(articles)
                            prev = next((a['href'] for a in parser.links if a.get('rel') == 'prev'), None)
                            self.assertEqual(prev, previous)
                            following = next((a['href'] for a in parser.links if a.get('rel') == 'next'), None)
                            if not following:
                                break
                            relative = current.as_posix()
                            previous = base + '/' + (relative + '/' if relative != '.' else '')
                            current = Path(following[len(base):].strip('/'))
                            number += 1
                        self.assertEqual(seen, [base + f'/posts/post-{n:02}/' for n in reversed(range(11))])
                    search = (output / 'all-posts/index.html').read_text()
                    self.assertIn(f'data-page-size="{size or 10}"', search)
            for invalid in [0, -1, True, '10']:
                config['posts_per_page'] = invalid
                config_path.write_text(json.dumps(config))
                result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                        env=env, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('posts_per_page', result.stderr)


if __name__ == '__main__':
    unittest.main()
