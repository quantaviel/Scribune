"""Check tag/category navigation, safe URLs, and subpath deployment."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.items.append(dict(attrs))


class TagNavigationTest(unittest.TestCase):
    def test_cloud_and_article_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            content = root / "content"
            for name, title, created, tags in [
                ("old", "较早文章", "2020-01-01", ["数学", "../", "C++/C#"]),
                ("new", "较新文章", "2024-01-01", ["数学"]),
            ]:
                folder = content / "posts" / name
                folder.mkdir(parents=True)
                (folder / "index.md").write_text(
                    f"---\ntitle: {title}\ndate: {created}\ntags: "
                    + json.dumps(tags, ensure_ascii=False) + "\ncategories: "
                    + json.dumps(tags[0], ensure_ascii=False) + "\n---\n正文",
                    encoding="utf-8",
                )
            for base in ("", "/journal"):
                with self.subTest(base=base):
                    output = root / "output"
                    env = dict(os.environ, BLOG_CONTENT_DIR=str(content),
                               BLOG_OUTPUT_DIR=str(output), BLOG_BASE_PATH=base)
                    env.pop("BLOG_CONFIG", None)
                    env.pop("BLOG_ASSETS_DIR", None)
                    subprocess.run([sys.executable, str(ROOT / "build.py")],
                                   env=env, check=True, capture_output=True)
                    links = Links()
                    cloud = (output / "tags" / "index.html").read_text()
                    links.feed(cloud)
                    tags = {item["id"]: item for item in links.items if "id" in item}
                    self.assertEqual(set(tags), {"数学", "../", "C++/C#"})
                    self.assertEqual(tags['数学']['aria-label'], '数学 (2 posts)')
                    self.assertEqual(tags['C++/C#']['aria-label'], 'C++/C# (1 post)')
                    self.assertEqual(len({tag["href"] for tag in tags.values()}), 3)
                    self.assertNotIn("较早文章", cloud)
                    self.assertGreater(
                        float(tags["数学"]["style"].split(":")[1].removesuffix("rem")),
                        float(tags["../"]["style"].split(":")[1].removesuffix("rem")),
                    )
                    for name, tag in tags.items():
                        relative = unquote(urlsplit(tag["href"]).path)[len(base):].lstrip("/")
                        detail = (output / relative / "index.html").read_text()
                        self.assertIn("较早文章", detail)
                        if name == "数学":
                            self.assertLess(detail.index("较新文章"), detail.index("较早文章"))
                        else:
                            self.assertNotIn("较新文章", detail)
                    links = Links()
                    category_index = (output / "categories" / "index.html").read_text()
                    links.feed(category_index)
                    categories = {item["id"]: item for item in links.items if "id" in item}
                    self.assertEqual(set(categories), {"数学"})
                    self.assertNotIn("较早文章", category_index)
                    self.assertNotIn("较新文章", category_index)
                    for name, category in categories.items():
                        relative = urlsplit(category["href"]).path[len(base):].lstrip("/")
                        detail = (output / relative / "index.html").read_text()
                        self.assertIn("All Categories", detail)
                        self.assertIn("较早文章", detail)
                        if name == "数学":
                            self.assertLess(detail.index("较新文章"), detail.index("较早文章"))
                        else:
                            self.assertNotIn("较新文章", detail)
                    article = (output / "posts" / "old" / "index.html").read_text()
                    for category in categories.values():
                        self.assertIn(f'href="{category["href"]}"', article)
                    for tag in tags.values():
                        self.assertIn(f'href="{tag["href"]}"', article)

    def test_single_category_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            post = root / 'content/posts/sample'
            post.mkdir(parents=True)
            env = dict(os.environ, BLOG_CONTENT_DIR=str(root / 'content'),
                       BLOG_OUTPUT_DIR=str(root / 'output'))
            for key in ('BLOG_CONFIG', 'BLOG_ASSETS_DIR', 'BLOG_BASE_PATH'):
                env.pop(key, None)
            for categories, valid in [(None, True), ('', True), ('数学', True),
                                      ('C++/C#', True), ([], False), (['数学'], False),
                                      (['数学', '学习笔记'], False), (True, False), ({'a': 'b'}, False)]:
                with self.subTest(categories=categories):
                    metadata = '' if categories is None else 'categories: ' + json.dumps(categories, ensure_ascii=False) + '\n'
                    (post / 'index.md').write_text(
                        '---\ntitle: 单分类测试\ndate: 2024-01-01\n'
                        'tags: [数学, 分析, 学习笔记]\n' + metadata + '---\n正文', encoding='utf-8')
                    result = subprocess.run([sys.executable, str(ROOT / 'build.py')],
                                            env=env, text=True, capture_output=True)
                    if valid:
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn('sample/index.md', result.stderr)
                        self.assertIn('categories 应为单个字符串', result.stderr)
                        # Failed builds must not replace the last successful site.
                        self.assertTrue((root / 'output/index.html').is_file())


if __name__ == "__main__":
    unittest.main()
