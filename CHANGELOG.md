# Changelog

All notable changes to `fpga-flow` will be documented in this file.

## [Unreleased]

### Added
- `Scope & Limitations` section in `README.md` clarifying offline bundled `examples/` runs vs. external Vivado/Yosys/OpenSTA report parsing and `fpga-bench` hardware calibration.
- `board/verify_fpga_flow_zu.py` end-to-end host & PYNQ-ZU PL bitstream verification runner.

### Verified
- `python -m fpga_flow doctor --workspace ..`: 31/31 standalone tools ready (18 new FPGA acceleration tools + 13 existing EDA tools).
- PYNQ-ZU (`192.168.3.1`) hardware smoke test via `board/verify_fpga_flow_zu.py` (`accelscope_zu.bit`): 512-beat BIST passed (`in_count=512`, `out_count=512`, `err_count=0`, `cycles=517`).

## [0.1.0] - 2026-12-22

### Added
- Modular, zero-dependency Python orchestrator composing 31 standalone FPGA acceleration, verification, PPA, and release tools.
- Profile-based selection, dependency DAG planning, reproducible `fpga-flow.lock.json`, offline bundle builder, and standalone HTML dashboard output.
