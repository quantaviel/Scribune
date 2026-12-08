"""Exercise publication against local Git repositories without SSH or a web server."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "generator"
PUBLISH = Path(__file__).resolve().parents[1] / "publish.py"
PUSH_TIME = int(datetime(2026, 12, 8, 12, 34, 56, tzinfo=timezone.utc).timestamp())


class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.seed = self.root / "author"
        shutil.copytree(ROOT / "templates" / "content", self.seed)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test Author")
        self.git("config", "user.email", "test@example.org")
        self.article = self.seed / "posts" / "welcome" / "index.md"
        self.article.write_text("---\ntitle: 自动日期\n---\n\n正文。", encoding="utf-8")
        old = self.seed / "posts" / "old"
        old.mkdir()
        (old / "index.md").write_text(
            "---\ntitle: 旧文章\ndate: 2020-02-03\n---\n\n保留日期。",
            encoding="utf-8",
        )
        self.first = self.commit("First articles", "2024-12-31T18:00:00+00:00")
        self.remote = self.root / "remote.git"
        subprocess.run(["git", "clone", "--bare", str(self.seed), str(self.remote)],
                       check=True, capture_output=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.assets = self.root / "assets"
        self.assets.mkdir()
        (self.assets / "logo.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        self.site = self.root / "site.json"
        config = json.loads((ROOT / "examples" / "site.json").read_text())
        config.update(title="测试博客", favicon="logo.svg")
        self.site.write_text(json.dumps(config), encoding="utf-8")
        self.state = self.root / "state"
        self.config = dict(
            content_repo=str(self.remote), branch="main", generator_dir=str(ROOT),
            state_dir=str(self.state), site_config=str(self.site),
            assets_dir=str(self.assets), ssh_key=str(self.root / "unused-key"),
            known_hosts=str(self.root / "unused-hosts"),
        )
        self.config_path = self.root / "deploy.json"

    def git(self, *args, env=None):
        return subprocess.check_output(["git", *args], cwd=self.seed,
                                       env=env, text=True, stderr=subprocess.DEVNULL).strip()

    def commit(self, message, timestamp="2026-11-28T00:00:00+00:00"):
        self.git("add", ".")
        env = dict(os.environ, GIT_AUTHOR_DATE=timestamp, GIT_COMMITTER_DATE=timestamp)
        self.git("commit", "-m", message, env=env)
        return self.git("rev-parse", "HEAD")

    def start_publish(self, commit, *, pushed_at=None, before=None, original_command=None):
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")
        env = dict(os.environ)
        env.pop("SSH_ORIGINAL_COMMAND", None)
        if original_command is not None:
            env["SSH_ORIGINAL_COMMAND"] = original_command
        command = [sys.executable, str(PUBLISH), str(self.config_path), "--commit", commit]
        if pushed_at is not None:
            command += ["--pushed-at", str(pushed_at)]
        if before is not None:
            command += ["--before", before]
        return subprocess.Popen(
            command,
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, umask=0o077,
        )

    def publish(self, commit, success=True, **kwargs):
        process = self.start_publish(commit, **kwargs)
        stdout, stderr = process.communicate(timeout=60)
        self.assertEqual(process.returncode == 0, success, stdout + stderr)
        return stdout

    def dates(self):
        data = json.loads((self.state / "current" / "search.json").read_text())
        return {post["title"]: post["date"] for post in data}

    def test_update_failure_retry_and_dates(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.assertEqual(self.dates(), {"自动日期": "2025-01-01", "旧文章": "2020-02-03"})
        self.assertEqual((original.parent / "commit").read_text(), self.first + "\n")
        self.assertIn("测试博客", (original / "index.html").read_text())
        for path in (self.state, self.state / "releases", original.parent, original):
            self.assertEqual(path.stat().st_mode & 0o777, 0o755)
        self.assertEqual((original / "assets" / "logo.svg").read_bytes(),
                         (self.assets / "logo.svg").read_bytes())

        self.article.write_text("---\ntitle: 自动日期\ndate: invalid\n---\n错误日期。",
                                encoding="utf-8")
        bad = self.commit("Invalid article")
        self.git("push", "origin", "main")
        self.publish(bad, success=False, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual((self.state / "current").resolve(), original)
        self.assertEqual(len(list((self.state / "releases").iterdir())), 1)

        self.article.write_text("---\ntitle: 自动日期\n---\n修改后的正文。", encoding="utf-8")
        fixed = self.commit("Fix article")
        self.git("push", "origin", "main")
        self.publish(bad)  # An obsolete retry must leave the live site untouched.
        self.assertEqual((self.state / "current").resolve(), original)
        self.publish(fixed, pushed_at=PUSH_TIME + 60, before=bad)
        self.assertEqual(self.dates()["自动日期"], "2025-01-01")
        self.assertIn("修改后的正文", (self.state / "current" / "posts" /
                                      "welcome" / "index.html").read_text())
        self.assertFalse(list(self.state.glob("checkout-*")))

    def test_theme_switch_and_invalid_selection(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        routes = {p.relative_to(original) for p in original.rglob("index.html")}
        config = json.loads(self.site.read_text())
        config["theme"] = "journal"
        self.site.write_text(json.dumps(config))
        self.publish(self.first)
        current = (self.state / "current").resolve()
        self.assertNotEqual(current, original)
        self.assertEqual({p.relative_to(current) for p in current.rglob("index.html")}, routes)
        self.assertIn('data-theme="journal"', (current / "index.html").read_text())
        self.assertEqual((current / "search.json").read_bytes(), (original / "search.json").read_bytes())
        config["theme"] = "missing"
        self.site.write_text(json.dumps(config))
        self.publish(self.first, success=False)
        self.assertEqual((self.state / "current").resolve(), current)

    def test_concurrent_requests(self):
        first = self.start_publish(self.first)
        second = self.start_publish(self.first)
        for process in (first, second):
            stdout, stderr = process.communicate(timeout=60)
            self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertEqual(self.dates()["自动日期"], "2025-01-01")
        self.assertFalse(list(self.state.glob(".current-*")))
        self.assertFalse(list(self.state.glob("checkout-*")))

    def test_new_push_during_build_skips_activation(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.article.write_text(self.article.read_text() + "\n新正文。", encoding="utf-8")
        requested = self.commit("Requested update")
        self.git("push", "origin", "main")
        wrapper = self.root / "generator"
        wrapper.mkdir()
        (wrapper / "build.py").write_text(
            "import subprocess, sys\n"
            f"subprocess.run([sys.executable, {str(ROOT / 'build.py')!r}], check=True)\n"
            f"subprocess.run(['git', '-C', {str(self.seed)!r}, 'commit', "
            "'--allow-empty', '-m', 'Newer push'], check=True)\n"
            f"subprocess.run(['git', '-C', {str(self.seed)!r}, 'push', "
            "'origin', 'main'], check=True)\n", encoding="utf-8",
        )
        self.config["generator_dir"] = str(wrapper)
        self.publish(requested, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual((self.state / "current").resolve(), original)
        self.assertEqual(len(list((self.state / "releases").iterdir())), 1)

    def test_reject_command_instead_of_sha(self):
        self.publish("main; echo invalid", success=False)
        self.assertFalse(self.state.exists())

    def timestamps(self):
        return json.loads(((self.state / "current").resolve().parent / "timestamps.json").read_text())

    def test_initial_dates_changes_new_article_and_rebuild(self):
        self.publish(self.first)
        initial = self.timestamps()
        self.assertTrue(all(item["updated"] is None for item in initial.values()))
        initial_index = json.loads((self.state / "current/search.json").read_text())
        self.assertTrue(all(post["updated"] == post["date"] for post in initial_index))

        self.article.write_text(self.article.read_text() + "\n首次上传的修改。", encoding="utf-8")
        revised = self.commit("Edit article", "2025-02-01T00:00:00+00:00")
        self.git("push", "origin", "main")
        self.publish(revised, pushed_at=PUSH_TIME, before=self.first)
        expected = datetime.fromtimestamp(PUSH_TIME, timezone.utc).isoformat()
        updated = self.timestamps()
        self.assertEqual(updated["posts/welcome/index.md"]["updated"], expected)
        self.assertEqual(updated["posts/old/index.md"], initial["posts/old/index.md"])
        index = json.loads((self.state / "current/search.json").read_text())
        self.assertEqual(index[0]["title"], "自动日期")
        self.assertEqual(datetime.fromisoformat(index[0]["updated"]).timestamp(), PUSH_TIME)
        self.publish(revised)
        self.assertEqual(self.timestamps(), updated)
        # A retry carries the same event, regardless of when the build runs.
        self.publish(revised, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual(self.timestamps(), updated)

        added = self.seed / "posts/new/index.md"
        added.parent.mkdir()
        added.write_text("---\ntitle: 新文章\ndate: 2026-12-08\n---\n正文。", encoding="utf-8")
        new_commit = self.commit("New article")
        self.git("push", "origin", "main")
        self.publish(new_commit, pushed_at=PUSH_TIME + 60, before=revised)
        self.assertIsNone(self.timestamps()["posts/new/index.md"]["updated"])
        self.assertEqual(self.timestamps()["posts/welcome/index.md"], updated["posts/welcome/index.md"])

        (self.article.parent / "picture.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        image_commit = self.commit("Change article image")
        self.git("push", "origin", "main")
        self.publish(image_commit, pushed_at=PUSH_TIME + 120, before=new_commit)
        self.assertEqual(self.timestamps()["posts/welcome/index.md"]["updated"],
                         datetime.fromtimestamp(PUSH_TIME + 120, timezone.utc).isoformat())

    def test_missing_push_time_preserves_site(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.article.write_text(self.article.read_text() + "\n未提供上传时间。", encoding="utf-8")
        changed = self.commit("Missing push event")
        self.git("push", "origin", "main")
        self.publish(changed, success=False)
        self.assertEqual((self.state / "current").resolve(), original)
        self.publish(changed, pushed_at=PUSH_TIME, before=self.first)

    def test_out_of_order_events_keep_each_article_push_time(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.article.write_text(self.article.read_text() + "\n先推送。", encoding="utf-8")
        first_push = self.commit("First push")
        self.git("push", "origin", "main")
        old_article = self.seed / "posts/old/index.md"
        old_article.write_text(old_article.read_text() + "\n后推送。", encoding="utf-8")
        second_push = self.commit("Second push")
        self.git("push", "origin", "main")
        self.publish(second_push, success=False, pushed_at=PUSH_TIME + 60, before=first_push)
        self.assertEqual((self.state / "current").resolve(), original)
        # The older event completes the ledger and publishes the current head.
        self.publish(first_push, pushed_at=PUSH_TIME, before=self.first)
        timestamps = self.timestamps()
        self.assertEqual(timestamps["posts/welcome/index.md"]["updated"],
                         datetime.fromtimestamp(PUSH_TIME, timezone.utc).isoformat())
        self.assertEqual(timestamps["posts/old/index.md"]["updated"],
                         datetime.fromtimestamp(PUSH_TIME + 60, timezone.utc).isoformat())
        self.assertEqual(((self.state / "current").resolve().parent / "commit").read_text().strip(),
                         second_push)

    def test_new_article_modified_before_first_publication(self):
        self.publish(self.first)
        added = self.seed / "posts/new/index.md"
        added.parent.mkdir()
        added.write_text("---\ntitle: 新文章\ndate: 2026-12-08\n---\n初稿。", encoding="utf-8")
        created = self.commit("Add unpublished article")
        self.git("push", "origin", "main")
        added.write_text(added.read_text() + "\n第二次上传。", encoding="utf-8")
        edited = self.commit("Edit unpublished article")
        self.git("push", "origin", "main")
        # The newer event can arrive first; this article already existed before it.
        self.publish(edited, pushed_at=PUSH_TIME + 60, before=created)
        expected = datetime.fromtimestamp(PUSH_TIME + 60, timezone.utc).isoformat()
        self.assertEqual(self.timestamps()["posts/new/index.md"]["updated"], expected)
        self.publish(created, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual(self.timestamps()["posts/new/index.md"]["updated"], expected)

    def test_empty_site_is_an_initialized_baseline(self):
        shutil.rmtree(self.seed / "posts")
        (self.seed / "posts").mkdir()
        (self.seed / "posts/.gitkeep").touch()
        empty = self.commit("Empty site")
        self.git("push", "origin", "main")
        self.publish(empty)
        self.assertEqual(self.timestamps(), {})
        added = self.seed / "posts/new/index.md"
        added.parent.mkdir()
        added.write_text("---\ntitle: 新文章\ndate: 2026-12-08\n---\n初稿。", encoding="utf-8")
        created = self.commit("Add article to empty site")
        self.git("push", "origin", "main")
        added.write_text(added.read_text() + "\n修改。", encoding="utf-8")
        edited = self.commit("Edit before publication")
        self.git("push", "origin", "main")
        self.publish(edited, pushed_at=PUSH_TIME, before=created)
        self.assertEqual(self.timestamps()["posts/new/index.md"]["updated"],
                         datetime.fromtimestamp(PUSH_TIME, timezone.utc).isoformat())

    def test_revert_before_publication_uses_latest_push(self):
        self.publish(self.first)
        original = self.article.read_text()
        self.article.write_text(original + "\n临时修改。", encoding="utf-8")
        edited = self.commit("Edit before publication")
        self.git("push", "origin", "main")
        self.git("revert", "--no-edit", edited)
        reverted = self.git("rev-parse", "HEAD")
        self.git("push", "origin", "main")
        self.assertEqual(self.article.read_text(), original)
        self.publish(reverted, pushed_at=PUSH_TIME + 60, before=edited)
        expected = datetime.fromtimestamp(PUSH_TIME + 60, timezone.utc).isoformat()
        self.assertEqual(self.timestamps()["posts/welcome/index.md"],
                         dict(revision=reverted, updated=expected))
        self.publish(edited, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual(self.timestamps()["posts/welcome/index.md"]["updated"], expected)

    def test_edit_and_revert_in_same_push_is_recorded(self):
        self.publish(self.first)
        self.article.write_text(self.article.read_text() + "\n本地修改。", encoding="utf-8")
        edited = self.commit("Local edit")
        self.git("revert", "--no-edit", edited)
        reverted = self.git("rev-parse", "HEAD")
        self.git("push", "origin", "main")
        self.publish(reverted, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual(self.timestamps()["posts/welcome/index.md"],
                         dict(revision=reverted,
                              updated=datetime.fromtimestamp(PUSH_TIME, timezone.utc).isoformat()))

    def test_article_edited_only_in_merge_commit(self):
        self.publish(self.first)
        self.git("checkout", "-b", "topic")
        (self.seed / "topic.txt").write_text("Topic branch change")
        self.commit("Topic change")
        self.git("checkout", "main")
        (self.seed / "main.txt").write_text("Main branch change")
        self.commit("Main change")
        self.git("merge", "--no-commit", "--no-ff", "topic")
        # Neither parent changed the article; its only edit is in the merge itself.
        self.article.write_text(self.article.read_text() + "\n合并时新增正文。", encoding="utf-8")
        merged = self.commit("Article edit during merge")
        self.git("push", "origin", "main")
        self.publish(merged, pushed_at=PUSH_TIME, before=self.first)
        self.assertEqual(self.timestamps()["posts/welcome/index.md"],
                         dict(revision=merged,
                              updated=datetime.fromtimestamp(PUSH_TIME, timezone.utc).isoformat()))
        self.assertIn("合并时新增正文", (self.state / "current/posts/welcome/index.html").read_text())

    def test_forced_command_is_strict_and_can_record_push(self):
        self.publish(self.first)
        self.article.write_text(self.article.read_text() + "\nSSH 推送。", encoding="utf-8")
        changed = self.commit("Forced command")
        self.git("push", "origin", "main")
        self.publish(changed, original_command=f"{changed} --pushed-at {PUSH_TIME} --before {self.first}")
        self.assertIsNotNone(self.timestamps()["posts/welcome/index.md"]["updated"])
        for command in (f"{changed}; echo injected", f"{changed} --pushed-at {PUSH_TIME}",
                        f"{changed} --pushed-at invalid --before {self.first}",
                        f"{changed} --pushed-at {PUSH_TIME} --before main", ""):
            with self.subTest(command=command):
                self.publish(changed, success=False, original_command=command)


if __name__ == "__main__":
    unittest.main()
