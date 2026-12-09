from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from specfile import Specfile

    HAS_SPECFILE = True
except ImportError:  # pragma: no cover - exercised via monkeypatch in unit tests
    Specfile = None  # type: ignore[assignment,misc]
    HAS_SPECFILE = False

__all__ = [
    "HAS_SPECFILE",
    "SpecError",
    "load_spec",
]


class SpecError(RuntimeError):
    """Raised when specfile parsing, rendering, or rpmspec invocation fails."""


def load_spec(
    spec_path: str | Path,
    sourcedir: str | Path | None = None,
) -> Any:
    """Load an RPM spec file using ``python3-specfile``.

    Args:
        spec_path: Path to the ``.spec`` file.
        sourcedir: Optional source directory passed to ``Specfile``.

    Returns:
        Instantiated ``specfile.Specfile`` object.

    Raises:
        SpecError: If ``python3-specfile`` is unavailable or the file is missing.
    """
    if not HAS_SPECFILE or Specfile is None:
        raise SpecError("python3-specfile ('specfile' package) is required to parse spec files.")
    path = Path(spec_path)
    if not path.is_file():
        raise SpecError(f"Spec file not found: {path}")
    return Specfile(path, sourcedir=sourcedir)
