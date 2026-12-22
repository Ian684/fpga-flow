# Fault-V Real Verilog Cross-Check (`rst-audit` & `fsm-audit`)

Empirical run of standalone `Ian684` EDA tools against real Verilog files in `fault-v/final/design/`.

## Files Inspected

The `final/design/` sparse checkout contains:
- `mapped_top.v` (~3.8 MB gate-level netlist)
- `macros/model.v` (OpenRAM 2 KiB SRAM behavioral model, 116 lines)
- `macros/vendor/sky130_sram_2kbyte_1rw1r_32x512_8.v`
- `macros/blackbox.v` (SRAM blackbox stub)
- `verify/threshold_probe.v` (single-module probe instantiating `sky130_fd_sc_hd__buf_8` + 8 SRAM macros)
- `macros/primitives*.v` and `macros/sky130_fd_sc_hd*.v` (PDK standard-cell libraries)

## Verified Tool Results

| Target File | Tool & Command | Exit | Result | Observation |
| --- | --- | ---: | --- | --- |
| `macros/model.v` | `python -m fsm_audit check <file>` | 0 | **7 errors (`SEQ_BLOCKING`)** | Correctly flagged blocking `=` assignments inside `always @(posedge clk0)` (L54-58) and `always @(posedge clk1)` (L73-74). Expected for OpenRAM behavioral simulation models, but a valid strict-lint catch. |
| `macros/model.v` | `python -m rst_audit audit <file> --format text` | 0 | `PASS \| Modules: 1 \| Domains: none` | Parsed the module cleanly; no reset pins or reset domains present in the SRAM model. |
| `verify/threshold_probe.v` | `python -m rst_audit audit <file> --format text` | 0 | `PASS \| Modules: 0 \| Domains: none` | **Parser edge case found:** structural-only module with compact port list (`input clk,a,output y`) and macro instances (no `always` blocks) reported `Modules: 0`. |
| `macros/blackbox.v` | `python -m rst_audit audit <file> --format text` | 0 | `PASS \| Modules: 0 \| Domains: none` | Same structural/stub reporting (`Modules: 0`). |

## Follow-Up Findings & Local Run Commands

1. **Actionable improvement for `rst-audit`**: Update module counting/reporting so structural wrapper or blackbox modules without `always` blocks are reported honestly (e.g. `Modules: 1 (0 sequential)`) instead of `Modules: 0`.
2. **Additional checks to run locally**:
   - `python -m fsm_audit check <fault-v>/final/design/verify/threshold_probe.v`
   - `python -m cdc_audit audit <fault-v>/final/design/macros/model.v --format text`
   - `python -m rtl_prove atpg <fault-v>/final/design/verify/threshold_probe.v` (expected to hit structural instantiation / macro limits documented in `rtl-prove/README.md`)
