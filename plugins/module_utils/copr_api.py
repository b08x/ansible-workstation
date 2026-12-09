from __future__ import annotations

import hashlib
import logging
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    from copr.v3 import Client, CoprException

    HAS_COPR = True
except ImportError:  # pragma: no cover - exercised via monkeypatch in unit tests
    Client = None  # type: ignore[assignment,misc]

    class CoprException(Exception):  # type: ignore[no-redef]
        """Fallback exception when python3-copr is unavailable."""

    HAS_COPR = False

__all__ = [
    "HAS_COPR",
    "INFLIGHT_STATES",
    "CoprApiError",
    "CoprBuildFailureError",
    "compute_file_sha256",
    "copr_exception_status",
    "create_copr_client",
    "discover_chroots",
    "get_package_safe",
    "get_project_safe",
    "plan_project_changes",
    "sanitize_copr_record",
    "submit_srpm_build",
]

_logger = logging.getLogger(__name__)

INFLIGHT_STATES = frozenset({"running", "starting", "pending", "importing"})


class CoprApiError(RuntimeError):
    """Raised when COPR configuration, SDK availability, or API calls fail."""


class CoprBuildFailureError(CoprApiError):
    """Raised when one or more COPR builds or chroots fail after collection."""

    def __init__(
        self,
        message: str,
        *,
        chroot_results: dict[str, dict[str, str]] | None = None,
        build_metadata: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.chroot_results: dict[str, dict[str, str]] = chroot_results or {}
        self.build_metadata: dict[str, dict[str, Any]] = build_metadata or {}


def _version_sort_key(chroot: str) -> tuple[int, str]:
    match = re.search(r"-(\d+)-", chroot)
    return (int(match.group(1)) if match else 0, chroot)


def copr_exception_status(exc: Any) -> int | None:
    """Return the HTTP status code carried by a copr.v3 exception, if any.

    The copr.v3 SDK stores the raw ``requests`` response on the exception's
    ``result`` munch under ``__response__``. A missing project or package raises
    ``CoprNoResultException`` whose message (e.g. ``"No package with name X in
    copr Y"``) contains neither ``"not found"`` nor ``"404"`` — only the
    embedded response status is a reliable signal.
    """
    result = getattr(exc, "result", None)
    response = getattr(result, "__response__", None)
    return getattr(response, "status_code", None)


def _is_json_safe(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str, Mapping, list, tuple))


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return sanitize_copr_record(value)
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item) for item in value if _is_json_safe(item)]
    return value


def sanitize_copr_record(record: Any) -> dict[str, Any]:
    """Convert a COPR Mapping/Munch into a plain JSON-serializable dict.

    Recursively converts nested ``Mapping``, ``list``, and ``tuple`` values
    to JSON-serializable primitives/containers while omitting dunder keys
    (``__*``) and non-JSON-serializable SDK objects.

    Args:
        record: Raw COPR response record (typically a ``Munch`` or ``Mapping``).

    Returns:
        Sanitized plain ``dict`` safe for ``json.dumps``.
    """
    if not isinstance(record, Mapping):
        return {}
    return {
        str(k): _sanitize_value(v)
        for k, v in record.items()
        if not str(k).startswith("__") and _is_json_safe(v)
    }


def create_copr_client(config_file: str | Path | None = None) -> Any:
    """Instantiate a ``copr.v3.Client`` from a COPR configuration file.

    Args:
        config_file: Path to the COPR config file (defaults to ``~/.config/copr``).

    Returns:
        Configured ``copr.v3.Client`` instance.

    Raises:
        CoprApiError: If ``copr`` is not installed, the config file is missing,
            or ``Client.create_from_config_file`` fails.
    """
    if not HAS_COPR or Client is None:
        raise CoprApiError("python3-copr ('copr.v3') is required for COPR API operations.")

    if config_file:
        path = Path(config_file).expanduser()
    elif env_cfg := os.environ.get("COPR_CONFIG"):
        path = Path(env_cfg).expanduser()
    else:
        path = Path.home() / ".config" / "copr"
    if not path.is_file():
        raise CoprApiError(
            f"COPR configuration file not found at '{path}'. "
            "Provide 'config_file' or create ~/.config/copr."
        )

    try:
        return Client.create_from_config_file(str(path))
    except Exception as exc:
        raise CoprApiError(f"Failed to load COPR client from '{path}': {exc}") from exc


def _select_arch_chroots(all_chroots: list[str], arch: str) -> list[str]:
    fedora_re = re.compile(rf"^fedora-(\d+)-{re.escape(arch)}$")
    epel_re = re.compile(rf"^epel-(\d+)-{re.escape(arch)}$")
    fedoras = sorted([c for c in all_chroots if fedora_re.match(c)], key=_version_sort_key)
    epels = sorted([c for c in all_chroots if epel_re.match(c)], key=_version_sort_key)
    selected = [*fedoras[-3:], f"fedora-rawhide-{arch}"]
    if epels:
        selected.append(epels[-1])
    return selected


def discover_chroots(
    client: Any,
    arches: Sequence[str] = ("x86_64",),
) -> list[str]:
    """Discover the 3 latest stable Fedora, Rawhide, and latest EPEL chroots.

    Args:
        client: ``copr.v3.Client`` instance.
        arches: Target architectures (e.g. ``["x86_64", "aarch64"]``).

    Returns:
        Ordered list of chroot names.

    Raises:
        CoprApiError: If querying ``mock_chroot_proxy.get_list`` fails.
    """
    try:
        raw_chroots = client.mock_chroot_proxy.get_list()
    except Exception as exc:
        raise CoprApiError(f"Failed to list COPR mock chroots: {exc}") from exc

    all_chroots = list(raw_chroots.keys() if isinstance(raw_chroots, dict) else raw_chroots)
    selected: list[str] = []
    for arch in arches:
        selected.extend(_select_arch_chroots(all_chroots, arch))
    return selected


def get_project_safe(
    client: Any,
    owner: str,
    project: str,
) -> dict[str, Any] | None:
    """Fetch COPR project metadata as a plain dict, or ``None`` if absent.

    Args:
        client: ``copr.v3.Client`` instance.
        owner: COPR owner username.
        project: COPR project name.

    Returns:
        JSON-serializable project dict, or ``None`` if not found.

    Raises:
        CoprApiError: On non-404 API errors.
    """
    try:
        proj = client.project_proxy.get(owner, project)
        return sanitize_copr_record(proj)
    except CoprException as exc:
        if copr_exception_status(exc) == 404 or "not found" in str(exc).lower():
            return None
        raise CoprApiError(f"Failed to fetch COPR project {owner}/{project}: {exc}") from exc
    except Exception as exc:
        raise CoprApiError(f"Failed to fetch COPR project {owner}/{project}: {exc}") from exc


def get_package_safe(
    client: Any,
    owner: str,
    project: str,
    package: str,
) -> dict[str, Any] | None:
    """Fetch COPR package metadata as a plain dict, or ``None`` if absent.

    Args:
        client: ``copr.v3.Client`` instance.
        owner: COPR owner username.
        project: COPR project name.
        package: Package name.

    Returns:
        JSON-serializable package dict, or ``None`` if not found.

    Raises:
        CoprApiError: On non-404 API errors.
    """
    try:
        pkg = client.package_proxy.get(owner, project, package)
        return sanitize_copr_record(pkg)
    except CoprException as exc:
        if copr_exception_status(exc) == 404 or "not found" in str(exc).lower():
            return None
        raise CoprApiError(
            f"Failed to fetch COPR package {owner}/{project}/{package}: {exc}"
        ) from exc
    except Exception as exc:
        raise CoprApiError(
            f"Failed to fetch COPR package {owner}/{project}/{package}: {exc}"
        ) from exc


def plan_project_changes(
    client: Any,
    owner: str,
    project: str,
    chroots: Sequence[str],
    options: dict[str, Any] | None = None,
    remove_chroots: Sequence[str] = (),
) -> dict[str, Any]:
    """Compute check-mode-safe project creation/modification plan.

    Args:
        client: ``copr.v3.Client`` instance.
        owner: COPR owner username.
        project: COPR project name.
        chroots: Desired chroot list (unioned with existing chroots).
        options: Desired boolean/scalar project options.
        remove_chroots: Chroots to remove from the project; removal takes
            precedence over the desired list, so EOL chroots falling outside
            the discovered set are retired by name.

    Returns:
        Structured JSON-serializable dict with ``changed``, ``created``,
        ``modified``, ``chroots``, and ``diff`` (``before``/``after``).
    """
    desired_chroots = sorted(set(chroots))
    removed = set(remove_chroots)
    target_chroots = sorted(set(desired_chroots) - removed)
    desired_options = dict(options or {})
    existing = get_project_safe(client, owner, project)

    if existing is None:
        return {
            "changed": True,
            "created": True,
            "modified": False,
            "chroots": target_chroots,
            "diff": {
                "before": {},
                "after": {"chroots": target_chroots, **desired_options},
            },
        }

    raw_chroots = existing.get("chroot_repos") or {}
    current_chroots = (
        sorted(raw_chroots.keys()) if isinstance(raw_chroots, dict) else sorted(raw_chroots)
    )
    before: dict[str, Any] = {"chroots": current_chroots}
    after: dict[str, Any] = {
        "chroots": sorted((set(current_chroots) | set(desired_chroots)) - removed)
    }

    for key, val in desired_options.items():
        before[key] = existing.get(key)
        after[key] = val

    modified = before != after
    return {
        "changed": modified,
        "created": False,
        "modified": modified,
        "chroots": after["chroots"],
        "diff": {"before": before, "after": after},
    }


def compute_file_sha256(path: str | Path) -> str:
    """Compute the SHA-256 hex digest of a local file.

    Args:
        path: Path to the local file.

    Returns:
        Lowercase 64-character SHA-256 hex digest.

    Raises:
        CoprApiError: If ``path`` does not exist or cannot be read.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise CoprApiError(f"Local SRPM file not found at srpm_path: '{file_path}'")
    digest = hashlib.sha256()
    try:
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
    except OSError as exc:
        raise CoprApiError(f"Failed to read srpm_path '{file_path}': {exc}") from exc
    return digest.hexdigest()


def submit_srpm_build(
    client: Any,
    owner: str,
    project: str,
    srpm_path: str | Path,
    chroots: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Upload a local SRPM file to COPR via ``build_proxy.create_from_file``.

    Args:
        client: ``copr.v3.Client`` instance.
        owner: COPR owner username.
        project: COPR project name.
        srpm_path: Local ``.src.rpm`` file path.
        chroots: Optional list of selected chroot identities.

    Returns:
        Dict with ``build_id``, ``chroots``, ``uploaded_digest``, and ``build``.

    Raises:
        CoprApiError: If ``srpm_path`` is missing or the upload fails.
    """
    selected_chroots = list(chroots or [])
    uploaded_digest = compute_file_sha256(srpm_path)
    buildopts: dict[str, Any] | None = {"chroots": selected_chroots} if selected_chroots else None
    try:
        raw_build = client.build_proxy.create_from_file(
            owner,
            project,
            str(srpm_path),
            buildopts=buildopts,
        )
    except Exception as exc:
        raise CoprApiError(
            f"Failed to upload SRPM '{srpm_path}' to {owner}/{project}: {exc}"
        ) from exc

    build = sanitize_copr_record(raw_build)
    raw_id = build.get("id")
    if raw_id is None:
        raise CoprApiError(f"COPR upload to {owner}/{project} did not return a build id")
    _logger.info("Uploaded SRPM %s to %s/%s as build %s", srpm_path, owner, project, raw_id)
    return {
        "build_id": int(raw_id),
        "chroots": selected_chroots,
        "uploaded_digest": uploaded_digest,
        "build": build,
    }
