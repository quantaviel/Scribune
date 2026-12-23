'use strict';
const vscode = require('vscode');
const path = require('node:path');
const { commands } = require('../package.json').contributes;
const titles = Object.fromEntries(commands.map(({ command, title }) => [command, title]));

class ScribuneSidebar {
    constructor(git, busy) {
        this.git = git;
        this.busy = busy;
        this.states = new Map();
        this.listeners = new Map();
        this.changed = new vscode.EventEmitter();
        this.onDidChangeTreeData = this.changed.event;
        const watch = repo => {
            this.listeners.set(repo, repo.state.onDidChange(() => this.changed.fire()));
            this.changed.fire();
        };
        git.repositories.forEach(watch);
        this.subscriptions = [git.onDidOpenRepository(watch), git.onDidCloseRepository(repo => {
            this.listeners.get(repo)?.dispose();
            this.listeners.delete(repo);
            this.states.delete(repo.rootUri.toString());
            this.changed.fire();
        })];
    }

    setState(repo, text) {
        this.states.set(repo.rootUri.toString(), text);
        this.changed.fire();
    }

    getTreeItem(item) { return item; }

    getChildren(item) {
        if (item) {
            const processing = this.busy.has(item.rootUri.toString());
            const upload = new vscode.TreeItem(processing ? 'Working…' : titles['scribune.upload']);
            upload.iconPath = new vscode.ThemeIcon(processing ? 'loading~spin' : 'cloud-upload');
            upload.tooltip = 'Save files, generate a commit message, and push all changes in this repository';
            if (!processing) upload.command = { command: 'scribune.upload', title: upload.label, arguments: [{ rootUri: item.rootUri }] };
            const create = new vscode.TreeItem(titles['scribune.newArticle']);
            create.iconPath = new vscode.ThemeIcon('new-file');
            create.tooltip = 'Enter a title and URL slug to create and open a Markdown post';
            if (!processing) create.command = { command: 'scribune.newArticle', title: create.label, arguments: [{ rootUri: item.rootUri }] };
            const logs = new vscode.TreeItem(titles['scribune.showOutput']);
            logs.iconPath = new vscode.ThemeIcon('output');
            logs.command = { command: 'scribune.showOutput', title: logs.label };
            return [create, upload, logs];
        }
        return this.git.repositories.map(repo => {
            const node = new vscode.TreeItem(path.basename(repo.rootUri.fsPath), vscode.TreeItemCollapsibleState.Expanded);
            node.rootUri = repo.rootUri;
            node.id = repo.rootUri.toString();
            node.contextValue = 'scribuneRepository';
            node.iconPath = new vscode.ThemeIcon('repo');
            const state = this.states.get(node.id) || 'Ready';
            node.description = `${repo.state.HEAD?.name || 'No branch'} · ${state}`;
            node.tooltip = `${repo.rootUri.fsPath}\n${state}`;
            return node;
        });
    }

    dispose() {
        this.subscriptions.forEach(subscription => subscription.dispose());
        this.listeners.forEach(listener => listener.dispose());
        this.changed.dispose();
    }
}
module.exports = { ScribuneSidebar, titles };
