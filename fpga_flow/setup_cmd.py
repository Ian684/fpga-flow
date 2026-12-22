"""Clone missing standalone FPGA tool repositories into a workspace."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION
from .registry import TOOLS
from .runner import discover_tool

DEFAULT_BASE_URL = "https://github.com/Ian684"


def run_setup(
    selected_names: list[str],
    *,
    workspace: Path,
    base_url: str = DEFAULT_BASE_URL,
    dry_run: bool = False,
    shallow: bool = True,
    lock_repos: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Ensure selected standalone tool repos exist in workspace (clone if missing).

    When lock_repos is provided, missing repos are checked out at their pinned
    commit SHA instead of the remote default branch HEAD.
    """
    workspace.mkdir(parents=True, exist_ok=True)
    clean_base = base_url.rstrip("/")
    items: list[dict[str, Any]] = []
    findings: list[dict[str, str]] = []

    cloned = 0
    present = 0
    failed = 0
    planned = 0

    for name in selected_names:
        spec = TOOLS.get(name)
        if spec is None:
            failed += 1
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "UNKNOWN_TOOL",
                    "message": f"Tool {name!r} is not in the fpga-flow registry.",
                    "location": name,
                }
            )
            items.append({"tool": name, "action": "failed", "repo_url": "", "dest": ""})
            continue

        loc = discover_tool(spec, workspace)
        dest = workspace / spec.name
        lock_entry = lock_repos.get(name) if lock_repos else None
        repo_url = (lock_entry.get("repo_url") if lock_entry else None) or f"{clean_base}/{spec.name}.git"
        pinned_commit = lock_entry.get("commit") if lock_entry else None

        if loc.available:
            present += 1
            item: dict[str, Any] = {
                "tool": name,
                "action": "present",
                "mode": loc.mode,
                "repo_url": repo_url,
                "dest": str(loc.repo_dir or loc.executable or dest),
            }
            if pinned_commit:
                item["pinned_commit"] = pinned_commit
            items.append(item)
            continue

        if pinned_commit:
            cmd = ["git", "clone", "--no-checkout", repo_url, str(dest)]
            fetch_cmd = ["git", "-C", str(dest), "fetch", "--depth", "1", "origin", pinned_commit] if shallow else None
            checkout_cmd = ["git", "-C", str(dest), "checkout", "--detach", pinned_commit]
        else:
            cmd = ["git", "clone"]
            if shallow:
                cmd.extend(["--depth", "1"])
            cmd.extend([repo_url, str(dest)])
            fetch_cmd = None
            checkout_cmd = None

        if dry_run:
            planned += 1
            item = {
                "tool": name,
                "action": "would-clone",
                "repo_url": repo_url,
                "dest": dest.as_posix(),
                "command": cmd,
            }
            if pinned_commit:
                item["pinned_commit"] = pinned_commit
                item["checkout_command"] = checkout_cmd
            items.append(item)
            continue

        if dest.exists():
            failed += 1
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "DEST_EXISTS_INVALID",
                    "message": f"{dest} already exists but does not contain expected tool package/script.",
                    "location": name,
                }
            )
            items.append({"tool": name, "action": "failed", "repo_url": repo_url, "dest": dest.as_posix()})
            continue

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode == 0 and pinned_commit:
                if fetch_cmd is not None:
                    # Best-effort shallow fetch of the pinned commit; fall back to local history if server rejects SHA fetch.
                    subprocess.run(fetch_cmd, capture_output=True, text=True, timeout=120)
                proc = subprocess.run(checkout_cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as exc:
            failed += 1
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "CLONE_EXCEPTION",
                    "message": f"Failed to run git clone for {name}: {exc}",
                    "location": name,
                }
            )
            items.append({"tool": name, "action": "failed", "repo_url": repo_url, "dest": dest.as_posix()})
            continue

        if proc.returncode == 0:
            cloned += 1
            item = {"tool": name, "action": "cloned", "repo_url": repo_url, "dest": dest.as_posix()}
            if pinned_commit:
                item["pinned_commit"] = pinned_commit
            items.append(item)
        else:
            failed += 1
            err_msg = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or ["git clone failed"]
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "CLONE_FAILED",
                    "message": f"git clone {repo_url} failed: {err_msg[0]}",
                    "location": name,
                }
            )
            items.append({"tool": name, "action": "failed", "repo_url": repo_url, "dest": dest.as_posix()})

    status = "fail" if failed > 0 else "pass"
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "fpga-flow",
        "command": "setup",
        "status": status,
        "target": workspace.as_posix(),
        "inputs": {
            "selected": selected_names,
            "base_url": clean_base,
            "dry_run": dry_run,
            "shallow": shallow,
            "locked": bool(lock_repos),
        },
        "metrics": {
            "total": len(selected_names),
            "present": present,
            "cloned": cloned,
            "would_clone": planned,
            "failed": failed,
        },
        "findings": findings,
        "artifacts": [],
        "items": items,
    }


def render_setup(payload: dict[str, Any], *, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(payload, indent=2)
    m = payload["metrics"]
    if fmt == "md":
        lines = [
            f"# fpga-flow setup — `{payload['status'].upper()}`",
            "",
            f"- Workspace: `{payload['target']}`",
            f"- Present: **{m['present']}** · Cloned: **{m['cloned']}** · Would clone: **{m['would_clone']}** · Failed: **{m['failed']}**",
            "",
            "| Tool | Action | Commit | Destination |",
            "| --- | --- | --- | --- |",
        ]
        for it in payload.get("items", []):
            sha = f"`{it['pinned_commit'][:12]}`" if it.get("pinned_commit") else "-"
            lines.append(f"| `{it['tool']}` | `{it['action']}` | {sha} | `{it['dest']}` |")
        return "\n".join(lines)

    header = (
        f"fpga-flow setup [{payload['target']}] — Status: {payload['status'].upper()} "
        f"({m['present']} present, {m['cloned']} cloned, {m['would_clone']} planned, {m['failed']} fail)"
    )
    lines = [header, "-" * max(74, len(header))]
    for it in payload.get("items", []):
        sha_tag = f" @{it['pinned_commit'][:8]}" if it.get("pinned_commit") else ""
        lines.append(f"  [{it['action'].upper():<11}] {it['tool']:<16}{sha_tag} -> {it['dest']}")
        if it["action"] == "would-clone" and it.get("command"):
            lines.append(f"                $ {' '.join(it['command'])}")
            if it.get("checkout_command"):
                lines.append(f"                $ {' '.join(it['checkout_command'])}")
    for f in payload.get("findings", []):
        lines.append(f"  [{f['severity']}] {f['code']}: {f['message']}")
    return "\n".join(lines)
