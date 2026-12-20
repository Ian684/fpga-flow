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
) -> dict[str, Any]:
    """Ensure selected standalone tool repos exist in workspace (clone if missing)."""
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
        repo_url = f"{clean_base}/{spec.name}.git"

        if loc.available:
            present += 1
            items.append(
                {
                    "tool": name,
                    "action": "present",
                    "mode": loc.mode,
                    "repo_url": repo_url,
                    "dest": str(loc.repo_dir or loc.executable or dest),
                }
            )
            continue

        cmd = ["git", "clone"]
        if shallow:
            cmd.extend(["--depth", "1"])
        cmd.extend([repo_url, str(dest)])

        if dry_run:
            planned += 1
            items.append(
                {
                    "tool": name,
                    "action": "would-clone",
                    "repo_url": repo_url,
                    "dest": dest.as_posix(),
                    "command": cmd,
                }
            )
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
            items.append({"tool": name, "action": "cloned", "repo_url": repo_url, "dest": dest.as_posix()})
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
            "| Tool | Action | Destination |",
            "| --- | --- | --- |",
        ]
        for it in payload.get("items", []):
            lines.append(f"| `{it['tool']}` | `{it['action']}` | `{it['dest']}` |")
        return "\n".join(lines)

    header = (
        f"fpga-flow setup [{payload['target']}] — Status: {payload['status'].upper()} "
        f"({m['present']} present, {m['cloned']} cloned, {m['would_clone']} planned, {m['failed']} fail)"
    )
    lines = [header, "-" * max(74, len(header))]
    for it in payload.get("items", []):
        lines.append(f"  [{it['action'].upper():<11}] {it['tool']:<16} -> {it['dest']}")
        if it["action"] == "would-clone" and it.get("command"):
            lines.append(f"                $ {' '.join(it['command'])}")
    for f in payload.get("findings", []):
        lines.append(f"  [{f['severity']}] {f['code']}: {f['message']}")
    return "\n".join(lines)
