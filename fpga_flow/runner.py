"""Tool discovery, subprocess execution, and result aggregation."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION
from .config import FlowConfig, StepConfig, substitute_vars
from .registry import TOOLS, ToolSpec


@dataclass
class ToolLocation:
    spec: ToolSpec
    available: bool
    repo_dir: Path | None = None
    executable: str | None = None
    mode: str = "missing"  # "workspace-module" | "path-cli" | "missing"


@dataclass
class StepResult:
    name: str
    tool: str
    stage: int
    status: str  # "pass" | "warn" | "fail" | "skipped" | "dry-run"
    exit_code: int
    duration_ms: float
    command: list[str]
    output_json: str | None = None
    stdout_excerpt: str = ""
    stderr_excerpt: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    findings: list[dict[str, Any]] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)


def discover_tool(spec: ToolSpec, workspace: Path) -> ToolLocation:
    """Locate a tool inside sibling workspace repos (package or single script) or on PATH."""
    candidate_dir = workspace / spec.name
    pkg_init = candidate_dir / spec.package / "__init__.py"
    if pkg_init.exists():
        return ToolLocation(
            spec=spec,
            available=True,
            repo_dir=candidate_dir,
            mode="workspace-module",
        )
    if spec.script:
        script_path = candidate_dir / spec.script
        if script_path.exists():
            return ToolLocation(
                spec=spec,
                available=True,
                repo_dir=candidate_dir,
                executable=str(script_path),
                mode="workspace-script",
            )
    exe = shutil.which(spec.name)
    if exe:
        return ToolLocation(
            spec=spec,
            available=True,
            executable=exe,
            mode="path-cli",
        )
    return ToolLocation(spec=spec, available=False, mode="missing")


def discover_all(workspace: Path) -> dict[str, ToolLocation]:
    return {name: discover_tool(spec, workspace) for name, spec in TOOLS.items()}


def _build_env(loc: ToolLocation, extra: dict[str, str]) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if loc.mode == "workspace-module" and loc.repo_dir is not None:
        existing = env.get("PYTHONPATH", "")
        parts = [str(loc.repo_dir)]
        if existing:
            parts.append(existing)
        env["PYTHONPATH"] = os.pathsep.join(parts)
    env.update(extra)
    return env


def _build_command(loc: ToolLocation, args: list[str]) -> list[str]:
    if loc.mode == "workspace-module":
        return [sys.executable, "-m", loc.spec.package, *args]
    if loc.mode == "workspace-script" and loc.executable:
        return [sys.executable, loc.executable, *args]
    if loc.mode == "path-cli" and loc.executable:
        return [loc.executable, *args]
    return [sys.executable, "-m", loc.spec.package, *args]


def _extract_json_payload(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        # Handle tools that might emit leading text before a JSON object
        idx = text.find("{")
        if idx >= 0:
            try:
                obj = json.loads(text[idx:])
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _normalize_envelope(
    tool_name: str,
    exit_code: int,
    payload: dict[str, Any] | None,
) -> tuple[str, dict[str, Any], list[dict[str, Any]], list[str]]:
    if payload is None:
        status = "pass" if exit_code == 0 else "fail"
        return status, {}, [], []

    metrics = payload.get("metrics", {}) if isinstance(payload.get("metrics"), dict) else {}
    raw_findings = payload.get("findings", [])
    findings = raw_findings if isinstance(raw_findings, list) else []
    raw_artifacts = payload.get("artifacts", [])
    artifacts = [str(a) for a in raw_artifacts] if isinstance(raw_artifacts, list) else []

    if "status" in payload and payload["status"] in ("pass", "warn", "fail"):
        status = str(payload["status"])
    elif exit_code != 0:
        status = "fail"
    elif any(isinstance(f, dict) and str(f.get("severity", "")).upper() == "ERROR" for f in findings):
        status = "fail"
    elif any(isinstance(f, dict) and str(f.get("severity", "")).upper() == "WARNING" for f in findings):
        status = "warn"
    else:
        status = "pass"

    # Legacy adapters for existing Ian684 EDA tools' native JSON schemas
    if not metrics:
        if "resources" in payload and isinstance(payload["resources"], dict):
            metrics = {"resources": payload["resources"]}
        elif "wns_ns" in payload and "violated_count" in payload:
            metrics = {k: payload[k] for k in ("total_paths", "violated_count", "met_count", "wns_ns", "tns_ns") if k in payload}
            if int(payload.get("violated_count", 0)) > 0:
                status = "fail"
        elif "diagnostics" in payload and "errors" in payload:
            metrics = {k: payload[k] for k in ("total_lines", "assignments", "ports_checked", "errors", "warnings") if k in payload}
            findings = payload["diagnostics"] if isinstance(payload["diagnostics"], list) else findings
            if int(payload.get("errors", 0)) > 0:
                status = "fail"
            elif int(payload.get("warnings", 0)) > 0:
                status = "warn"
        elif "equivalent" in payload:
            metrics = {k: payload[k] for k in ("equivalent", "input_bits", "output_bits", "differing_ports") if k in payload}
            status = "pass" if payload.get("equivalent") else "fail"
        elif "assertion_count" in payload and "failed" in payload:
            metrics = {k: payload[k] for k in ("cycles_sampled", "assertion_count", "passed", "failed") if k in payload}
            status = "fail" if int(payload.get("failed", 0)) > 0 else "pass"
        elif "diff_matched" in payload:
            metrics = {"diff_matched": payload["diff_matched"], "commits_checked": payload.get("commits_checked", 0)}
            status = "pass" if payload.get("diff_matched") else "fail"
        elif "sqnr_db" in payload and "max_abs_error" in payload:
            metrics = {k: payload[k] for k in ("format", "total_bits", "sqnr_db", "mse", "max_abs_error", "saturations") if k in payload}
        elif "solutions" in payload and isinstance(payload["solutions"], list) and payload["solutions"]:
            best = payload["solutions"][0]
            metrics = {"profile": payload.get("profile"), "d": best.get("d"), "m": best.get("m"), "vco_mhz": best.get("vco_mhz"), "max_abs_ppm": best.get("max_abs_ppm")}
        elif "finding_count" in payload:
            metrics = {"finding_count": payload["finding_count"]}
            for k in ("module_count", "crossing_count", "fsm_count"):
                if k in payload:
                    metrics[k] = payload[k]
    return status, metrics, findings, artifacts


def run_pipeline(
    cfg: FlowConfig,
    selected_names: list[str],
    *,
    workspace: Path,
    out_dir: Path,
    dry_run: bool = False,
    continue_on_error: bool = False,
    only_available: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    steps_dir = out_dir / "steps"
    steps_dir.mkdir(parents=True, exist_ok=True)

    var_map: dict[str, str] = {
        "workspace": workspace.as_posix(),
        "target": cfg.target,
        "out_dir": out_dir.as_posix(),
    }
    for k, v in cfg.variables.items():
        var_map[f"vars.{k}"] = v
        var_map[k] = v

    results: list[StepResult] = []
    aborted = False
    t_total_start = time.perf_counter()

    for step_name in selected_names:
        step: StepConfig = cfg.steps.get(step_name) or StepConfig(
            name=step_name,
            tool=step_name,
            enabled=True,
            args=list(TOOLS[step_name].default_args) if step_name in TOOLS else [],
            depends_on=list(TOOLS[step_name].depends_on) if step_name in TOOLS else [],
        )
        spec = TOOLS.get(step.tool) or ToolSpec(
            name=step.tool,
            package=step.tool.replace("-", "_"),
            stage=50,
            tier="custom",
            description="Custom step",
        )
        loc = discover_tool(spec, workspace)
        resolved_args = [substitute_vars(a, var_map) for a in step.args]
        cmd = _build_command(loc, resolved_args)

        if aborted:
            results.append(
                StepResult(
                    name=step.name,
                    tool=step.tool,
                    stage=spec.stage,
                    status="skipped",
                    exit_code=0,
                    duration_ms=0.0,
                    command=cmd,
                    findings=[
                        {
                            "severity": "INFO",
                            "code": "SKIPPED_UPSTREAM_FAIL",
                            "message": "Skipped because an earlier step failed.",
                            "location": step.name,
                        }
                    ],
                )
            )
            continue

        if not loc.available:
            if only_available:
                results.append(
                    StepResult(
                        name=step.name,
                        tool=step.tool,
                        stage=spec.stage,
                        status="skipped",
                        exit_code=0,
                        duration_ms=0.0,
                        command=cmd,
                        findings=[
                            {
                                "severity": "WARNING",
                                "code": "TOOL_NOT_FOUND",
                                "message": f"{spec.name} not found in {workspace} or PATH (skipped via --only-available).",
                                "location": step.name,
                            }
                        ],
                    )
                )
                continue
            if dry_run:
                results.append(
                    StepResult(
                        name=step.name,
                        tool=step.tool,
                        stage=spec.stage,
                        status="dry-run",
                        exit_code=0,
                        duration_ms=0.0,
                        command=cmd,
                        findings=[
                            {
                                "severity": "WARNING",
                                "code": "TOOL_NOT_FOUND",
                                "message": f"{spec.name} is not currently installed in {workspace} or PATH.",
                                "location": step.name,
                            }
                        ],
                    )
                )
                continue
            res = StepResult(
                name=step.name,
                tool=step.tool,
                stage=spec.stage,
                status="fail",
                exit_code=1,
                duration_ms=0.0,
                command=cmd,
                findings=[
                    {
                        "severity": "ERROR",
                        "code": "TOOL_NOT_FOUND",
                        "message": f"{spec.name} not found in {workspace} or PATH.",
                        "location": step.name,
                    }
                ],
            )
            results.append(res)
            if not continue_on_error and not step.allow_fail:
                aborted = True
            continue

        if dry_run:
            results.append(
                StepResult(
                    name=step.name,
                    tool=step.tool,
                    stage=spec.stage,
                    status="dry-run",
                    exit_code=0,
                    duration_ms=0.0,
                    command=cmd,
                )
            )
            continue

        step_cwd = Path(substitute_vars(step.cwd, var_map)) if step.cwd else (loc.repo_dir or workspace)
        env = _build_env(loc, {k: substitute_vars(v, var_map) for k, v in step.extra_env.items()})
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(step_cwd),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=step.timeout_sec,
            )
            rc = proc.returncode
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
        except subprocess.TimeoutExpired:
            rc = 124
            stdout = ""
            stderr = f"Step timed out after {step.timeout_sec}s"
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        step_json_path = steps_dir / f"{step.name}.json"
        payload = _extract_json_payload(stdout)
        if payload is not None:
            step_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            var_map[f"step.{step.name}.json"] = step_json_path.as_posix()
            saved_json = step_json_path.as_posix()
        else:
            saved_json = None
            (steps_dir / f"{step.name}.log").write_text(stdout + ("\n--- STDERR ---\n" + stderr if stderr else ""), encoding="utf-8")

        status, metrics, findings, artifacts = _normalize_envelope(step.tool, rc, payload)
        if rc != 0 and status != "fail":
            status = "fail"
        if rc == 124:
            findings.append(
                {
                    "severity": "ERROR",
                    "code": "TIMEOUT",
                    "message": f"Exceeded timeout of {step.timeout_sec}s.",
                    "location": step.name,
                }
            )

        res = StepResult(
            name=step.name,
            tool=step.tool,
            stage=spec.stage,
            status=status,
            exit_code=rc,
            duration_ms=duration_ms,
            command=cmd,
            output_json=saved_json,
            stdout_excerpt=stdout.strip()[:400],
            stderr_excerpt=stderr.strip()[:400],
            metrics=metrics,
            findings=findings,
            artifacts=artifacts,
        )
        results.append(res)
        if status == "fail" and not continue_on_error and not step.allow_fail:
            aborted = True

    total_ms = round((time.perf_counter() - t_total_start) * 1000.0, 2)
    counts = {
        "total": len(results),
        "pass": sum(1 for r in results if r.status == "pass"),
        "warn": sum(1 for r in results if r.status == "warn"),
        "fail": sum(1 for r in results if r.status == "fail"),
        "skipped": sum(1 for r in results if r.status == "skipped"),
        "dry_run": sum(1 for r in results if r.status == "dry-run"),
    }
    if counts["fail"] > 0:
        overall = "fail"
    elif counts["warn"] > 0:
        overall = "warn"
    else:
        overall = "pass"

    all_findings: list[dict[str, Any]] = []
    all_artifacts: list[str] = []
    for r in results:
        for f in r.findings:
            if isinstance(f, dict):
                entry = dict(f)
                entry.setdefault("tool", r.tool)
                all_findings.append(entry)
        all_artifacts.extend(r.artifacts)

    summary: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool": "fpga-flow",
        "command": "plan" if dry_run else "run",
        "status": overall,
        "target": cfg.target,
        "inputs": {
            "pipeline_name": cfg.name,
            "workspace": workspace.as_posix(),
            "selected_steps": selected_names,
            "dry_run": dry_run,
        },
        "metrics": {
            **counts,
            "total_duration_ms": total_ms,
        },
        "findings": all_findings,
        "artifacts": all_artifacts,
        "steps": [
            {
                "name": r.name,
                "tool": r.tool,
                "stage": r.stage,
                "status": r.status,
                "exit_code": r.exit_code,
                "duration_ms": r.duration_ms,
                "command": r.command,
                "output_json": r.output_json,
                "metrics": r.metrics,
                "findings": r.findings,
                "artifacts": r.artifacts,
                "stderr_excerpt": r.stderr_excerpt,
            }
            for r in results
        ],
    }

    if not dry_run:
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
