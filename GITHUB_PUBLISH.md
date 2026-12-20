# GitHub Publish Guide — FPGA Acceleration Suite (10 Tools + `fpga-flow`)

All 11 repositories live under `E:\codex\gemini\` and include:
- `pyproject.toml`, `LICENSE` (MIT), `.gitignore`, `.github/workflows/ci.yml`, `PLAN.md`, `README.md`
- `docs/images/banner.png` (`1280×400`, referenced in `README.md`)
- `docs/images/social-preview.png` (`1280×640`, upload in GitHub **Settings → General → Social preview**)
- Passing `unittest` suites + `compileall` clean

## 1. Repository Names, Descriptions & Topics

| # | Repo | Stage | Description | Topics |
| --- | --- | --- | --- | --- |
| 1 | `accel-roofline` | S0 (P0) | Zero-dependency FPGA Roofline & Amdahl feasibility analyzer with ASCII plots, target presets, and regression diffs. | `fpga`, `roofline`, `amdahl`, `dse`, `hardware-acceleration`, `pynq-z2`, `eda`, `python` |
| 2 | `bram-plan` | S1 (P0) | Zero-dependency FPGA on-chip BRAM/LUTRAM banking, line-buffer, and fragmentation planner with Verilog wrapper generation. | `fpga`, `bram`, `lutram`, `verilog`, `memory-banking`, `pynq-z2`, `eda`, `python` |
| 3 | `dma-budget` | S1 (P0) | Zero-dependency Host-FPGA AXI4 DMA burst, 4KB-split, ping-pong buffer, and overlap scheduler with Pareto sweeps. | `fpga`, `axi4`, `dma`, `pynq-z2`, `scheduling`, `hardware-acceleration`, `eda`, `python` |
| 4 | `axi-wrap` | S2 (P0) | Zero-dependency AXI4-Stream/DMA Verilog wrapper and PYNQ/C driver stub generator. | `fpga`, `axi4`, `axi-stream`, `verilog`, `pynq`, `rtl-generator`, `eda`, `python` |
| 5 | `tb-forge` | S4 (P1) | Zero-dependency FPGA boundary test-vector generator, golden diff, and functional/toggle coverage auditor. | `fpga`, `verilog`, `testbench`, `verification`, `coverage`, `fixed-point`, `eda`, `python` |
| 6 | `rst-audit` | S3 (P1) | Zero-dependency Verilog/SystemVerilog Reset Domain Crossing (RDC), polarity, and unreset register static auditor. | `fpga`, `verilog`, `rdc`, `reset`, `linter`, `rtl`, `eda`, `python` |
| 7 | `pwr-budget` | S5 (P1) | Zero-dependency Vivado power report and VCD/SAIF switching activity hotspot auditor and regression comparator. | `fpga`, `vivado`, `power-analysis`, `vcd`, `saif`, `ppa`, `eda`, `python` |
| 8 | `memmap-lint` | S2 (P2) | Zero-dependency multi-IP SoC memory map, alignment, IRQ, and C/Python/Device-Tree drift auditor. | `fpga`, `soc`, `memory-map`, `zynq`, `devicetree`, `csr`, `eda`, `python` |
| 9 | `fpga-bench` | S6 (P2) | Zero-dependency FPGA benchmark runner, numerical accuracy scorer, and Roofline/DMA calibration tool. | `fpga`, `benchmark`, `roofline`, `dma`, `pynq-z2`, `calibration`, `eda`, `python` |
| 10 | `bit-manifest` | S6 (P2) | Zero-dependency FPGA bitstream, HWH/XSA, CSR, and driver SHA-256 manifest bundler and compatibility verifier. | `fpga`, `bitstream`, `pynq`, `sha256`, `reproducibility`, `release-engineering`, `eda`, `python` |
| 11 | `fpga-flow` | Orchestrator | Flexible, modular, zero-dependency orchestrator composing 26 standalone FPGA acceleration, verification, PPA, and release tools. | `fpga`, `eda`, `orchestrator`, `hardware-acceleration`, `pynq-z2`, `pipeline`, `verilog`, `python` |
| 12 | `tcl-gen` | S5 (Impl) | Zero-dependency reproducible Vivado TCL, Yosys synthesis script, and Verilator Makefile generator. | `fpga`, `vivado`, `yosys`, `verilator`, `tcl`, `build-automation`, `eda`, `python` |
| 13 | `synth-diff` | S5 (PPA) | Zero-dependency FPGA PPA regression aggregator merging util-budget, sta-digest, and pwr-budget reports. | `fpga`, `ppa`, `regression`, `vivado`, `pareto`, `dashboard`, `eda`, `python` |
| 14 | `conv-tiler` | S1 (DSE) | Zero-dependency FPGA CNN Conv2D and GEMM tiling, dataflow (WS/OS/RS), and BRAM/DSP reuse planner. | `fpga`, `cnn`, `gemm`, `dataflow`, `tiling`, `pynq-z2`, `dse`, `python` |

## 2. One-Shot PowerShell Commands (with `gh` CLI)

```powershell
$repos = @(
  @{ name="accel-roofline"; desc="Zero-dependency FPGA Roofline & Amdahl feasibility analyzer with ASCII plots, target presets, and regression diffs."; topics="fpga,roofline,amdahl,dse,hardware-acceleration,pynq-z2,eda,python" },
  @{ name="bram-plan";      desc="Zero-dependency FPGA on-chip BRAM/LUTRAM banking, line-buffer, and fragmentation planner with Verilog wrapper generation."; topics="fpga,bram,lutram,verilog,memory-banking,pynq-z2,eda,python" },
  @{ name="dma-budget";     desc="Zero-dependency Host-FPGA AXI4 DMA burst, 4KB-split, ping-pong buffer, and overlap scheduler with Pareto sweeps."; topics="fpga,axi4,dma,pynq-z2,scheduling,hardware-acceleration,eda,python" },
  @{ name="axi-wrap";       desc="Zero-dependency AXI4-Stream/DMA Verilog wrapper and PYNQ/C driver stub generator."; topics="fpga,axi4,axi-stream,verilog,pynq,rtl-generator,eda,python" },
  @{ name="tb-forge";       desc="Zero-dependency FPGA boundary test-vector generator, golden diff, and functional/toggle coverage auditor."; topics="fpga,verilog,testbench,verification,coverage,fixed-point,eda,python" },
  @{ name="rst-audit";      desc="Zero-dependency Verilog/SystemVerilog Reset Domain Crossing (RDC), polarity, and unreset register static auditor."; topics="fpga,verilog,rdc,reset,linter,rtl,eda,python" },
  @{ name="pwr-budget";     desc="Zero-dependency Vivado power report and VCD/SAIF switching activity hotspot auditor and regression comparator."; topics="fpga,vivado,power-analysis,vcd,saif,ppa,eda,python" },
  @{ name="memmap-lint";    desc="Zero-dependency multi-IP SoC memory map, alignment, IRQ, and C/Python/Device-Tree drift auditor."; topics="fpga,soc,memory-map,zynq,devicetree,csr,eda,python" },
  @{ name="fpga-bench";     desc="Zero-dependency FPGA benchmark runner, numerical accuracy scorer, and Roofline/DMA calibration tool."; topics="fpga,benchmark,roofline,dma,pynq-z2,calibration,eda,python" },
  @{ name="bit-manifest";   desc="Zero-dependency FPGA bitstream, HWH/XSA, CSR, and driver SHA-256 manifest bundler and compatibility verifier."; topics="fpga,bitstream,pynq,sha256,reproducibility,release-engineering,eda,python" },
  @{ name="fpga-flow";      desc="Flexible, modular, zero-dependency orchestrator composing 10+ FPGA acceleration, verification, PPA, and release tools."; topics="fpga,eda,orchestrator,hardware-acceleration,pynq-z2,pipeline,verilog,python" }
)

foreach ($r in $repos) {
  $dir = "E:\codex\gemini\$($r.name)"
  Push-Location $dir
  if (-not (Test-Path ".git")) { git init -b main }
  git add .
  git commit -m "feat: initial release v0.1.0"
  gh repo create "Ian684/$($r.name)" --public --source . --remote origin --push --description $r.desc
  gh repo edit "Ian684/$($r.name)" --add-topic $r.topics
  Pop-Location
}
```

> **Social Preview Upload:** GitHub API does not expose a REST endpoint for uploading custom social preview images — open each repo's `https://github.com/Ian684/<repo>/settings` and upload `E:\codex\gemini\<repo>\docs\images\social-preview.png` (`1280×640`).
