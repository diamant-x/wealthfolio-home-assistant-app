#!/usr/bin/env python3
"""Apply a Wealthfolio version bump only when its report is safe."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


class UnsafeUpgrade(RuntimeError):
    pass


def replace_once(text: str, pattern: str, replacement: str, label: str) -> str:
    updated, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise UnsafeUpgrade(f"expected exactly one {label} entry")
    return updated


def bump_app_version(current: str, upstream_current: str, target: str) -> str:
    parse = lambda value: tuple(int(part) for part in value.split("."))
    old_major, old_minor, old_patch = parse(upstream_current)
    new_major, new_minor, new_patch = parse(target)
    app_major, app_minor, app_patch = parse(current)
    if (new_major, new_minor, new_patch) <= (
        old_major,
        old_minor,
        old_patch,
    ):
        raise UnsafeUpgrade("target Wealthfolio version is not newer")
    if new_major != old_major:
        return f"{app_major + 1}.0.0"
    if new_minor != old_minor:
        return f"{app_major}.{app_minor + 1}.0"
    return f"{app_major}.{app_minor}.{app_patch + 1}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.repository_root.resolve()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    required = (
        report.get("overall"),
        report.get("runtime", {}).get("status"),
        report.get("migration_warning"),
        report.get("implementation_safe"),
    )
    if required != ("patch_clean", "runtime_compatible", False, True):
        raise UnsafeUpgrade(
            "compatibility report is not fully safe for deterministic update"
        )
    if any(patch.get("status") != "patch_clean" for patch in report["patches"]):
        raise UnsafeUpgrade("one or more patches are not cleanly applicable")
    current = str(report["current_version"])
    target = str(report["target_version"])

    dockerfile = root / "wealthfolio/Dockerfile"
    docker_text = dockerfile.read_text(encoding="utf-8")
    docker_text = replace_once(
        docker_text,
        rf"^ARG WEALTHFOLIO_VERSION={re.escape(current)}$",
        f"ARG WEALTHFOLIO_VERSION={target}",
        "WEALTHFOLIO_VERSION",
    )

    config_path = root / "wealthfolio/config.yaml"
    config_text = config_path.read_text(encoding="utf-8")
    match = re.search(r"^version: ([0-9]+\.[0-9]+\.[0-9]+)$", config_text, re.MULTILINE)
    if not match:
        raise UnsafeUpgrade("could not read app version from config.yaml")
    old_app_version = match.group(1)
    new_app_version = bump_app_version(old_app_version, current, target)
    config_text = replace_once(
        config_text,
        rf"^version: {re.escape(old_app_version)}$",
        f"version: {new_app_version}",
        "app version",
    )

    changelog = root / "wealthfolio/CHANGELOG.md"
    entries = "\n".join(
        f"- [{release['version']}]({release['url']})"
        for release in report["releases"]
    )
    addition = (
        f"## {new_app_version}\n\n"
        f"- Update Wealthfolio from {current} to {target} with compatibility "
        "checks showing clean patches and unchanged runtime integration.\n"
        f"- Release notes reviewed without skipping intervening releases:\n"
        f"{entries}\n"
        "\n"
    )
    changelog_text = replace_once(
        changelog.read_text(encoding="utf-8"),
        r"^# Changelog\n\n",
        f"# Changelog\n\n{addition}",
        "changelog heading",
    )

    docs = root / "wealthfolio/DOCS.md"
    marker = "Automated compatibility checks currently cover Wealthfolio"
    docs_text = docs.read_text(encoding="utf-8")
    updated_line = (
        f"Automated compatibility checks currently cover Wealthfolio **{target}**. "
        "Review the associated upgrade issue and PR before updating; keep a backup "
        "of `/data` even when no upstream migration warning is reported."
    )
    if marker in docs_text:
        docs_text = replace_once(
            docs_text,
            rf"^{marker}.*$",
            updated_line,
            "automated upgrade documentation",
        )
    else:
        docs_text = replace_once(
            docs_text,
            r"## Updating\n\n",
            f"## Updating\n\n{updated_line}\n\n",
            "Updating heading",
        )
    for path, text in (
        (dockerfile, docker_text),
        (config_path, config_text),
        (changelog, changelog_text),
        (docs, docs_text),
    ):
        path.write_text(text, encoding="utf-8")
    print(
        f"Prepared Wealthfolio {target} as FolioHome {new_app_version}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, json.JSONDecodeError, UnsafeUpgrade) as error:
        print(f"wealthfolio upgrade preparation failed: {error}", file=__import__("sys").stderr)
        raise SystemExit(1)
