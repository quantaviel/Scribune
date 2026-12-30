# Scribune Site Generator

[Scribune](../README.md) turns Markdown posts into a static blog with a searchable index. Pandoc converts each post to HTML, Jinja2 renders the pages, and KaTeX typesets math in the browser.

[Quick start](#quick-start) · [Content repository](#content-repository) · [Writing posts](#writing-posts) · [Site settings](#site-settings) · [Themes](#themes) · [Tests](#tests)

## Quick start

Install **Python 3.9+**, **Git**, and **Pandoc 3.x**. Start at the root of your Scribune checkout in Bash or Zsh. If you already followed the [project quick start](../README.md#quick-start), activate your existing environment and start at `cd generator`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r generator/requirements.txt
cd generator
python build.py
python -m http.server 8000 --bind 127.0.0.1 --directory public
```

Open the [local preview](http://127.0.0.1:8000/) to browse the [example posts](examples/content/posts/). Press Ctrl+C to stop the server. After editing a post or changing a setting, rerun the last two commands and refresh the page.

**Each successful build replaces the entire output directory.** Keep posts, images, and settings outside `public/`. All remaining commands run from `generator/`.

## Content repository

Keep your writing in a separate Git repository so you can publish posts independently of generator updates. The [starter files](templates/content/) include a welcome post, a writing guide, a `.gitignore`, and a GitHub Actions workflow.

### Start a new blog

The following commands create a `blog-content` directory next to your Scribune checkout. Commit the welcome post so Scribune can read its publication date from Git.

```bash
mkdir ../../blog-content
cp -R templates/content/. ../../blog-content/
git -C ../../blog-content init -b main
git -C ../../blog-content add .
git -C ../../blog-content commit -m "Start a Scribune blog"
```

Build the new blog with the bundled [example settings](examples/site.json).

```bash
BLOG_CONTENT_DIR=../../blog-content python build.py
python -m http.server 8000 --bind 127.0.0.1 --directory public
```

### Use an existing repository

Point `BLOG_CONTENT_DIR` at the directory containing `posts/`. To customize the site, copy [`examples/site.json`](examples/site.json) outside the output directory, edit it, and supply its path in `BLOG_CONFIG`.

```bash
BLOG_CONTENT_DIR=/path/to/blog-content \
BLOG_CONFIG=/path/to/site.json \
python build.py
```

### Publish

You can serve `public/` on any static host. To use the included [GitHub Actions workflow](templates/content/.github/workflows/publish.yml), create an empty GitHub repository, replace `YOUR_ACCOUNT` below, and push the new content repository.

```bash
git -C ../../blog-content remote add origin git@github.com:YOUR_ACCOUNT/blog-content.git
git -C ../../blog-content push -u origin main
```

Follow the [deployment guide](../tools/deploy/README.md) to configure the server and repository secrets before enabling `PUBLISH_NGINX`. The server builds with a pinned generator version and switches the live site only after a successful build. Updating the generator and publishing a post are separate operations.

## Writing posts

Create one directory per post. The file `posts/binary-search/index.md` becomes `/posts/binary-search/`. Renaming the directory changes the URL, so set up a redirect if readers already have the old link.

```markdown
---
title: Finding the first match
date: 2026-01-15
tags: [algorithms, search]
categories: Programming
description: How to handle repeated values in a sorted array.
---

## Which match should we return? {#first-match}

For the array `[2, 4, 4, 7]`, searching for `4` should return index `1`.
Binary search can find that index in $O(\log n)$ time.
```

| Field | Format | Behavior |
| --- | --- | --- |
| `title` | Text, required | Appears on the post page and in listings and search results |
| `date` | `YYYY-MM-DD` | Sets the publication date. Omit it to use [Git history](#publication-and-update-dates). |
| `tags` | List of strings | Each tag links to its own listing. |
| `categories` | One string | Omit it or use `""` for an uncategorized post. A list fails validation. |
| `description` | Text | Optional summary for listings. Leave it empty to show only the title, date, and tags. |

Keep images beside `index.md` and use relative links such as `![Search interval](interval.svg)`. Scribune copies the other files in the post directory to the public site. Include only files intended for publication. The generator accepts raw HTML, so build content from trusted authors.

### Code, math, and collapsible sections

- Add a language name to a fenced code block to enable syntax highlighting. Hover over the upper-right corner or use the keyboard to focus **Copy**. Copying preserves indentation and omits line numbers. Use HTTPS or localhost for clipboard access.
- Pandoc generates heading IDs for the table of contents. Use an explicit ID such as `{#first-match}` to keep a link stable when you edit a heading.
- Use `<details>` with a `<summary>` for optional explanations or code. Both themes draw a border around the expanded content.
- Wrap inline math in `$` and display math in `$$`. Equations are unnumbered by default. To label a multiline expression, put a single `\tag` after `\end{aligned}`.

```markdown
$$
\begin{aligned}
T(n) &= T(n/2) + 1 \\
     &= T(n/4) + 2
\end{aligned}
\tag{1}
$$
```

See the [writing example](examples/content/posts/writing-guide/index.md) for tables, figures, code, and formulas. The site bundles [KaTeX](assets/vendor/katex/README.md) and its fonts.

### Theorems and proofs

Wrap ordinary Markdown in a [Pandoc fenced div](https://pandoc.org/MANUAL.html#extension-fenced_divs). Leave a blank line before and after each block. A simple theorem starts with `::: theorem`. Use braces to add a stable ID, a plain-text title, or a number from a source.

```markdown
::: {.lemma #lem-even title="Squares of even integers"}
If $n$ is even, then $n^2$ is even.
:::

::: proof
Write $n=2k$. Then $n^2=2(2k^2)$.
:::

By [](#lem-even), an odd square must have an odd root.
```

- `theorem`, `lemma`, `proposition`, `corollary`, `axiom`, `definition`, `conjecture`, and `invariant` share one sequence starting at 1 in each post. An explicit number such as `::: {.lemma number="4.3"}` leaves that sequence unchanged.
- `proof`, `example`, and `remark` have no automatic numbers. Proofs end with □. Start a folded proof with `::: {.proof .collapse}` to let readers expand it.
- `[](#lem-even)` becomes a link labeled “Lemma 1” even before the lemma appears. Use `[the parity argument](#lem-even)` to choose your own link text. Keep each ID unique within the post, including section headings.
- The site's `language` controls the labels. They appear in full-text search and stay out of the table of contents.

### Pseudocode

Write each step as a Markdown bullet inside `::: algorithm`. Indent a nested step by two spaces. Mark keywords with `**…**` to set them in bold monospace. Use inline math for variables, operators, and calls such as `$\operatorname{Search}(A,x)$`.

```markdown
::: {.algorithm #alg-max title="Maximum of a Nonempty Array"}
- $m \gets A[0]$
- **for** $i \gets 1$ **to** $n-1$ **do**
  - **if** $A[i] > m$ **then**
    - $m \gets A[i]$
- **return** $m$
:::

In [](#alg-max), [line 4](#alg-max-L4) updates the maximum.
```

Algorithms have their own sequence in each post. Add `number="2"` to preserve a source number without advancing the sequence. Add `.collapse` after `.algorithm` to fold the entire block, including any explanatory paragraphs. Only bullets receive line numbers. When you insert or remove steps, check links to lines below the edit.

See the [binary search example](examples/content/posts/binary-search/index.md) for a loop with two branches.

### Publication and update dates

An explicit `date` takes precedence. Otherwise Scribune uses the author timestamp of the commit that first added the Markdown file, converted to the site's time zone. This requires a committed post and a full Git history. Add a date to preview an uncommitted draft or preserve the original date when moving a post.

The [publisher](../tools/deploy/README.md#how-dates-and-releases-work) initially uses the publication date for each post. Later pushes that change the post, its metadata, or its images update the timestamp using GitHub's push time. Rebuilding a theme leaves these dates intact. Post pages show **Updated** only when the two values differ.

Local builds use publication dates unless you set `BLOG_UPDATED_DATES` to a JSON file. To reproduce the live site's ordering, use the active release's `updated-dates.json`. Keys are paths relative to the content repository. Values are ISO timestamps with a time zone offset or `null` for unchanged posts.

```json
{
  "posts/binary-search/index.md": "2026-01-18T09:30:00+08:00",
  "posts/welcome/index.md": null
}
```

## Listings and search

The home page, tag and category listings, and adjacent post links follow the same order. The most recently updated posts come first, with newer publication dates breaking ties. Hover over a listing date to see its full value.

| Route | What readers see |
| --- | --- |
| `/` | Recent posts, with additional pages at `/page/2/`, `/page/3/`, and so on |
| `/tags/` | A tag cloud sized by post count |
| `/categories/` | Categories and their post counts |
| `/all-posts/` | Search titles and body text. Sort by last update, title, or publication date (oldest or newest first). |
| `/search/` | A redirect to `/all-posts/` |

Each tag and category has its own paginated listing. The tag and category indexes each occupy a single page.

**All Posts** loads `search.json` in the browser, then filters and sorts the results before paginating. Changing the query or sort order returns to page one. Share a search with a URL such as `/all-posts/?q=binary&sort=date-asc`. Without JavaScript, the page shows every post.

## Site settings

The table lists the defaults used by [`build.py`](build.py) when a key is absent. The [example configuration](examples/site.json) explicitly enables line numbers and full-width tables.

| Key | Default | Purpose |
| --- | --- | --- |
| `title` | Required | Site name in the header and browser title |
| `base_path` | Required | Use `""` at the domain root or a prefix such as `"/blog"` for a subpath. |
| `subtitle` | Omitted | Optional text below the site name |
| `description` | Omitted | Site description in page metadata |
| `author` | Omitted | Author in page metadata |
| `theme` | `"default"` | Name of a directory under [`themes/`](themes/) |
| `language` | `"en"` | English (`en`) or Simplified Chinese (`zh-CN`) for the interface and HTML `lang` attribute |
| `posts_per_page` | `10` | Positive integer controlling the size of each post listing page |
| `favicon` | `"favicon.svg"` | Path to an icon relative to the assets directory |
| `code_line_numbers` | `false` | Add line numbers to code blocks |
| `table_full_width` | `false` | Stretch tables to the width of the article |
| `images_centered` | `true` | Center images and captions |
| `timezone` | `"Asia/Shanghai"` | IANA time zone for Git-derived publication dates and displayed update times |

Changing the interface language preserves the original post titles, body text, descriptions, tags, and category names. Rebuild after changing any setting.

### Environment variables

Default file paths are relative to `generator/`. Use absolute paths for overrides when running from another directory.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BLOG_CONTENT_DIR` | `examples/content/` | Root of the content repository |
| `BLOG_CONFIG` | `examples/site.json` | Site settings file |
| `BLOG_OUTPUT_DIR` | `public/` | Dedicated directory replaced on successful builds |
| `BLOG_ASSETS_DIR` | `assets/` | Custom files that override bundled assets with matching paths |
| `BLOG_BASE_PATH` | `base_path` from the settings file | Override the URL prefix for one build. Keep `base_path` in the JSON file. |
| `BLOG_UPDATED_DATES` | Unset | Path to the [post update records](#publication-and-update-dates) |

For small visual changes, set `BLOG_ASSETS_DIR` to a custom directory and add a `style.css` file. Both themes load it last. To use a custom icon, put `logo.png` in the same directory and set `"favicon": "logo.png"`.

## Themes

Choose [`default`](themes/default/) for top navigation and a left-hand table of contents, or [`journal`](themes/journal/) for a left sidebar and a right-hand table of contents on desktop. Both themes use [shared listing styles](assets/listings.css) and [article styles](assets/article.css). Changing themes preserves URLs, pagination, and the search index.

### Build a theme

Copy a complete theme, for example with `cp -R themes/default themes/notebook`, and set `"theme": "notebook"`. Start the directory name with a lowercase letter and use only lowercase letters, digits, and hyphens. Each theme needs its own `assets/style.css` and all seven Jinja2 templates under `templates/`.

| Template | Role and data |
| --- | --- |
| `base.html` | Shared page shell with `site`, `base`, `icon_url`, `theme_url`, `navigation`, `title`, and `custom_style` |
| `post.html` | Article with `post`, `rendered_title`, `body`, `toc`, `terms`, `neighbors`, and `article_classes` |
| `listing.html` | Recent posts and individual tag or category listings with `posts`, `back`, and `pagination` |
| `all-posts.html` | Search page with `posts` and `page_size` |
| `terms.html` | Tag or category index with `kind` and `terms` |
| `cards.html` | Shared macro for rendering post lists |
| `pagination.html` | Page links, current page, disabled controls, and gaps |

Use `theme_url` for theme files and `{{ base }}/assets/` for shared assets so subpath deployments work. Jinja2 escapes ordinary fields. The generator passes the title, body, and table of contents rendered by Pandoc as trusted HTML.

### Keep browser features working

The shared scripts rely on the following elements and attributes.

| Feature | Required markup |
| --- | --- |
| [Interface text](assets/i18n.js) | Embed the selected translation dictionary as JSON in `#ui-messages` and load `i18n.js` before other scripts that use it. |
| [Math](assets/math.js) and [article controls](assets/contents.js) | Mark the article with `data-article`. Use `<details data-contents>` for the optional table of contents. |
| [Search](assets/search.js) | Keep `#article-search`, an input named `q` with `data-search-input`, and `#post-sort` named `sort`. |
| Results | Give `#results` both `data-page-size` and `data-index-url`. Include all post cards initially and set each card's `data-post-url` to its post URL. |
| Search feedback | Provide `#status` for the result count and `#search-pagination` for page controls. |

Edit [`locales/en.json`](locales/en.json) and [`locales/zh-CN.json`](locales/zh-CN.json) together. Use `t(key, **values)` in templates and `uiText(key, values)` in JavaScript. Both support named placeholders such as `{count}`.

## Tests

With the Python environment active and Node.js installed, run both suites from `generator/`. The Python suite also uses Node.js to check the bundled KaTeX renderer.

```bash
python -m unittest discover -s tests
node --test tests/*.test.js
```
