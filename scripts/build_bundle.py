"""Build an offline zip bundle containing fpga-flow and selected standalone tools."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fpga_flow import SCHEMA_VERSION
from fpga_flow.lock import find_default_lockfile, load_lockfile
from fpga_flow.registry import PROFILES, TOOLS
from fpga_flow.selector import SelectionSpec, parse_csv, select_steps

EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", ".fpga-flow", ".mypy_cache", "dist", "build"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}


def _should_skip(rel_path: Path) -> bool:
    if any(part in EXCLUDE_DIRS for part in rel_path.parts):
        return True
    if rel_path.suffix in EXCLUDE_SUFFIXES:
        return True
    return False


def _add_dir_to_zip(zf: zipfile.ZipFile, src_dir: Path, arc_prefix: str) -> int:
    count = 0
    for path in sorted(src_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(src_dir)
        if _should_skip(rel):
            continue
        zf.write(path, arcname=f"{arc_prefix}/{rel.as_posix()}")
        count += 1
    return count


def build_bundle(
    *,
    workspace: Path,
    selected: list[str],
    out_path: Path,
    profile_label: str,
    lock_repos: dict[str, dict[str, str]] | None = None,
    skip_missing: bool = False,
) -> dict:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bundle_root = out_path.stem
    included: list[str] = []
    missing: list[str] = []
    commits: dict[str, str] = {}
    file_count = 0

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        file_count += _add_dir_to_zip(zf, REPO_ROOT, f"{bundle_root}/fpga-flow")
        for name in selected:
            tool_dir = workspace / name
            if not tool_dir.is_dir():
                missing.append(name)
                if not skip_missing:
                    raise FileNotFoundError(f"Tool repo directory not found: {tool_dir}")
                continue
            file_count += _add_dir_to_zip(zf, tool_dir, f"{bundle_root}/{name}")
            included.append(name)
            if lock_repos and name in lock_repos:
                commits[name] = lock_repos[name]["commit"]

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "tool": "fpga-flow",
            "kind": "bundle-manifest",
            "profile": profile_label,
            "included_tools": included,
            "missing_tools": missing,
            "locked_commits": commits,
            "file_count": file_count,
        }
        zf.writestr(f"{bundle_root}/BUNDLE_MANIFEST.json", json.dumps(manifest, indent=2))
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package fpga-flow and selected tools into an offline zip bundle.")
    parser.add_argument("--workspace", type=Path, default=REPO_ROOT.parent, help="Directory containing sibling tool repos")
    parser.add_argument("--profile", choices=sorted(PROFILES), default=None, help="Built-in profile to bundle")
    parser.add_argument("--select", default=None, help="Comma-separated tools/profiles/@tags to bundle")
    parser.add_argument("--exclude", default=None, help="Comma-separated tools/@tags to exclude")
    parser.add_argument("--with-deps", action="store_true", help="Include upstream dependencies")
    parser.add_argument("--lock", type=Path, default=None, help="Optional lockfile path for commit metadata")
    parser.add_argument("--out", type=Path, default=None, help="Output zip path (default: dist/fpga-flow-<profile>.zip)")
    parser.add_argument("--skip-missing", action="store_true", help="Skip tool repos missing in workspace")
    args = parser.parse_args(argv)

    profile = args.profile or ("p0-core" if not args.select else None)
    label = profile or "custom"
    out_path = args.out or (REPO_ROOT / "dist" / f"fpga-flow-{label}.zip")

    available_steps = list(TOOLS.keys())
    deps_map = {name: list(spec.depends_on) for name, spec in TOOLS.items()}
    sel_spec = SelectionSpec(
        profile=profile,
        select=parse_csv(args.select) or None,
        exclude=parse_csv(args.exclude) or None,
        with_deps=bool(args.with_deps),
    )
    selected = select_steps(available_steps, deps_map, sel_spec)

    lock_path = args.lock or find_default_lockfile()
    lock_repos = load_lockfile(lock_path) if lock_path and lock_path.is_file() else None

    try:
        manifest = build_bundle(
            workspace=args.workspace.resolve(),
            selected=selected,
            out_path=out_path.resolve(),
            profile_label=label,
            lock_repos=lock_repos,
            skip_missing=bool(args.skip_missing),
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Built {out_path} ({len(manifest['included_tools'])} tools, "
        f"{manifest['file_count']} files, {len(manifest['missing_tools'])} missing)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
