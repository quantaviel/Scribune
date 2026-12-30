<p align="center">
  <img src="generator/assets/favicon.svg" width="72" height="72" alt="">
</p>

<h1 align="center">Scribune</h1>

<p align="center">A static blog generator for people who write Markdown, math, and code.</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#write-a-post">Write a post</a> ·
  <a href="#deployment">Deployment</a> ·
  <a href="#development">Development</a>
</p>

Scribune turns a Git repository of Markdown posts and images into a static website. You can preview your blog locally, publish by pushing to GitHub, and switch themes without editing your posts.

## Features

- **Technical writing.** Combine KaTeX formulas with [theorems and proofs](generator/README.md#theorems-and-proofs) and [pseudocode with numbered steps](generator/README.md#pseudocode). Link to a result, an algorithm, or an individual step. Pandoc renders Markdown with syntax highlighting, optional code line numbers, and a table of contents.
- **Search and navigation.** Readers can browse tags and categories or search titles and full text. The *All Posts* page sorts by last update, title, or publication date and keeps the search and sort options in the URL.
- **Themes and languages.** Choose `default` or `journal` and set the interface to English (`en`, the default) or Simplified Chinese (`zh-CN`). Your posts, tags, and category names stay in their original language.
- **Git-based publishing.** The included GitHub Actions workflow triggers a server build. The server tracks changes to posts and images by push time, so rebuilding the same content preserves article dates.

## Quick start

Install **Python 3.9+**, **Pandoc 3.x**, and **Git**. Run these commands in a Bash or Zsh shell to preview the bundled example site.

```bash
git clone https://github.com/quantaviel/Scribune.git scribune
cd scribune
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r generator/requirements.txt
python generator/build.py
python -m http.server 8000 --bind 127.0.0.1 --directory generator/public
```

Open the [local preview](http://127.0.0.1:8000/). Try editing an [example post](generator/examples/content/posts/) or changing the theme in [`site.json`](generator/examples/site.json). Press Ctrl+C to stop the server, rerun the last two commands, and refresh the page. Each build replaces `generator/public/`, so keep your source files elsewhere.

## Write a post

Each post lives in `posts/<slug>/index.md` alongside its images. The folder name determines the URL. For example, `posts/binary-search/index.md` becomes `/posts/binary-search/`.

```markdown
---
title: Finding the first match with binary search
date: 2026-01-15
tags: [algorithms, search]
categories: Programming
---

## What happens when values repeat?

In a sorted array, we can find the first matching index in $O(\log n)$ time.
```

Only `title` is required. If you omit `date`, Scribune uses the first Git commit that added the post. Set a date to preview an uncommitted post. Use a list for `tags` and a single string for `categories`.

To start your own blog, copy the [starter files](generator/templates/content/) into a separate Git repository and commit them. From the Scribune repository root, point the generator at your content and a copy of the [example settings](generator/examples/site.json).

```bash
BLOG_CONTENT_DIR=/path/to/blog-content \
BLOG_CONFIG=/path/to/site.json \
python generator/build.py
```

### Optional writing tools

Use any text editor, or create a post with the [CLI](tools/scribune/README.md) or [VS Code extension](tools/scribune-plugin/README.md). With `scribune` on your `PATH`, run this command in your **content repository**.

```bash
scribune new binary-search --title "Finding the first match with binary search"
```

Edit the new file, then review `git status --short` before running `scribune upload`. The upload command **stages changes across the entire repository**, generates a commit message from the diff, commits, and pushes the current branch.

## Deployment

You can serve `generator/public/` on any static host. For automated publishing to Nginx, follow the [deployment guide](tools/deploy/README.md) to configure the server and enable the [GitHub Actions workflow](generator/templates/content/.github/workflows/publish.yml) in your content repository.

On a push to `main`, the server fetches the content and builds it with a pinned version of Scribune. It switches to the new site only if the build succeeds and the commit is still the latest on `main`. If a build fails, the previous site stays online.

## Development

| Component | Guide |
| --- | --- |
| [Generator](generator/README.md) | Post format, site settings, templates, and themes |
| [CLI](tools/scribune/README.md) | Creating posts, uploading changes, and building standalone binaries |
| [VS Code extension](tools/scribune-plugin/README.md) | Installing the extension and packaging a platform-specific VSIX |
| [Deployment tools](tools/deploy/README.md) | Server setup, GitHub Actions, Nginx, and rollbacks |

To run the tests, install Node.js and npm in addition to the quick start prerequisites. From the repository root, with the Python virtual environment active, run the following commands.

```bash
python -m unittest discover -s generator/tests
node --test generator/tests/*.test.js
python -m unittest discover -s tools/deploy/tests
python -m unittest discover -s tools/scribune/tests
npm --prefix tools/scribune-plugin test
```
