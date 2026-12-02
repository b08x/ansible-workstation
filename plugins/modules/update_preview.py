#!/usr/bin/python3
"""
Ansible module to preview pending updates across multiple package managers.

This module inspects pending updates from DNF, Flatpak, npm, bun, cargo, go,
and uv without mutating the host. It returns structured data about what would
change, including version diffs and reboot requirements.
"""

from __future__ import absolute_import, division, print_function

import json
import os
import subprocess

from ansible.module_utils.basic import AnsibleModule


__metaclass__ = type

DOCUMENTATION = r"""
---
module: update_preview
short_description: Preview pending updates across package managers
version_added: "1.0.0"
description:
  - Inspects pending updates across DNF, Flatpak, npm, bun, cargo, go, and uv
  - Returns structured data about what would change without mutating the host
  - Read-only module that never installs, upgrades, or downloads packages
author: "b08x"
options:
  user_home:
    description:
      - The home directory of the user for user-scoped managers
    type: str
    required: false
    default: ~
  user_name:
    description:
      - The username for user-scoped managers
    type: str
    required: false
    default: ""
notes:
  - This module is read-only and will never mutate the host
  - All package manager probes are performed in check/dry-run mode
  - Managers that are not available on the system are gracefully skipped
  - Returns detailed structured data for each manager's pending updates
requirements:
  - Python 3.6+
  - Appropriate package managers installed on the target system
"""

EXAMPLES = r"""
- name: Preview all pending updates
  update_preview:
    user_home: "{{ ansible_user_dir | default(lookup('env', 'HOME')) }}"
    user_name: "{{ ansible_user_id | default(lookup('env', 'USER')) }}"
  register: updates
  changed_when: false

- name: Preview updates for specific user
  update_preview:
    user_home: /home/specific_user
    user_name: specific_user
  register: user_updates
  changed_when: false
"""

RETURN = r"""
updates:
  description: Structured update information per package manager
  type: dict
  returned: always
  sample:
    dnf:
      packages:
        - name: kernel
          old_version: 5.14.10
          new_version: 5.14.11
          type: upgrade
          repo: fedora-updates
      reboot_required: true
    flatpak:
      system:
        - name: org.gnome.Platform
          old_version: 42.0
          new_version: 43.0
          type: upgrade
          remote: flathub
      user:
        - name: com.spotify.Client
          old_version: 1.1.84
          new_version: 1.1.86
          type: upgrade
          remote: flathub
reboot_required_packages:
  description: List of packages that require a reboot
  type: list
  returned: always
  sample: ['kernel-5.14.11', 'systemd-249']
skipped_managers:
  description: Managers that were probed but unavailable on the system
  type: dict
  returned: always
  sample:
    cargo: "cargo-update not installed"
    go: "go binary not found"
summary:
  description: Human-readable summary of pending updates
  type: str
  returned: always
  sample: "12 updates pending: 5 DNF (1 reboot required), 4 Flatpak, 3 npm"
"""


class UpdatePreviewError(Exception):
    """Custom exception for update preview errors."""

    pass


def _run_command(cmd, check_rc=True, env=None):
    """Run a command and return its output."""
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        return result.stdout, result.stderr, result.returncode
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdatePreviewError(f"Command failed: {' '.join(cmd)}: {e}")


def _get_dnf_updates():
    """Get pending DNF/DNF5 updates."""
    result = {
        "packages": [],
        "upgrades": [],
        "installs": [],
        "obsoletes": [],
        "reboot_required": False,
    }

    for check_cmd in ["dnf5", "dnf"]:
        try:
            if check_cmd == "dnf5":
                stdout, stderr, rc = _run_command(
                    ["dnf5", "check-upgrade", "--json"], check_rc=False
                )
            else:
                stdout, stderr, rc = _run_command(
                    ["dnf", "check-update", "--refresh", "--json"], check_rc=False
                )

            if rc == 0 and stdout.strip():
                try:
                    data = json.loads(stdout)
                    if "updates" in data:
                        for pkg in data["updates"]:
                            result["packages"].append(
                                {
                                    "name": pkg.get("name", ""),
                                    "old_version": pkg.get("old_version", ""),
                                    "new_version": pkg.get("new_version", ""),
                                    "type": "upgrade",
                                    "repo": pkg.get("repo", "unknown"),
                                }
                            )
                            name_lower = pkg.get("name", "").lower()
                            if any(
                                kw in name_lower for kw in ["kernel", "systemd", "mesa", "nvidia"]
                            ):
                                result["reboot_required"] = True
                    for trans_type in ["upgrades", "installs", "obsoletes"]:
                        if trans_type in data:
                            for pkg in data[trans_type]:
                                pkg_type = "upgrade" if trans_type == "upgrades" else trans_type
                                result[trans_type].append(
                                    {
                                        "name": pkg.get("name", ""),
                                        "old_version": pkg.get("old_version", ""),
                                        "new_version": pkg.get("new_version", ""),
                                        "type": pkg_type,
                                        "repo": pkg.get("repo", "unknown"),
                                    }
                                )
                                name_lower = pkg.get("name", "").lower()
                                if any(
                                    kw in name_lower
                                    for kw in ["kernel", "systemd", "mesa", "nvidia"]
                                ):
                                    result["reboot_required"] = True
                    return result
                except json.JSONDecodeError:
                    pass

            if rc == 0 and stdout.strip():
                for line in stdout.strip().split("\n"):
                    if line.strip() and not line.startswith("Last metadata"):
                        parts = line.split()
                        if len(parts) >= 3:
                            result["packages"].append(
                                {
                                    "name": parts[0],
                                    "old_version": parts[1],
                                    "new_version": parts[2],
                                    "type": "upgrade",
                                    "repo": parts[3] if len(parts) > 3 else "unknown",
                                }
                            )
                            name_lower = parts[0].lower()
                            if any(
                                kw in name_lower for kw in ["kernel", "systemd", "mesa", "nvidia"]
                            ):
                                result["reboot_required"] = True
                return result
        except UpdatePreviewError:
            continue
    return result


def _get_flatpak_updates(user_home, user_name):
    """Get pending Flatpak updates for system and user."""
    result = {"system": [], "user": []}

    try:
        stdout, stderr, rc = _run_command(
            ["flatpak", "remote-ls", "--updates", "--system", "--json"], check_rc=False
        )
        if rc == 0 and stdout.strip():
            try:
                updates = json.loads(stdout)
                for update in updates:
                    result["system"].append(
                        {
                            "name": update.get("name", ""),
                            "old_version": update.get("installed", ""),
                            "new_version": update.get("latest", ""),
                            "type": "upgrade",
                            "remote": update.get("origin", "unknown"),
                        }
                    )
            except json.JSONDecodeError:
                pass
    except UpdatePreviewError:
        pass

    try:
        if user_home:
            env = os.environ.copy()
            env["XDG_DATA_HOME"] = os.path.join(user_home, ".local", "share")
            stdout, stderr, rc = _run_command(
                ["flatpak", "remote-ls", "--updates", "--user", "--json"],
                check_rc=False,
                env=env,
            )
            if rc == 0 and stdout.strip():
                try:
                    updates = json.loads(stdout)
                    for update in updates:
                        result["user"].append(
                            {
                                "name": update.get("name", ""),
                                "old_version": update.get("installed", ""),
                                "new_version": update.get("latest", ""),
                                "type": "upgrade",
                                "remote": update.get("origin", "unknown"),
                            }
                        )
                except json.JSONDecodeError:
                    pass
    except UpdatePreviewError:
        pass

    return result


def _get_npm_updates(user_home):
    """Get pending npm global updates."""
    result = {"packages": []}
    try:
        stdout, stderr, rc = _run_command(["npm", "outdated", "-g", "--json"], check_rc=False)
        if rc == 0 and stdout.strip():
            try:
                data = json.loads(stdout)
                for pkg_name, pkg_info in data.items():
                    if isinstance(pkg_info, dict):
                        result["packages"].append(
                            {
                                "name": pkg_name,
                                "old_version": pkg_info.get("current", ""),
                                "new_version": pkg_info.get("latest", pkg_info.get("wanted", "")),
                                "type": "upgrade",
                                "source": "npm",
                            }
                        )
            except json.JSONDecodeError:
                pass
    except UpdatePreviewError:
        pass
    return result


def _get_bun_updates(user_home):
    """Get pending bun global updates."""
    result = {"packages": []}
    try:
        stdout, stderr, rc = _run_command(["bun", "outdated", "-g"], check_rc=False)
        if rc == 0 and stdout.strip():
            for line in stdout.strip().split("\n"):
                line = line.strip()
                if not line or line.startswith("No outdated") or "All packages" in line:
                    continue
                if "->" in line:
                    parts = line.split("->")
                    if len(parts) >= 2:
                        left = parts[0].strip()
                        right = parts[1].strip()
                        if "@" in left:
                            pkg_parts = left.rsplit("@", 1)
                            name = pkg_parts[0].strip()
                            old_ver = pkg_parts[1].strip()
                        else:
                            pkg_parts = left.rsplit(None, 1)
                            if len(pkg_parts) >= 2:
                                name = pkg_parts[0].strip()
                                old_ver = pkg_parts[1].strip()
                            else:
                                name = left
                                old_ver = ""
                        new_ver = right.strip()
                        result["packages"].append(
                            {
                                "name": name,
                                "old_version": old_ver,
                                "new_version": new_ver,
                                "type": "upgrade",
                                "source": "bun",
                            }
                        )
    except UpdatePreviewError:
        pass
    return result


def _get_cargo_updates(user_home):
    """Get pending cargo updates."""
    result = {"packages": []}
    try:
        stdout, stderr, rc = _run_command(["cargo", "install-update", "-l"], check_rc=False)
        if rc == 0 and stdout.strip():
            for line in stdout.strip().split("\n"):
                line = line.strip()
                if not line or line.startswith("Package") or "-" * 40 in line:
                    continue
                if "->" in line:
                    parts = line.split("->")
                    if len(parts) >= 2:
                        left = parts[0].strip()
                        right = parts[1].strip()
                        left_parts = left.rsplit(None, 1)
                        if len(left_parts) >= 2:
                            name = left_parts[0].strip()
                            old_ver = left_parts[1].strip()
                        else:
                            name = left
                            old_ver = ""
                        new_ver = right.strip()
                        result["packages"].append(
                            {
                                "name": name,
                                "old_version": old_ver,
                                "new_version": new_ver,
                                "type": "upgrade",
                                "source": "cargo",
                            }
                        )
    except UpdatePreviewError:
        pass
    return result


def _get_go_updates(user_home):
    """Get pending Go binary updates."""
    result = {"binaries": []}
    try:
        go_paths = [
            "/usr/bin/go",
            "/usr/local/bin/go",
            os.path.join(user_home, "go", "bin", "go") if user_home else None,
            os.path.join(user_home, ".local", "bin", "go") if user_home else None,
        ]
        go_path = None
        for path in go_paths:
            if path and os.path.exists(path):
                go_path = path
                break
        if not go_path:
            return result
        gopath = os.path.dirname(os.path.dirname(go_path))
        if not os.path.exists(gopath):
            gopath = os.path.join(user_home, "go") if user_home else None
        if gopath and os.path.exists(gopath):
            bin_dir = os.path.join(gopath, "bin")
            if os.path.exists(bin_dir):
                for bin_name in os.listdir(bin_dir):
                    bin_path = os.path.join(bin_dir, bin_name)
                    if os.path.isfile(bin_path) and os.access(bin_path, os.X_OK):
                        stdout, stderr, rc = _run_command([bin_path, "--version"], check_rc=False)
                        if rc == 0:
                            version = stdout.strip().split("\n")[0] if stdout.strip() else ""
                            stdout2, stderr2, rc2 = _run_command(
                                [go_path, "list", "-m", "-u", bin_name], check_rc=False
                            )
                            if rc2 == 0 and stdout2.strip():
                                lines = stdout2.strip().split("\n")
                                if len(lines) >= 2:
                                    old_line = lines[0].strip()
                                    new_line = lines[1].strip() if len(lines) > 1 else ""
                                    if old_line and new_line and old_line != new_line:
                                        old_ver = old_line.split()[-1] if old_line.split() else ""
                                        new_ver = new_line.split()[-1] if new_line.split() else ""
                                        if old_ver != new_ver:
                                            result["binaries"].append(
                                                {
                                                    "name": bin_name,
                                                    "old_version": old_ver,
                                                    "new_version": new_ver,
                                                    "type": "upgrade",
                                                    "source": "go",
                                                }
                                            )
    except UpdatePreviewError:
        pass
    return result


def _get_uv_updates(user_home):
    """Get pending uv tool updates."""
    result = {"tools": []}
    try:
        stdout, stderr, rc = _run_command(["uv", "tool", "list", "--json"], check_rc=False)
        if rc == 0 and stdout.strip():
            try:
                tools = json.loads(stdout)
                for tool in tools:
                    name = tool.get("name", "")
                    current = tool.get("version", "")
                    stdout2, stderr2, rc2 = _run_command(
                        ["uv", "tool", "upgrade", name, "--dry-run", "--json"],
                        check_rc=False,
                    )
                    if rc2 == 0 and stdout2.strip():
                        try:
                            upgrade_info = json.loads(stdout2)
                            new_version = upgrade_info.get("version", "")
                            if new_version and new_version != current:
                                result["tools"].append(
                                    {
                                        "name": name,
                                        "old_version": current,
                                        "new_version": new_version,
                                        "type": "upgrade",
                                        "source": "uv",
                                    }
                                )
                        except json.JSONDecodeError:
                            pass
            except json.JSONDecodeError:
                pass
        if not result["tools"]:
            stdout, stderr, rc = _run_command(["uv", "tool", "list"], check_rc=False)
            if rc == 0 and stdout.strip():
                for line in stdout.strip().split("\n"):
                    line = line.strip()
                    if not line or line.startswith("Tool") or "-" * 40 in line:
                        continue
                    parts = line.split()
                    if len(parts) >= 2:
                        name = parts[0]
                        current = parts[1]
                        stdout2, stderr2, rc2 = _run_command(
                            ["uv", "tool", "upgrade", name, "--dry-run"],
                            check_rc=False,
                        )
                        if rc2 == 0 and stdout2.strip():
                            for upgrade_line in stdout2.strip().split("\n"):
                                if "->" in upgrade_line:
                                    up_parts = upgrade_line.split("->")
                                    if len(up_parts) >= 2:
                                        new_version = up_parts[-1].strip()
                                        if new_version != current:
                                            result["tools"].append(
                                                {
                                                    "name": name,
                                                    "old_version": current,
                                                    "new_version": new_version,
                                                    "type": "upgrade",
                                                    "source": "uv",
                                                }
                                            )
    except UpdatePreviewError:
        pass
    return result


def _probe_manager(manager_func, *args, **kwargs):
    """Probe a manager function and handle errors gracefully."""
    try:
        result = manager_func(*args, **kwargs)
        return True, result
    except Exception as e:
        return False, str(e)


def _generate_summary(updates, reboot_packages, skipped):
    """Generate a human-readable summary."""
    parts = []
    total_count = 0
    managers_count = {
        "dnf": len(updates.get("dnf", {}).get("packages", [])),
        "flatpak": len(updates.get("flatpak", {}).get("system", []))
        + len(updates.get("flatpak", {}).get("user", [])),
        "npm": len(updates.get("npm", {}).get("packages", [])),
        "bun": len(updates.get("bun", {}).get("packages", [])),
        "cargo": len(updates.get("cargo", {}).get("packages", [])),
        "go": len(updates.get("go", {}).get("binaries", [])),
        "uv": len(updates.get("uv", {}).get("tools", [])),
    }
    dnf_reboot = updates.get("dnf", {}).get("reboot_required", False)
    for manager, count in managers_count.items():
        if count > 0:
            reboot_str = " (reboot required)" if manager == "dnf" and dnf_reboot else ""
            parts.append(f"{count} {manager}{reboot_str}")
            total_count += count
    skipped_list = list(skipped.keys())
    if skipped_list:
        parts.append(f"skipped: {', '.join(skipped_list)}")
    if total_count == 0 and not skipped_list:
        return "No pending updates found"
    if total_count == 0:
        return f"No pending updates ({', '.join(skipped_list)} skipped)"
    return f"{total_count} updates pending: {', '.join(parts)}"


def _get_reboot_packages(updates):
    """Extract reboot-required packages from updates."""
    reboot_packages = []
    dnf_packages = updates.get("dnf", {}).get("packages", [])
    for pkg in dnf_packages:
        name_lower = pkg.get("name", "").lower()
        if any(kw in name_lower for kw in ["kernel", "systemd", "mesa", "nvidia"]):
            pkg_name = pkg.get("name", "")
            if pkg_name not in reboot_packages:
                reboot_packages.append(pkg_name)
    for trans_type in ["upgrades", "installs", "obsoletes"]:
        dnf_trans = updates.get("dnf", {}).get(trans_type, [])
        for pkg in dnf_trans:
            name_lower = pkg.get("name", "").lower()
            if any(kw in name_lower for kw in ["kernel", "systemd", "mesa", "nvidia"]):
                pkg_name = pkg.get("name", "")
                if pkg_name not in reboot_packages:
                    reboot_packages.append(pkg_name)
    return reboot_packages


def main():
    """Main entry point for the Ansible module."""
    module_args = dict(
        user_home=dict(type="str", default="~"),
        user_name=dict(type="str", default=""),
    )
    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
    )
    user_home = module.params["user_home"]
    if user_home and user_home != "~":
        user_home = os.path.expanduser(user_home)
    else:
        user_home = os.path.expanduser("~")
    user_name = module.params["user_name"]
    changed = False
    result = {
        "updates": {},
        "reboot_required_packages": [],
        "skipped_managers": {},
        "summary": "",
    }
    managers = {
        "dnf": lambda: _get_dnf_updates(),
        "flatpak": lambda: _get_flatpak_updates(user_home, user_name),
        "npm": lambda: _get_npm_updates(user_home),
        "bun": lambda: _get_bun_updates(user_home),
        "cargo": lambda: _get_cargo_updates(user_home),
        "go": lambda: _get_go_updates(user_home),
        "uv": lambda: _get_uv_updates(user_home),
    }
    for manager_name, manager_func in managers.items():
        success, data = _probe_manager(manager_func)
        if success:
            result["updates"][manager_name] = data
        else:
            result["skipped_managers"][manager_name] = data
    result["reboot_required_packages"] = _get_reboot_packages(result["updates"])
    result["summary"] = _generate_summary(
        result["updates"], result["reboot_required_packages"], result["skipped_managers"]
    )
    module.exit_json(
        changed=changed,
        **result,
    )


if __name__ == "__main__":
    main()
