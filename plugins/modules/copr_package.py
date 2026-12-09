#!/usr/bin/python
# Copyright: (c) 2026, Syncopated
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import annotations

DOCUMENTATION = r"""
---
module: copr_package
short_description: Register SCM packages in COPR, trigger builds, and watch build progress
description:
  - Registers or updates an SCM package in a COPR project with
    C(srpm_build_method=make_srpm), C(subdirectory=packages/<package>), and
    C(webhook_rebuild=true).
  - Optionally triggers a build (C(state=built) or C(state=watched)) and polls
    build and chroot statuses, failing fast if any chroot enters C(failed).
  - Supports check mode with before/after diffs.
options:
  owner:
    description: COPR owner / FAS username.
    type: str
    required: true
  project:
    description: COPR project name.
    type: str
    required: true
  package:
    description: Package name in COPR and under C(packages/<package>).
    type: str
    required: true
  clone_url:
    description: Git repository clone URL for SCM registration/updates.
    type: str
    required: false
    default: ""
  subdir:
    description: Repository subdirectory containing the spec (defaults to C(packages/<package>)).
    type: str
    required: false
    default: ""
  spec:
    description: Spec file name relative to C(subdir) (defaults to C(<package>.spec)).
    type: str
    required: false
    default: ""
  committish:
    description: Optional Git branch, tag, or commit hash.
    type: str
    required: false
    default: ""
  scm_type:
    description: SCM type for COPR SCM source.
    type: str
    required: false
    default: git
  srpm_build_method:
    description: COPR SRPM build method.
    type: str
    required: false
    default: make_srpm
  webhook_rebuild:
    description: Enable automatic webhook rebuilds.
    type: bool
    required: false
    default: true
  state:
    description: Desired package state (C(present), C(built), or C(watched)).
    type: str
    choices:
      - present
      - built
      - watched
    required: false
    default: present
  watch:
    description: Wait for triggered build to finish and fail fast on chroot failure.
    type: bool
    required: false
    default: false
  interval:
    description: Polling interval in seconds when watching builds.
    type: int
    required: false
    default: 90
  srpm_path:
    description: Local source RPM path to upload via C(build_proxy.create_from_file).
    type: path
    required: false
    default: ""
  chroots:
    description: Selected COPR chroot identities for local SRPM upload.
    type: list
    elements: str
    required: false
    default: []
  config_file:
    description: Path to COPR client config file (defaults to C(~/.config/copr)).
    type: path
    required: false
    default: ""
author:
  - Syncopated (@syncopated)
"""

EXAMPLES = r"""
- name: Register SCM package in COPR
  copr_package:
    owner: myuser
    project: my-packages
    package: ripgrep
    clone_url: https://github.com/myuser/fedora-packages.git

- name: Trigger build and watch until completion
  copr_package:
    owner: myuser
    project: my-packages
    package: ripgrep
    state: built
    watch: true
    interval: 90

- name: Upload a locally built SRPM to the syncopated COPR project
  copr_package:
    owner: b08x
    project: syncopated
    srpm_path: "{{ syncopated_srpm_dir }}/<pkg>.src.rpm"
    chroots: "{{ syncopated_copr_chroots }}"
"""

RETURN = r"""
changed:
  description: Whether the package was created/updated or a build was triggered.
  type: bool
  returned: always
package_id:
  description: COPR package ID if known.
  type: int
  returned: always
build_ids:
  description: List of triggered/watched build IDs.
  type: list
  elements: int
  returned: always
build_id:
  description: Primary submitted build ID when available.
  type: int
  returned: always
chroots:
  description: Chroots submitted for a local SRPM upload.
  type: list
  elements: str
  returned: always
uploaded_digest:
  description: SHA-256 hex digest of the uploaded local SRPM.
  type: str
  returned: always
build_status:
  description: Final build status (C(none), C(planned), C(submitted), or COPR state).
  type: str
  returned: always
chroot_results:
  description: Mapping of build ID string to per-chroot state dict.
  type: dict
  returned: always
build_metadata:
  description: Mapping of build ID string to collected stage and remote result/log metadata.
  type: dict
  returned: always
diff:
  description: Before/after package configuration mapping.
  type: dict
  returned: always
"""

import logging  # noqa: E402
import time  # noqa: E402
from collections.abc import Callable  # noqa: E402
from typing import Any  # noqa: E402

from ansible.module_utils import copr_api  # noqa: E402
from ansible.module_utils.basic import AnsibleModule  # noqa: E402

_logger = logging.getLogger(__name__)
_WATCH_INFLIGHT = copr_api.INFLIGHT_STATES | {"waiting"}


def _build_source_dict(params: dict[str, Any], package: str) -> dict[str, Any]:
    subdir = params.get("subdir") or f"packages/{package}"
    source_dict: dict[str, Any] = {
        "clone_url": params.get("clone_url") or "",
        "subdirectory": subdir,
        "spec": params.get("spec") or f"{package}.spec",
        "source_build_method": params.get("srpm_build_method") or "make_srpm",
        "scm_type": params.get("scm_type") or "git",
    }
    committish = params.get("committish") or ""
    if committish:
        source_dict["committish"] = committish
    return source_dict


def _existing_source_value(existing_src: dict[str, Any], key: str) -> Any:
    if key == "source_build_method" and key not in existing_src:
        return existing_src.get("srpm_build_method")
    return existing_src.get(key)


def _package_needs_update(
    existing: dict[str, Any] | None,
    source_dict: dict[str, Any],
    webhook_rebuild: bool,
) -> bool:
    if existing is None:
        return True
    if existing.get("source_type") != "scm":
        return True
    if bool(existing.get("webhook_rebuild")) != bool(webhook_rebuild):
        return True
    existing_src = copr_api.sanitize_copr_record(existing.get("source_dict") or {})
    return any(_existing_source_value(existing_src, k) != v for k, v in source_dict.items())


def _extract_id(obj: Any) -> int | None:
    if obj is None:
        return None
    if isinstance(obj, dict):
        val = obj.get("id")
    else:
        val = getattr(obj, "id", None)
    return int(val) if val is not None else None


def _build_chroot_log_links(result_url: str, stage: str) -> dict[str, str]:
    base = result_url.rstrip("/")
    if not base:
        return {}
    if stage == "source_build":
        return {"source_build": f"{base}/builder-live.log.gz"}
    return {
        "build": f"{base}/builder-live.log.gz",
        "root": f"{base}/root.log.gz",
        "backend": f"{base}/backend.log.gz",
    }


def _summarize_chroots(
    chroots: list[dict[str, Any]],
) -> tuple[dict[str, str], dict[str, dict[str, Any]], bool, bool]:
    ch_map: dict[str, str] = {}
    ch_meta: dict[str, dict[str, Any]] = {}
    any_busy = False
    any_failed = False

    for ch in chroots:
        cname = str(ch.get("name", ""))
        cstate = str(ch.get("state", "")).lower()
        result_url = str(ch.get("result_url") or "")
        stage = "build" if cstate == "failed" else cstate
        ch_map[cname] = cstate
        ch_meta[cname] = {
            "state": cstate,
            "stage": stage,
            "result_url": result_url,
            "logs": _build_chroot_log_links(result_url, stage),
        }
        any_busy = any_busy or (cstate in _WATCH_INFLIGHT)
        any_failed = any_failed or (cstate == "failed")

    return ch_map, ch_meta, any_busy, any_failed


def _resolve_build_stage(bstate: str, any_chroot_failed: bool) -> str:
    if any_chroot_failed:
        return "build"
    if bstate == "failed":
        return "source_build"
    return bstate


def _collect_build_snapshot(
    client: Any,
    bid: int,
) -> tuple[str, bool, dict[str, str], dict[str, Any]]:
    build_info = copr_api.sanitize_copr_record(client.build_proxy.get(bid))
    bstate = str(build_info.get("state", "")).lower()
    chroots = [
        copr_api.sanitize_copr_record(c) for c in client.build_chroot_proxy.get_list(build_id=bid)
    ]
    ch_map, ch_meta, any_chroot_busy, any_chroot_failed = _summarize_chroots(chroots)
    meta = {
        "state": bstate,
        "stage": _resolve_build_stage(bstate, any_chroot_failed),
        "result_url": str(build_info.get("result_url") or ""),
        "chroots": ch_meta,
    }
    busy = (bstate in _WATCH_INFLIGHT) or any_chroot_busy
    return bstate, busy, ch_map, meta


def _poll_builds_until_done(
    client: Any,
    build_ids: list[int],
    interval: int,
    sleep: Callable[[float], None],
) -> tuple[dict[int, str], dict[str, dict[str, str]], dict[str, dict[str, Any]]]:
    chroot_results: dict[str, dict[str, str]] = {}
    build_metadata: dict[str, dict[str, Any]] = {}
    final_states: dict[int, str] = {}

    while True:
        any_busy = False
        for bid in build_ids:
            bstate, busy, ch_map, meta = _collect_build_snapshot(client, bid)
            final_states[bid] = bstate
            chroot_results[str(bid)] = ch_map
            build_metadata[str(bid)] = meta
            any_busy = any_busy or busy

        if not any_busy:
            return final_states, chroot_results, build_metadata
        sleep(interval)


def _collect_failed_chroots(
    build_ids: list[int],
    chroot_results: dict[str, dict[str, str]],
) -> dict[int, list[str]]:
    failed: dict[int, list[str]] = {}
    for bid in build_ids:
        names = [n for n, st in chroot_results.get(str(bid), {}).items() if st == "failed"]
        if names:
            failed[bid] = names
    return failed


def _raise_on_build_failures(
    build_ids: list[int],
    final_states: dict[int, str],
    chroot_results: dict[str, dict[str, str]],
    build_metadata: dict[str, dict[str, Any]],
) -> None:
    failed_chroots = _collect_failed_chroots(build_ids, chroot_results)
    failed_builds = {bid: st for bid, st in final_states.items() if st != "succeeded"}
    if not failed_builds and not failed_chroots:
        return
    _logger.warning(
        "COPR watch finished with failures: builds=%s chroots=%s",
        failed_builds,
        failed_chroots,
    )
    raise copr_api.CoprBuildFailureError(
        f"COPR build(s) did not succeed: builds={failed_builds}, chroots={failed_chroots}",
        chroot_results=chroot_results,
        build_metadata=build_metadata,
    )


def watch_builds_with_metadata(
    client: Any,
    build_ids: list[int],
    interval: int = 90,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[str, dict[str, dict[str, str]], dict[str, dict[str, Any]]]:
    """Poll COPR build and chroot states until all chroots finish without fail-fast."""
    sleep = sleep_fn or time.sleep
    final_states, chroot_results, build_metadata = _poll_builds_until_done(
        client,
        build_ids,
        interval,
        sleep,
    )
    _raise_on_build_failures(build_ids, final_states, chroot_results, build_metadata)
    return "succeeded", chroot_results, build_metadata


def watch_builds(
    client: Any,
    build_ids: list[int],
    interval: int = 90,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[str, dict[str, dict[str, str]]]:
    """Poll COPR build and chroot states until all chroots finish."""
    status, chroot_results, _meta = watch_builds_with_metadata(
        client,
        build_ids,
        interval=interval,
        sleep_fn=sleep_fn,
    )
    return status, chroot_results


def _sync_copr_package(
    copr_client: Any,
    owner: str,
    project: str,
    package: str,
    existing: dict[str, Any] | None,
    source_dict: dict[str, Any],
    webhook_rebuild: bool,
    check_mode: bool,
) -> tuple[bool, int | None]:
    pkg_changed = _package_needs_update(existing, source_dict, webhook_rebuild)
    pkg_res: dict[str, Any] | None = None
    if pkg_changed and not check_mode:
        api_source_dict = {**source_dict, "webhook_rebuild": webhook_rebuild}
        proxy_fn = (
            copr_client.package_proxy.add if existing is None else copr_client.package_proxy.edit
        )
        pkg_res = copr_api.sanitize_copr_record(
            proxy_fn(
                ownername=owner,
                projectname=project,
                packagename=package,
                source_type="scm",
                source_dict=api_source_dict,
            )
        )
    return pkg_changed, _extract_id(pkg_res) or _extract_id(existing)


def _submit_copr_build(
    copr_client: Any,
    owner: str,
    project: str,
    package: str,
    srpm_path: str,
    selected_chroots: list[str],
) -> tuple[list[int], str]:
    if srpm_path:
        submission = copr_api.submit_srpm_build(
            copr_client,
            owner,
            project,
            srpm_path,
            chroots=selected_chroots,
        )
        return [int(submission["build_id"])], str(submission["uploaded_digest"])
    build_obj = copr_client.package_proxy.build(
        ownername=owner,
        projectname=project,
        packagename=package,
    )
    bid = _extract_id(build_obj)
    return ([bid] if bid is not None else []), ""


def _execute_copr_build(
    copr_client: Any,
    owner: str,
    project: str,
    package: str,
    srpm_path: str,
    selected_chroots: list[str],
    check_mode: bool,
    should_watch: bool,
    interval: int,
    sleep_fn: Callable[[float], None] | None,
) -> tuple[list[int], str, str, dict[str, dict[str, str]], dict[str, dict[str, Any]]]:
    uploaded_digest = copr_api.compute_file_sha256(srpm_path) if srpm_path else ""
    if check_mode:
        return [], uploaded_digest, "planned", {}, {}

    build_ids, submitted_digest = _submit_copr_build(
        copr_client,
        owner,
        project,
        package,
        srpm_path,
        selected_chroots,
    )
    if submitted_digest:
        uploaded_digest = submitted_digest

    if should_watch and build_ids:
        build_status, chroot_results, build_metadata = watch_builds_with_metadata(
            copr_client,
            build_ids,
            interval=interval,
            sleep_fn=sleep_fn,
        )
        return build_ids, uploaded_digest, build_status, chroot_results, build_metadata
    return build_ids, uploaded_digest, "submitted", {}, {}


def _assemble_module_result(
    existing: dict[str, Any] | None,
    source_dict: dict[str, Any],
    webhook_rebuild: bool,
    sync_requested: bool,
    pkg_changed: bool,
    package_id: int | None,
    should_build: bool,
    selected_chroots: list[str],
    build_outcome: tuple[list[int], str, str, dict[str, dict[str, str]], dict[str, dict[str, Any]]],
) -> dict[str, Any]:
    build_ids, uploaded_digest, build_status, chroot_results, build_metadata = build_outcome
    after_cfg = (
        {"source_type": "scm", "source_dict": source_dict, "webhook_rebuild": webhook_rebuild}
        if sync_requested
        else (existing or {})
    )
    return {
        "changed": bool(pkg_changed or should_build),
        "package_id": package_id,
        "build_id": build_ids[0] if build_ids else None,
        "build_ids": build_ids,
        "chroots": selected_chroots,
        "uploaded_digest": uploaded_digest,
        "build_status": build_status,
        "chroot_results": chroot_results,
        "build_metadata": build_metadata,
        "diff": {"before": existing or {}, "after": after_cfg},
    }


def run_module(
    module: AnsibleModule,
    client: Any | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    params = module.params
    state = params.get("state", "present")
    srpm_path = str(params.get("srpm_path") or "")
    selected_chroots = [str(c) for c in (params.get("chroots") or []) if c]
    copr_client = client or copr_api.create_copr_client(params.get("config_file") or None)
    existing = copr_api.get_package_safe(
        copr_client, params["owner"], params["project"], params["package"]
    )
    source_dict = _build_source_dict(params, params["package"])
    sync_requested = (bool(params.get("clone_url")) or state == "present") and not srpm_path
    webhook_rebuild = bool(params.get("webhook_rebuild", True))

    if sync_requested and existing is None and not (params.get("clone_url") or ""):
        raise ValueError("clone_url is required when registering a new COPR package")

    pkg_changed, package_id = (
        _sync_copr_package(
            copr_client,
            params["owner"],
            params["project"],
            params["package"],
            existing,
            source_dict,
            webhook_rebuild,
            module.check_mode,
        )
        if sync_requested
        else (False, _extract_id(existing))
    )

    should_build = state in ("built", "watched")
    build_outcome: tuple[
        list[int], str, str, dict[str, dict[str, str]], dict[str, dict[str, Any]]
    ] = ([], "", "none", {}, {})
    if should_build:
        should_watch = bool(params.get("watch", False)) or state == "watched"
        build_outcome = _execute_copr_build(
            copr_client,
            params["owner"],
            params["project"],
            params["package"],
            srpm_path,
            selected_chroots,
            module.check_mode,
            should_watch,
            int(params.get("interval", 90)),
            sleep_fn,
        )

    return _assemble_module_result(
        existing,
        source_dict,
        webhook_rebuild,
        sync_requested,
        pkg_changed,
        package_id,
        should_build,
        selected_chroots,
        build_outcome,
    )


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            "owner": {"type": "str", "required": True},
            "project": {"type": "str", "required": True},
            "package": {"type": "str", "required": True},
            "clone_url": {"type": "str", "required": False, "default": ""},
            "subdir": {"type": "str", "required": False, "default": ""},
            "spec": {"type": "str", "required": False, "default": ""},
            "committish": {"type": "str", "required": False, "default": ""},
            "scm_type": {"type": "str", "required": False, "default": "git"},
            "srpm_build_method": {"type": "str", "required": False, "default": "make_srpm"},
            "webhook_rebuild": {"type": "bool", "required": False, "default": True},
            "state": {
                "type": "str",
                "required": False,
                "default": "present",
                "choices": ["present", "built", "watched"],
            },
            "watch": {"type": "bool", "required": False, "default": False},
            "interval": {"type": "int", "required": False, "default": 90},
            "srpm_path": {"type": "path", "required": False, "default": ""},
            "chroots": {"type": "list", "elements": "str", "required": False, "default": []},
            "config_file": {"type": "path", "required": False, "default": ""},
        },
        supports_check_mode=True,
    )
    try:
        result = run_module(module)
    except copr_api.CoprBuildFailureError as exc:
        module.fail_json(
            msg=str(exc),
            chroot_results=exc.chroot_results,
            build_metadata=exc.build_metadata,
        )
        return
    except Exception as exc:  # noqa: BLE001
        module.fail_json(msg=str(exc))
        return
    module.exit_json(**result)


if __name__ == "__main__":
    main()
