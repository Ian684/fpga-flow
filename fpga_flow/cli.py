"""Command-line interface for fpga-flow."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .config import FlowConfig, StepConfig, load_config, scaffold_config
from .lock import (
    DEFAULT_LOCKFILE,
    check_lockfile,
    find_default_lockfile,
    generate_lockfile,
    load_lockfile,
    render_lock_report,
)
from .registry import PROFILES, TOOLS, resolve_target
from .render import VALID_FORMATS, render_doctor, render_html, render_summary, render_tool_list
from .runner import discover_all, run_pipeline
from .selector import SelectionSpec, parse_csv, select_steps
from .setup_cmd import DEFAULT_BASE_URL, render_setup, run_setup


def _add_selection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--profile",
        choices=sorted(PROFILES),
        default=None,
        help="Named preset pipeline profile (e.g. full, p0-core, dse, ppa, release)",
    )
    parser.add_argument(
        "--select",
        default=None,
        help="Comma-separated tools, profiles, or @tags (e.g. accel-roofline,dma-budget,@ppa)",
    )
    parser.add_argument(
        "--exclude",
        default=None,
        help="Comma-separated tools or @tags to exclude",
    )
    parser.add_argument("--from", dest="from_ref", default=None, help="Start stage (0..6) or tool name")
    parser.add_argument("--to", dest="to_ref", default=None, help="End stage (0..6) or tool name")
    parser.add_argument(
        "--with-deps",
        action="store_true",
        help="Automatically pull in upstream dependencies of selected tools",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fpga-flow",
        description="Modular, selectable orchestrator for FPGA acceleration, verification, PPA, and release tools.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List registered tools, profiles, and local availability")
    p_list.add_argument("--workspace", type=Path, default=None, help="Directory containing sibling tool repos")
    p_list.add_argument("--tag", default=None, help="Filter by tag or tier (e.g. p0, new, existing, ppa)")
    p_list.add_argument("--installed-only", action="store_true")
    p_list.add_argument("--format", dest="fmt", choices=("text", "json", "md"), default="text")

    p_doc = sub.add_parser("doctor", help="Probe workspace & PATH for available tools")
    p_doc.add_argument("--workspace", type=Path, default=None)
    p_doc.add_argument("--format", dest="fmt", choices=("text", "json", "md"), default="text")

    p_setup = sub.add_parser("setup", help="Clone missing standalone tool repos into workspace")
    p_setup.add_argument("--workspace", type=Path, default=None, help="Directory to clone repos into")
    p_setup.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Git host prefix (default: {DEFAULT_BASE_URL})")
    _add_selection_args(p_setup)
    p_setup.add_argument(
        "--lock",
        type=Path,
        default=None,
        help=f"Lockfile path to pin repo commits (default: {DEFAULT_LOCKFILE} if present)",
    )
    p_setup.add_argument(
        "--latest",
        action="store_true",
        help="Ignore lockfile and clone the latest default branch",
    )
    p_setup.add_argument("--full-history", action="store_true", help="Clone full git history instead of --depth 1")
    p_setup.add_argument("--dry-run", action="store_true", help="Print git clone commands without running them")
    p_setup.add_argument("--format", dest="fmt", choices=("text", "json", "md"), default="text")

    p_lock = sub.add_parser("lock", help="Generate or verify fpga-flow.lock.json from local git repos")
    p_lock.add_argument("--workspace", type=Path, default=None, help="Directory containing sibling tool git repos")
    p_lock.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Git host prefix (default: {DEFAULT_BASE_URL})")
    p_lock.add_argument(
        "--out",
        type=Path,
        default=Path(DEFAULT_LOCKFILE),
        help=f"Output lockfile path (default: {DEFAULT_LOCKFILE})",
    )
    p_lock.add_argument("--lock", type=Path, default=None, help="Lockfile path to verify when using --check")
    p_lock.add_argument("--check", action="store_true", help="Verify local workspace commits match the lockfile")
    p_lock.add_argument("--format", dest="fmt", choices=("text", "json", "md"), default="text")

    p_init = sub.add_parser("init", help="Generate a customizable fpga-flow.json config")
    p_init.add_argument("--profile", choices=sorted(PROFILES), default="full")
    p_init.add_argument("--target", default="xc7z020")
    p_init.add_argument("--workspace", type=Path, default=None)
    p_init.add_argument("--out-dir", default=".fpga-flow")
    p_init.add_argument("--out", type=Path, default=Path("fpga-flow.json"))
    p_init.add_argument("--name", default="fpga-accel-pipeline")

    for cmd_name, help_text in (
        ("plan", "Resolve selected pipeline DAG and print commands without executing"),
        ("run", "Execute selected FPGA acceleration pipeline steps"),
    ):
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument("--config", type=Path, default=None, help="Optional fpga-flow.json pipeline config")
        p.add_argument("--workspace", type=Path, default=None, help="Directory containing sibling tool repos")
        p.add_argument("--target", default=None, help="Target FPGA preset (default: xc7z020 / pynq-z2)")
        p.add_argument("--out-dir", type=Path, default=None, help="Directory for step JSONs and summary report")
        _add_selection_args(p)
        p.add_argument("--only-available", action="store_true", help="Skip tools missing on disk/PATH")
        if cmd_name == "run":
            p.add_argument("--dry-run", action="store_true")
            p.add_argument("--continue-on-error", action="store_true")
            p.add_argument("--html", type=Path, default=None, help="Also write standalone HTML dashboard")
        p.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="text")
        p.add_argument("--strict", action="store_true", help="Exit 1 on fail (or warn with --fail-on-warn)")
        p.add_argument("--fail-on-warn", action="store_true")

    p_rep = sub.add_parser("report", help="Re-render an existing summary.json into text/md/json/html")
    p_rep.add_argument("summary", type=Path, help="Path to summary.json")
    p_rep.add_argument("--out", type=Path, default=None, help="Optional output file path")
    p_rep.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="html")

    return parser


def _default_workspace(explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    # Parent of fpga-flow repo (e.g. E:\codex\gemini)
    here = Path(__file__).resolve().parent.parent.parent
    return here


def _build_flow_config(args: argparse.Namespace) -> tuple[FlowConfig, list[str], Path, Path]:
    if args.config is not None:
        cfg = load_config(args.config)
        workspace = args.workspace.resolve() if args.workspace else Path(cfg.workspace).resolve()
        if args.target:
            cfg.target = resolve_target(args.target)
        out_dir = args.out_dir.resolve() if args.out_dir else Path(cfg.out_dir).resolve()
        available_steps = [name for name, st in cfg.steps.items() if st.enabled]
        deps_map = {name: list(st.depends_on) for name, st in cfg.steps.items()}
    else:
        workspace = _default_workspace(args.workspace)
        target = resolve_target(args.target or "xc7z020")
        out_dir = (args.out_dir or Path(".fpga-flow")).resolve()
        steps = {
            name: StepConfig(
                name=name,
                tool=spec.name,
                enabled=True,
                args=list(spec.default_args),
                depends_on=list(spec.depends_on),
            )
            for name, spec in TOOLS.items()
        }
        cfg = FlowConfig(
            name="fpga-accel-pipeline",
            target=target,
            workspace=str(workspace),
            out_dir=str(out_dir),
            steps=steps,
        )
        available_steps = [name for name, spec in TOOLS.items() if spec.tier.startswith("new-")]
        deps_map = {name: list(spec.depends_on) for name, spec in TOOLS.items()}

    spec = SelectionSpec(
        profile=args.profile,
        select=parse_csv(args.select) or None,
        exclude=parse_csv(args.exclude) or None,
        from_ref=args.from_ref,
        to_ref=args.to_ref,
        with_deps=bool(args.with_deps),
    )
    selected = select_steps(available_steps, deps_map, spec)
    return cfg, selected, workspace, out_dir


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            ws = _default_workspace(args.workspace)
            locs = discover_all(ws)
            print(render_tool_list(locs, tag=args.tag, installed_only=args.installed_only, fmt=args.fmt))
            return 0

        if args.command == "doctor":
            ws = _default_workspace(args.workspace)
            locs = discover_all(ws)
            print(render_doctor(locs, ws.as_posix(), fmt=args.fmt))
            return 0

        if args.command == "setup":
            ws = _default_workspace(args.workspace)
            available_steps = list(TOOLS.keys())
            deps_map = {name: list(spec.depends_on) for name, spec in TOOLS.items()}
            sel_spec = SelectionSpec(
                profile=args.profile or ("full" if not args.select else None),
                select=parse_csv(args.select) or None,
                exclude=parse_csv(args.exclude) or None,
                from_ref=args.from_ref,
                to_ref=args.to_ref,
                with_deps=bool(args.with_deps),
            )
            selected = select_steps(available_steps, deps_map, sel_spec)
            lock_repos = None
            if not args.latest:
                lock_path = args.lock or find_default_lockfile()
                if lock_path is not None:
                    if not lock_path.is_file():
                        raise ValueError(f"Lockfile not found: {lock_path}")
                    lock_repos = load_lockfile(lock_path)
            res = run_setup(
                selected,
                workspace=ws,
                base_url=args.base_url,
                dry_run=bool(args.dry_run),
                shallow=not bool(args.full_history),
                lock_repos=lock_repos,
            )
            print(render_setup(res, fmt=args.fmt))
            return 1 if res["status"] == "fail" else 0

        if args.command == "lock":
            ws = _default_workspace(args.workspace)
            if args.check:
                lock_path = args.lock or find_default_lockfile() or args.out
                if not lock_path.is_file():
                    raise ValueError(f"Lockfile not found: {lock_path}")
                lock_repos = load_lockfile(lock_path)
                report = check_lockfile(ws, lock_repos)
                print(render_lock_report(report, fmt=args.fmt))
                return 1 if report["status"] == "fail" else 0
            payload, findings = generate_lockfile(ws, base_url=args.base_url)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            if args.fmt == "json":
                print(
                    json.dumps(
                        {
                            "out": args.out.as_posix(),
                            "locked": len(payload["repos"]),
                            "findings": findings,
                        },
                        indent=2,
                    )
                )
            else:
                print(f"Wrote {args.out} ({len(payload['repos'])} repos locked)")
                for f in findings:
                    print(f"  [{f['severity']}] {f['code']}: {f['message']}")
            return 0

        if args.command == "init":
            ws = _default_workspace(args.workspace)
            data = scaffold_config(
                profile=args.profile,
                target=args.target,
                workspace=ws.as_posix(),
                out_dir=args.out_dir,
                name=args.name,
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(f"Wrote {args.out} (profile={args.profile}, target={resolve_target(args.target)})")
            return 0

        if args.command in ("plan", "run"):
            cfg, selected, workspace, out_dir = _build_flow_config(args)
            is_dry = args.command == "plan" or bool(getattr(args, "dry_run", False))
            summary = run_pipeline(
                cfg,
                selected,
                workspace=workspace,
                out_dir=out_dir,
                dry_run=is_dry,
                continue_on_error=bool(getattr(args, "continue_on_error", False)),
                only_available=bool(args.only_available),
            )
            if args.command == "run" and getattr(args, "html", None):
                args.html.parent.mkdir(parents=True, exist_ok=True)
                args.html.write_text(render_html(summary), encoding="utf-8")
                summary["artifacts"].append(args.html.as_posix())
            print(render_summary(summary, fmt=args.fmt))
            if args.strict:
                if summary["status"] == "fail":
                    return 1
                if args.fail_on_warn and summary["status"] == "warn":
                    return 1
            return 0

        if args.command == "report":
            if not args.summary.exists():
                raise ValueError(f"Summary JSON not found: {args.summary}")
            summary = json.loads(args.summary.read_text(encoding="utf-8"))
            rendered = render_summary(summary, fmt=args.fmt)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(rendered, encoding="utf-8")
                print(f"Wrote {args.out}")
            else:
                print(rendered)
            return 0
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
