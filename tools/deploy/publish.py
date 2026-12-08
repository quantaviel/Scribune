"""Generate and publish a content-repository revision on a Linux server."""
import argparse
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def run(*command, cwd=None, env=None):
    return subprocess.check_output(command, cwd=cwd, env=env, text=True).strip()


def push_timestamp(value):
    if value is None:
        return None
    if not re.fullmatch(r"[1-9][0-9]{0,9}", str(value)):
        raise ValueError("pushed-at 必须是 GitHub 推送事件的 Unix 秒时间戳")
    return datetime.fromtimestamp(int(value), timezone.utc).isoformat()


def publication_request(command):
    """Parse the forced SSH command as data, never as a shell command."""
    parts = shlex.split(command)
    if len(parts) == 1:
        return parts[0], None, None
    if len(parts) == 5 and parts[1] == "--pushed-at" and parts[3] == "--before":
        push_timestamp(parts[2])
        return parts[0], parts[2], parts[4]
    raise ValueError("发布参数应为 SHA [--pushed-at UNIX_SECONDS --before SHA]")


def record_push(repository, state, before, commit, timestamp):
    """Remember each pushed article revision, including skipped or failed builds."""
    path = state / "push-times.json"
    times = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if timestamp is None:
        return times
    revisions = commit if before == "0" * 40 else f"{before}..{commit}"
    changed = run("git", "log", "-m", "--format=", "--name-only", "-z", revisions,
                  "--", "posts", cwd=repository)
    directories = {"/".join(name.split("/")[:2]) for name in changed.split("\0")
                   if len(name.split("/")) >= 3}
    for directory in sorted(directories):
        revision = run("git", "log", "-1", "--format=%H", commit, "--", directory,
                       cwd=repository)
        if revision:
            article = directory + "/index.md"
            created = before == "0" * 40 or subprocess.run(
                ["git", "cat-file", "-e", f"{before}:{article}"], cwd=repository,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ).returncode != 0
            times.setdefault(article, {}).setdefault(
                revision, dict(timestamp=timestamp, created=created))
    temporary = state / ".push-times.json"
    temporary.write_text(json.dumps(times), encoding="utf-8")
    os.replace(temporary, path)
    return times


def article_timestamps(repository, checkout, commit, previous, push_times, *, initialized):
    manifest = {}
    for source in sorted((checkout / "posts").glob("*/index.md")):
        relative = source.relative_to(checkout)
        revision = run("git", "log", "-1", "--format=%H", commit, "--",
                       relative.parent.as_posix(), cwd=repository)
        old = previous.get(relative.as_posix())
        updated = old["updated"] if old else None
        if initialized and (old is None or revision != old["revision"]):
            event = push_times.get(relative.as_posix(), {}).get(revision)
            if event is None:
                raise ValueError(
                    f"{relative}: 文章已修改但缺少 GitHub 推送时间；"
                    "请运行对应 push 事件的发布任务，或提供 --pushed-at 和 --before"
                )
            updated = None if old is None and event["created"] else event["timestamp"]
        manifest[relative.as_posix()] = dict(revision=revision, updated=updated)
    return manifest


def publish(config_path, commit, *, pushed_at=None, before=None):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("发布参数必须是完整的 Git 提交 SHA")
    pushed_at = push_timestamp(pushed_at)
    if (pushed_at is None) != (before is None):
        raise ValueError("pushed-at 和 before 必须一起提供")
    if before is not None and not re.fullmatch(r"[0-9a-f]{40}", before):
        raise ValueError("before 必须是完整的 Git 提交 SHA")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    state = Path(config["state_dir"]).resolve()
    generator = Path(config["generator_dir"]).resolve()
    site = Path(config["site_config"]).resolve()
    branch = config.get("branch", "main")
    run("git", "check-ref-format", "--branch", branch)
    for path in (generator / "build.py", site):
        if not path.is_file():
            raise ValueError(f"缺少配置或生成器文件：{path}")

    state.mkdir(parents=True, exist_ok=True)
    state.chmod(0o755)
    releases = state / "releases"
    releases.mkdir(exist_ok=True)
    releases.chmod(0o755)
    env = dict(os.environ)
    # Use the server's dedicated, read-only repository key.
    env["GIT_SSH_COMMAND"] = shlex.join([
        "ssh", "-i", config["ssh_key"], "-o", "IdentitiesOnly=yes",
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={config['known_hosts']}",
    ])
    with (state / "publish.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        repository = state / "content.git"
        if not repository.exists():
            # Rename only a complete clone so interrupted clones can be retried.
            with tempfile.TemporaryDirectory(dir=state) as directory:
                clone = Path(directory) / "content.git"
                run("git", "clone", "--bare", "--", config["content_repo"],
                    str(clone), env=env)
                clone.rename(repository)
            repository.chmod(0o700)
        if run("git", "rev-parse", "--is-shallow-repository", cwd=repository) != "false":
            raise ValueError("服务器内容仓库必须保留完整历史")

        def current_remote_commit():
            reference = f"refs/remotes/origin/{branch}"
            run("git", "fetch", "origin", f"+refs/heads/{branch}:{reference}",
                cwd=repository, env=env)
            return run("git", "rev-parse", reference, cwd=repository)

        latest = current_remote_commit()
        push_times = record_push(repository, state, before, commit, pushed_at)
        previous_path = (state / "current").resolve().parent / "timestamps.json"
        if commit != latest:
            if pushed_at is None or not previous_path.is_file():
                print("已跳过过期发布请求，等待当前分支的最新任务")
                return
            # Out-of-order event delivery can fill a date missing from a newer build.
            # Build only the current branch head, using each article's recorded event.
            commit = latest

        release = Path(tempfile.mkdtemp(prefix="release-", dir=releases))
        checkout = Path(tempfile.mkdtemp(prefix="checkout-", dir=state))
        pending = state / f".current-{release.name}"
        activated = False
        try:
            run("git", "worktree", "add", "--detach", str(checkout), commit,
                cwd=repository)
            previous = (json.loads(previous_path.read_text(encoding="utf-8"))
                        if previous_path.is_file() else {})
            timestamps = article_timestamps(repository, checkout, commit, previous, push_times,
                                            initialized=previous_path.is_file())
            # Both records activate with the site, so failed builds cannot change dates.
            (release / "timestamps.json").write_text(
                json.dumps(timestamps, ensure_ascii=False), encoding="utf-8")
            dates_path = release / "updated-dates.json"
            dates_path.write_text(json.dumps({
                path: item["updated"] for path, item in timestamps.items()
                if item["updated"] is not None
            }, ensure_ascii=False), encoding="utf-8")
            build_env = dict(env)
            # Each build receives explicit paths, independently of the SSH shell.
            for name in ("BLOG_BASE_PATH", "BLOG_ASSETS_DIR"):
                build_env.pop(name, None)
            build_env.update(
                BLOG_CONTENT_DIR=str(checkout),
                BLOG_CONFIG=str(site),
                BLOG_OUTPUT_DIR=str(release / "site"),
                BLOG_UPDATED_DATES=str(dates_path),
            )
            if config.get("assets_dir"):
                build_env["BLOG_ASSETS_DIR"] = str(Path(config["assets_dir"]).resolve())
            subprocess.run([sys.executable, str(generator / "build.py")],
                           env=build_env, check=True)
            if not (release / "site" / "index.html").is_file():
                raise ValueError("构建产物缺少首页")
            if commit != current_remote_commit():
                print("构建期间出现新提交，已跳过本次切换")
                return
            for path in [release, *release.rglob("*")]:
                path.chmod(0o755 if path.is_dir() else 0o644)
            # Store the deployed revision inside the release for atomic tracking.
            (release / "commit").write_text(commit + "\n", encoding="utf-8")
            pending.symlink_to(release / "site", target_is_directory=True)
            os.replace(pending, state / "current")
            activated = True
            print(f"已发布 {commit}")
        finally:
            pending.unlink(missing_ok=True)
            try:
                run("git", "worktree", "remove", "--force", str(checkout), cwd=repository)
            except subprocess.CalledProcessError:
                shutil.rmtree(checkout, ignore_errors=True)
                run("git", "worktree", "prune", cwd=repository)
            if not activated:
                shutil.rmtree(release)


def main():
    parser = argparse.ArgumentParser(description="从独立内容仓库构建并原子发布博客")
    parser.add_argument("config", type=Path, help="服务器部署 JSON 配置")
    parser.add_argument("--commit", help="手动发布的完整提交 SHA")
    parser.add_argument("--pushed-at", help="GitHub 推送事件的 Unix 秒时间戳")
    parser.add_argument("--before", help="该推送事件发生前的完整提交 SHA")
    args = parser.parse_args()
    if "SSH_ORIGINAL_COMMAND" in os.environ:
        commit, pushed_at, before = publication_request(os.environ["SSH_ORIGINAL_COMMAND"])
    else:
        commit, pushed_at, before = args.commit or "", args.pushed_at, args.before
    publish(args.config.resolve(), commit, pushed_at=pushed_at, before=before)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"发布失败：{error}", file=sys.stderr)
        sys.exit(1)
