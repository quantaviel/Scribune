'use strict';
const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { createRequire } = require('node:module');

exports.run = async function () {
    const root = process.env.SCRIBUNE_TEST_REPO;
    assert.ok(root, 'Set SCRIBUNE_TEST_REPO');
    const extension = vscode.extensions.getExtension('quantaviel.scribune');
    assert.ok(extension);
    const { sidebar } = await extension.activate();
    const api = (await vscode.extensions.getExtension('vscode.git').activate()).getAPI(1);
    let repo;
    for (let i = 0; i < 100 && !repo; i++) {
        repo = api.repositories.find(r => r.rootUri.fsPath === root);
        if (!repo) await new Promise(resolve => setTimeout(resolve, 100));
    }
    assert.ok(repo, 'Git repository detected');
    assert.equal(extension.packageJSON.displayName, 'Scribune');
    const git = (...args) => execFileSync('git', ['-C', root, ...args], { encoding: 'utf8' }).trim();
    const bundled = path.join(extension.extensionPath, 'bin', process.platform === 'win32' ? 'scribune.exe' : 'scribune');
    fs.accessSync(bundled, fs.constants.X_OK);
    assert.equal(extension.packageJSON.contributes.configuration, undefined, 'No executable path configuration required');
    await vscode.commands.executeCommand('workbench.view.extension.scribune');
    await vscode.commands.executeCommand('scribune.repositories.focus');
    const initialNode = sidebar.getChildren().find(item => item.rootUri.fsPath === root);
    const actions = sidebar.getChildren(initialNode);
    assert.deepEqual(actions.map(item => item.label), ['New Post', 'Upload Changes', 'Show Logs']);
    for (const action of actions) {
        const entry = extension.packageJSON.contributes.commands.find(c => c.command === action.command.command);
        assert.equal(entry.category, 'Scribune');
        assert.equal(entry.title, action.label);
        assert.equal(action.command.title, action.label);
    }
    const createAction = actions.find(item => item.command?.command === 'scribune.newArticle');
    assert.ok(createAction, 'Sidebar exposes new article');
    const headBeforeCreate = git('rev-parse', 'HEAD');
    const stagedBeforeCreate = git('diff', '--cached', '--name-only');
    const slug = `plugin-article-${Date.now()}`;
    // VS Code APIs are scoped by extension; use the installed extension's API.
    const extensionVscode = createRequire(path.join(extension.extensionPath, 'src/extension.js'))('vscode');
    const originalInput = extensionVscode.window.showInputBox;
    const answers = ['新建测试文章', slug];
    extensionVscode.window.showInputBox = async options => {
        assert.equal(options.title, 'Scribune: New Post');
        assert.equal(options.prompt, answers.length === 2 ? 'Post title' : 'URL slug');
        const answer = answers.shift();
        assert.equal(options.validateInput(answer), undefined);
        return answer;
    };
    try {
        await vscode.commands.executeCommand(createAction.command.command, ...createAction.command.arguments);
    } finally { extensionVscode.window.showInputBox = originalInput; }
    assert.equal(answers.length, 0, 'Both prompts shown');
    const createdPath = path.join(root, 'posts', slug, 'index.md');
    assert.equal(vscode.window.activeTextEditor.document.uri.fsPath, createdPath);
    assert.match(fs.readFileSync(createdPath, 'utf8'), /title: "新建测试文章"/);
    assert.equal(git('rev-parse', 'HEAD'), headBeforeCreate, 'Creation does not commit');
    assert.equal(git('diff', '--cached', '--name-only'), stagedBeforeCreate, 'Creation does not stage');
    assert.match(sidebar.getChildren().find(item => item.id === initialNode.id).description, /Created /);
    // Cancelling input leaves the new-article list untouched.
    const postsBeforeCancel = fs.readdirSync(path.join(root, 'posts'));
    extensionVscode.window.showInputBox = async () => undefined;
    try {
        await vscode.commands.executeCommand(createAction.command.command, ...createAction.command.arguments);
    } finally { extensionVscode.window.showInputBox = originalInput; }
    assert.deepEqual(fs.readdirSync(path.join(root, 'posts')), postsBeforeCancel);
    const doc = await vscode.workspace.openTextDocument(path.join(root, 'post.md'));
    await vscode.window.showTextDocument(doc);
    const edit = new vscode.WorkspaceEdit();
    edit.insert(doc.uri, new vscode.Position(1, 0), '\nSaved by plugin\n');
    await vscode.workspace.applyEdit(edit);
    assert.equal(doc.isDirty, true);
    // Slow commit hook gives the actual SCM input time to display the generated message.
    fs.writeFileSync(path.join(root, '.git/hooks/pre-commit'), '#!/bin/sh\nsleep 2\n', { mode: 0o755 });
    await vscode.commands.executeCommand('workbench.view.extension.scribune');
    await vscode.commands.executeCommand('scribune.repositories.focus');
    const node = sidebar.getChildren().find(item => item.rootUri.fsPath === root);
    assert.ok(node, 'Sidebar lists the article repository');
    assert.match(node.description, /main/);
    const uploadAction = sidebar.getChildren(node).find(item => item.command?.command === 'scribune.upload');
    assert.ok(uploadAction, 'Sidebar exposes one-click upload');
    const uploading = vscode.commands.executeCommand(uploadAction.command.command, ...uploadAction.command.arguments);
    let filled = false;
    for (let i = 0; i < 150 && !filled; i++) {
        filled = repo.inputBox.value.startsWith('Upload content: add 1, update 1');
        if (!filled) await new Promise(resolve => setTimeout(resolve, 100));
    }
    assert.ok(filled, 'Generated message filled in real SCM input');
    assert.match(repo.inputBox.value, /提交时间：/);
    assert.match(repo.inputBox.value, /文件修改时间：/);
    assert.match(repo.inputBox.value, /文章：/);
    assert.match(repo.inputBox.value, /\+ Saved by plugin/);
    assert.match(sidebar.getChildren().find(item => item.id === node.id).description, /Uploading…/);
    assert.equal(sidebar.getChildren(node)[1].label, 'Working…');
    assert.ok(sidebar.getChildren(node).slice(0, 2).every(item => !item.command), 'Creation and upload disabled while busy');
    await uploading;
    assert.equal(doc.isDirty, false);
    assert.equal(repo.inputBox.value, '');
    assert.equal(git('rev-parse', 'HEAD'), git('rev-parse', '@{upstream}'));
    assert.match(git('log', '-1', '--format=%B'), /Upload content: add 1, update 1/);
    assert.match(fs.readFileSync(path.join(root, 'post.md'), 'utf8'), /Saved by plugin/);
    assert.equal(git('status', '--porcelain'), '');
    assert.match(sidebar.getChildren().find(item => item.id === node.id).description, /Uploaded /);
    assert.ok(sidebar.getChildren(node).find(item => item.command?.command === 'scribune.upload'), 'Upload re-enabled after completion');
    assert.ok(sidebar.getChildren(node).find(item => item.command?.command === 'scribune.newArticle'), 'New article re-enabled after completion');
    assert.match(git('show', `HEAD:posts/${slug}/index.md`), /title: "新建测试文章"/);
    console.log('SCRIBUNE_EXTENSION_TEST_PASSED');
};
