#!/usr/bin/env python3
"""Produce a conservative compatibility report for a Wealthfolio upgrade."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
WARNING_PATTERN = re.compile(
    r"\b(migrat(?:e|es|ed|ion|ions)|downgrad(?:e|es|ed|ing|ation)|"
    r"synchroni[sz](?:e|ed|es|ation|ations)|database|"
    r"breaking(?:[ -]change)?s?|backwards?[ -]incompatible|"
    r"data format|recalculat(?:e|es|ed|ing|ion)|backup|back up|restore|"
    r"manual (?:action|step|upgrade)|action required|must (?:be )?run before)\b",
    re.IGNORECASE,
)


class CheckError(RuntimeError):
    pass


def run(
    args: list[str],
    *,
    cwd: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as error:
        raise CheckError(f"could not run {args[0]}: {error}") from error
    if check and result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise CheckError(f"{' '.join(args)} failed: {detail}")
    return result


def version_tuple(value: str) -> tuple[int, int, int]:
    match = SEMVER.fullmatch(value)
    if not match:
        raise CheckError(f"invalid stable semantic version: {value}")
    return tuple(int(part) for part in match.groups())


def tag(version: str) -> str:
    return version if version.startswith("v") else f"v{version}"


def release_notes(
    releases_path: Path, current: str, target: str
) -> list[dict[str, object]]:
    try:
        releases = json.loads(releases_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CheckError(f"could not read release metadata: {error}") from error
    current_number = version_tuple(current)
    target_number = version_tuple(target)
    selected = []
    for release in releases:
        name = str(release.get("tag_name", ""))
        if release.get("draft") or release.get("prerelease"):
            continue
        try:
            number = version_tuple(name)
        except CheckError:
            continue
        if current_number < number <= target_number:
            selected.append(release)
    selected.sort(key=lambda item: version_tuple(str(item["tag_name"])))
    if target != current and not any(
        version_tuple(str(item["tag_name"])) == target_number for item in selected
    ):
        raise CheckError(f"release metadata does not contain target tag {tag(target)}")
    return [
        {
            "version": str(item["tag_name"]).removeprefix("v"),
            "url": item.get("html_url") or "",
            "body": item.get("body") or "",
            "published_at": item.get("published_at") or "",
            "warnings": sorted(
                set(
                    WARNING_PATTERN.findall(str(item.get("body") or ""))
                )
            ),
        }
        for item in selected
    ]


def touched_files(patch: Path) -> list[str]:
    result = []
    for line in patch.read_text(encoding="utf-8", errors="strict").splitlines():
        match = re.match(r"^diff --git a/(.+) b/(.+)$", line)
        if match and match.group(2) not in result:
            result.append(match.group(2))
    if not result:
        raise CheckError(f"{patch.name} does not contain a git patch header")
    return result


def read_patterns(path: Path, patterns: list[str]) -> dict[str, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise CheckError(f"could not inspect {path}: {error}") from error
    return {
        pattern: sorted(set(re.findall(pattern, text, re.MULTILINE)))
        for pattern in patterns
    }


def runtime_evidence(root: Path) -> dict[str, object]:
    dockerfile = root / "Dockerfile"
    config = root / "apps/server/src/config.rs"
    for required in (dockerfile, config):
        if not required.is_file():
            raise CheckError(f"upstream runtime file is missing: {required}")
    docker_patterns = [
        r"^FROM(?: --platform=[^\s]+)?[ \t]+.*$",
        r"^ENV[ \t]+.*(?:WF_|CONNECT_).*$",
        r"^(?:EXPOSE|CMD|ENTRYPOINT|WORKDIR)[ \t]+.*$",
        r"^[ \t]*(?:RUN[ \t]+)?apk[ \t]+add.*$",
        r"^[ \t]*cargo[ \t]+build.*$",
    ]
    config_patterns = [
        r'(?:"(?:WF_[A-Z0-9_]+|[A-Za-z_./-]*(?:data|listen)[A-Za-z_./-]*)")',
        r"\b(?:[0-9]{4,5}|0\.0\.0\.0|127\.0\.0\.1)\b",
        r'(?:"[^"]*(?:wealthfolio\.db|/data)[^"]*")',
    ]
    return {
        "dockerfile": read_patterns(dockerfile, docker_patterns),
        "server_config": read_patterns(config, config_patterns),
    }


def repository_evidence(root: Path) -> dict[str, object]:
    paths = [
        root / "wealthfolio/Dockerfile",
        root / "wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py",
        root / "wealthfolio/config.yaml",
        root / "wealthfolio/DOCS.md",
    ]
    result = {}
    patterns = [
        r"WF_[A-Z0-9_]+=[^\\s\"']+",
        r"WF_[A-Z0-9_]+",
        r"/data(?:/[A-Za-z0-9_.-]+)?",
        r"(?<![0-9])8088(?![0-9])",
        r"wealthfolio/wealthfolio:[^\\s]+",
    ]
    for path in paths:
        result[str(path.relative_to(root))] = read_patterns(path, patterns)
    return result


def target_runtime_literals(evidence: dict[str, object]) -> set[str]:
    literals = set()
    for value in evidence.values():
        for matches in value.values():
            for match in matches:
                literals.update(
                    re.findall(
                        r"WF_(?:LISTEN_ADDR|DATA_DIR|DB_PATH)",
                        match,
                    )
                )
                literals.update(
                    re.findall(r"/data(?:/[A-Za-z0-9_.-]+)?", match)
                )
                if "LISTEN" in match or "0.0.0.0" in match or "EXPOSE" in match:
                    literals.update(
                        re.findall(
                            r"(?<![0-9])(?:[0-9]{4,5})(?![0-9])",
                            match,
                        )
                    )
    return literals


def sensitive_changed_files(clone: Path, current: str, target: str) -> list[str]:
    changed = run(
        ["git", "diff", "--name-only", tag(current), tag(target)],
        cwd=clone,
    ).stdout.splitlines()
    return sorted(
        path
        for path in changed
        if path == "Dockerfile"
        or path == "apps/server/src/config.rs"
        or path == "Cargo.lock"
        or path.endswith("/Cargo.toml")
        or path.endswith("/Cargo.lock")
        or path.startswith("apps/server/")
        and re.search(
            r"(docker|runtime|config|entrypoint|environment|env|migration)",
            path,
            re.IGNORECASE,
        )
    )


def markdown(report: dict[str, object]) -> str:
    lines = [
        f"# Wealthfolio upgrade compatibility: {report['current_version']} → {report['target_version']}",
        "",
        "**Factual evidence is marked below. Final compatibility and merge decisions remain human judgment.**",
        "",
        "## Classification",
        "",
        f"- Overall: `{report['overall']}`",
        f"- Runtime: `{report['runtime']['status']}`",
        f"- Migration warning: `{report['migration_warning']}`",
    ]
    for patch in report["patches"]:
        lines.append(f"- Patch `{patch['name']}`: `{patch['status']}`")
    lines.extend(["", "## Release-by-release evidence", ""])
    for release in report["releases"]:
        lines.extend(
            [
                f"### {release['version']}",
                "",
                f"Published: {release['published_at'] or 'unknown'}",
                f"[Upstream release]({release['url']})" if release["url"] else "",
                "",
                "Warnings detected:"
                + (
                    " " + ", ".join(release["warnings"])
                    if release["warnings"]
                    else " none"
                ),
                "",
                "```text",
                str(release["body"]).strip() or "(no release notes)",
                "```",
                "",
            ]
        )
    lines.extend(["## Runtime-sensitive upstream changes", ""])
    changed = report["runtime"]["changed_files"]
    lines.extend(f"- `{path}`" for path in changed)
    if not changed:
        lines.append("- None")
    lines.extend(["", "## Repository comparison inputs", ""])
    lines.extend(
        f"- `{path}`" for path in report["repository_files_compared"]
    )
    lines.extend(["", "## Patch-touched files", ""])
    for patch in report["patches"]:
        lines.append(f"### `{patch['name']}`")
        lines.extend(f"- `{path}`" for path in patch["files"])
        lines.append("")
    lines.extend(
        [
            "## Interpretation boundary",
            "",
            "Patch apply results, changed paths, release-note matches, and extracted runtime values are factual.",
            "Compatibility classifications are conservative automation decisions. Changed runtime/build files, patch conflicts, or warning keywords require review.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--current")
    parser.add_argument("--target", required=True)
    parser.add_argument(
        "--upstream",
        default="https://github.com/wealthfolio/wealthfolio.git",
    )
    parser.add_argument("--releases-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repository_root.resolve()
    dockerfile = root / "wealthfolio/Dockerfile"
    if not args.current:
        match = re.search(
            r"^ARG WEALTHFOLIO_VERSION=(\S+)$",
            dockerfile.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        if not match:
            raise CheckError("could not read WEALTHFOLIO_VERSION")
        args.current = match.group(1)
    current_version = args.current.removeprefix("v")
    target_version = args.target.removeprefix("v")
    if version_tuple(target_version) < version_tuple(current_version):
        raise CheckError("target version is older than the pinned version")
    releases = release_notes(
        args.releases_file, current_version, target_version
    )
    patches = sorted((root / "wealthfolio/patches").glob("*.patch"))
    if not patches:
        raise CheckError("no custom patches found")

    with tempfile.TemporaryDirectory(prefix="wealthfolio-upgrade-") as temp:
        temp_root = Path(temp)
        clone = temp_root / "upstream"
        current_root = temp_root / "current"
        target_root = temp_root / "target"
        run(["git", "clone", "--quiet", args.upstream, str(clone)])
        run(
            ["git", "worktree", "add", "--quiet", "--detach", str(current_root), tag(current_version)],
            cwd=clone,
        )
        run(
            ["git", "worktree", "add", "--quiet", "--detach", str(target_root), tag(target_version)],
            cwd=clone,
        )

        patch_results = []
        for patch in patches:
            files = touched_files(patch)
            forward = run(
                ["git", "apply", "--check", str(patch)],
                cwd=target_root,
                check=False,
            )
            reverse = run(
                ["git", "apply", "--reverse", "--check", str(patch)],
                cwd=target_root,
                check=False,
            )
            if forward.returncode > 1 or reverse.returncode > 1:
                raise CheckError(
                    f"git apply failed for {patch.name}: "
                    f"{forward.stderr.strip() or reverse.stderr.strip()}"
                )
            if forward.returncode == 0:
                status = "patch_clean"
            elif reverse.returncode == 0:
                status = "patch_obsolete"
            else:
                status = "patch_needs_rebase"
            touched_diff = run(
                ["git", "diff", "--stat", tag(current_version), tag(target_version), "--", *files],
                cwd=clone,
                check=False,
            )
            patch_results.append(
                {
                    "name": patch.name,
                    "files": files,
                    "status": status,
                    "apply_error": forward.stderr.strip()
                    if forward.returncode
                    else "",
                    "upstream_changes": bool(touched_diff.stdout.strip()),
                    "upstream_diff": touched_diff.stdout.strip(),
                }
            )

        current_evidence = runtime_evidence(current_root)
        target_evidence = runtime_evidence(target_root)
        changed_files = sensitive_changed_files(
            clone, current_version, target_version
        )
        repository_runtime = repository_evidence(root)
        repository_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in [
                root / "wealthfolio/Dockerfile",
                root / "wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py",
                root / "wealthfolio/config.yaml",
                root / "wealthfolio/DOCS.md",
            ]
        )
        missing_repository_literals = sorted(
            literal
            for literal in target_runtime_literals(target_evidence)
            if literal not in repository_text
        )
        runtime_changed = (
            current_evidence != target_evidence
            or bool(changed_files)
            or bool(missing_repository_literals)
        )
        runtime_status = (
            "runtime_change_needed" if runtime_changed else "runtime_compatible"
        )
        migration = any(release["warnings"] for release in releases)
        unsafe = (
            any(patch["status"] != "patch_clean" for patch in patch_results)
            or any(patch["upstream_changes"] for patch in patch_results)
            or runtime_changed
            or migration
        )
        report = {
            "schema_version": 1,
            "current_version": current_version,
            "target_version": target_version,
            "unchanged": current_version == target_version,
            "releases": releases,
            "patches": patch_results,
            "runtime": {
                "status": runtime_status,
                "changed_files": changed_files,
                "current_evidence": current_evidence,
                "target_evidence": target_evidence,
                "repository_evidence": repository_runtime,
                "target_literals_missing_from_repository": missing_repository_literals,
            },
            "migration_warning": migration,
            "repository_files_compared": [
                "wealthfolio/Dockerfile",
                "wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py",
                "wealthfolio/config.yaml",
                "wealthfolio/DOCS.md",
            ],
            "implementation_safe": not unsafe and current_version != target_version,
            "overall": "manual_review_required" if unsafe else "patch_clean",
        }
        if current_version == target_version:
            report["overall"] = "unchanged"
            report["runtime"]["status"] = "runtime_compatible"

    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "report.json"
    markdown_path = output / "report.md"
    json_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(markdown(report), encoding="utf-8")
    print(f"{json_path}\n{markdown_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (CheckError, OSError) as error:
        print(f"wealthfolio upgrade check failed: {error}", file=sys.stderr)
        raise SystemExit(1)
