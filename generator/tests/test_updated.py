"""Publication dates drive ordering and only revised articles show an update."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpdatedTest(unittest.TestCase):
    def test_pushed_timestamp_order_timezone_and_initial_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for slug, created in [('old', '2020-01-01'), ('new', '2025-01-01'),
                                  ('same-day', '2026-12-08')]:
                folder = root / 'content/posts' / slug
                folder.mkdir(parents=True)
                (folder / 'index.md').write_text(
                    f'---\ntitle: {slug}\ndate: {created}\ntags: [共享]\n'
                    'categories: 技术\n---\n正文', encoding='utf-8')
            updates = root / 'updates.json'
            updates.write_text(json.dumps({
                'posts/old/index.md': '2026-12-08T01:00:00+00:00',
                'posts/same-day/index.md': '2026-12-08T02:00:00+00:00',
            }))
            config = json.loads((ROOT / 'examples/site.json').read_text())
            for theme, language in (('default', 'en'), ('journal', 'zh-CN')):
                config['theme'] = theme
                config['language'] = language
                (root / 'site.json').write_text(json.dumps(config))
                env = dict(os.environ, BLOG_CONTENT_DIR=str(root / 'content'),
                           BLOG_OUTPUT_DIR=str(root / 'output'), BLOG_BASE_PATH='',
                           BLOG_CONFIG=str(root / 'site.json'), BLOG_UPDATED_DATES=str(updates))
                env.pop('BLOG_ASSETS_DIR', None)
                result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                        env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = root / 'output'
                data = json.loads((output / 'search.json').read_text())
                self.assertEqual([p['title'] for p in data], ['same-day', 'old', 'new'])
                self.assertEqual(data[1]['updated_display'], '2026-12-08 09:00:00')
                self.assertEqual(data[2]['updated'], data[2]['date'])
                for page in [output / 'index.html', output / 'all-posts/index.html',
                             *output.glob('tags/*/index.html'),
                             *output.glob('categories/*/index.html')]:
                    html = page.read_text()
                    self.assertLess(html.index('>same-day</a>'), html.index('>old</a>'))
                    self.assertLess(html.index('>old</a>'), html.index('>new</a>'))
                self.assertIn('2026-12-08 09:00:00', (output / 'posts/old/index.html').read_text())
                updated_label = 'Updated: ' if language == 'en' else '修改：'
                self.assertIn(f' · {updated_label}<time',
                              (output / 'posts/same-day/index.html').read_text())
                self.assertNotIn(f' · {updated_label}<time',
                                 (output / 'posts/new/index.html').read_text())


if __name__ == '__main__':
    unittest.main()
