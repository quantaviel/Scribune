# Scribune 部署工具

内容仓库的 GitHub Actions 向服务器发送提交 SHA、推送前 SHA 和 GitHub 上传时间，本工具拉取完整历史，调用固定版本的[生成器](../../generator/README.md)构建，并原子切换线上目录。返回[仓库说明](../../README.md)。

## 配置服务器

发布脚本适用于 Linux，依赖 Git、Python 3.9+、Jinja2 和 Pandoc 3.x。下面以全新 Ubuntu 24.04 服务器、main 分支、blog.example.com 和 /var/www/blog 为例。替换域名、仓库名和路径后执行。脚本通过 Python 标准库加锁。除特别注明的本机步骤外，命令均在服务器执行；使用绝对路径的命令不依赖当前目录。

### 1. 安装生成器和站点配置

~~~bash
sudo apt-get update
sudo apt-get install -y git python3 python3-jinja2 pandoc nginx
sudo useradd --create-home --shell /bin/bash blog-deploy
sudo git clone https://github.com/quantaviel/Scribune.git /opt/blog-generator
sudo git -C /opt/blog-generator checkout --detach origin/main
sudo install -d -m 755 /etc/blog /etc/blog/assets
sudo cp /opt/blog-generator/generator/examples/site.json /etc/blog/site.json
sudo cp /opt/blog-generator/tools/deploy/deploy.example.json /etc/blog/deploy.json
sudo install -d -o blog-deploy -g blog-deploy -m 755 /var/lib/blog
sudo install -d -o blog-deploy -g blog-deploy -m 700 /home/blog-deploy/.ssh
~~~

安装时的生成器提交已固定。记录 git -C /opt/blog-generator rev-parse HEAD 的结果，以便复现或升级。

编辑 /etc/blog/site.json 和 /etc/blog/deploy.json。

| 部署配置字段 | 含义 |
|---|---|
| content_repo | 自己的内容仓库 SSH 地址 |
| branch | 内容仓库发布分支，默认 main |
| generator_dir | 包含 build.py 的目录，本例为 /opt/blog-generator/generator |
| state_dir | 完整 Git 历史、构建锁和发布版本所在的持久化目录 |
| site_config | 站点配置文件绝对路径 |
| assets_dir | 自定义资源目录，省略或留空时使用生成器默认资源 |
| ssh_key | 服务器读取内容仓库的专用私钥路径 |
| known_hosts | 已核验的 GitHub SSH 主机记录文件 |

模板中的路径与上述安装命令对应。先修改 content_repo 为自己的仓库地址。仅使用默认图标时，assets_dir 对应的空目录可以保留。

### 2. 授权服务器只读拉取内容仓库

服务器与 GitHub Actions 分别使用自己的密钥。在服务器生成内容仓库读取密钥。

~~~bash
sudo -u blog-deploy ssh-keygen -t ed25519 -N '' \
  -C blog-content-readonly -f /home/blog-deploy/.ssh/content_key
sudo cat /home/blog-deploy/.ssh/content_key.pub
~~~

把公钥添加到内容仓库的 Settings → Deploy keys，保留只读权限。可以先采集 GitHub 主机记录，再将指纹与官方文档核对，通过后设置文件权限。官方公钥和指纹见 [GitHub SSH 文档](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)。

~~~bash
ssh-keyscan -t ed25519 github.com | sudo tee /home/blog-deploy/.ssh/known_hosts >/dev/null
sudo ssh-keygen -lf /home/blog-deploy/.ssh/known_hosts
# 与官方指纹核对一致后继续
sudo chown blog-deploy:blog-deploy /home/blog-deploy/.ssh/known_hosts
sudo chmod 600 /home/blog-deploy/.ssh/known_hosts
~~~

### 3. 授权 Actions 调用固定发布命令

在自己电脑上、仓库目录外生成 Actions 登录服务器的密钥。

~~~bash
ssh-keygen -t ed25519 -N '' -C blog-actions -f ./blog-actions-key
scp ./blog-actions-key.pub YOUR_ADMIN@YOUR_SERVER:/tmp/blog-actions-key.pub
~~~

在服务器为新建的 blog-deploy 用户配置该公钥。下面这条记录将登录操作限制为固定脚本，SHA 由脚本校验。

~~~bash
printf 'restrict,command="/usr/bin/python3 /opt/blog-generator/tools/deploy/publish.py /etc/blog/deploy.json" %s\n' \
  "$(cat /tmp/blog-actions-key.pub)" \
  | sudo tee /home/blog-deploy/.ssh/authorized_keys >/dev/null
sudo chown blog-deploy:blog-deploy /home/blog-deploy/.ssh/authorized_keys
sudo chmod 600 /home/blog-deploy/.ssh/authorized_keys
~~~

### 4. 配置 Nginx 和 HTTPS

创建站点链接，并复制 Nginx 示例。

~~~bash
sudo ln -s /var/lib/blog/current /var/www/blog
sudo cp /opt/blog-generator/tools/deploy/nginx.conf /etc/nginx/conf.d/blog.conf
~~~

将配置中的 blog.example.com 改为自己的域名。首次发布后，脚本会生成 /var/lib/blog/current。检查并重载 Nginx。

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

将域名 DNS A/AAAA 记录指向服务器，让 Nginx 能接收公网 80、443 端口，再按服务器的证书管理方式启用 HTTPS。使用 Certbot 时可执行下面的命令，并按提示完成签发，确认自动续期任务可用。

~~~bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d blog.example.com --redirect
sudo systemctl list-timers --all | grep certbot
~~~

上述 Nginx 示例将博客托管于域名根目录，base_path 应留空。子路径部署还需要让对应 URL 路径映射到生成目录，并调整 Nginx 的 location。

## 配置内容仓库的 Actions

在内容仓库 Settings → Secrets and variables → Actions 中添加以下配置。

| 类型 | 名称 | 内容 |
|---|---|---|
| Variable | NGINX_HOST | 服务器公网域名或 IPv4 地址 |
| Variable | NGINX_PORT | SSH 端口，省略时为 22 |
| Variable | NGINX_USER | blog-deploy |
| Variable | PUBLISH_NGINX | true，最后启用 |
| Secret | NGINX_SSH_KEY | 本机生成的 blog-actions-key 私钥全文 |
| Secret | NGINX_KNOWN_HOSTS | 已核验的服务器 SSH known_hosts 记录 |

主机记录填写服务器的完整真实公钥。默认端口记录形如 blog.example.com ssh-ed25519 AAAA…，非默认端口形如 [blog.example.com]:2222 ssh-ed25519 AAAA…。通过服务器管理员或可信 SSH 会话核验主机公钥与指纹后填写。

服务器发布目录由 /etc/blog/deploy.json 和 Nginx 配置决定。私钥保存为 Actions Secret，公钥安装在服务器。工作流权限只需 contents: read，内容仓库允许执行 Actions 即可。

启用开关后推送 main，或在 Actions 中手动运行 Publish blog to Nginx。若更改发布分支，需同时修改工作流的 branches 和服务器配置的 branch。

## 修改时间与升级

修改时间取 GitHub `push` 事件的 `repository.pushed_at`，而非提交时间或构建时间。工作流将它与 `before` SHA 一起传入受限 SSH 命令：`SHA --pushed-at UNIX_SECONDS --before SHA`。命令只解析这几个固定参数，不执行传入的 shell 文本。GitHub 的事件定义见[官方文档](https://docs.github.com/en/webhooks/webhook-events-and-payloads#push)。

首次使用新版发布器时，所有文章的修改时间初始化为创建日期。之后按文章目录最后一次变更提交判断变化，正文、元数据、目录内图片及还原操作均计入；新文章初始修改时间等于创建日期。重新发布同一版本、切换主题或修改其他文章不会刷新时间。

已有站点升级顺序：

1. 安装同一提交的生成器与 `tools/deploy/publish.py`，更新 `generator_dir` 和 SSH 固定命令路径。
2. 用当前内容提交手动运行新版发布器，初始化所有文章的时间基线。
3. 将内容仓库的发布工作流同步为 [publish.yml 模板](../../generator/templates/content/.github/workflows/publish.yml)，再推送生效。无需改写文章 Front Matter。

每次推送先把各文章版本的上传时间写入 `state_dir/push-times.json`，失败或延迟到达的任务也会保留记录。每个成功 release 在网站目录外保存 `timestamps.json` 和 `updated-dates.json`，随网站原子激活；生成器读取后者。请连同 `state_dir` 一起备份这些记录，不要删除后重新初始化，否则会丢失修改时间。

工作流不设置 concurrency 分组，避免 GitHub 丢弃尚未运行的推送任务；服务器锁负责串行处理。乱序到达的旧事件补全记录后可以构建最新分支头，过期内容不会上线。若最新文章版本的推送事件尚未到达，构建报错并保留线上版本；后续对应事件会补全记录并重新发布。

手动 `workflow_dispatch` 或仅传 SHA 的命令适合重建已记录的内容。文章已改变但缺少上传时间时，发布器会拒绝猜测日期，应重新运行对应的 **push 事件任务**。手动恢复时可明确传入原事件的 `--pushed-at` 和 `--before`，不要用当前时间替代。迁移文章路径会按新文章处理；强制改写历史时，推送前 SHA 必须仍存在于服务器完整仓库中。

## 验证、维护与恢复

首次发布后检查以下结果。

1. Actions 显示成功，日志包含已发布的提交 SHA。
2. 打开网站检查名称、图标、文章、图片、公式和搜索。
3. 添加一篇省略 date 的文章，提交后检查创建日期；再次修改并推送，创建日期应保持一致，修改时间应等于此次 GitHub 上传时间，首页应将其排到前面。
4. 修改后推送，即可触发下一次服务器构建。构建期间线上继续使用已发布目录。

脚本使用完整 Git 历史、跨进程锁和独立工作树。构建前后都会检查分支头，过期内容不会替换线上版本。失败的构建产物会清理，成功的版本保留在 state_dir/releases/，当前线上目录由 state_dir/current 指向。

查看当前发布提交时，先运行 readlink -f /var/lib/blog/current 得到 site 路径，再读取其父目录中的 commit 文件。备份 /etc/blog/、部署密钥和内容仓库。释放磁盘时保留当前版本，再手动清理其他旧发布目录。

升级生成器前确保 Python 依赖已安装（Ubuntu 可使用 `sudo apt-get install -y python3-jinja2`；虚拟环境使用 `python -m pip install -r /opt/blog-generator/generator/requirements.txt`）。发布脚本与构建使用同一 Python 解释器。升级生成器时，在 /opt/blog-generator 中获取并检出一个经过验证的明确提交，再手动触发内容仓库工作流。回退生成器同样检出旧提交并重新发布；跨越本次目录调整时，还需同步恢复下文列出的两个部署路径。更换内容仓库时，使用新的 state_dir，让完整 Git 历史与仓库保持对应。

本地检查生成器与发布脚本时，先安装 `generator/requirements.txt`、Git、Pandoc 和 Node.js，再从仓库根目录执行：

~~~bash
python3 generator/build.py
python3 -m unittest discover -s generator/tests
node --test generator/tests/search.test.js
python3 -m unittest discover -s tools/deploy/tests
~~~

## 已有安装的目录迁移

此次整理只调整仓库内的文件位置，没有修改任何远端服务器。仍固定在旧提交的服务器可以继续运行；升级到新布局时，需要在服务器同步调整以下路径：

1. 在 `/opt/blog-generator` 检出已验证的新提交。
2. 将 `/etc/blog/deploy.json` 的 `generator_dir` 从 `/opt/blog-generator` 改为 `/opt/blog-generator/generator`。
3. 在 `/home/blog-deploy/.ssh/authorized_keys` 中，将已有 Actions 公钥记录的固定命令脚本从 `/opt/blog-generator/deploy/publish.py` 改为 `/opt/blog-generator/tools/deploy/publish.py`，保留公钥和 `restrict` 限制。
4. 更新运维脚本中引用的仓库路径，然后手动触发内容仓库 Actions，按上文检查发布结果。

| 原仓库路径 | 新仓库路径 |
|---|---|
| `build.py`、`requirements.txt`、`assets/`、`themes/`、`math.lua`、`line-numbers.lua` | `generator/` 下的同名文件或目录 |
| `examples/`、`templates/content/`、`public/` | `generator/` 下的同名目录 |
| `deploy/` | `tools/deploy/` |
| `quark.py`、`quark.spec`、`requirements-build.txt`、`build/`、`dist/` | `tools/scribune/`，入口和打包文件改为 `scribune.py`、`scribune.spec` |
| `blog-plugin/` | `tools/scribune-plugin/`，VSIX 产物位于其 `dist/` |

内容仓库、`/etc/blog/site.json`、`state_dir`、已安装的 Nginx 配置、GitHub Secrets 与工作流参数不受目录调整影响。网页仍使用原有 `/assets/`、`/theme/` 和文章 URL；它们不会增加 `generator/` 前缀。本地开发应按各组件文档使用新路径重新构建二进制和扩展。
