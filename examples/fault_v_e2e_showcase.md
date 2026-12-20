# Fault-V End-to-End Case Study (`PYNQ-Z2` / `xc7z020`)

This showcase walks the Fault-V quantized INT8/INT4 CNN workload through all 7 stages of the **31-tool** standalone FPGA acceleration suite orchestrated by `fpga-flow`:

```mermaid
flowchart LR
  S0["S0: accel-roofline"] --> S1["S1: conv-tiler · bitwidth-opt · fxp-forge\nbram-plan · dma-budget · ddr-arbiter"]
  S1 --> S2["S2: systolic-gen · axi-wrap · csrforge\nmemmap-lint · rtl-link · clk-plan"]
  S2 --> S3["S3: rst-audit · cdc-audit · fsm-audit\nsdc-lint · pinconflict"]
  S3 --> S4["S4: tb-forge · rv-pipe · rtl-prove · wave-assert"]
  S4 --> S5["S5: tcl-gen · util-budget · sta-digest\npipe-cut · pwr-budget · synth-diff"]
  S5 --> S6["S6: ila-digest · fpga-bench · bit-manifest"]
```

## Run the Entire Showcase

```sh
cd fpga-flow
python -m fpga_flow run --profile with-existing --workspace .. --target pynq-z2 --html .fpga-flow/fault_v_all31.html
```

## Run Only the AI / Accelerator Core Flow

```sh
python -m fpga_flow run \
  --select 'accel-roofline,conv-tiler,bitwidth-opt,bram-plan,dma-budget,ddr-arbiter,systolic-gen,axi-wrap,tcl-gen,synth-diff,ila-digest,fpga-bench,bit-manifest' \
  --workspace .. --target pynq-z2 --html .fpga-flow/fault_v_core.html
```

## Stage-by-Stage Artifacts Generated

1. **S1 (`conv-tiler` + `bitwidth-opt`):** Selects optimal `(Tm, Tn, Tr, Tc, WS/OS/RS)` tile sizes for `xc7z020` (`DSP=220, BRAM36=140`) and allocates per-layer INT4/INT8/INT16 precision.
2. **S2 (`systolic-gen` + `axi-wrap`):** Emits synthesizable `fault_v_dot4_8x8_pe.v`, `fault_v_dot4_8x8_array.v`, `tb_fault_v_dot4_8x8_array.v`, plus AXI4-Lite/AXIS shells and PYNQ/C driver stubs.
3. **S4 (`tb-forge`):** Generates deterministic corner-case `$readmemh` `.hex` vectors and testbench skeletons.
4. **S5 (`tcl-gen` + `pipe-cut` + `synth-diff`):** Generates reproducible Vivado `build.tcl`, Yosys `.ys`, and Verilator `Makefile`, diagnoses critical paths for Fmax cuts, and aggregates cross-version PPA regressions.
5. **S6 (`ila-digest` + `fpga-bench` + `bit-manifest`):** Decodes on-board ILA AXI4-Stream CSV captures, calibrates Roofline/DMA error vs measured latency, and seals `.bit` + `.hwh` + CSR + XDC + driver with SHA-256.
