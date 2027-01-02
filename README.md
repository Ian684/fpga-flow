<!-- banner:start -->
<p align="center"><img src="docs/images/banner.png" alt="fpga-flow" width="100%"></p>
<!-- banner:end -->

# fpga-flow

`fpga-flow` is a flexible, zero-dependency Python **interface & orchestrator** that keeps every tool as an **independent standalone repository** and lets you compose **any subset** of all **31 tools**: 18 FPGA acceleration & implementation-closure tools plus 13 existing `Ian684` EDA tools.

Each tool runs in its own subprocess with only the Python standard library (Python 3.10+) — `fpga-flow` never modifies or absorbs the standalone repos.

---

## Quick Start

### Option 1: Use a single standalone tool (no `fpga-flow` needed)

```sh
git clone https://github.com/Ian684/accel-roofline.git
cd accel-roofline

# Run directly with zero dependencies
python -m accel_roofline analyze examples/dot4_cnn_workload.json --target pynq-z2

# Or install as a CLI command
pip install .
accel-roofline analyze examples/dot4_cnn_workload.json --target pynq-z2 --format md
```

> **Note:** `pinconflict` is a single-file script — run it via `python pinconflict.py examples/clean.xdc --format json`.

### Option 2: Use `fpga-flow setup` to fetch any subset

`fpga-flow` auto-discovers sibling repos in `--workspace` (default: parent directory of `fpga-flow`) and executables on `PATH`.

```sh
mkdir fpga-suite && cd fpga-suite
git clone https://github.com/Ian684/fpga-flow.git
cd fpga-flow

# Preview what would be cloned
python -m fpga_flow setup --profile p0-core --dry-run

# Clone the 4 P0 core tools (or --profile full for all 18 new, --profile with-existing for all 31)
# Automatically pins commits from fpga-flow.lock.json when present; add --latest to track branch HEAD
python -m fpga_flow setup --profile p0-core

# Clone only specific tools + their upstream dependencies
python -m fpga_flow setup --select axi-wrap --with-deps

# Verify local availability and lockfile commit alignment
python -m fpga_flow doctor
python -m fpga_flow lock --check
```

### Reproducible Lockfile & Offline Bundles

`fpga-flow.lock.json` pins the tested commit SHA for each standalone repo while keeping every tool decoupled:

```sh
# Regenerate fpga-flow.lock.json from sibling git repos in --workspace
python -m fpga_flow lock --workspace .. --out fpga-flow.lock.json

# Verify local workspace commits match the lockfile
python -m fpga_flow lock --check --workspace ..

# Build a self-contained offline zip bundle for a profile (used by Release Bundles CI)
python scripts/build_bundle.py --profile p0-core --workspace .. --out dist/fpga-flow-p0-core.zip
```

### Option 3: One-shot batch clone scripts

#### PowerShell (Windows)

```powershell
mkdir fpga-suite; cd fpga-suite
$tools = @(
  "fpga-flow",
  # 18 FPGA acceleration & implementation-closure tools
  "accel-roofline","conv-tiler","bitwidth-opt","bram-plan","dma-budget","ddr-arbiter",
  "systolic-gen","axi-wrap","memmap-lint",
  "tb-forge","rst-audit","tcl-gen","pipe-cut","pwr-budget","synth-diff",
  "ila-digest","fpga-bench","bit-manifest",
  # 13 existing EDA tools (remove any you don't need)
  "fxp-forge","csrforge","rtl-link","clk-plan",
  "fsm-audit","cdc-audit","sdc-lint","pinconflict",
  "rv-pipe","rtl-prove","wave-assert","util-budget","sta-digest"
)
foreach ($t in $tools) {
  if (-not (Test-Path $t)) { git clone --depth 1 "https://github.com/Ian684/$t.git" }
}
```

#### Bash (Linux / macOS)

```sh
mkdir -p fpga-suite && cd fpga-suite
for t in \
  fpga-flow \
  accel-roofline conv-tiler bitwidth-opt bram-plan dma-budget ddr-arbiter \
  systolic-gen axi-wrap memmap-lint \
  tb-forge rst-audit tcl-gen pipe-cut pwr-budget synth-diff \
  ila-digest fpga-bench bit-manifest \
  fxp-forge csrforge rtl-link clk-plan \
  fsm-audit cdc-audit sdc-lint pinconflict \
  rv-pipe rtl-prove wave-assert util-budget sta-digest
do
  [ -d "$t" ] || git clone --depth 1 "https://github.com/Ian684/$t.git"
done
```

---

## Running Pipelines with `fpga-flow`

```sh
cd fpga-flow

# 1. Inspect local workspace & availability
python -m fpga_flow doctor --workspace ..
python -m fpga_flow list --workspace .. --tag p0

# 2. Run a built-in profile
python -m fpga_flow run --profile p0-core --workspace .. --target pynq-z2
python -m fpga_flow run --profile full --workspace .. --target pynq-z2 --html .fpga-flow/report.html
python -m fpga_flow run --profile with-existing --workspace .. --target pynq-z2 --html .fpga-flow/report_all23.html

# 3. Mix & match tools, profiles, or @tags (pulling upstream deps automatically)
python -m fpga_flow plan --select 'accel-roofline,dma-budget,@ppa' --with-deps
python -m fpga_flow run --select 'accel-roofline,dma-budget,@ppa' --with-deps --only-available

# 4. Run a contiguous stage slice or exclude specific tools
python -m fpga_flow run --from 0 --to 2 --exclude memmap-lint --only-available
```

> **Windows PowerShell tip:** Always quote arguments containing `@tag` (e.g. `--select 'accel-roofline,@ppa'`) so PowerShell does not interpret `@ppa` as array splatting.

### Selection Flags

| Flag | Example | Purpose |
| --- | --- | --- |
| `--profile` | `p0-core`, `dse`, `ppa`, `release`, `full`, `with-existing` | Named preset combinations |
| `--select` | `'accel-roofline,dma-budget,@audit'` | Pick exact tools, profiles, or `@tags` |
| `--exclude` | `'bit-manifest,@existing'` | Drop specific tools or tags |
| `--from` / `--to` | `--from 1 --to 5` or `--from bram-plan` | Run any contiguous stage/tool slice |
| `--with-deps` | `--select axi-wrap --with-deps` | Auto-include upstream DAG dependencies |
| `--only-available` | `--profile with-existing --only-available` | Skip missing repos cleanly |
| `--dry-run` / `plan` | `plan --profile full` | Preview resolved DAG & exact commands |
| `--continue-on-error` | `--continue-on-error` | Keep executing remaining steps after failure |
| `--html` | `--html .fpga-flow/report.html` | Write standalone dark-theme HTML dashboard |
| `--strict` / `--fail-on-warn` | `--strict --fail-on-warn` | CI-friendly non-zero exit on failures/warnings |

### Built-in Profiles

| Profile | Included Tools |
| --- | --- |
| `p0-core` | `accel-roofline`, `bram-plan`, `dma-budget`, `axi-wrap` |
| `dse` | `accel-roofline`, `conv-tiler`, `bitwidth-opt`, `bram-plan`, `dma-budget`, `ddr-arbiter` |
| `rtl-audit` | `rst-audit`, `fsm-audit`, `cdc-audit`, `sdc-lint`, `memmap-lint` |
| `verify` | `tb-forge`, `rtl-prove`, `wave-assert`, `rv-pipe` |
| `ppa` | `tcl-gen`, `util-budget`, `sta-digest`, `pipe-cut`, `pwr-budget`, `synth-diff` |
| `release` | `memmap-lint`, `ila-digest`, `fpga-bench`, `bit-manifest` |
| `full` | All 18 new FPGA acceleration & closure tools |
| `with-existing` | All 31 tools (18 new + 13 existing EDA repos) |

---

## Using `fpga-flow` on Your Own FPGA Project

By default, running without `--config` runs each tool's bundled `examples/`. To point the pipeline at your own RTL, constraints, Vivado/Yosys reports, or workloads:

```sh
cd fpga-flow
python -m fpga_flow init --profile p0-core --target xc7z020 --out my_project.json
```

Edit `my_project.json` to enable/disable steps and update `args` to your project files (variables `${workspace}`, `${target}`, `${out_dir}`, and `${step.<name>.json}` are supported):

```json
{
  "rst-audit": {
    "tool": "rst-audit",
    "enabled": true,
    "args": ["audit", "D:/my_fpga/rtl/top.v", "--format", "json", "--strict"],
    "depends_on": []
  }
}
```

Then run:

```sh
python -m fpga_flow run --config my_project.json --html .fpga-flow/report.html --format md
```

---

## Recommended End-to-End Workflow

1. **Feasibility:** `accel-roofline` — classify compute- vs memory-bound and Amdahl speedup ceiling.
2. **Quantization & Memory/DMA DSE:** `fxp-forge` → `bram-plan` → `dma-budget`.
3. **Interfaces & SoC Integration:** `axi-wrap` (Verilog shells + PYNQ/C driver stubs) → `csrforge` / `memmap-lint` / `rtl-link` / `clk-plan`.
4. **Static Audit:** `rst-audit`, `cdc-audit`, `fsm-audit`, `sdc-lint`, `pinconflict`.
5. **Verification:** `tb-forge`, `wave-assert`, `rtl-prove`, `rv-pipe`.
6. **Implementation & PPA Trio:** `util-budget` (area) + `sta-digest` (timing) + `pwr-budget` (power/SAIF/VCD).
7. **Board Calibration & Release:** `fpga-bench` (measure & calibrate Roofline/DMA) → `bit-manifest` (bind `.bit`/`.hwh`/CSR/driver with SHA-256).

---

## All 31 Integrated Standalone Tools

See also the [Fault-V End-to-End Showcase](examples/fault_v_e2e_showcase.md) and the [Fault-V Real Verilog Cross-Check](examples/fault_v_real_rtl_audit.md).

| Stage | Tool | Category | Purpose |
| --- | --- | --- | --- |
| S0 | [accel-roofline](https://github.com/Ian684/accel-roofline) | new-p0 | Roofline & Amdahl feasibility analyzer |
| S1 | [conv-tiler](https://github.com/Ian684/conv-tiler) | new-ext | CNN Conv2D / GEMM loop-tiling & WS/OS/RS dataflow planner |
| S1 | [bitwidth-opt](https://github.com/Ian684/bitwidth-opt) | new-ext | Multi-layer mixed-precision (INT4/INT8/INT16) allocator |
| S1 | [bram-plan](https://github.com/Ian684/bram-plan) | new-p0 | BRAM/LUTRAM banking, line-buffer & fragmentation planner |
| S1 | [dma-budget](https://github.com/Ian684/dma-budget) | new-p0 | AXI4 DMA burst, 4KB-split, ping-pong & overlap scheduler |
| S1 | [ddr-arbiter](https://github.com/Ian684/ddr-arbiter) | new-ext | Multi-master DDR3/HP-port contention & QoS simulator |
| S1 | [fxp-forge](https://github.com/Ian684/fxp-forge) | existing | Fixed-point (Qm.n) quantization analyzer & LUT generator |
| S2 | [systolic-gen](https://github.com/Ian684/systolic-gen) | new-ext | Parameterized INT4/INT8/INT16 systolic array Verilog generator |
| S2 | [axi-wrap](https://github.com/Ian684/axi-wrap) | new-p0 | AXI4-Stream/DMA Verilog wrappers & PYNQ/C driver stubs |
| S2 | [memmap-lint](https://github.com/Ian684/memmap-lint) | new-p2 | SoC memory map, alignment, IRQ & C/Py/DTS drift auditor |
| S2 | [csrforge](https://github.com/Ian684/csrforge) | existing | CSR register map validator & bus/driver generator |
| S2 | [rtl-link](https://github.com/Ian684/rtl-link) | existing | Multi-file Verilog hierarchy linker & port-width auditor |
| S2 | [clk-plan](https://github.com/Ian684/clk-plan) | existing | PLL/MMCM multi-output clock & divider solver |
| S3 | [rst-audit](https://github.com/Ian684/rst-audit) | new-p1 | Reset Domain Crossing (RDC), polarity & init auditor |
| S3 | [fsm-audit](https://github.com/Ian684/fsm-audit) | existing | Verilog synthesis linter & FSM auditor |
| S3 | [cdc-audit](https://github.com/Ian684/cdc-audit) | existing | Clock Domain Crossing (CDC) static auditor |
| S3 | [sdc-lint](https://github.com/Ian684/sdc-lint) | existing | SDC/XDC timing constraint checker |
| S3 | [pinconflict](https://github.com/Ian684/pinconflict) | existing | XDC pin collision & I/O standard conflict checker |
| S4 | [tb-forge](https://github.com/Ian684/tb-forge) | new-p1 | Boundary test-vector generator, golden diff & coverage |
| S4 | [rv-pipe](https://github.com/Ian684/rv-pipe) | existing | RV32IM assembler, Golden ISS & 5-stage pipeline sim |
| S4 | [rtl-prove](https://github.com/Ian684/rtl-prove) | existing | Verilog equivalence (CEC), BMC & ATPG engine |
| S4 | [wave-assert](https://github.com/Ian684/wave-assert) | existing | Offline VCD temporal assertion & protocol verifier |
| S5 | [tcl-gen](https://github.com/Ian684/tcl-gen) | new-ext | Vivado TCL, Yosys .ys & Verilator Makefile generator |
| S5 | [pipe-cut](https://github.com/Ian684/pipe-cut) | new-ext | Critical-path pipeline cut & Fmax optimization advisor |
| S5 | [pwr-budget](https://github.com/Ian684/pwr-budget) | new-p1 | Vivado power & SAIF/VCD activity hotspot auditor |
| S5 | [util-budget](https://github.com/Ian684/util-budget) | existing | Vivado & Yosys resource utilization budget auditor |
| S5 | [sta-digest](https://github.com/Ian684/sta-digest) | existing | OpenSTA & Vivado timing report summarizer |
| S5 | [synth-diff](https://github.com/Ian684/synth-diff) | new-ext | PPA regression aggregator & Pareto trend dashboard |
| S6 | [ila-digest](https://github.com/Ian684/ila-digest) | new-ext | Vivado ILA CSV AXI4-Stream decoder & deadlock detector |
| S6 | [fpga-bench](https://github.com/Ian684/fpga-bench) | new-p2 | Benchmark runner & Roofline/DMA calibration tool |
| S6 | [bit-manifest](https://github.com/Ian684/bit-manifest) | new-p2 | `.bit`/`.hwh`/CSR/driver SHA-256 manifest & verifier |

---

## Outputs, Targets & Exit Codes

- **Formats:** `--format text|json|md|html` (re-render any saved summary via `python -m fpga_flow report summary.json --format html --out report.html`).
- **Artifacts written by `run`:**
  - `.fpga-flow/summary.json` (unified `schema_version: "1.0"` envelope)
  - `.fpga-flow/steps/<step>.json` (normalized per-step output)
  - Optional standalone HTML dashboard via `--html`
- **Target presets:** `xc7z020` / `pynq-z2` (`LUT=53200, FF=106400, BRAM=140, DSP=220, IO=200`), `xc7a35t` / `arty-a7-35t`, `xc7a100t` / `arty-a7-100t`, `ice40up5k`, `ecp5-85f`.
- **Exit codes:**
  - `0` — pass (or non-strict mode)
  - `1` — parse/input error, or `--strict` failure (or warning with `--fail-on-warn`)
  - `2` — regression or integrity/contract mismatch in standalone `compare` / `diff` / `verify --strict`

## Scope & Limitations

- **Offline orchestration vs. external EDA**: Without `--config`, `fpga-flow` runs each standalone tool's bundled `examples/` to verify the pipeline contract. Steps that parse implementation reports (`util-budget`, `sta-digest`, `pwr-budget`, `ila-digest`) require real outputs exported from Vivado, Yosys, or OpenSTA to audit your own design.
- **Lightweight static & formal engines**: Standalone Python checkers (`rst-audit`, `cdc-audit`, `fsm-audit`, `rtl-prove`) intentionally target zero-dependency, fast CI checks and bounded RTL subsets; they complement rather than replace full vendor sign-off flows.
- **Cross-verification**: Use `fpga-bench` with real on-board latency measurements to calibrate Roofline/DMA model error against hardware runs.
- **Board bring-up record (2027-01-02)**: Connected to both PYNQ-Z2 and TUL PYNQ-ZU RevB through Jupyter and identified their runtimes. The 13-test Python suite passed on the ZU host (ARM64, Python 3.10.4, PYNQ 3.0.1). The Z2 image reports Python 3.6.5 / PYNQ 2.5, below this package's Python 3.10 minimum, so the suite was not run there.
- **PL validation status**: No repository bitstream was loaded onto either board. This repository does not include a `.bit`/`.hwh` design artifact, so the ZU result is host-side software validation, not FPGA fabric validation; the Z2 has not had the suite run on its current image.

## On-Board Verification (PYNQ-ZU)

`board/verify_fpga_flow_zu.py` runs both a host-side workspace check (`--host-only`) and an end-to-end PL overlay smoke test on **PYNQ-ZU (`192.168.3.1`)**:

- **Host check (`verify_fpga_flow_zu.py --host-only`):** `exit_code: 0`
- **Bitstream:** `/home/xilinx/jupyter_notebooks/accelscope_verify/accelscope_zu.bit`
- **Detected IPs:** `["accelscope_axi_lite", "zynq_ultra_ps_e"]`
- **512-beat hardware BIST:** `in_count = 512`, `out_count = 512`, `err_count = 0`, `cycles = 517`, `pass: true`

## Development

Requires Python 3.10 or later; zero third-party dependencies.

```sh
python -m unittest discover -s tests -v
python -m compileall -q fpga_flow tests
```

## License

Copyright © 2026 Ian684. Licensed under the MIT License; see [LICENSE](LICENSE).
