"""Regression tests for desktop removal reconciliation Jinja expressions.

Loads the real Ansible task definitions from ``playbooks/tasks/desktop/`` and
evaluates their expressions through Ansible's ``Templar`` engine to guard
against ansible-core 2.19+/2.20 strict-undefined and JSON ``null`` regressions.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

try:
    from ansible.template import trust_as_template as _ansible_trust_as_template
except ImportError:  # pragma: no cover - ansible-core < 2.19
    _ansible_trust_as_template = None

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_TASKS_DIR = REPO_ROOT / "playbooks" / "tasks" / "desktop"
RECONCILE_REMOVALS_PATH = DESKTOP_TASKS_DIR / "reconcile_removals.yml"
REMOVE_DESKTOPS_PATH = DESKTOP_TASKS_DIR / "remove_desktops.yml"
STATE_COMMIT_PATH = DESKTOP_TASKS_DIR / "state_commit.yml"

ISO8601_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _trust_value(value: Any) -> Any:
    """Recursively mark strings as trusted templates for ansible-core 2.19+.

    Args:
        value: Arbitrary parsed YAML scalar, list, or mapping.

    Returns:
        The structure with all string leaves wrapped via ``trust_as_template``
        when running on ansible-core 2.19+, or unchanged on older versions.
    """
    if isinstance(value, str):
        if _ansible_trust_as_template is not None:
            return _ansible_trust_as_template(value)
        return value
    if isinstance(value, dict):
        return {key: _trust_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_trust_value(item) for item in value]
    return value


def _load_task_by_name(path: Path, task_name: str) -> dict[str, Any]:
    """Load an Ansible task mapping from a YAML task file by its ``name``.

    Args:
        path: Path to the YAML task file.
        task_name: Exact ``name`` value of the task to extract.

    Returns:
        The matching task dictionary.

    Raises:
        KeyError: If no task with ``task_name`` exists in ``path``.
    """
    tasks = yaml.safe_load(path.read_text(encoding="utf-8"))
    for task in tasks:
        if isinstance(task, dict) and task.get("name") == task_name:
            return task
    raise KeyError(f"Task {task_name!r} not found in {path}")


def _encode_state_b64(state: dict[str, Any]) -> str:
    """Serialize a state mapping as base64-encoded JSON mimicking ``slurp``.

    Args:
        state: JSON-serializable desktop state mapping.

    Returns:
        ASCII base64 string suitable for ``_desktop_state_raw.content``.
    """
    return base64.b64encode(json.dumps(state).encode("utf-8")).decode("ascii")


def _render(expr: Any, variables: dict[str, Any]) -> Any:
    """Evaluate a Jinja template expression or structure with Ansible ``Templar``.

    Args:
        expr: Template string or nested structure loaded from a task file.
        variables: Variable context made available to ``Templar``.

    Returns:
        Rendered Python value.
    """
    templar = Templar(loader=DataLoader(), variables=variables)
    return templar.template(_trust_value(expr))


def _eval_when(when_expr: str, variables: dict[str, Any]) -> bool:
    """Evaluate an Ansible task ``when`` conditional with ``Templar``.

    Args:
        when_expr: Raw ``when`` expression string from a task file.
        variables: Variable context made available to ``Templar``.

    Returns:
        Boolean result of the conditional.
    """
    templar = Templar(loader=DataLoader(), variables=variables)
    if hasattr(templar, "evaluate_conditional"):
        return bool(templar.evaluate_conditional(_trust_value(when_expr)))
    return bool(templar.template(_trust_value(f"{{{{ ({when_expr}) | bool }}}}")))


@pytest.fixture(scope="module")
def desktop_expressions() -> dict[str, Any]:
    """Extract live task expressions from the desktop reconciliation YAML files.

    Returns:
        Mapping of logical keys to task expressions loaded directly from YAML.
    """
    parse_task = _load_task_by_name(RECONCILE_REMOVALS_PATH, "Parse existing desktop state")
    compute_task = _load_task_by_name(RECONCILE_REMOVALS_PATH, "Compute desktops pending removal")
    in_progress_task = _load_task_by_name(
        REMOVE_DESKTOPS_PATH, "Build in-progress desktop state payload"
    )
    desired_task = _load_task_by_name(STATE_COMMIT_PATH, "Build desired desktop state payload")
    commit_task = _load_task_by_name(STATE_COMMIT_PATH, "Write reconciled desktop state atomically")

    return {
        "parse_existing": parse_task["ansible.builtin.set_fact"]["_desktop_state_existing"],
        "compute_removals": compute_task["ansible.builtin.set_fact"]["_desktop_to_remove"],
        "build_in_progress": in_progress_task["ansible.builtin.set_fact"][
            "_desktop_in_progress_state"
        ],
        "build_desired": desired_task["ansible.builtin.set_fact"]["_desktop_desired_state"],
        "commit_when": commit_task["when"],
    }


class TestDesktopReconcileStateParsing:
    """Tests for Layer 1 state parsing and base64 JSON decoding."""

    def test_first_adoption_parses_canonical_schema_and_commit_guard(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """First adoption yields canonical empty state, empty removals, and check-mode guard."""
        stat_missing = {"stat": {"exists": False}}
        selected = ["gnome"]
        login_manager = "gdm"

        existing = _render(
            desktop_expressions["parse_existing"],
            {"_desktop_state_stat": stat_missing},
        )
        assert existing == {
            "managed_desktops": [],
            "login_manager": None,
            "in_progress": None,
        }

        to_remove = _render(
            desktop_expressions["compute_removals"],
            {
                "_desktop_state_existing": existing,
                "_desktop_selected": selected,
            },
        )
        assert to_remove == []

        desired = _render(
            desktop_expressions["build_desired"],
            {
                "_desktop_selected": selected,
                "_desktop_login_manager": login_manager,
            },
        )
        commit_vars = {
            "_desktop_state_stat": stat_missing,
            "_desktop_state_existing": existing,
            "_desktop_desired_state": desired,
        }
        assert _eval_when(
            desktop_expressions["commit_when"],
            {**commit_vars, "ansible_check_mode": False},
        )
        assert not _eval_when(
            desktop_expressions["commit_when"],
            {**commit_vars, "ansible_check_mode": True},
        )

    def test_existing_file_decodes_base64_json_verbatim(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """Existing state file is decoded from base64 JSON without mutating keys."""
        on_disk = {
            "managed_desktops": ["gnome", "sway"],
            "login_manager": "gdm",
            "in_progress": None,
        }
        existing = _render(
            desktop_expressions["parse_existing"],
            {
                "_desktop_state_stat": {"stat": {"exists": True}},
                "_desktop_state_raw": {"content": _encode_state_b64(on_disk)},
            },
        )
        assert existing == on_disk

    def test_raw_empty_dict_computes_empty_removals_and_triggers_drift_heal(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """Existing '{}' file does not raise undefined errors and triggers schema drift commit."""
        stat_exists = {"stat": {"exists": True}}
        existing = _render(
            desktop_expressions["parse_existing"],
            {
                "_desktop_state_stat": stat_exists,
                "_desktop_state_raw": {"content": _encode_state_b64({})},
            },
        )
        assert existing == {}

        to_remove = _render(
            desktop_expressions["compute_removals"],
            {
                "_desktop_state_existing": existing,
                "_desktop_selected": [],
            },
        )
        assert to_remove == []

        desired = _render(
            desktop_expressions["build_desired"],
            {
                "_desktop_selected": [],
                "_desktop_login_manager": None,
            },
        )
        assert _eval_when(
            desktop_expressions["commit_when"],
            {
                "_desktop_state_stat": stat_exists,
                "_desktop_state_existing": existing,
                "_desktop_desired_state": desired,
                "ansible_check_mode": False,
            },
        )

    def test_post_commit_steady_state_is_idempotent(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """Post-commit matching state computes no removals and skips rewriting state."""
        stat_exists = {"stat": {"exists": True}}
        on_disk = {
            "managed_desktops": ["gnome"],
            "login_manager": "gdm",
            "in_progress": None,
        }
        existing = _render(
            desktop_expressions["parse_existing"],
            {
                "_desktop_state_stat": stat_exists,
                "_desktop_state_raw": {"content": _encode_state_b64(on_disk)},
            },
        )
        to_remove = _render(
            desktop_expressions["compute_removals"],
            {
                "_desktop_state_existing": existing,
                "_desktop_selected": ["gnome"],
            },
        )
        assert to_remove == []

        desired = _render(
            desktop_expressions["build_desired"],
            {
                "_desktop_selected": ["gnome"],
                "_desktop_login_manager": "gdm",
            },
        )
        assert not _eval_when(
            desktop_expressions["commit_when"],
            {
                "_desktop_state_stat": stat_exists,
                "_desktop_state_existing": existing,
                "_desktop_desired_state": desired,
                "ansible_check_mode": False,
            },
        )


class TestDesktopRemovalComputation:
    """Tests for Layer 2 removal computation across normal and malformed states."""

    @pytest.mark.parametrize(
        ("existing", "selected", "expected"),
        [
            pytest.param(
                {
                    "managed_desktops": ["gnome", "sway"],
                    "login_manager": "gdm",
                    "in_progress": None,
                },
                ["gnome"],
                ["sway"],
                id="deselected-desktop",
            ),
            pytest.param(
                {
                    "managed_desktops": ["gnome"],
                    "login_manager": "gdm",
                    "in_progress": {"removing": ["cosmic"]},
                },
                ["gnome"],
                ["cosmic"],
                id="interrupted-removal",
            ),
            pytest.param(
                {
                    "managed_desktops": ["gnome"],
                    "login_manager": "gdm",
                    "in_progress": {"removing": ["cosmic"]},
                },
                ["gnome", "cosmic"],
                [],
                id="reselected-during-interrupted-removal",
            ),
            pytest.param(
                {
                    "managed_desktops": ["gnome"],
                    "login_manager": "gdm",
                    "in_progress": {},
                },
                ["gnome"],
                [],
                id="empty-in-progress-missing-removing-key",
            ),
            pytest.param(
                {
                    "managed_desktops": ["gnome", "sway"],
                    "login_manager": "gdm",
                    "in_progress": "corrupt",
                },
                ["gnome"],
                ["sway"],
                id="non-mapping-in-progress-safely-ignored",
            ),
            pytest.param(
                {
                    "managed_desktops": ["gnome"],
                    "login_manager": "gdm",
                    "in_progress": None,
                },
                [],
                ["gnome"],
                id="managed-to-empty-transition",
            ),
        ],
    )
    def test_compute_desktops_pending_removal(
        self,
        desktop_expressions: dict[str, Any],
        existing: dict[str, Any],
        selected: list[str],
        expected: list[str],
    ) -> None:
        """Compute pending removals accurately across normal, interrupted, and edge states."""
        result = _render(
            desktop_expressions["compute_removals"],
            {
                "_desktop_state_existing": existing,
                "_desktop_selected": selected,
            },
        )
        assert result == expected


class TestJsonNullAndInProgressPayload:
    """Tests for JSON null hardening in removal computation and in-progress payloads."""

    def test_explicit_json_null_values_handled_safely(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """Explicit JSON nulls decode cleanly, yield [] removals, and fall back in payload."""
        on_disk = {
            "managed_desktops": None,
            "login_manager": None,
            "in_progress": {"removing": None},
        }
        existing = _render(
            desktop_expressions["parse_existing"],
            {
                "_desktop_state_stat": {"stat": {"exists": True}},
                "_desktop_state_raw": {"content": _encode_state_b64(on_disk)},
            },
        )
        assert existing == on_disk

        to_remove = _render(
            desktop_expressions["compute_removals"],
            {
                "_desktop_state_existing": existing,
                "_desktop_selected": ["gnome"],
            },
        )
        assert to_remove == []

        payload = _render(
            desktop_expressions["build_in_progress"],
            {
                "_desktop_state_existing": existing,
                "_desktop_login_manager": "gdm",
                "_desktop_selected": ["gnome"],
                "_desktop_to_remove": ["sway"],
            },
        )
        assert payload["managed_desktops"] == []
        assert payload["login_manager"] == "gdm"
        assert payload["in_progress"]["target_desktops"] == ["gnome"]
        assert payload["in_progress"]["removing"] == ["sway"]
        assert ISO8601_UTC_RE.match(payload["in_progress"]["started_at"])

    def test_in_progress_payload_preserves_existing_values_and_handles_missing_keys(
        self, desktop_expressions: dict[str, Any]
    ) -> None:
        """In-progress payload keeps existing values when set and falls back on empty dict."""
        populated = _render(
            desktop_expressions["build_in_progress"],
            {
                "_desktop_state_existing": {
                    "managed_desktops": ["gnome", "sway"],
                    "login_manager": "sddm",
                    "in_progress": None,
                },
                "_desktop_login_manager": "gdm",
                "_desktop_selected": ["gnome"],
                "_desktop_to_remove": ["sway"],
            },
        )
        assert populated["managed_desktops"] == ["gnome", "sway"]
        assert populated["login_manager"] == "sddm"

        missing_keys = _render(
            desktop_expressions["build_in_progress"],
            {
                "_desktop_state_existing": {},
                "_desktop_login_manager": "gdm",
                "_desktop_selected": ["gnome"],
                "_desktop_to_remove": ["sway"],
            },
        )
        assert missing_keys["managed_desktops"] == []
        assert missing_keys["login_manager"] == "gdm"
