#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2026, Syncopated
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import annotations

DOCUMENTATION = r"""
---
module: rpm_update_check
short_description: Discover latest upstream versions for catalog packages
description:
  - Reads the package catalog and checks every entry that carries an
    C(update) policy against its upstream for a newer version.
  - Supported strategies are C(github-releases) (with automatic C(/tags)
    fallback), C(github-tags), C(gitlab-tags), C(pypi), C(url-regex), and
    C(none) (unmanaged).
  - Compares versions with an rpm-style, prerelease-aware ordering
    (C(1.0.0-rc1) sorts before C(1.0.0)).
  - Returns a per-package report plus an C(updates) list topologically
    ordered by C(build_after) edges inside the update set.
  - Per-package upstream failures are captured in the report and the
    C(failed) list; they do not abort the run.
  - Reads C(GITHUB_TOKEN) or C(GH_TOKEN) from the environment to raise
    GitHub API rate limits.
options:
  entries:
    description: >-
      The syncopated_catalog mapping from the project catalog YAML (load it
      controller-side with M(ansible.builtin.include_vars) and pass it here;
      the module never parses YAML itself).
    type: dict
    required: true
  packages:
    description: Restrict the check to these catalog entries. Empty checks all.
    type: list
    elements: str
    default: []
  include_prerelease:
    description: Consider prerelease tags/versions as update candidates.
    type: bool
    default: false
  timeout:
    description: Per-request timeout in seconds.
    type: int
    default: 20
author:
  - Syncopated (@syncopated)
"""

EXAMPLES = r"""
- name: Check every managed catalog entry for upstream updates
  rpm_update_check:
    entries: "{{ syncopated_catalog }}"

- name: Check a single package including prereleases
  rpm_update_check:
    entries: "{{ syncopated_catalog }}"
    packages: [eww]
    include_prerelease: true
"""

RETURN = r"""
changed:
  description: Always false; the check is read-only.
  type: bool
  returned: always
checked:
  description: Number of catalog entries examined (managed and unmanaged).
  type: int
  returned: always
report:
  description: One entry per examined package with status and version facts.
  type: list
  elements: dict
  returned: always
updates:
  description: >-
    Packages with an available update and auto rebuild enabled, ordered
    topologically by build_after inside the set.
  type: list
  elements: dict
  returned: always
manual_updates:
  description: Packages with an available update but auto rebuild disabled.
  type: list
  elements: str
  returned: always
failed_checks:
  description: Package names whose upstream check errored.
  type: list
  elements: str
  returned: always
unmanaged:
  description: Package names without an update policy (or check none).
  type: list
  elements: str
  returned: always
"""

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402
import urllib.request  # noqa: E402
from typing import Any  # noqa: E402

from ansible.module_utils.basic import AnsibleModule  # noqa: E402

_USER_AGENT = "syncopated-update-check"
_PRE_TOKENS = {"dev": -4, "a": -3, "alpha": -3, "b": -2, "beta": -2, "c": -1, "pre": -1, "rc": -1}
_TOKEN_RE = re.compile(r"\d+|[a-z]+")
_LEADING_V_RE = re.compile(r"^[vV](?=\d)")
_GITHUB_REPO_RE = re.compile(r"github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+?)(?:\.git)?/?$")
_GITLAB_URL_RE = re.compile(r"^(https?://[^/]+)/(.+?)(?:\.git)?/?$")

Strategies = dict[str, Any]


def version_key(version: str) -> tuple[tuple[int, int], ...]:
    """Return a sortable key for an rpm-style version string.

    Numeric segments compare numerically; prerelease tokens (rc, beta,
    alpha, dev, pre) sort before the final release of the same version.
    """
    key: list[tuple[int, int]] = []
    for part in re.split(r"[._+~\-]", version.strip().lower()):
        for token in _TOKEN_RE.findall(part):
            if token.isdigit():
                key.append((1, int(token)))
            else:
                key.append((0, _PRE_TOKENS.get(token, 0)))
    key.append((1, 0))
    return tuple(key)


def is_prerelease(version: str) -> bool:
    """Whether a version carries a prerelease token (rc, beta, alpha, ...)."""
    return any(pair[1] < 0 for pair in version_key(version))


def normalize_tag(tag: str, prefix: str) -> str:
    """Strip a configured (or a leading v) prefix from an upstream tag."""
    cleaned = tag.strip()
    if prefix and cleaned.startswith(prefix):
        return cleaned[len(prefix) :]
    return _LEADING_V_RE.sub("", cleaned, count=1)


def _github_token() -> str:
    """Return a GitHub API token from the environment, if any."""
    return os.environ.get("GITHUB_TOKEN", "") or os.environ.get("GH_TOKEN", "")


def fetch_text(url: str, timeout: int, headers: dict[str, str] | None = None) -> str:
    """GET a URL and return the decoded body."""
    request = urllib.request.Request(
        url,
        headers={"User-Agent": _USER_AGENT, **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_json(url: str, timeout: int, headers: dict[str, str] | None = None) -> Any:
    """GET a URL and parse the JSON body."""
    return json.loads(fetch_text(url, timeout, headers))


def _github_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    token = _github_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def github_repo_from_url(url: str) -> str:
    """Extract owner/name from a github.com URL."""
    match = _GITHUB_REPO_RE.search(url or "")
    if not match:
        raise ValueError(f"cannot derive github repo from {url!r}; set update.repo")
    return f"{match.group(1)}/{match.group(2)}"


def candidates_github(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> list[str]:
    """Release tags from api.github.com, falling back to the tags endpoint."""
    repo = str(policy.get("repo") or github_repo_from_url(entry.get("source_url", "")))
    base = f"https://api.github.com/repos/{repo}"
    headers = _github_headers()
    releases = fetch_json(f"{base}/releases?per_page=40", timeout, headers)
    tags: list[str] = []
    if isinstance(releases, list):
        for release in releases:
            if prerelease or not release.get("prerelease"):
                tags.append(str(release.get("tag_name") or ""))
    if not tags:
        tag_objects = fetch_json(f"{base}/tags?per_page=100", timeout, headers)
        if isinstance(tag_objects, list):
            tags = [str(tag.get("name") or "") for tag in tag_objects]
    return tags


def candidates_github_tags(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> list[str]:
    """Tags from the api.github.com tags endpoint."""
    repo = str(policy.get("repo") or github_repo_from_url(entry.get("source_url", "")))
    tag_objects = fetch_json(
        f"https://api.github.com/repos/{repo}/tags?per_page=100", timeout, _github_headers()
    )
    if not isinstance(tag_objects, list):
        return []
    return [str(tag.get("name") or "") for tag in tag_objects]


def candidates_gitlab(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> list[str]:
    """Tags from a GitLab instance's public API v4."""
    project = str(policy.get("repo") or "")
    if not project:
        match = _GITLAB_URL_RE.match(entry.get("source_url", ""))
        if not match:
            raise ValueError(
                f"cannot derive gitlab project from {entry.get('source_url')!r}; set update.repo"
            )
        project = match.group(2)
    match = _GITLAB_URL_RE.match(entry.get("source_url", "") or "https://gitlab.com/")
    host = (match.group(1) if match else "https://gitlab.com").rstrip("/")
    quoted = urllib.parse.quote(project, safe="")
    data = fetch_json(f"{host}/api/v4/projects/{quoted}/repository/tags?per_page=100", timeout)
    if not isinstance(data, list):
        return []
    return [str(tag.get("name") or "") for tag in data]


def pypi_project(entry: dict[str, Any], policy: dict[str, Any]) -> str:
    """Resolve the PyPI project name for a catalog entry."""
    if policy.get("project"):
        return str(policy["project"])
    name = str(entry.get("name") or "")
    if name.startswith("python3-"):
        return name[len("python3-") :]
    if name.startswith("python-"):
        return name[len("python-") :]
    return name


def candidates_pypi(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> list[str]:
    """Released versions from the PyPI JSON API."""
    project = pypi_project(entry, policy)
    data = fetch_json(f"https://pypi.org/pypi/{project}/json", timeout)
    releases = data.get("releases", {}) if isinstance(data, dict) else {}
    return [str(version) for version in releases]


def candidates_url_regex(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> list[str]:
    """Version strings extracted from an arbitrary URL via a regex."""
    url = str(policy.get("url") or "")
    pattern = str(policy.get("version_pattern") or "")
    if not url or not pattern:
        raise ValueError("url-regex check requires update.url and update.version_pattern")
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"invalid version_pattern {pattern!r}: {exc}") from exc
    body = fetch_text(url, timeout)
    matches = [m.group(1) if m.groups() else m.group(0) for m in compiled.finditer(body)]
    return matches


_CANDIDATES = {
    "github-releases": candidates_github,
    "github-tags": candidates_github_tags,
    "gitlab-tags": candidates_gitlab,
    "pypi": candidates_pypi,
    "url-regex": candidates_url_regex,
}


def check_entry(
    entry: dict[str, Any], policy: dict[str, Any], prerelease: bool, timeout: int
) -> tuple[str, str]:
    """Return (latest_tag, latest_version) for one catalog entry."""
    strategy = str(policy.get("check") or "")
    finder = _CANDIDATES.get(strategy)
    if finder is None:
        raise ValueError(f"unknown update check strategy {strategy!r}")
    allow_pre = prerelease or bool(policy.get("include_prerelease", False))
    prefix = str(policy.get("version_prefix") or "")
    candidates: list[tuple[tuple[tuple[int, int], ...], str, str]] = []
    for tag in finder(entry, policy, allow_pre, timeout):
        version = normalize_tag(tag, prefix)
        if not version or (not allow_pre and is_prerelease(version)):
            continue
        candidates.append((version_key(version), tag, version))
    if not candidates:
        raise ValueError("no usable version candidates upstream")
    best = max(candidates, key=lambda item: item[0])
    return best[1], best[2]


def order_updates(updates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Topologically order an update set by build_after edges inside it."""
    by_name = {entry["package"]: entry for entry in updates}
    pending = {
        name: [dep for dep in entry.get("build_after", []) if dep in by_name]
        for name, entry in by_name.items()
    }
    ordered: list[dict[str, Any]] = []
    while pending:
        ready = [
            entry["package"]
            for entry in updates
            if entry["package"] in pending and not pending[entry["package"]]
        ]
        if not ready:
            ordered.extend(by_name[name] for name in pending)
            break
        for name in ready:
            ordered.append(by_name[name])
            del pending[name]
        for deps in pending.values():
            deps[:] = [dep for dep in deps if dep in pending]
    return ordered


def check_catalog(
    entries: dict[str, Any], packages: list[str], prerelease: bool, timeout: int
) -> dict[str, Any]:
    """Check every (or the selected) catalog entry and build the report."""
    selected = set(packages) if packages else None
    report: list[dict[str, Any]] = []
    found: list[dict[str, Any]] = []
    manual: list[str] = []
    failed: list[str] = []
    unmanaged: list[str] = []
    for name, entry in entries.items():
        if selected is not None and name not in selected:
            continue
        if not isinstance(entry, dict):
            entry = {}
        policy = entry.get("update") or {}
        if not isinstance(policy, dict):
            policy = {}
        current = str(entry.get("version") or "")
        base = {
            "package": name,
            "check": str(policy.get("check") or "none"),
            "current_version": current,
            "spec_path": str(entry.get("spec_path") or ""),
        }
        if str(policy.get("check") or "none") in ("", "none"):
            unmanaged.append(name)
            report.append({**base, "status": "unmanaged", "update_available": False})
            continue
        try:
            latest_tag, latest_version = check_entry(entry, policy, prerelease, timeout)
        except (urllib.error.URLError, ValueError, OSError) as exc:
            failed.append(name)
            report.append(
                {**base, "status": "failed", "update_available": False, "error": str(exc)}
            )
            continue
        available = version_key(latest_version) > version_key(current) if current else True
        base.update(
            {
                "latest_tag": latest_tag,
                "latest_version": latest_version,
                "update_available": available,
            }
        )
        if not available:
            report.append({**base, "status": "current"})
        elif policy.get("auto_rebuild", True):
            found.append(
                {
                    "package": name,
                    "current_version": current,
                    "latest_version": latest_version,
                    "latest_tag": latest_tag,
                    "check": str(policy.get("check")),
                    "spec_path": str(entry.get("spec_path") or ""),
                    "build_after": list(entry.get("build_after") or []),
                }
            )
            report.append({**base, "status": "updated"})
        else:
            manual.append(name)
            report.append({**base, "status": "manual"})
    return {
        "checked": len(report),
        "report": report,
        "updates": order_updates(found),
        "manual_updates": manual,
        "failed_checks": failed,
        "unmanaged": unmanaged,
    }


def run_module(module: AnsibleModule) -> dict[str, Any]:
    return {
        "changed": False,
        **check_catalog(
            dict(module.params["entries"]),
            list(module.params["packages"]),
            bool(module.params["include_prerelease"]),
            int(module.params["timeout"]),
        ),
    }


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            "entries": {"type": "dict", "required": True},
            "packages": {"type": "list", "elements": "str", "default": []},
            "include_prerelease": {"type": "bool", "default": False},
            "timeout": {"type": "int", "default": 20},
        },
        supports_check_mode=True,
    )
    try:
        result = run_module(module)
    except (RuntimeError, ValueError) as exc:
        module.fail_json(msg=str(exc))
    module.exit_json(**result)


if __name__ == "__main__":
    main()
