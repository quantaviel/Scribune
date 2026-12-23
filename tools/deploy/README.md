# Scribune Deployment Tools

Publish a [Scribune](../../README.md) blog to Nginx when you push to GitHub. The [workflow](../../generator/templates/content/.github/workflows/publish.yml) sends the content revision and push time to the server. The [publisher](publish.py) fetches the full Git history, builds with a pinned generator, and atomically switches the live site to the new release.

[Server setup](#server-setup) · [GitHub Actions](#github-actions) · [Verify a release](#verify-a-release) · [Upgrades and recovery](#upgrades-and-recovery)

## Server setup

The publisher runs on Linux and requires Git, Python 3.9+, Jinja2, and Pandoc 3.x. This guide uses a fresh Ubuntu 24.04 server, the `main` branch, and `blog.example.com`. Substitute your own host, domain, and content repository. Run commands on the server unless a step specifies your local machine.

### 1. Install Scribune

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-jinja2 pandoc nginx
sudo useradd --create-home --shell /bin/bash blog-deploy
sudo git clone https://github.com/quantaviel/Scribune.git /opt/blog-generator
sudo git -C /opt/blog-generator checkout --detach origin/main
sudo git -C /opt/blog-generator rev-parse HEAD
sudo install -d -m 755 /etc/blog /etc/blog/assets
sudo cp /opt/blog-generator/generator/examples/site.json /etc/blog/site.json
sudo cp /opt/blog-generator/tools/deploy/deploy.example.json /etc/blog/deploy.json
sudo install -d -o blog-deploy -g blog-deploy -m 755 /var/lib/blog
sudo install -d -o blog-deploy -g blog-deploy -m 700 /home/blog-deploy/.ssh
```

Save the generator commit printed by `rev-parse` for future rollbacks. Edit [site settings](../../generator/examples/site.json) in `/etc/blog/site.json` and replace the sample repository URL in [`/etc/blog/deploy.json`](deploy.example.json).

| Setting | Purpose |
| --- | --- |
| `content_repo` | SSH clone URL of your content repository |
| `branch` | Branch to publish, matching the workflow trigger |
| `generator_dir` | Directory containing `build.py`, here `/opt/blog-generator/generator` |
| `state_dir` | Persistent storage for Git history, timestamps, releases, and the publish lock |
| `site_config` | Absolute path to the site settings |
| `assets_dir` | Optional directory of custom assets, such as a favicon or stylesheet |
| `ssh_key` | Private key the server uses to fetch content |
| `known_hosts` | File containing the verified GitHub host key |

### 2. Give the server read access to the content repository

Create a dedicated key for the server to read from GitHub.

```bash
sudo -u blog-deploy ssh-keygen -t ed25519 -N '' \
  -C blog-content-readonly -f /home/blog-deploy/.ssh/content_key
sudo cat /home/blog-deploy/.ssh/content_key.pub
```

In the content repository, add the public key under **Settings → Deploy keys**. Leave write access disabled.

```bash
ssh-keyscan -t ed25519 github.com > "$HOME/github.hosts"
ssh-keygen -lf "$HOME/github.hosts"
```

Compare the result with [GitHub's published SSH fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints). Install the host key only after you have verified the fingerprint.

```bash
sudo install -o blog-deploy -g blog-deploy -m 600 \
  "$HOME/github.hosts" /home/blog-deploy/.ssh/known_hosts
```

### 3. Allow GitHub Actions to run the publisher

On **your local machine**, outside any Git repository, create a separate key for Actions and copy its public half to the server.

```bash
ssh-keygen -t ed25519 -N '' -C blog-actions -f ./blog-actions-key
scp ./blog-actions-key.pub YOUR_ADMIN@YOUR_SERVER:blog-actions-key.pub
```

Back on the **server**, sign in as the same administrator. Restrict this key to the publishing command. The publisher parses the requested commit and push metadata from `SSH_ORIGINAL_COMMAND`.

```bash
printf 'restrict,command="/usr/bin/python3 /opt/blog-generator/tools/deploy/publish.py /etc/blog/deploy.json" %s\n' \
  "$(cat "$HOME/blog-actions-key.pub")" \
  | sudo tee -a /home/blog-deploy/.ssh/authorized_keys >/dev/null
sudo chown blog-deploy:blog-deploy /home/blog-deploy/.ssh/authorized_keys
sudo chmod 600 /home/blog-deploy/.ssh/authorized_keys
```

### 4. Configure Nginx and HTTPS

The [sample Nginx configuration](nginx.conf) serves the blog at the domain root. Leave `base_path` empty for this setup. If you serve the blog under a subpath, adjust both `base_path` and the Nginx location.

```bash
sudo ln -s /var/lib/blog/current /var/www/blog
sudo cp /opt/blog-generator/tools/deploy/nginx.conf /etc/nginx/conf.d/blog.conf
sudoedit /etc/nginx/conf.d/blog.conf
```

Replace `blog.example.com` with your domain, point DNS at the server, and allow HTTP and HTTPS traffic. The first successful publish creates the target of the `current` symlink.

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Use your existing TLS setup or request a certificate with Certbot.

```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d blog.example.com --redirect
sudo systemctl list-timers --all | grep certbot
```

## GitHub Actions

Copy the [publish workflow](../../generator/templates/content/.github/workflows/publish.yml) to `.github/workflows/publish.yml` in your **content repository**. The [starter repository](../../generator/templates/content/) already includes it. Configure **Settings → Secrets and variables → Actions** there.

| Type | Name | Value |
| --- | --- | --- |
| Variable | `NGINX_HOST` | Server hostname or public IPv4 address |
| Variable | `NGINX_PORT` | SSH port, defaulting to `22` |
| Variable | `NGINX_USER` | `blog-deploy` |
| Secret | `NGINX_SSH_KEY` | Full private key from the local `blog-actions-key` file |
| Secret | `NGINX_KNOWN_HOSTS` | Verified SSH host entry for the deployment server |
| Variable | `PUBLISH_NGINX` | Set to `true` after configuring the other values |

Verify the server host key with your administrator or through a trusted SSH session. Use the full `known_hosts` line for the configured host. For a custom port, the host field takes the form `[blog.example.com]:2222`.

Push to `main` or run **Publish blog to Nginx** manually from the Actions tab. To publish another branch, change both the workflow's `branches` filter and the server's `branch` setting.

## Verify a release

Check that the workflow log reports the expected content commit. Compare it with the live release on the server.

```bash
site=$(readlink -f /var/lib/blog/current)
cat "$(dirname "$site")/commit"
```

Open the site and check a post, its images, and search. After editing and pushing an existing post, verify that the publication date stays the same and the update time reflects the push.

## Upgrades and recovery

To upgrade or roll back Scribune, use a tested generator commit or the commit saved during installation. Replace `GENERATOR_SHA` with that revision.

```bash
sudo git -C /opt/blog-generator fetch origin
sudo git -C /opt/blog-generator checkout --detach GENERATOR_SHA
```

Check the [Python dependencies](../../generator/requirements.txt) in the interpreter that runs the publisher. Rebuild the current content using the manual workflow or run the publisher directly on the server. Replace `CONTENT_SHA` with the full 40-character commit ID at the tip of your content branch.

```bash
sudo -u blog-deploy /usr/bin/python3 /opt/blog-generator/tools/deploy/publish.py \
  /etc/blog/deploy.json --commit CONTENT_SHA
```

- **Recover a missing timestamp.** Rerun the original push job. A manual rebuild has no push timestamp. For manual recovery, pass the original event's `--pushed-at` Unix timestamp and `--before` commit together with `--commit` to [`publish.py`](publish.py).
- **Preserve history.** Back up `/etc/blog/`, the deployment keys, the content repository, and `state_dir`. Keep the active release when pruning old releases. Use a separate state directory if you switch content repositories.

### How dates and releases work

The first release uses each post's creation date as its initial update date. New posts follow the same rule. Later edits to text, metadata, or images use the [GitHub push event](https://docs.github.com/en/webhooks/webhook-events-and-payloads#push) time. Rebuilding the same content or changing themes preserves those dates.

The publisher serializes builds and records push times in `state_dir/push-times.json`, even when a build fails. Delayed events can fill gaps. Each release keeps `timestamps.json` and `updated-dates.json` alongside the site directory, outside the web root. The server checks the branch again before switching `current`. A failed build or a newer push leaves the live release in place.

## Tests

Follow the [development instructions](../../README.md#development) to set up the environment. From the Scribune repository root, run the publisher tests against temporary Git repositories.

```bash
python -m unittest discover -s tools/deploy/tests
```
