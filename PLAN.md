# fpga-flow PLAN

Flexible, zero-dependency orchestrator uniting the 10 FPGA acceleration tools and optional hooks for existing `Ian684` EDA tools.

## Goals
- Select any subset of tools via `--profile`, `--select`, `--exclude`, `--from`, `--to`, or per-step `enabled` flags in JSON config.
- Resolve DAG dependencies deterministically without external libraries.
- Support dry-run planning, continue-on-error, sibling repo auto-discovery, and unified JSON (`schema_version: "1.0"`), Markdown, text, and standalone HTML reports.
- Work cleanly on Windows, Linux, and macOS with Python 3.10+.
