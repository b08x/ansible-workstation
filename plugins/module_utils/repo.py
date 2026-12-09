from __future__ import annotations

from pathlib import Path

__all__ = [
    "package_layout_roots",
]


def package_layout_roots(repo_dir: str | Path) -> list[Path]:
    """Return existing package-layout roots under ``repo_dir``.

    Recognizes the legacy flat ``packages/`` root and the in-repo catalog
    ``specs/<owner>/<project>/`` roots. In both layouts, package
    directories sit one level below a returned root, so
    ``root.glob("*/*.spec")`` finds every spec.

    Args:
        repo_dir: Path to the target git repository.

    Returns:
        Sorted list of root directories that exist on disk (may be empty).
    """
    root = Path(repo_dir)
    roots: list[Path] = []

    legacy = root / "packages"
    if legacy.is_dir():
        roots.append(legacy)

    specs_root = root / "specs"
    if specs_root.is_dir():
        for owner_dir in sorted(specs_root.iterdir()):
            if not owner_dir.is_dir():
                continue
            for project_dir in sorted(owner_dir.iterdir()):
                if project_dir.is_dir():
                    roots.append(project_dir)

    return sorted(roots)
