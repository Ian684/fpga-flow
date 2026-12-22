"""Lockfile management for reproducible multi-repo fpga-flow setups."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION
from .registry import TOOLS

DEFAULT_LOCKFILE = "fpga-flow.lock.json"
DEFAULT_BASE_URL = "https://github.com/Ian684"


def find_default_lockfile() -> Path | None:
    """Return the bundled fpga-flow.lock.json at the repo root if present."""
    candidate = Path(__file__).resolve().parent.parent / DEFAULT_LOCKFILE
    return candidate if candidate.is_file() else None


def load_lockfile(path: Path) -> dict[str, dict[str, str]]:
    """Load a lockfile and return its mapping of tool name -> lock metadata."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid lockfile {path}: expected JSON object")
    repos = data.get("repos")
    if not isinstance(repos, dict):
        raise ValueError(f"Invalid lockfile {path}: missing 'repos' object")
    cleaned: dict[str, dict[str, str]] = {}
    for name, entry in repos.items():
        if isinstance(entry, str):
            cleaned[name] = {"commit": entry.strip()}
        elif isinstance(entry, dict) and isinstance(entry.get("commit"), str):
            cleaned[name] = {
                str(k): str(v) for k, v in entry.items() if v is not None
            }
        else:
            raise ValueError(f"Invalid lockfile entry for {name!r} in {path}")
    return cleaned


def _git_head(repo_dir: Path) -> tuple[str | None, str | None]:
    """Return (commit_sha, exact_tag) for a local git repo, or (None, None)."""
    if not (repo_dir / ".git").exists():
        return None, None
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None, None
    tag: str | None = None
    try:
        t = subprocess.check_output(
            ["git", "-C", str(repo_dir), "describe", "--tags", "--exact-match", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        if t:
            tag = t
    except (OSError, subprocess.SubprocessError):
        pass
    return commit or None, tag


def generate_lockfile(
    workspace: Path,
    *,
    tool_names: list[str] | None = None,
    base_url: str = DEFAULT_BASE_URL,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Inspect sibling tool repos in workspace and build a lockfile dictionary."""
    clean_base = base_url.rstrip("/")
    names = list(tool_names) if tool_names is not None else sorted(TOOLS.keys())
    repos: dict[str, dict[str, str]] = {}
    findings: list[dict[str, str]] = []

    for name in names:
        repo_dir = workspace / name
        commit, tag = _git_head(repo_dir)
        if not commit:
            findings.append(
                {
                    "severity": "WARN",
                    "code": "NO_GIT_REPO",
                    "message": f"Skipped {name!r}: {repo_dir} is missing or not a git repository.",
                    "location": name,
                }
            )
            continue
        entry: dict[str, str] = {
            "repo_url": f"{clean_base}/{name}.git",
            "commit": commit,
        }
        if tag:
            entry["tag"] = tag
        repos[name] = entry

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool": "fpga-flow",
        "kind": "lockfile",
        "base_url": clean_base,
        "repos": repos,
    }
    return payload, findings


def check_lockfile(workspace: Path, lock_repos: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Compare local git HEAD commits in workspace against lock_repos."""
    items: list[dict[str, Any]] = []
    findings: list[dict[str, str]] = []
    matched = 0
    mismatched = 0
    missing = 0

    for name in sorted(lock_repos.keys()):
        expected = lock_repos[name]["commit"]
        actual, _ = _git_head(workspace / name)
        if actual is None:
            missing += 1
            items.append(
                {
                    "tool": name,
                    "status": "missing",
                    "expected": expected,
                    "actual": "",
                }
            )
            findings.append(
                {
                    "severity": "WARN",
                    "code": "LOCK_MISSING",
                    "message": f"{name} is not present as a git repo in {workspace.as_posix()}.",
                    "location": name,
                }
            )
        elif actual == expected:
            matched += 1
            items.append(
                {
                    "tool": name,
                    "status": "match",
                    "expected": expected,
                    "actual": actual,
                }
            )
        else:
            mismatched += 1
            items.append(
                {
                    "tool": name,
                    "status": "mismatch",
                    "expected": expected,
                    "actual": actual,
                }
            )
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "LOCK_MISMATCH",
                    "message": f"{name} is at {actual[:12]}, expected {expected[:12]}.",
                    "location": name,
                }
            )

    status = "fail" if mismatched > 0 else ("warn" if missing > 0 else "pass")
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "fpga-flow",
        "command": "lock-check",
        "status": status,
        "target": workspace.as_posix(),
        "metrics": {
            "total": len(lock_repos),
            "match": matched,
            "mismatch": mismatched,
            "missing": missing,
        },
        "findings": findings,
        "items": items,
    }


def render_lock_report(payload: dict[str, Any], *, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(payload, indent=2)
    m = payload["metrics"]
    if fmt == "md":
        lines = [
            f"# fpga-flow lock check — `{payload['status'].upper()}`",
            "",
            f"- Workspace: `{payload['target']}`",
            f"- Match: **{m['match']}** · Mismatch: **{m['mismatch']}** · Missing: **{m['missing']}**",
            "",
            "| Tool | Status | Expected | Actual |",
            "| --- | --- | --- | --- |",
        ]
        for it in payload.get("items", []):
            exp = it["expected"][:12] if it["expected"] else "-"
            act = it["actual"][:12] if it["actual"] else "-"
            lines.append(f"| `{it['tool']}` | `{it['status']}` | `{exp}` | `{act}` |")
        return "\n".join(lines)

    header = (
        f"fpga-flow lock --check [{payload['target']}] — Status: {payload['status'].upper()} "
        f"({m['match']} match, {m['mismatch']} mismatch, {m['missing']} missing)"
    )
    lines = [header, "-" * max(74, len(header))]
    for it in payload.get("items", []):
        exp = it["expected"][:12] if it["expected"] else "-"
        act = it["actual"][:12] if it["actual"] else "-"
        lines.append(f"  [{it['status'].upper():<8}] {it['tool']:<16} expected={exp} actual={act}")
    for f in payload.get("findings", []):
        lines.append(f"  [{f['severity']}] {f['code']}: {f['message']}")
    return "\n".join(lines)
