# Scribune CLI

Create Markdown posts and push changes from your blog's **content repository**. The [Scribune](../../README.md) CLI uses your Git identity, credentials, hooks, and signing settings. The [VS Code extension](../scribune-plugin/README.md) bundles the same CLI.

[Create a post](#create-a-post) · [Upload changes](#upload-changes) · [JSON events](#json-events) · [Build the CLI](#build-the-cli) · [Tests](#tests)

## Installation

Install Git and put the [standalone binary](#build-the-cli) on your `PATH`. To run from source with Python 3.9+, replace `scribune` in the examples with `python3 /path/to/tools/scribune/scribune.py`. The CLI uses only the Python standard library.

## Create a post

Both `new` and `upload` work from any directory inside your content repository. To run them elsewhere, pass `--repo /path/to/blog-content`.

```bash
scribune new binary-search --title "Finding the first match with binary search"
```

This creates `posts/binary-search/index.md` with today's local date and leaves the file unstaged. You can write your first post before configuring a remote.

```markdown
---
title: "Finding the first match with binary search"
date: 2026-01-15
tags: []
categories: ""
description: ""
---
```

- The slug becomes part of the post URL. Keep it to 80 characters or fewer, using lowercase ASCII letters, digits, and single hyphens between words. Scribune rejects reserved names and existing post directories.
- The title must fit on one line and contain 1–200 characters. Unicode and quotation marks are supported.
- Use a list for `tags` and a single string for `categories`. Keep images alongside `index.md` and link to them with relative paths.

## Upload changes

**Review `git status --short` first.** Even when run from a subdirectory, `upload` stages changes across the entire repository, including deletions, existing staged changes, and new files that Git does not ignore.

```bash
scribune upload
```

Scribune generates a commit message from the staged diff, commits the changes, and pushes the current branch. If you use [automated publishing](../deploy/README.md), check GitHub Actions separately to confirm deployment.

| Situation | What happens |
| --- | --- |
| The branch has an upstream | Scribune pushes to the configured remote and branch. |
| The branch has no upstream | Scribune pushes to the same branch name on `origin` and sets the upstream on success. |
| The remote is missing, HEAD is detached, or a merge, rebase, cherry-pick, revert, or conflict is pending | Scribune stops before staging. |
| The working tree and index are clean | Scribune pushes existing commits without creating an empty commit. An empty repository exits immediately. |
| The push fails | Your commit stays local. Resolve the issue, synchronize with the remote if needed, and rerun `scribune upload`. |

### Commit messages

A subject such as `Upload content: add 2, update 1, delete 1` summarizes the staged changes. The body lists file paths, line counts, and available filesystem modification times with the local time zone offset. Renames appear as a deletion and an addition. Binary files get metadata only.

For Markdown files, the message includes the title and up to three added and three removed lines, each truncated to 180 characters. New and deleted posts use excerpts from the body, skipping front matter. Scribune generates these excerpts locally.

## JSON events

Add `--json` to either command to receive one JSON object per line on stdout. Logs and errors go to stderr. Each object has an `event` field.

| Event | When emitted | Additional fields |
| --- | --- | --- |
| `created` | `new` wrote the post | `path` (absolute), `title`, `slug`, `date` |
| `message` | `upload` prepared the commit message | `message` |
| `committed` | Git created a local commit | None |
| `uploaded` | The push succeeded | `sha`, `remote`, `branch` |
| `empty` | The repository has no commits or changes to push | None |

## Build the CLI

From `tools/scribune/`, run the following commands in Bash or Zsh.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-build.txt
pyinstaller --clean --noconfirm scribune.spec
./dist/scribune --version
```

Build separately on each target operating system and architecture. The executable at `dist/scribune` (`dist/scribune.exe` on Windows) includes the Python runtime. Users only need Git installed.

## Tests

The tests build a post with the [site generator](../../generator/README.md) and exercise uploads against temporary local Git remotes. Install Git and Pandoc 3.x, then run from `tools/scribune/` with the virtual environment active.

```bash
python -m pip install -r ../../generator/requirements.txt
python -m unittest discover -s tests
```

After packaging, run the same suite against the executable.

```bash
SCRIBUNE_BINARY="$PWD/dist/scribune" python -m unittest discover -s tests
```
