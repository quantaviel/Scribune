'use strict';
const vscode = require('vscode');
const path = require('node:path');
const { runScribune } = require('./client');
const { ScribuneSidebar, titles } = require('./sidebar');

function contains(root, file) {
    const relative = path.relative(root, file);
    return relative === '' || (!relative.startsWith('..' + path.sep) && relative !== '..' && !path.isAbsolute(relative));
}

async function selectRepository(api, sourceControl) {
    if (sourceControl?.rootUri) {
        return api.repositories.find(repo => repo.rootUri.toString() === sourceControl.rootUri.toString());
    }
    const uri = vscode.window.activeTextEditor?.document.uri;
    const active = uri && api.getRepository(uri);
    if (active) return active;
    if (api.repositories.length === 1) return api.repositories[0];
    if (!api.repositories.length) throw new Error('Open your content repository in VS Code first.');
    const selected = await vscode.window.showQuickPick(api.repositories.map(repo => ({
        label: path.basename(repo.rootUri.fsPath), description: repo.rootUri.fsPath, repo
    })), { placeHolder: 'Select a content repository' });
    return selected?.repo;
}

async function activate(context) {
    const extension = vscode.extensions.getExtension('vscode.git');
    const git = (await extension.activate()).getAPI(1);
    const output = vscode.window.createOutputChannel('Scribune');
    const executable = path.join(context.extensionPath, 'bin', process.platform === 'win32' ? 'scribune.exe' : 'scribune');
    const busy = new Set();
    const sidebar = new ScribuneSidebar(git, busy);
    context.subscriptions.push(sidebar, vscode.window.createTreeView('scribune.repositories', { treeDataProvider: sidebar }));
    const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 20);
    status.text = '$(book) Scribune';
    status.tooltip = 'Open the Scribune sidebar';
    status.command = 'workbench.view.extension.scribune';
    const updateStatus = () => git.repositories.length ? status.show() : status.hide();
    updateStatus();
    context.subscriptions.push(output, status, git.onDidOpenRepository(updateStatus), git.onDidCloseRepository(updateStatus));
    context.subscriptions.push(vscode.commands.registerCommand('scribune.showOutput', () => output.show()));

    async function runOperation(sourceControl, work) {
        if (!vscode.workspace.isTrusted) return;
        let repo;
        let key;
        let acquired = false;
        try {
            repo = await selectRepository(git, sourceControl);
            if (!repo) return;
            key = repo.rootUri.toString();
            if (busy.has(key)) {
                vscode.window.showInformationMessage('Wait for the current operation in this repository to finish.');
                return;
            }
            busy.add(key);
            acquired = true;
            sidebar.changed.fire();
            await work(repo);
        } catch (error) {
            if (acquired) sidebar.setState(repo, 'Failed · See logs');
            output.appendLine(String(error));
            const detail = error.code === 'ENOENT' || error.code === 'EACCES'
                ? 'The bundled CLI is missing or cannot run. Reinstall the extension for your platform.'
                : error.message.split('\n')[0];
            const choice = await vscode.window.showErrorMessage(`Scribune: ${detail}`, titles['scribune.showOutput']);
            if (choice) output.show();
        } finally {
            if (acquired) {
                busy.delete(key);
                sidebar.changed.fire();
            }
        }
    }

    context.subscriptions.push(vscode.commands.registerCommand('scribune.newArticle', sourceControl => runOperation(sourceControl, async repo => {
        const dialogTitle = `Scribune: ${titles['scribune.newArticle']}`;
        const title = await vscode.window.showInputBox({
            title: dialogTitle, prompt: 'Post title', ignoreFocusOut: true,
            validateInput: value => !value.trim() || /[\r\n]/.test(value) || value.trim().length > 200
                ? 'Enter a single-line title with 1–200 characters.' : undefined
        });
        if (title === undefined) return;
        const slug = await vscode.window.showInputBox({
            title: dialogTitle, prompt: 'URL slug', placeHolder: 'binary-search', ignoreFocusOut: true,
            validateInput: value => value.length > 80 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value) || /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/.test(value)
                ? 'Use up to 80 lowercase letters, digits, and single hyphens between words. Avoid reserved names.' : undefined
        });
        if (slug === undefined) return;
        sidebar.setState(repo, 'Creating post…');
        output.appendLine(`\nCreating post ${slug} in ${repo.rootUri.fsPath}`);
        const result = await runScribune(executable, repo.rootUri.fsPath,
            ['new', slug, '--title', title.trim()], ['created'], () => {}, text => output.append(text));
        const document = await vscode.workspace.openTextDocument(vscode.Uri.file(result.path));
        await vscode.window.showTextDocument(document, { preview: false });
        sidebar.setState(repo, `Created ${result.slug}`);
        await repo.status();
    })));

    context.subscriptions.push(vscode.commands.registerCommand('scribune.upload', sourceControl => runOperation(sourceControl, async repo => {
        let message;
        let committed = false;
        sidebar.setState(repo, 'Uploading…');
        try {
            await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification,
                title: `Scribune: Uploading changes from ${path.basename(repo.rootUri.fsPath)}`, cancellable: false }, async () => {
                for (const document of vscode.workspace.textDocuments) {
                    if (document.isDirty && document.uri.scheme === 'file' && contains(repo.rootUri.fsPath, document.uri.fsPath)) {
                        if (!await document.save()) throw new Error('Could not save all files. Upload canceled.');
                    }
                }
                output.appendLine(`\nUploading changes from ${repo.rootUri.fsPath}`);
                const result = await runScribune(executable, repo.rootUri.fsPath, ['upload'], ['uploaded', 'empty'], event => {
                    if (event.event === 'message') {
                        message = event.message;
                        repo.inputBox.value = message;
                    } else if (event.event === 'committed') {
                        committed = true;
                        if (repo.inputBox.value === message) repo.inputBox.value = '';
                    }
                }, text => output.append(text));
                const summary = result.event === 'empty' ? 'Nothing to upload' : `Uploaded ${result.sha.slice(0, 12)}`;
                sidebar.setState(repo, summary);
                await repo.status();
                const next = result.event === 'uploaded' ? ' Check GitHub Actions for deployment status.' : '';
                vscode.window.showInformationMessage(`Scribune: ${summary}.${next}`);
            });
        } finally {
            // Keep generated text after a rejected commit, clear only after commit succeeds.
            if (committed && repo.inputBox.value === message) repo.inputBox.value = '';
        }
    })));
    return { sidebar };
}
exports.activate = activate;
