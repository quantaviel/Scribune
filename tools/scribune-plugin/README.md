# Scribune for VS Code

Create Markdown posts, edit them in VS Code, and push your changes from the [Scribune](https://github.com/quantaviel/Scribune) sidebar. The extension bundles the [Scribune CLI](https://github.com/quantaviel/Scribune/blob/main/tools/scribune/README.md) and its Python runtime. It uses your existing Git identity, credentials, hooks, and signing settings.

[Installation](#installation) · [Commands](#commands) · [Create a post](#create-a-post) · [Upload changes](#upload-changes) · [Build and test](#build-and-test)

## Installation

1. Install Git and enable the built-in Git extension in VS Code 1.85 or later.
2. Choose a VSIX that matches the **extension host** or [build one from source](#build-and-test). For Remote SSH, WSL, and Dev Containers, use the remote environment's operating system and architecture.
3. In the Extensions view, open the **…** menu, select **Install from VSIX…**, and choose the package.
4. Open your content repository in a trusted workspace. Select **Scribune** in the Activity Bar to see your repositories, branches, and latest operation results.

## Commands

Choose an action under a repository in the **Posts** view or use the Command Palette.

| Command Palette | Action |
| --- | --- |
| `Scribune: New Post` | Create a post and open it in the editor |
| `Scribune: Upload Changes` | Save changes, commit, and push |
| `Scribune: Show Logs` | Open the Scribune output channel |

In a workspace with multiple repositories, Scribune uses the repository you click. If you run a command without selecting one, it checks the active editor and prompts you to choose if needed. Each repository can run one operation at a time.

## Create a post

Select **New Post** and enter a title and a URL slug. For example, `binary-search` creates `posts/binary-search/index.md` with your title, today's date, and empty fields for tags, category, and description.

Keep the slug to 80 characters or fewer. Use lowercase ASCII letters and digits, with single hyphens between words. Scribune rejects reserved device names and existing folders. You can cancel either prompt without creating a file. Creating a post leaves it local and unstaged.

## Upload changes

Review the entire repository in Source Control before selecting **Upload Changes**. This action commits and pushes automatically.

1. Scribune saves modified files open in the selected repository. A failed or canceled save stops the upload.
2. It stages additions, edits, and deletions across the repository, including previously staged changes. Git's ignore rules apply.
3. It generates a commit message from the staged diff, including file statistics and short excerpts of Markdown changes. The message appears in the Source Control input and clears after a successful commit. If a hook rejects the commit, the message stays visible.
4. It pushes to the current branch's upstream. If the branch has no upstream, Scribune pushes to the same branch name on `origin` and sets up tracking.

If a push fails, the local commit remains available. Select **Show Logs**, resolve the problem, and retry the upload. Scribune can push pending commits without creating an empty one.

A successful upload confirms the Git push. If you use the [deployment workflow](https://github.com/quantaviel/Scribune/blob/main/tools/deploy/README.md), check GitHub Actions in your content repository for the publication result.

## Build and test

Start at the Scribune repository root with Python 3.9+, Git, Node.js 22+, and npm. The following commands use a Unix shell.

```bash
cd tools/scribune
python3 -m venv .venv
.venv/bin/pip install -r requirements-build.txt
.venv/bin/pyinstaller --clean --noconfirm scribune.spec
cd ../scribune-plugin
npm ci
npm test
npm run package
```

Build on each target platform. The packaging script checks the CLI version, copies the native executable into `bin/`, and writes a platform-specific package such as `dist/scribune-0.5.0-darwin-arm64.vsix`. The script accepts x64 and ARM64 targets on macOS, Linux, and Windows.

The separate VS Code extension host test in `extension-tests/run.js` exercises the bundled executable. Set `SCRIBUNE_TEST_REPO` to the absolute path of a disposable repository with a committed `post.md` on `main` and a local test remote. The test writes a pre-commit hook, creates a post, and pushes a commit.
