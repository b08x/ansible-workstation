"""Hermetic regression tests for Sway Jinja2 templates and EWW configuration.

Validates that all Sway templates render cleanly under Ansible's default
``trim_blocks=True`` / ``lstrip_blocks=False`` semantics without fused lines,
passes ``sway -C`` in an isolated ``HOME`` directory under both role defaults
and ``gir.yml`` host overrides, and preserves unique EWW symbol declarations.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

import jinja2
import pytest
import yaml

__all__: list[str] = [
    "test_eww_yuck_symbol_uniqueness_and_dictation_poller",
    "test_hermetic_sway_check_defaults_profile",
    "test_hermetic_sway_check_gir_profile",
    "test_keys_template_omits_whisp_binding_for_defaults",
    "test_keys_template_separates_scratchpad_bindings_for_gir",
    "test_output_template_emits_ten_standalone_workspaces_for_gir",
    "test_output_template_omits_workspaces_for_defaults",
    "test_rules_template_omits_whisp_cleanly_for_defaults",
    "test_rules_template_preserves_line_boundaries_for_gir",
    "test_stage_complete_sway_tree_renders_strictly",
    "test_sway_templates_forbid_whitespace_stripping_delimiters",
]

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SWAY_ROLE_DIR = _REPO_ROOT / "roles" / "sway"
_SWAY_TEMPLATES_DIR = _SWAY_ROLE_DIR / "templates" / "home" / ".config" / "sway"
_SWAY_CONFIG_D_DIR = _SWAY_TEMPLATES_DIR / "config.d"
_SWAY_DEFAULTS_PATH = _SWAY_ROLE_DIR / "defaults" / "main.yml"
_SWAY_THEME_PATH = _SWAY_ROLE_DIR / "vars" / "themes" / "aphelion.yml"
_EWW_YUCK_PATH = _SWAY_ROLE_DIR / "files" / "home" / ".config" / "eww" / "eww.yuck"
_GROUP_ALL_VARS_PATH = _REPO_ROOT / "inventory" / "group_vars" / "all.yml"
_GIR_HOST_VARS_PATH = _REPO_ROOT / "inventory" / "host_vars" / "gir.yml"

_TRUTHY_STRINGS = frozenset({"true", "yes", "1", "on"})
_THEME_OVERRIDE_KEYS = (
    "gtk_theme",
    "icon_theme",
    "cursor_theme",
    "kvantum_theme",
    "gui_font",
    "term_font",
    "term_font_size",
)
_DERIVED_SWAY_KEYS = (
    "sway_compositor",
    "sway_volume_helper_path",
    "sway_menu_command",
    "sway_eww_menu_icon",
)

_FUSED_BRACE_RULE_RE = re.compile(r"\}.*for_window")
_FUSED_RULE_COMMENT_RE = re.compile(r"for_window.*#")
_FUSED_WS_COMMENT_RE = re.compile(r"# Workspace to output assignment \(data-driven\).*workspace")
_STANDALONE_WS_RE = re.compile(r"^workspace (?:[1-9]|10) output (?:DP-1|eDP-1)$")
_EWW_DECL_RE = re.compile(r"\(\s*(defpoll|defvar|deflisten)\s+([A-Za-z0-9_-]+)")


def _ansible_bool(value: Any) -> bool:
    """Coerce scalar values to booleans matching Ansible's ``bool`` filter.

    Args:
        value: Arbitrary template filter input.

    Returns:
        Coerced boolean result.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in _TRUTHY_STRINGS
    return bool(value)


def _ansible_quote(value: Any) -> str:
    """Shell-quote values matching Ansible's ``quote`` filter.

    Args:
        value: Arbitrary scalar value to shell-escape.

    Returns:
        POSIX shell-quoted string.
    """
    return shlex.quote(str(value))


def _ansible_regex_replace(value: Any, pattern: str = "", replacement: str = "") -> str:
    """Apply regex substitution matching Ansible's ``regex_replace`` filter.

    Args:
        value: Input string or scalar.
        pattern: Regular expression pattern to match.
        replacement: Replacement string.

    Returns:
        Substituted string.
    """
    return re.sub(pattern, replacement, str(value))


def _create_jinja_env() -> jinja2.Environment:
    """Build a Jinja2 environment matching ``ansible.builtin.template`` defaults.

    Returns:
        Configured ``jinja2.Environment`` with ``StrictUndefined`` and filters.
    """
    env = jinja2.Environment(
        trim_blocks=True,
        lstrip_blocks=False,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
    )
    env.filters["bool"] = _ansible_bool
    env.filters["quote"] = _ansible_quote
    env.filters["regex_replace"] = _ansible_regex_replace
    return env


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    """Load a YAML file and verify its top-level document is a mapping.

    Args:
        path: Path to the YAML file on disk.

    Returns:
        Parsed dictionary mapping.
    """
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), f"Expected YAML mapping in {path}"
    return loaded


def _merge_theme_palette(context: dict[str, Any], base_palette: dict[str, Any]) -> dict[str, Any]:
    """Combine non-empty ``sway_*`` theme overrides onto the base palette.

    Mirrors ``Apply toolkit and font overrides`` in ``roles/sway/tasks/main.yml``.

    Args:
        context: Role variable mapping containing ``sway_*`` keys.
        base_palette: ``_sway_distro_theme_palette`` loaded from ``aphelion.yml``.

    Returns:
        Merged ``_sway_theme_palette`` dictionary.
    """
    palette = dict(base_palette)
    for key in _THEME_OVERRIDE_KEYS:
        override_val = context.get(f"sway_{key}", "")
        if override_val != "":
            palette[key] = override_val
    return palette


def _resolve_derived_defaults(env: jinja2.Environment, context: dict[str, Any]) -> None:
    """Evaluate self-referential Jinja2 expressions in ``defaults/main.yml``.

    Args:
        env: Configured Ansible-equivalent Jinja2 environment.
        context: Mutable variable context updated in place.
    """
    for key in _DERIVED_SWAY_KEYS:
        raw_val = context.get(key)
        if isinstance(raw_val, str) and "{" in raw_val:
            context[key] = env.from_string(raw_val).render(context).strip()


def _build_context(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Construct an authoritative Sway template rendering context.

    Args:
        overrides: Optional host_vars or test-specific variable overrides.

    Returns:
        Complete variable dictionary ready for ``StrictUndefined`` rendering.
    """
    env = _create_jinja_env()
    defaults_data = _load_yaml_mapping(_SWAY_DEFAULTS_PATH)
    group_all_data = _load_yaml_mapping(_GROUP_ALL_VARS_PATH)
    theme_data = _load_yaml_mapping(_SWAY_THEME_PATH)

    context: dict[str, Any] = {
        **defaults_data,
        "user": dict(group_all_data["user"]),
        "ansible_facts": {"distribution": "Fedora"},
    }
    if overrides:
        context.update(overrides)

    _resolve_derived_defaults(env, context)
    context["_sway_theme_palette"] = _merge_theme_palette(
        context, theme_data["_sway_distro_theme_palette"]
    )
    return context


def _build_gir_context() -> dict[str, Any]:
    """Construct the ``gir`` workstation host_vars rendering context.

    Returns:
        Complete variable dictionary with ``inventory/host_vars/gir.yml`` applied.
    """
    gir_vars = _load_yaml_mapping(_GIR_HOST_VARS_PATH)
    return _build_context(gir_vars)


def _render_template(rel_path: str, context: dict[str, Any]) -> str:
    """Render a single template relative to ``roles/sway/templates/home/.config/sway``.

    Args:
        rel_path: Relative template path such as ``config.d/08-rules.conf.j2``.
        context: Variable context dictionary.

    Returns:
        Rendered configuration text.
    """
    env = _create_jinja_env()
    source = (_SWAY_TEMPLATES_DIR / rel_path).read_text(encoding="utf-8")
    return env.from_string(source).render(context)


def _stage_sway_tree(tmp_home: Path, context: dict[str, Any]) -> Path:
    """Render ``config`` and all ``config.d/*.conf`` fragments into ``tmp_home``.

    Args:
        tmp_home: Isolated temporary ``HOME`` directory.
        context: Variable context dictionary.

    Returns:
        Path to the staged ``<tmp_home>/.config/sway/config`` entry file.
    """
    sway_dir = tmp_home / ".config" / "sway"
    config_d_dir = sway_dir / "config.d"
    config_d_dir.mkdir(parents=True, exist_ok=True)

    config_path = sway_dir / "config"
    config_path.write_text(_render_template("config.j2", context), encoding="utf-8")

    for j2_path in sorted(_SWAY_CONFIG_D_DIR.glob("*.conf.j2")):
        rel_name = f"config.d/{j2_path.name}"
        dest_path = config_d_dir / j2_path.name[:-3]
        dest_path.write_text(_render_template(rel_name, context), encoding="utf-8")

    return config_path


def _sway_supports_swayfx() -> bool:
    """Detect whether the installed ``sway`` binary supports SwayFX directives.

    Returns:
        True when ``sway --version`` reports ``swayfx``, otherwise False.
    """
    sway_bin = shutil.which("sway")
    if sway_bin is None:
        return False
    proc = subprocess.run(
        [sway_bin, "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    return "swayfx" in f"{proc.stdout}\n{proc.stderr}".lower()


def _run_hermetic_sway_check(
    tmp_home: Path, context: dict[str, Any]
) -> subprocess.CompletedProcess[str]:
    """Stage the Sway config tree and run ``sway -C`` with isolated ``HOME``.

    Args:
        tmp_home: Temporary directory bound to ``HOME`` for ``include`` expansion.
        context: Variable context dictionary for template staging.

    Returns:
        Completed subprocess result from ``sway -C``.
    """
    stage_context = dict(context)
    if not _sway_supports_swayfx():
        stage_context["sway_compositor"] = "sway"
    config_path = _stage_sway_tree(tmp_home, stage_context)
    return subprocess.run(
        ["sway", "-C", "-c", str(config_path)],
        env={**os.environ, "HOME": str(tmp_home), "WLR_BACKENDS": "headless"},
        capture_output=True,
        text=True,
        check=False,
    )


def _parse_eww_declarations(yuck_path: Path) -> list[tuple[str, str]]:
    """Extract ``(defpoll|defvar|deflisten) <identifier>`` pairs from non-comment lines.

    Args:
        yuck_path: Path to ``eww.yuck``.

    Returns:
        Ordered list of ``(form_kind, identifier_name)`` tuples.
    """
    non_comment_lines = [
        line
        for line in yuck_path.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith(";")
    ]
    return _EWW_DECL_RE.findall("\n".join(non_comment_lines))


def test_sway_templates_forbid_whitespace_stripping_delimiters() -> None:
    """Ensure zero ``{%-`` or ``-%}`` delimiters exist across Sway ``.j2`` files."""
    j2_paths = sorted(_SWAY_TEMPLATES_DIR.rglob("*.j2"))
    assert len(j2_paths) >= 15
    offenders = [
        str(path.relative_to(_REPO_ROOT))
        for path in j2_paths
        if "{%-" in path.read_text(encoding="utf-8") or "-%}" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_rules_template_preserves_line_boundaries_for_gir() -> None:
    """Verify F1-S1: ``08-rules.conf.j2`` keeps ``}``, Whisp rule, and comment separate."""
    rendered = _render_template("config.d/08-rules.conf.j2", _build_gir_context())
    lines = rendered.splitlines()

    expected_rule = (
        'for_window [app_id="^io.github.tanaybhomia.Whisp$"] '
        "floating enable, resize set 480 200, move position center"
    )
    assert "}" in lines
    assert expected_rule in lines
    assert "# Per-app max render time for responsive input" in lines
    assert not any(_FUSED_BRACE_RULE_RE.search(line) for line in lines)
    assert not any(_FUSED_RULE_COMMENT_RE.search(line) for line in lines)


def test_rules_template_omits_whisp_cleanly_for_defaults() -> None:
    """Verify F2-S1: ``08-rules.conf.j2`` omits Whisp cleanly when app_id is empty."""
    rendered = _render_template("config.d/08-rules.conf.j2", _build_context())
    lines = rendered.splitlines()

    assert "Whisp" not in rendered
    assert "}" in lines
    assert "# Per-app max render time for responsive input" in lines
    assert "\n\n\n" not in rendered
    assert "}\n\n# Per-app max render time for responsive input\n" in rendered
    assert not any(_FUSED_BRACE_RULE_RE.search(line) for line in lines)
    assert not any(_FUSED_RULE_COMMENT_RE.search(line) for line in lines)


def test_output_template_emits_ten_standalone_workspaces_for_gir() -> None:
    """Verify F3-S1: ``03-output.conf.j2`` emits 10 standalone workspace lines for gir."""
    rendered = _render_template("config.d/03-output.conf.j2", _build_gir_context())
    lines = rendered.splitlines()

    assert "# Workspace to output assignment (data-driven)" in lines
    assert not any(_FUSED_WS_COMMENT_RE.search(line) for line in lines)
    ws_lines = [line for line in lines if _STANDALONE_WS_RE.match(line)]
    assert len(ws_lines) == 10


def test_output_template_omits_workspaces_for_defaults() -> None:
    """Verify F3-S2: ``03-output.conf.j2`` emits zero workspace lines when map is empty."""
    rendered = _render_template("config.d/03-output.conf.j2", _build_context())
    lines = rendered.splitlines()

    assert [line for line in lines if line.startswith("workspace ")] == []
    assert not any(_FUSED_WS_COMMENT_RE.search(line) for line in lines)
    assert "output * bg #101319 solid_color\n\n# Lid switch handling\n" in rendered


def test_keys_template_separates_scratchpad_bindings_for_gir() -> None:
    """Verify F4-S1: ``07-keys.conf.j2`` places scratchpad and Whisp on distinct lines."""
    rendered = _render_template("config.d/07-keys.conf.j2", _build_gir_context())
    lines = rendered.splitlines()

    scratchpad_line = "bindsym $mod+minus scratchpad show"
    expected_whisp = (
        "bindsym $mod+Shift+w exec $sway/scratchpad-toggle "
        "'[app_id=\"^io.github.tanaybhomia.Whisp$\"]' "
        "'flatpak run io.github.tanaybhomia.Whisp'"
    )
    assert scratchpad_line in lines
    scratchpad_idx = lines.index(scratchpad_line)
    assert lines[scratchpad_idx + 1] == expected_whisp


def test_keys_template_omits_whisp_binding_for_defaults() -> None:
    """Verify F4-S2: ``07-keys.conf.j2`` omits only the Whisp binding when empty."""
    rendered = _render_template("config.d/07-keys.conf.j2", _build_context())
    non_empty_lines = [line for line in rendered.splitlines() if line.strip()]

    assert non_empty_lines[-1] == "bindsym $mod+minus scratchpad show"
    assert "scratchpad-toggle" not in rendered
    assert "Whisp" not in rendered


@pytest.mark.parametrize("profile", ["defaults", "gir"])
def test_stage_complete_sway_tree_renders_strictly(tmp_path: Path, profile: str) -> None:
    """Ensure the full Sway template tree renders without undefined variables."""
    context = _build_gir_context() if profile == "gir" else _build_context()
    config_path = _stage_sway_tree(tmp_path, context)

    staged_fragments = sorted((tmp_path / ".config" / "sway" / "config.d").glob("*.conf"))
    assert config_path.is_file()
    assert len(staged_fragments) == 13
    assert "{{" not in config_path.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("sway") is None, reason="sway binary not installed")
def test_hermetic_sway_check_defaults_profile(tmp_path: Path) -> None:
    """Verify F5-S1: Complete Sway config tree passes ``sway -C`` under role defaults."""
    result = _run_hermetic_sway_check(tmp_path, _build_context())
    assert (
        result.returncode == 0
    ), f"sway -C failed for defaults profile:\nstdout: {result.stdout}\nstderr: {result.stderr}"


@pytest.mark.skipif(shutil.which("sway") is None, reason="sway binary not installed")
def test_hermetic_sway_check_gir_profile(tmp_path: Path) -> None:
    """Verify F5-S2: Complete Sway config tree passes ``sway -C`` under gir overrides."""
    result = _run_hermetic_sway_check(tmp_path, _build_gir_context())
    assert (
        result.returncode == 0
    ), f"sway -C failed for gir profile:\nstdout: {result.stdout}\nstderr: {result.stderr}"


def test_eww_yuck_symbol_uniqueness_and_dictation_poller() -> None:
    """Verify F6-S1: ``eww.yuck`` has unique identifiers and ``defpoll dictation_info``."""
    declarations = _parse_eww_declarations(_EWW_YUCK_PATH)
    names = [name for _kind, name in declarations]

    assert len(declarations) > 0
    assert len(names) == len(set(names)), f"Duplicate EWW symbols in {names}"
    dictation_forms = [kind for kind, name in declarations if name == "dictation_info"]
    assert dictation_forms == ["defpoll"]
    assert ("defvar", "dictation_info") not in declarations
