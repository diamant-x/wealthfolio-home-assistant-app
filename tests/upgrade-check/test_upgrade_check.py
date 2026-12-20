#!/usr/bin/env python3
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[2]
CHECK = REPOSITORY / ".github/scripts/check-wealthfolio-upgrade.sh"
PREPARE = REPOSITORY / ".github/scripts/prepare-wealthfolio-upgrade.py"


def run(*args, cwd=None, check=True):
    return subprocess.run(
        list(map(str, args)),
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


class Fixture:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.upstream = self.root / "upstream"
        self.app = self.root / "app"
        self.upstream.mkdir()
        self.app.mkdir()
        (self.app / "wealthfolio/patches").mkdir(parents=True)
        run("git", "init", "--quiet", cwd=self.upstream)
        run("git", "config", "user.email", "tests@example.invalid", cwd=self.upstream)
        run("git", "config", "user.name", "Tests", cwd=self.upstream)
        run("git", "config", "commit.gpgsign", "false", cwd=self.upstream)
        self.write_upstream()
        run("git", "add", ".", cwd=self.upstream)
        run(
            "git",
            "commit",
            "--quiet",
            "-m",
            "v1.0.0\n\nCo-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>",
            cwd=self.upstream,
        )
        run("git", "tag", "v1.0.0", cwd=self.upstream)
        self.current_patch()
        self.write_app()

    def write_upstream(self, expose="8088"):
        (self.upstream / "apps/server/src").mkdir(parents=True, exist_ok=True)
        (self.upstream / "Dockerfile").write_text(
            "FROM alpine:3.21\n"
            'ENV WF_LISTEN_ADDR="0.0.0.0:8088" WF_DATA_DIR="/data"\n'
            f"EXPOSE {expose}\n"
            'CMD ["/wealthfolio-server"]\n'
        )
        (self.upstream / "apps/server/src/config.rs").write_text(
            'pub const DB: &str = "/data/wealthfolio.db";\n'
            'pub const LISTEN: &str = "0.0.0.0:8088";\n'
        )
        (self.upstream / "src").mkdir(exist_ok=True)
        (self.upstream / "src/feature.rs").write_text(
            "fn header() { 0 }\n"
            "fn value() { 1 }\n"
            "fn middle() { 2 }\n"
            "fn stable_one() { 3 }\n"
            "fn stable_two() { 4 }\n"
            "fn stable_three() { 5 }\n"
            "fn stable_four() { 6 }\n"
            "fn footer() { 7 }\n"
        )
        (self.upstream / "README.md").write_text("release 1.0.0\n")

    def write_app(self):
        (self.app / "wealthfolio/Dockerfile").write_text(
            "ARG WEALTHFOLIO_VERSION=1.0.0\n"
            'ENV WF_LISTEN_ADDR="0.0.0.0:8088" WF_DATA_DIR="/data"\n'
            'ENV WF_DB_PATH="/data/wealthfolio.db"\n'
        )
        (self.app / "wealthfolio/rootfs/usr/local/bin").mkdir(parents=True)
        (self.app / "wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py").write_text(
            "#!/usr/bin/env python3\n"
        )
        (self.app / "wealthfolio/config.yaml").write_text("version: 1.0.0\n")
        (self.app / "wealthfolio/DOCS.md").write_text(
            "# Docs\n\n## Updating\n\nReview release notes before updating.\n"
        )
        (self.app / "wealthfolio/CHANGELOG.md").write_text("# Changelog\n\n")

    def current_patch(self):
        feature = self.upstream / "src/feature.rs"
        original = feature.read_text()
        feature.write_text(original.replace("fn value() { 1 }", "fn value() { 2 }"))
        patch = run("git", "diff", cwd=self.upstream).stdout
        feature.write_text(original)
        self.patch_text = patch
        (self.app / "wealthfolio/patches/custom.patch").write_text(patch)

    def tag_target(self, change="unrelated"):
        if change == "unrelated":
            (self.upstream / "README.md").write_text("release 1.0.1\n")
        elif change == "conflict":
            (self.upstream / "src/feature.rs").write_text(
                "fn header() { 0 }\n"
                "fn value() { 9 }\n"
                "fn middle() { 2 }\n"
                "fn stable_one() { 3 }\n"
                "fn stable_two() { 4 }\n"
                "fn stable_three() { 5 }\n"
                "fn stable_four() { 6 }\n"
                "fn footer() { 7 }\n"
            )
        elif change == "obsolete":
            (self.upstream / "src/feature.rs").write_text(
                "fn header() { 0 }\n"
                "fn value() { 2 }\n"
                "fn middle() { 2 }\n"
                "fn stable_one() { 3 }\n"
                "fn stable_two() { 4 }\n"
                "fn stable_three() { 5 }\n"
                "fn stable_four() { 6 }\n"
                "fn footer() { 7 }\n"
            )
        elif change == "runtime":
            self.write_upstream(expose="8089")
        run("git", "add", ".", cwd=self.upstream)
        run(
            "git",
            "commit",
            "--quiet",
            "-m",
            "v1.0.1\n\nCo-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>",
            cwd=self.upstream,
        )
        run("git", "tag", "v1.0.1", cwd=self.upstream)

    def report(self, *, body="", target="1.0.1", check=True):
        output = self.root / "output"
        releases = self.root / "releases.json"
        releases.write_text(
            json.dumps(
                []
                if target == "1.0.0"
                else [
                    {
                        "tag_name": "v1.0.1",
                        "draft": False,
                        "prerelease": False,
                        "body": body,
                        "html_url": "https://example.invalid/v1.0.1",
                        "published_at": "2026-01-01T00:00:00Z",
                    }
                ]
            )
        )
        result = run(
            CHECK,
            "--current",
            "1.0.0",
            "--target",
            target,
            "--upstream",
            self.upstream,
            "--releases-file",
            releases,
            "--output-dir",
            output,
            "--repository-root",
            self.app,
            check=check,
        )
        if not check:
            return result
        return json.loads((output / "report.json").read_text())

    def close(self):
        self.temp.cleanup()


class UpgradeCheckTests(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()

    def tearDown(self):
        self.fixture.close()

    def test_clean_patch_is_safe(self):
        self.fixture.tag_target()
        report = self.fixture.report()
        self.assertEqual(report["patches"][0]["status"], "patch_clean")
        self.assertEqual(report["runtime"]["status"], "runtime_compatible")
        self.assertTrue(report["implementation_safe"])

    def test_patch_conflict_requires_review(self):
        self.fixture.tag_target("conflict")
        report = self.fixture.report()
        self.assertEqual(
            report["patches"][0]["status"], "patch_needs_rebase"
        )
        self.assertFalse(report["implementation_safe"])

    def test_changed_patch_file_requires_semantic_review(self):
        (self.fixture.upstream / "src/feature.rs").write_text(
            "fn header() { 0 }\n"
            "fn value() { 1 }\n"
            "fn middle() { 2 }\n"
            "fn stable_one() { 3 }\n"
            "fn stable_two() { 4 }\n"
            "fn stable_three() { 5 }\n"
            "fn stable_four() { 6 }\n"
            "fn footer() { 8 }\n"
        )
        run("git", "add", ".", cwd=self.fixture.upstream)
        run(
            "git",
            "commit",
            "--quiet",
            "-m",
            "v1.0.1\n\nCo-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>",
            cwd=self.fixture.upstream,
        )
        run("git", "tag", "v1.0.1", cwd=self.fixture.upstream)
        report = self.fixture.report()
        self.assertEqual(report["patches"][0]["status"], "patch_clean")
        self.assertTrue(report["patches"][0]["upstream_changes"])
        self.assertFalse(report["implementation_safe"])

    def test_obsolete_patch_requires_review(self):
        self.fixture.tag_target("obsolete")
        report = self.fixture.report()
        self.assertEqual(report["patches"][0]["status"], "patch_obsolete")
        self.assertFalse(report["implementation_safe"])

    def test_runtime_sensitive_change_requires_review(self):
        self.fixture.tag_target("runtime")
        report = self.fixture.report()
        self.assertIn("Dockerfile", report["runtime"]["changed_files"])
        self.assertEqual(report["runtime"]["status"], "runtime_change_needed")
        self.assertFalse(report["implementation_safe"])

    def test_unchanged_target_is_reported_without_upgrade(self):
        report = self.fixture.report(target="1.0.0")
        self.assertTrue(report["unchanged"])
        self.assertEqual(report["overall"], "unchanged")
        self.assertFalse(report["implementation_safe"])

    def test_nonexistent_tag_fails(self):
        result = self.fixture.report(target="1.0.2", check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_migration_warning_requires_review(self):
        self.fixture.tag_target()
        report = self.fixture.report(body="Database migration requires a backup.")
        self.assertTrue(report["migration_warning"])
        self.assertEqual(report["overall"], "manual_review_required")
        self.assertFalse(report["implementation_safe"])

    def test_breaking_changes_heading_requires_review(self):
        self.fixture.tag_target()
        report = self.fixture.report(
            body="## Breaking changes\n- Removed the legacy API."
        )
        self.assertTrue(report["migration_warning"])
        self.assertFalse(report["implementation_safe"])

    def test_backup_instruction_requires_review(self):
        self.fixture.tag_target()
        report = self.fixture.report(body="Back up your data before upgrading.")
        self.assertTrue(report["migration_warning"])
        self.assertFalse(report["implementation_safe"])

    def test_preparer_updates_all_expected_files(self):
        self.fixture.tag_target()
        report = self.fixture.report()
        report_path = self.fixture.root / "safe.json"
        report_path.write_text(json.dumps(report))
        run(
            "python3",
            PREPARE,
            "--report",
            report_path,
            "--repository-root",
            self.fixture.app,
        )
        self.assertIn(
            "ARG WEALTHFOLIO_VERSION=1.0.1",
            (self.fixture.app / "wealthfolio/Dockerfile").read_text(),
        )
        self.assertIn(
            "version: 1.0.1",
            (self.fixture.app / "wealthfolio/config.yaml").read_text(),
        )
        self.assertIn(
            "## 1.0.1",
            (self.fixture.app / "wealthfolio/CHANGELOG.md").read_text(),
        )
        self.assertIn(
            "Wealthfolio **1.0.1**",
            (self.fixture.app / "wealthfolio/DOCS.md").read_text(),
        )

    def test_preparer_refuses_unsafe_report_without_writing(self):
        self.fixture.tag_target("conflict")
        report = self.fixture.report()
        report_path = self.fixture.root / "unsafe.json"
        report_path.write_text(json.dumps(report))
        dockerfile = self.fixture.app / "wealthfolio/Dockerfile"
        before = dockerfile.read_text()
        result = run(
            "python3",
            PREPARE,
            "--report",
            report_path,
            "--repository-root",
            self.fixture.app,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, dockerfile.read_text())


if __name__ == "__main__":
    unittest.main()
