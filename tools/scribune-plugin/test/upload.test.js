'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { runScribune } = require('../src/client');

function fixture(t) {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'scribune-plugin-'));
    t.after(() => fs.rmSync(root, { recursive: true, force: true }));
    const repo = path.join(root, 'author');
    const remote = path.join(root, 'remote.git');
    const git = (cwd, ...args) => execFileSync('git', ['-C', cwd, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
    git(root, 'init', '--bare', remote);
    git(root, 'init', '-b', 'main', repo);
    git(repo, 'config', 'user.name', 'Scribune Test');
    git(repo, 'config', 'user.email', 'scribune@example.invalid');
    git(repo, 'remote', 'add', 'origin', remote);
    const executable = path.join(root, 'scribune');
    const script = `#!/usr/bin/env python3\nimport runpy\nrunpy.run_path(${JSON.stringify(path.resolve(__dirname, '../../scribune/scribune.py'))}, run_name='__main__')\n`;
    fs.writeFileSync(executable, script, { mode: 0o755 });
    return { root, repo, remote, git, executable };
}

test('actual Scribune emits message before commit and uploads; retry creates no empty commit', async t => {
    const f = fixture(t);
    fs.writeFileSync(path.join(f.repo, '文章.md'), '# Article');
    const events = [];
    const result = await runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], event => {
        if (event.event === 'message') {
            assert.match(event.message, /Upload content: add 1/);
            assert.match(event.message, /提交时间：/);
            assert.match(event.message, /文件修改时间：/);
            assert.match(event.message, /文章：Article/);
            assert.match(event.message, /\+ # Article/);
            assert.throws(() => f.git(f.repo, 'rev-parse', '--verify', 'HEAD'));
        }
        events.push(event.event);
    }, () => {});
    assert.deepEqual(events, ['message', 'committed', 'uploaded']);
    assert.equal(f.git(f.remote, 'rev-parse', 'refs/heads/main'), result.sha);
    const repeat = [];
    await runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], event => repeat.push(event.event), () => {});
    assert.deepEqual(repeat, ['uploaded']);
    assert.equal(f.git(f.repo, 'rev-list', '--count', 'HEAD'), '1');
});

test('push rejection preserves commit and reports error without uploaded event', async t => {
    const f = fixture(t);
    const hook = path.join(f.remote, 'hooks/pre-receive');
    fs.writeFileSync(hook, '#!/bin/sh\nexit 1\n', { mode: 0o755 });
    fs.writeFileSync(path.join(f.repo, 'post.md'), '# Post');
    const events = [];
    await assert.rejects(runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], event => events.push(event.event), () => {}), /本地提交/);
    assert.deepEqual(events, ['message', 'committed']);
    fs.unlinkSync(hook);
    const result = await runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], () => {}, () => {});
    assert.equal(f.git(f.repo, 'rev-parse', 'HEAD'), result.sha);
    assert.equal(f.git(f.repo, 'rev-list', '--count', 'HEAD'), '1');
});

test('missing bundled executable reports ENOENT', async t => {
    const f = fixture(t);
    await assert.rejects(runScribune(path.join(f.root, 'missing'), f.repo, ['upload'], ['uploaded', 'empty'], () => {}, () => {}), { code: 'ENOENT' });
});

test('unsupported protocol is not reported as success', async t => {
    const f = fixture(t);
    fs.writeFileSync(f.executable, '#!/bin/sh\necho legacy-output\n', { mode: 0o755 });
    await assert.rejects(runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], () => {}, () => {}), /Reinstall the extension/);
});


test('new article creates a file with metadata without staging or committing', async t => {
    const f = fixture(t);
    const events = [];
    const created = await runScribune(f.executable, f.repo,
        ['new', 'new-article', '--title', '中文新文章'], ['created'], event => events.push(event.event), () => {});
    assert.deepEqual(events, ['created']);
    assert.equal(fs.realpathSync(created.path), fs.realpathSync(path.join(f.repo, 'posts/new-article/index.md')));
    assert.match(fs.readFileSync(created.path, 'utf8'), /title: "中文新文章"/);
    assert.match(created.date, /^\d{4}-\d{2}-\d{2}$/);
    assert.equal(f.git(f.repo, 'diff', '--cached', '--name-only'), '');
    assert.throws(() => f.git(f.repo, 'rev-parse', '--verify', 'HEAD'));
    const original = fs.readFileSync(created.path, 'utf8');
    await assert.rejects(runScribune(f.executable, f.repo,
        ['new', 'new-article', '--title', '不能覆盖'], ['created'], () => {}, () => {}));
    assert.equal(fs.readFileSync(created.path, 'utf8'), original);
    const uploaded = await runScribune(f.executable, f.repo, ['upload'], ['uploaded', 'empty'], () => {}, () => {});
    assert.equal(f.git(f.remote, 'rev-parse', 'refs/heads/main'), uploaded.sha);
});

test('new action rejects upload outcome instead of treating wrong protocol as creation', async t => {
    const f = fixture(t);
    fs.writeFileSync(f.executable, `#!/bin/sh\necho '{"event":"uploaded"}'\n`, { mode: 0o755 });
    await assert.rejects(runScribune(f.executable, f.repo,
        ['new', 'unused', '--title', 'Unused'], ['created'], () => {}, () => {}), /Reinstall the extension/);
});
