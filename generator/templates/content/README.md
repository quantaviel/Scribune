# Scribune Blog Content

This repository holds the Markdown posts and images for a [Scribune](https://github.com/quantaviel/Scribune) blog. The server keeps the site settings and generator version separately.

## Write a post

Create a folder under [`posts/`](posts/) and save the post as `index.md`. The folder name sets the URL. For example, `posts/first-post/index.md` appears at `/posts/first-post/`.

```markdown
---
title: My first post
date: 2026-01-15
tags: [notes, writing]
categories: Personal
description: A short introduction to this blog.
---

## Hello

This is my first post.
```

- Only `title` is required. Use a list for `tags` and one string for `categories`.
- Set `date` to preview an uncommitted post or preserve its original publication date. Otherwise Scribune uses the first Git commit that added the post.
- Store images next to `index.md` and link to them with relative paths. Everything else in the post folder is copied to the public site.

For local previews, math, code blocks, and site configuration, see the [generator guide](https://github.com/quantaviel/Scribune/blob/main/generator/README.md).

## Use the writing tools

You can edit files directly or create a post with the [Scribune CLI](https://github.com/quantaviel/Scribune/blob/main/tools/scribune/README.md) from anywhere in this repository.

```bash
scribune new first-post --title "My first post"
```

The CLI fills in today's date and leaves the new file unstaged. It refuses to overwrite an existing post. In [VS Code](https://github.com/quantaviel/Scribune/blob/main/tools/scribune-plugin/README.md), select **New Post** in the Scribune sidebar to create and open the file.

When you finish editing, review `git status --short`. Running `scribune upload` or selecting **Upload Changes** stages changes across the **entire repository**, generates a commit message, commits, and pushes. The CLI uses the branch's upstream or sets up tracking on `origin` for a new branch. If a push fails, you can retry without creating an empty commit.

## Publish

Follow the [deployment guide](https://github.com/quantaviel/Scribune/blob/main/tools/deploy/README.md) to configure the server, repository variables, and secrets. Once enabled, the [publish workflow](.github/workflows/publish.yml) runs on pushes to `main`. Check the Actions tab for the deployment result.

New posts initially show only their publication date. Later pushes that change the text, metadata, or images update the post's timestamp without changing its publication date. The home page lists the most recently updated posts first.
