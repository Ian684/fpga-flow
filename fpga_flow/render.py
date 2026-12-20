"""Render text, Markdown, JSON, and standalone HTML reports for fpga-flow."""

from __future__ import annotations

import html
import json
from typing import Any

from .registry import PROFILES, STAGES, TOOLS
from .runner import ToolLocation

VALID_FORMATS = ("text", "json", "md", "html")


def render_tool_list(
    locations: dict[str, ToolLocation],
    *,
    tag: str | None = None,
    installed_only: bool = False,
    fmt: str = "text",
) -> str:
    items = []
    for name, loc in locations.items():
        if tag and tag.lower() not in loc.spec.tags and loc.spec.tier != tag.lower():
            continue
        if installed_only and not loc.available:
            continue
        items.append(loc)

    if fmt == "json":
        payload = {
            "schema_version": "1.0",
            "tool": "fpga-flow",
            "command": "list",
            "status": "pass",
            "target": "all",
            "inputs": {"tag": tag, "installed_only": installed_only},
            "metrics": {
                "total": len(items),
                "available": sum(1 for l in items if l.available),
            },
            "findings": [],
            "artifacts": [],
            "tools": [
                {
                    "name": l.spec.name,
                    "package": l.spec.package,
                    "stage": l.spec.stage,
                    "stage_name": STAGES.get(l.spec.stage, "Custom"),
                    "tier": l.spec.tier,
                    "available": l.available,
                    "mode": l.mode,
                    "tags": list(l.spec.tags),
                    "description": l.spec.description,
                }
                for l in items
            ],
            "profiles": PROFILES,
        }
        return json.dumps(payload, indent=2)

    if fmt == "md":
        lines = [
            "| Stage | Tool | Tier | Status | Tags | Description |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for l in items:
            st = "ready" if l.available else "missing"
            lines.append(
                f"| S{l.spec.stage} | `{l.spec.name}` | {l.spec.tier} | {st} | {', '.join(l.spec.tags)} | {l.spec.description} |"
            )
        return "\n".join(lines)

    lines = [
        f"fpga-flow Tool Registry ({sum(1 for l in items if l.available)}/{len(items)} available)",
        "-" * 78,
    ]
    for l in items:
        badge = "[OK]  " if l.available else "[MISS]"
        lines.append(f"  S{l.spec.stage} {badge} {l.spec.name:<16} {l.spec.tier:<8} {l.spec.description}")
    lines.append("")
    lines.append("Profiles: " + ", ".join(f"{k} ({len(v)})" for k, v in PROFILES.items() if k != "custom"))
    return "\n".join(lines)


def render_doctor(locations: dict[str, ToolLocation], workspace: str, *, fmt: str = "text") -> str:
    new_locs = [l for l in locations.values() if l.spec.tier.startswith("new-")]
    ext_locs = [l for l in locations.values() if l.spec.tier == "existing"]
    new_ok = sum(1 for l in new_locs if l.available)
    ext_ok = sum(1 for l in ext_locs if l.available)
    status = "pass" if new_ok == len(new_locs) else ("warn" if new_ok > 0 else "fail")

    if fmt == "json":
        findings = [
            {
                "severity": "WARNING" if l.spec.tier == "existing" else "ERROR",
                "code": "TOOL_MISSING",
                "message": f"{l.spec.name} not found in {workspace} or PATH",
                "location": l.spec.name,
            }
            for l in locations.values()
            if not l.available
        ]
        return json.dumps(
            {
                "schema_version": "1.0",
                "tool": "fpga-flow",
                "command": "doctor",
                "status": status,
                "target": "workspace",
                "inputs": {"workspace": workspace},
                "metrics": {
                    "new_ready": new_ok,
                    "new_total": len(new_locs),
                    "existing_ready": ext_ok,
                    "existing_total": len(ext_locs),
                },
                "findings": findings,
                "artifacts": [],
            },
            indent=2,
        )

    if fmt == "md":
        lines = [
            f"### fpga-flow Doctor — `{workspace}`",
            f"- New suite tools: **{new_ok}/{len(new_locs)}** ready",
            f"- Existing EDA hooks: **{ext_ok}/{len(ext_locs)}** ready",
            "",
            "| Tool | Tier | Mode | Path |",
            "| --- | --- | --- | --- |",
        ]
        for l in locations.values():
            p = str(l.repo_dir or l.executable or "-")
            lines.append(f"| `{l.spec.name}` | {l.spec.tier} | {l.mode} | `{p}` |")
        return "\n".join(lines)

    lines = [
        f"fpga-flow doctor  [workspace: {workspace}]",
        f"  New FPGA Acceleration Suite : {new_ok}/{len(new_locs)} ready",
        f"  Existing Ian684 EDA Hooks   : {ext_ok}/{len(ext_locs)} ready",
        "-" * 74,
    ]
    for l in locations.values():
        tag = "[OK]  " if l.available else "[MISS]"
        loc_info = l.mode if l.available else "not found"
        lines.append(f"  {tag} S{l.spec.stage}  {l.spec.name:<16} {l.spec.tier:<8} ({loc_info})")
    return "\n".join(lines)


def render_summary(summary: dict[str, Any], *, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(summary, indent=2)
    if fmt == "html":
        return render_html(summary)

    m = summary["metrics"]
    steps = summary.get("steps", [])
    mode = summary.get("command", "run").upper()

    if fmt == "md":
        lines = [
            f"# fpga-flow {mode} — `{summary.get('target', 'xc7z020')}`",
            "",
            f"- **Status:** `{summary['status'].upper()}`",
            f"- **Steps:** {m['pass']} pass · {m['warn']} warn · {m['fail']} fail · {m['skipped']} skipped · {m['dry_run']} dry-run",
            f"- **Total duration:** {m.get('total_duration_ms', 0.0):.1f} ms",
            "",
            "| Stage | Step | Status | Exit | Duration (ms) | Findings |",
            "| --- | --- | --- | ---: | ---: | ---: |",
        ]
        for s in steps:
            lines.append(
                f"| S{s['stage']} | `{s['name']}` | `{s['status'].upper()}` | {s['exit_code']} | {s['duration_ms']:.1f} | {len(s.get('findings', []))} |"
            )
        return "\n".join(lines)

    header = (
        f"fpga-flow {mode} [{summary.get('target', 'xc7z020')}] — "
        f"Status: {summary['status'].upper()} "
        f"({m['pass']} pass, {m['warn']} warn, {m['fail']} fail, {m['skipped']} skip, {m['dry_run']} dry)"
    )
    lines = [header, "-" * max(76, len(header))]
    for s in steps:
        st = s["status"].upper().ljust(7)
        dur = f"{s['duration_ms']:7.1f} ms"
        f_cnt = len(s.get("findings", []))
        lines.append(f"  S{s['stage']} [{st}] {s['name']:<16} rc={s['exit_code']}  {dur}  findings={f_cnt}")
        if s["status"] == "dry-run":
            cmd_preview = " ".join(s["command"])
            lines.append(f"       $ {cmd_preview}")
    lines.append("-" * max(76, len(header)))
    lines.append(f"Total time: {m.get('total_duration_ms', 0.0):.1f} ms")
    return "\n".join(lines)


def render_html(summary: dict[str, Any]) -> str:
    m = summary["metrics"]
    steps = summary.get("steps", [])
    rows_html = []
    badge_colors = {
        "pass": "#2ea043",
        "warn": "#d29922",
        "fail": "#f85149",
        "skipped": "#8b949e",
        "dry-run": "#58a6ff",
    }
    for s in steps:
        st = s["status"]
        color = badge_colors.get(st, "#8b949e")
        stage_label = f"S{s['stage']} · {html.escape(STAGES.get(s['stage'], 'Custom'))}"
        f_count = len(s.get("findings", []))
        metrics_json = html.escape(json.dumps(s.get("metrics", {}), ensure_ascii=False))
        rows_html.append(
            f"<tr>"
            f"<td>{stage_label}</td>"
            f"<td><code>{html.escape(s['name'])}</code></td>"
            f"<td><span class='badge' style='background:{color}22;color:{color};border:1px solid {color}'>{html.escape(st.upper())}</span></td>"
            f"<td>{s['duration_ms']:.1f} ms</td>"
            f"<td>{f_count}</td>"
            f"<td class='mono'>{metrics_json[:120]}</td>"
            f"</tr>"
        )

    findings_html = []
    for f in summary.get("findings", [])[:60]:
        sev = str(f.get("severity", "INFO")).upper()
        scol = "#f85149" if sev == "ERROR" else ("#d29922" if sev == "WARNING" else "#58a6ff")
        findings_html.append(
            f"<li><span style='color:{scol};font-weight:600'>[{html.escape(sev)}]</span> "
            f"<code>{html.escape(str(f.get('tool', '')))}</code> "
            f"<strong>{html.escape(str(f.get('code', '')))}</strong>: "
            f"{html.escape(str(f.get('message', '')))}</li>"
        )

    title = html.escape(f"fpga-flow report — {summary.get('inputs', {}).get('pipeline_name', 'pipeline')}")
    overall_color = badge_colors.get(summary.get("status", "pass"), "#8b949e")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ background:#0d1117; color:#e6edf3; font-family:ui-sans-serif,system-ui,-apple-system,sans-serif; margin:0; padding:32px; }}
  .wrap {{ max-width:1180px; margin:0 auto; }}
  h1 {{ margin:0 0 8px 0; font-size:28px; }}
  .sub {{ color:#8b949e; margin-bottom:24px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:24px; }}
  .card {{ background:#161b22; border:1px solid #30363d; border-radius:10px; padding:14px 18px; }}
  .card .k {{ color:#8b949e; font-size:12px; text-transform:uppercase; letter-spacing:.05em; }}
  .card .v {{ font-size:26px; font-weight:700; margin-top:4px; }}
  table {{ width:100%; border-collapse:collapse; background:#161b22; border:1px solid #30363d; border-radius:10px; overflow:hidden; }}
  th, td {{ padding:11px 14px; border-bottom:1px solid #21262d; text-align:left; font-size:14px; }}
  th {{ color:#8b949e; background:#12171e; font-weight:600; }}
  .badge {{ padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700; }}
  code, .mono {{ font-family:ui-monospace,SFMono-Regular,Consolas,monospace; font-size:12px; }}
  .mono {{ color:#8b949e; max-width:340px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  ul {{ background:#161b22; border:1px solid #30363d; border-radius:10px; padding:16px 28px; line-height:1.65; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>fpga-flow Dashboard</h1>
  <div class="sub">Target: <code>{html.escape(str(summary.get('target', 'xc7z020')))}</code> · Mode: <code>{html.escape(str(summary.get('command', 'run')))}</code> · Total time: {m.get('total_duration_ms', 0.0):.1f} ms</div>
  <div class="cards">
    <div class="card"><div class="k">Status</div><div class="v" style="color:{overall_color}">{html.escape(summary['status'].upper())}</div></div>
    <div class="card"><div class="k">Passed</div><div class="v" style="color:#2ea043">{m['pass']}</div></div>
    <div class="card"><div class="k">Warnings</div><div class="v" style="color:#d29922">{m['warn']}</div></div>
    <div class="card"><div class="k">Failed</div><div class="v" style="color:#f85149">{m['fail']}</div></div>
    <div class="card"><div class="k">Skipped</div><div class="v" style="color:#8b949e">{m['skipped']}</div></div>
  </div>
  <h2>Pipeline Steps</h2>
  <table>
    <thead><tr><th>Stage</th><th>Step</th><th>Status</th><th>Duration</th><th>Findings</th><th>Key Metrics</th></tr></thead>
    <tbody>{"".join(rows_html)}</tbody>
  </table>
  <h2>Findings</h2>
  <ul>{"".join(findings_html) if findings_html else "<li>No findings reported.</li>"}</ul>
</div>
</body>
</html>
"""
