"""Exercise statement markup through the same build used for published posts."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TheoremTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'out'
        self.config = self.root / 'site.json'
        self.env = dict(os.environ, BLOG_CONTENT_DIR=str(self.root / 'blog'),
                        BLOG_OUTPUT_DIR=str(self.out), BLOG_CONFIG=str(self.config),
                        BLOG_BASE_PATH='/notes')
        self.env.pop('BLOG_ASSETS_DIR', None)
        self.env.pop('BLOG_UPDATED_DATES', None)

    def post(self, name, body):
        folder = self.root / 'blog/posts' / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'index.md').write_text(f'---\ntitle: {name}\ndate: 2025-01-01\n---\n\n{body}')

    def build(self, lang='en', theme='default', check=True):
        self.config.write_text(json.dumps(dict(title='Test', base_path='', language=lang, theme=theme)))
        return subprocess.run([sys.executable, str(ROOT / 'build.py')], env=self.env,
                              check=check, text=True, capture_output=True)

    def test_labels_references_and_proofs(self):
        self.post('math', '''## Overview

See [](#result), [custom](#result) and [](#paper).

::: definition
Inline $x$.
:::

::: {.lemma #paper number="4.3"}
1. First
2. Second
:::

::: {.proof .collapse title="A < B & C"}
$$x^2$$
:::

::: {.theorem #result title="Parity"}
Text.
:::

::: proof
By [](#paper).
:::

::: example
An example.
:::

::: remark
A remark.
:::

::: corollary
Done.
:::

::: {.sidebar title="Untouched"}
Ordinary div.
:::

```
::: theorem
```
''')
        self.post('second', '::: axiom\nNew post.\n:::\n')
        for lang, theme, labels in [
            ('zh-CN', 'default', ['定义 1', '引理 4.3', '定理 2', '推论 3', '公理 1', '证明', '例', '注']),
            ('en', 'journal', ['Definition 1', 'Lemma 4.3', 'Theorem 2', 'Corollary 3',
                               'Axiom 1', 'Proof', 'Example', 'Remark']),
        ]:
            with self.subTest(language=lang):
                self.build(lang, theme)
                html = ' '.join((self.out / 'posts/math/index.html').read_text().split())
                index = {p['title']: p['body'] for p in json.loads((self.out / 'search.json').read_text())}
                definition, lemma, theorem, corollary, axiom, proof, example, remark = labels
                self.assertIn(axiom, index['second'])
                for label in (definition, lemma, theorem, corollary, proof, example, remark):
                    self.assertIn(label, index['math'])
                title = theorem + ('（Parity）' if lang == 'zh-CN' else ' (Parity)')
                self.assertIn(f'<strong>{title}</strong>', html)
                self.assertIn(title, index['math'])
                self.assertNotIn('toc-result', html)
                self.assertIn('toc-overview', html)
                self.assertIn(f'<a href="#result">{theorem}</a>', html)
                self.assertIn('<a href="#result">custom</a>', html)
                self.assertEqual(html.count(f'<a href="#paper">{lemma}</a>'), 2)
                self.assertIn(f'<details><summary>{proof}', html)
                self.assertIn('A &lt; B &amp; C', html)
                self.assertIn('<span class="math display">x^2</span>', html)
                self.assertIn('<ol type="1">', html)
                self.assertEqual(html.count('class="qed">□</span>'), 2)
                self.assertIn('class="sidebar" title="Untouched"', html)
                self.assertIn('<code>::: theorem</code>', html)

    def test_nested_order_and_id_conflicts(self):
        self.post('math', ''':::: proposition
Outer

::: conjecture
Inner
:::
::::

::: {.invariant #inv}
Always
:::

[](#missing)
''')
        self.assertIn('Unknown statement reference #missing', self.build().stderr)
        body = json.loads((self.out / 'search.json').read_text())[0]['body']
        self.assertIn('Proposition 1', body)
        self.assertIn('Conjecture 2', body)
        self.assertIn('Invariant 3', body)
        for other in ('## Section {#x}', '::: {.lemma #x}\nLemma.\n:::'):
            self.post('math', f'{other}\n\n::: {{.theorem #x}}\nTheorem.\n:::\n')
            result = self.build(check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Duplicate statement ID: #x', result.stderr)


if __name__ == '__main__':
    unittest.main()
