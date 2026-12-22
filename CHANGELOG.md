# Changelog

All notable changes to `fpga-flow` will be documented in this file.

## [Unreleased]

### Added
- `Scope & Limitations` section in `README.md` clarifying offline bundled `examples/` runs vs. external Vivado/Yosys/OpenSTA report parsing and `fpga-bench` hardware calibration.

### Verified
- `python -m fpga_flow doctor --workspace ..`: 31/31 standalone tools ready (18 new FPGA acceleration tools + 13 existing EDA tools).

## [0.1.0] - 2026-12-22

### Added
- Modular, zero-dependency Python orchestrator composing 31 standalone FPGA acceleration, verification, PPA, and release tools.
- Profile-based selection, dependency DAG planning, reproducible `fpga-flow.lock.json`, offline bundle builder, and standalone HTML dashboard output.
