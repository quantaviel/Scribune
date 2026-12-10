# Scribune 站点生成器

本目录维护站点生成器、主题和共用资源。文章与配图放在独立的内容仓库，日常只需编辑文章并推送。返回[仓库说明](../README.md)，部署配置见[部署工具](../tools/deploy/README.md)。

发布流程为「内容仓库 push → GitHub Actions 发送提交 SHA → 服务器拉取完整内容历史 → 固定版本生成器构建 → 切换站点目录」。生成器更新需要单独升级服务器版本。

支持数学公式、代码高亮与行号、表格、文章目录、标签、分类、修改时间排序、文章搜索与排序、相邻文章导航。
代码块右上角悬浮“复制”按钮，不额外预留空间。平时完全透明，鼠标移到按钮自身或键盘聚焦按钮时显示按钮和文字。只复制代码正文，保留缩进和换行，不包含行号。剪贴板功能需要通过 HTTPS 或 localhost 访问，并在点击后显示复制结果。

## 目录

以下路径相对于 `generator/`。

| 路径 | 用途 |
|---|---|
| `build.py`、`math.lua`、`line-numbers.lua` | 生成器与 Pandoc 过滤器 |
| `assets/` | 共用脚本、图标与 KaTeX 资源 |
| `themes/` | 主题模板与样式 |
| `requirements.txt` | Python 模板依赖 |
| `examples/site.json` | 站点配置示例 |
| `locales/` | 网站界面的英文与简体中文翻译字典 |
| `examples/content/posts/` | 本地渲染示例文章 |
| `templates/content/` | 内容仓库起始文件，包含固定发布工作流 |
| `tests/` | 生成器测试 |
| `public/` | 本地生成产物，由 Git 忽略 |

## 本地预览

需要 Python 3.9+、Pandoc 3.x、Jinja2，以及用于读取文章历史的 Git。

~~~bash
git clone https://github.com/quantaviel/Scribune.git scribune
cd scribune/generator
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python3 build.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
~~~

打开 http://127.0.0.1:8000/ 可查看自带示例。以下命令均在 `generator/` 目录执行；预览自己的内容仓库时，使用绝对路径指定内容和配置。

~~~bash
BLOG_CONTENT_DIR=/path/to/blog-content \
BLOG_CONFIG=/path/to/site.json \
python3 build.py
~~~

修改文章后重新生成并刷新浏览器。构建会替换整个输出目录。本地清理时可删除 public/ 后重新构建。

## 创建内容仓库

在 GitHub 创建一个空仓库，例如 YOUR_ACCOUNT/blog-content，可以选择私有仓库。以下命令从 `generator/` 目录开始，在生成器仓库旁创建内容仓库。将仓库地址替换为自己的值。

~~~bash
mkdir ../../blog-content
cp -R templates/content/. ../../blog-content/
cd ../../blog-content
git init -b main
git add .
git commit -m "Create blog content repository"
git remote add origin git@github.com:YOUR_ACCOUNT/blog-content.git
git push -u origin main
~~~

这时发布开关尚未开启，完成[服务器和 Secrets 配置](../tools/deploy/README.md)后再启用。内容仓库保留 posts/、README、.gitignore 和 .github/workflows/publish.yml。日常只需修改 posts/。删除 welcome 示例后，至少保留一个 posts/文章目录/index.md，使 Git 能保存 posts/ 目录。

## 文章与日期

每篇文章放在 posts/唯一名称/index.md，图片放在同一目录，使用相对路径引用。
建议文章目录和图片文件名使用英文、数字与连字符，文章标题仍可用中文。目录名直接决定文章网址；更改已发布目录时，需在 Nginx 为旧网址配置跳转。
文章小节锚点由 Pandoc 按标题文字生成，保留中文，目录链接同步指向对应小节。重复标题会自动添加后缀以区分；也可在 Markdown 标题后用 {#custom-id} 显式指定锚点。
首页、标签内文章、分类内文章和“全部”统一展示修改日期、标题、可点击的方块标签及可选的文章 description。未修改的文章使用创建日期；鼠标悬停日期可查看完整时间。未填写 description 时不显示简介，不自动截取正文。所有文章列表与相邻文章导航默认按修改时间从新到旧排列，同一修改时间再按创建日期排序。
“全部”使用 /all-posts/ 路径，原 /archive/ 及其分页地址不再生成，支持标题与正文搜索，提供四种排序：默认（修改时间从新到旧）、按照标题、按照发布时间（从早到晚）、按照发布时间（从晚到早）。发布时间使用文章的创建日期；标题按中文／字母及数字顺序排列。搜索与排序保存在 URL 中，可复制链接分享；旧 /search/ 跳转至“全部”。标签与分类仍可通过各自的导航页面浏览。
首页、标签和分类内文章、“全部”及其分页共用 `assets/listings.css` 中的列表与分页样式，两个主题均采用日期与文章内容分栏的列表，手机上自动改为单列。“全部”页的搜索框和排序下拉框常驻，不再提供筛选面板。
所有文章列表按 posts_per_page 分页，默认每页 10 篇，只有多页时显示分页控件。静态列表的第一页保留原网址，后续页使用 page/2/、page/3/ 等路径；“全部”在浏览器中先对全部匹配结果排序再分页，修改搜索词或排序时回到第一页。未启用 JavaScript 时“全部”展示完整文章列表。标签词云和分类名称索引不分页。
分页显示当前页及前后各 3 页的可点击页码并高亮当前页，超出范围的页码用省略号表示。<<、<、>、>> 分别跳到第一页、上一页、下一页和最后一页。到达边界时，对应的首尾或前后按钮置灰且不可点击。

~~~markdown
---
title: 第一篇文章
tags: [笔记, 数学]
categories: 学习
---

## 勾股定理

行内公式 $a^2+b^2=c^2$。

![示意图](figure.png)
~~~

title 必填，tags 为可选列表，可填写多个标签。categories 为可选的单个字符串，例如 categories: 学习；省略、留空或填写空字符串表示未分类，不再支持列表写法（包括只有一项的列表）。类型错误会导致构建失败，错误信息会指出文章路径。date 可以填写 YYYY-MM-DD，也可以省略。

- 显式 date 始终优先，适合迁移旧文章和手动指定创建日期。
- 省略时使用文章首次加入 Git 的作者时间，按站点 timezone 转为日期。
- 修改正文不改变创建日期。文章页仅在修改时间不等于创建时间时显示“修改”。
- 自动推导需要完整历史。服务器脚本完整克隆仓库，未提交的新文章在本地应先提交或填写 date。
- Git 对改名的追踪依赖相似度。批量迁移或重写历史前应填写原 date。

修改时间由[服务器发布流程](../tools/deploy/README.md)记录 GitHub 推送事件的 `repository.pushed_at`，精确到秒并按站点时区展示。第一次启用时所有文章的修改时间初始化为创建日期；新文章也以创建日期作为初始修改时间。之后修改正文、元数据或文章目录内配图并推送，会更新该文章的修改时间。重建主题、失败重试和修改其他文章不会刷新其时间。

生成器通过 `BLOG_UPDATED_DATES` 读取发布器生成的 JSON，键为 `posts/目录/index.md`，值为带时区的 ISO 时间或 null。独立本地构建未传入这份记录时，文章均显示创建日期；若要复现线上排序，应传入线上当前 release 的 `updated-dates.json`。不使用文件 mtime 或本地 Git 提交时间推断上传时间。

代码块使用三个反引号加语言名，例如 python。表格支持左、中、右对齐。公式手动编号使用与 Typora 和 VS Code 数学预览兼容的语法。

~~~markdown
$$
a^2+b^2=c^2 \tag{1}
$$
~~~

普通公式默认无编号。多行公式使用 aligned，将整块公式的 tag 放在 end{aligned} 后。公式由随网站提供的 KaTeX 0.19.1 脚本和字体渲染，支持原生 tag 编号，公式居中、编号靠右。构建服务器需要 Python（含 Jinja2）、Git 和 Pandoc。更多写法见 [示例文章](examples/content/posts/writing-guide/index.md)。文章支持原生 HTML，发布内容会公开展示。

标签页以词云展示标签，字号随对应文章数量变化。点击标签可进入该标签的独立文章列表，列表按修改时间倒序排列。文章头部的标签链接也指向对应列表。

分类首页展示全部分类与文章数量，点击分类进入独立页面，按修改时间倒序列出文章。文章头部的分类链接可直接进入对应列表。

## 站点配置

将 examples/site.json 复制为自己的配置文件。服务器上放在 /etc/blog/site.json，与内容仓库单独维护。

| 字段 | 示例默认值 | 说明 |
|---|---|---|
| title | My Blog | 页头与浏览器标题中的站点名称 |
| subtitle | 省略 | 可选页头副标题 |
| description | 省略 | 可选页面描述元数据 |
| author | 省略 | 可选作者元数据 |
| theme | default | 构建时选择 themes/ 下的主题，可选 default、journal |
| language | en | 界面语言，可选 en（英文）、zh-CN（简体中文）；省略时默认英文 |
| base_path | 空字符串 | 域名根目录留空，子路径使用 /blog |
| posts_per_page | 10 | 所有文章列表每页显示的篇数，必须为正整数；省略时默认 10 |
| favicon | favicon.svg | 相对于静态资源目录的 SVG、PNG 或 ICO 图标路径 |
| code_line_numbers | true | 代码块显示行号 |
| table_full_width | true | 表格铺满正文宽度 |
| images_centered | true | 图片与图注居中 |
| timezone | Asia/Shanghai | 首次 Git 提交时间使用的 IANA 时区 |

在站点设置 `site.json` 中修改 `"language": "en"` 或 `"language": "zh-CN"`，重新构建后生效。语言设置适用于两个主题的导航、页面标题、搜索与排序、分页、文章元数据、目录和代码复制提示，同时设置 HTML 的 `lang`。文章标题、正文、摘要、标签／分类名称及自定义站点名称等作者内容保持原文。日期保留统一的 ISO 格式，时区仍由 `timezone` 控制。未知语言值会使构建失败，已有输出保持不变。

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| BLOG_CONTENT_DIR | examples/content | 内容仓库目录 |
| BLOG_CONFIG | examples/site.json | 站点配置 JSON 路径 |
| BLOG_OUTPUT_DIR | public | 专用于构建产物的目录，构建成功后整体替换 |
| BLOG_ASSETS_DIR | 本目录的 assets/ | 自定义资源目录，构建时覆盖 assets/ 同名资源；其中 style.css 在主题样式后加载 |
| BLOG_BASE_PATH | 配置中的 base_path | 临时覆盖访问路径 |
| BLOG_UPDATED_DATES | 无 | 发布器生成的文章修改时间 JSON；未提供时使用创建日期 |

自定义图标可放到 /etc/blog/assets/logo.png，将 favicon 改为 logo.png。修改服务器上的配置后，可手动运行内容仓库的 Actions 重新发布。日期时区只影响从 Git 自动推导的日期。

## 切换与开发主题

在站点配置中设置 `"theme": "default"` 或 `"theme": "journal"`，然后重新构建。省略 theme 时使用 default，未知名称或缺少必需模板会使构建失败，已有输出保持不变。

- **default**：保留原有顶部导航、按日期排列的文章列表和正文左侧目录。
- **journal**：桌面端左侧站点导航、双列文章卡片和正文右侧目录；较窄屏幕目录放到正文上方，手机上导航和文章列表改为纵向布局。

主题不改变文章内容格式、URL、排序、分页规则和搜索索引。服务器修改 `/etc/blog/site.json` 后，重新触发已有发布流程即可切换；首次升级须先安装 Jinja2 并升级固定的生成器版本。主题随生成器一起版本化，内容仓库无需增加文件。

界面文案集中在 `locales/en.json` 与 `locales/zh-CN.json`。模板使用全局 `t(key, **values)`，浏览器脚本使用 `uiText(key, values)`；二者读取同一份语言字典。占位符使用 `{name}`，文章数量按语言处理单复数。`base.html` 将选定字典安全地嵌入 `#ui-messages`，并在其他脚本前加载 `assets/i18n.js`，无需额外请求翻译文件。

每套主题为 `themes/<名称>/templates/` 与 `themes/<名称>/assets/`。主题名使用小写字母开头的小写字母、数字或连字符。复制一套完整主题开发即可；没有跨主题继承、模板回退或 Python 插件入口。主题资源输出到 `/theme/`（自动带 base_path），共用脚本和 KaTeX 输出到 `/assets/`。站点自定义 `style.css` 作为额外样式在主题之后加载，不再替代整份默认主题样式。

模板统一使用 Jinja2，普通字段自动转义；仅 Pandoc 生成的标题 HTML、正文 HTML 和目录 HTML 作为可信 HTML 传入。文章本身支持原生 HTML，应只发布可信内容。模板分工如下：

| 模板 | 职责与页面数据 |
|---|---|
| base.html | 公共页面外壳；site、base、icon_url、theme_url、navigation、title、custom_style |
| post.html | 文章页；post、rendered_title、body、toc、terms、neighbors、article_classes |
| listing.html | 首页和标签／分类文章列表；posts、back、pagination |
| all-posts.html | 全部文章、搜索与排序；posts、page_size |
| terms.html | 标签词云或分类入口；kind、terms（名称、URL、数量、字号） |
| cards.html | 文章卡片宏，供静态列表和“全部”复用 |
| pagination.html | 核心算好的分页控件数据，包括 URL、当前页、禁用状态与省略标记 |

核心负责所有文章处理和链接计算，主题只渲染数据。共用脚本使用以下 DOM 约定，调整布局时须保留：

- 文章容器 `data-article`：公式、表格滚动和代码复制的作用范围。
- 目录 `<details data-contents>`：控制手机折叠；无目录时可以省略。
- 搜索表单 `#article-search`，字段名为 q、sort；搜索输入保留 `data-search-input`，排序下拉框为 `#post-sort`。
- 搜索结果 `#results`，设置 `data-page-size` 和 `data-index-url`，初始包含全部候选卡片。
- 搜索状态 `#status`、分页 `#search-pagination`。
- 每个候选卡片根元素设置 `data-post-url`，值为对应文章 URL；结果容器须能容纳相同卡片结构。

## 验证

在 `generator/` 目录、已安装上述依赖的 Python 环境中运行；公式测试还使用 Node.js 检查随站点提供的 KaTeX。

~~~bash
python3 build.py
python3 -m unittest discover -s tests
~~~
