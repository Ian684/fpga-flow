"""Pipeline JSON config loading, scaffolding, and variable substitution."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .registry import PROFILES, TOOLS, resolve_target

_VAR_RE = re.compile(r"\$\{([a-zA-Z0-9_.-]+)\}")


@dataclass
class StepConfig:
    name: str
    tool: str
    enabled: bool = True
    args: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    cwd: str | None = None
    allow_fail: bool = False
    timeout_sec: int = 120
    extra_env: dict[str, str] = field(default_factory=dict)


@dataclass
class FlowConfig:
    name: str
    target: str
    workspace: str
    out_dir: str
    variables: dict[str, str] = field(default_factory=dict)
    steps: dict[str, StepConfig] = field(default_factory=dict)


def substitute_vars(text: str, mapping: dict[str, str]) -> str:
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        return mapping.get(key, match.group(0))

    return _VAR_RE.sub(repl, text)


def scaffold_config(
    *,
    profile: str = "full",
    target: str = "xc7z020",
    workspace: str | Path = ".",
    out_dir: str = ".fpga-flow",
    name: str = "fpga-accel-pipeline",
) -> dict[str, Any]:
    if profile not in PROFILES:
        raise ValueError(f"Unknown profile {profile!r}. Choose from: {', '.join(PROFILES)}")
    target_norm = resolve_target(target)
    selected = PROFILES[profile] if profile != "custom" else PROFILES["full"]

    steps_payload: dict[str, Any] = {}
    for tool_name in TOOLS:
        spec = TOOLS[tool_name]
        steps_payload[tool_name] = {
            "tool": spec.name,
            "enabled": tool_name in selected,
            "args": list(spec.default_args),
            "depends_on": list(spec.depends_on),
            "allow_fail": False,
            "timeout_sec": 120,
        }

    return {
        "schema_version": "1.0",
        "name": name,
        "target": target_norm,
        "workspace": str(workspace),
        "out_dir": out_dir,
        "vars": {
            "fmax_mhz": "100",
        },
        "steps": steps_payload,
    }


def load_config(path: Path) -> FlowConfig:
    if not path.exists():
        raise ValueError(f"Config file not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid config JSON {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Pipeline config must be a JSON object")

    steps_raw = raw.get("steps", {})
    if not isinstance(steps_raw, dict):
        raise ValueError("'steps' must be an object mapping step names to configs")

    steps: dict[str, StepConfig] = {}
    for step_name, cfg in steps_raw.items():
        if not isinstance(cfg, dict):
            raise ValueError(f"Step {step_name!r} must be an object")
        tool_name = str(cfg.get("tool", step_name))
        default_deps = list(TOOLS[tool_name].depends_on) if tool_name in TOOLS else []
        default_args = list(TOOLS[tool_name].default_args) if tool_name in TOOLS else []
        args_raw = cfg.get("args", default_args)
        if not isinstance(args_raw, list) or not all(isinstance(a, str) for a in args_raw):
            raise ValueError(f"Step {step_name!r} 'args' must be a list of strings")
        deps_raw = cfg.get("depends_on", default_deps)
        if not isinstance(deps_raw, list) or not all(isinstance(d, str) for d in deps_raw):
            raise ValueError(f"Step {step_name!r} 'depends_on' must be a list of strings")
        env_raw = cfg.get("extra_env", {})
        if not isinstance(env_raw, dict):
            raise ValueError(f"Step {step_name!r} 'extra_env' must be an object")
        steps[step_name] = StepConfig(
            name=step_name,
            tool=tool_name,
            enabled=bool(cfg.get("enabled", True)),
            args=args_raw,
            depends_on=deps_raw,
            cwd=str(cfg["cwd"]) if cfg.get("cwd") is not None else None,
            allow_fail=bool(cfg.get("allow_fail", False)),
            timeout_sec=int(cfg.get("timeout_sec", 120)),
            extra_env={str(k): str(v) for k, v in env_raw.items()},
        )

    vars_raw = raw.get("vars", {})
    if not isinstance(vars_raw, dict):
        raise ValueError("'vars' must be an object")

    return FlowConfig(
        name=str(raw.get("name", path.stem)),
        target=resolve_target(str(raw.get("target", "xc7z020"))),
        workspace=str(raw.get("workspace", path.parent)),
        out_dir=str(raw.get("out_dir", ".fpga-flow")),
        variables={str(k): str(v) for k, v in vars_raw.items()},
        steps=steps,
    )
