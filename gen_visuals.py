"""Generate matching 1280x640 social-preview.png and 1280x400 banner.png for all 11 repos."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\codex\gemini")

REPOS = [
    ("accel-roofline", "Zero-dependency FPGA Roofline & Amdahl feasibility analyzer with ASCII plots and target presets.", "#38bdf8", "Python · zero dependencies · FPGA Roofline / DSE", "$ python -m accel_roofline analyze examples/dot4_cnn_workload.json --target pynq-z2", ["Roofline [xc7z020 | 100 MHz] - BOUND: COMPUTE-BOUND", "  OI: 36.0 OPs/byte  |  Peak: 44.0 GOPS  |  BW: 3.20 GB/s", "  Theoretical speedup (Amdahl): 5.84x   [PASS]"]),
    ("bram-plan", "Zero-dependency FPGA on-chip BRAM/LUTRAM banking, line-buffer, and fragmentation planner.", "#4ade80", "Python · zero dependencies · FPGA Memory / BRAM", "$ python -m bram_plan plan examples/conv_linebuf.json --target pynq-z2", ["BRAM Plan [xc7z020] - PASS | 10.0 / 140 BRAM36 (7.1%)", "  ifm_linebuf   32x2048  banks=4  BRAM36  eff=90.3%  no", "  weight_cache  64x2048  banks=2  BRAM36  eff=94.1%  no"]),
    ("dma-budget", "Zero-dependency Host-FPGA AXI/DMA burst, ping-pong buffer, and overlap scheduler.", "#fb923c", "Python · zero dependencies · AXI4 DMA / Scheduling", "$ python -m dma_budget analyze examples/cnn_dma_pynq_z2.json --target pynq-z2", ["DMA Budget [xc7z020] - PASS | Bottleneck: compute-bound", "  DMA: 2.18 GB/s (88.4%)  |  Overlap saved: 0.72 ms", "  DMA  |0000111122223333....|  COMP |....0000111122223333|"]),
    ("axi-wrap", "Zero-dependency AXI4-Stream/DMA Verilog wrapper and PYNQ/C driver stub generator.", "#a78bfa", "Python · zero dependencies · AXI4 RTL / Drivers", "$ python -m axi_wrap gen accel-shell --spec examples/dot4_shell_spec.json --driver both", ["axi-wrap gen - Status: PASS", "  [GEN] dot4_accel_accel_shell.v  (AXI4-Lite + AXIS)", "  [GEN] dot4_accel_pynq.py   [GEN] dot4_accel_driver.h"]),
    ("tb-forge", "Zero-dependency FPGA boundary test-vector generator, golden diff, and coverage auditor.", "#f472b6", "Python · zero dependencies · FPGA Verification / TB", "$ python -m tb_forge gen examples/dot4_tb_spec.json --out build_tb", ["tb-forge gen [dot4_int8] - Status: PASS", "  [GEN] input.hex  golden.hex  vectors.json  tb_dot4.v", "  Boundary bins covered: 8/8 (100.0%)"]),
    ("rst-audit", "Zero-dependency Verilog Reset Domain Crossing (RDC), polarity, and init static auditor.", "#f87171", "Python · zero dependencies · RTL Static Audit / RDC", "$ python -m rst_audit audit examples/buggy_rdc_top.v", ["Reset Audit - Status: FAIL | Domains: rst_a, rst_b_n", "  [ERROR  ] RST_RDC: dom_a_reg (rst_a) -> dom_b_reg (rst_b_n)", "  [ERROR  ] RST_MIXED_POLARITY: active-high + active-low"]),
    ("pwr-budget", "Zero-dependency Vivado power report and SAIF/VCD switching activity auditor.", "#facc15", "Python · zero dependencies · FPGA PPA / Power", "$ python -m pwr_budget audit examples/vivado_power.rpt --target pynq-z2", ["Power Budget [xc7z020 | VIVADO] - Status: PASS", "  Total: 1482.0 / 2500.0 mW (59.3%) | Tj: 42.1 C", "  PS7: 612 mW  BRAM: 214 mW  Signals: 195 mW"]),
    ("memmap-lint", "Zero-dependency multi-IP SoC memory map, alignment, IRQ, and C/Py/DTS drift auditor.", "#2dd4bf", "Python · zero dependencies · SoC MemMap / Drift", "$ python -m memmap_lint audit examples/pynq_z2_soc_map.json", ["memmap-lint audit | target=xc7z020 | status=PASS", "  Regions: 4 | Registers: 19 | IRQs: 4 | Errors: 0", "  0x40400000 axi_dma_0   0x43C00000 dot4_accel_0"]),
    ("fpga-bench", "Zero-dependency FPGA benchmark runner and Roofline/DMA calibration tool.", "#60a5fa", "Python · zero dependencies · FPGA Bench / Calibration", "$ python -m fpga_bench run examples/dot4_cnn_bench.json --target pynq-z2", ["fpga-bench [xc7z020] - PASS | Speedup: 5.19x vs CPU", "  Latency: mean=2.19 ms  p50=2.19  p95=2.26  p99=2.28", "  Acc: MaxAbsErr=1.0  Cosine=0.99998  pass=True"]),
    ("bit-manifest", "Zero-dependency FPGA bitstream, HWH/XSA, CSR, and driver SHA-256 manifest bundler & verifier.", "#34d399", "Python · zero dependencies · Release Integrity / SHA256", "$ python -m bit_manifest verify manifest.json --root examples --strict", ["bit-manifest verify [xc7z020] - Status: PASS", "  Verified OK: 5/5  (bit, hwh, csr, xdc, driver)", "  Stem match: OK  |  Part: xc7z020clg400-1  [CLEAN]"]),
    ("fpga-flow", "Flexible, modular, zero-dependency orchestrator composing 31 standalone FPGA acceleration & EDA tools.", "#38bdf8", "Python · zero dependencies · End-to-End FPGA Flow", "$ python -m fpga_flow run --profile with-existing --target pynq-z2", ["fpga-flow RUN [xc7z020] - PASS (31 pass, 0 warn, 0 fail)", "  S0-S2 Roofline/Tiler/Bitwidth/DDR/Systolic/AXI -> S3-S4 Audit/TB", "  -> S5 tcl-gen/pipe-cut/synth-diff -> S6 ila-digest/bench/manifest"]),
    ("systolic-gen", "Zero-dependency parameterized INT8/INT4 systolic array and DOT4 MAC Verilog generator for FPGAs.", "#e879f9", "Python · zero dependencies · Systolic Array / RTL", "$ python -m systolic_gen gen --spec examples/dot4_8x8.json --out build", ["systolic-gen gen [xc7z020] - PASS | 8x8 OS INT8", "  Peak: 12.8 GOPS @ 100 MHz | DSP=32/220 | Latency=15 cyc", "  [GEN] pe.v  array.v  tb_array.v"]),
    ("pipe-cut", "Zero-dependency FPGA critical-path pipeline cut and Fmax optimization advisor for sta-digest reports.", "#fb7185", "Python · zero dependencies · Timing Closure / Fmax", "$ python -m pipe_cut advise examples/sample_sta_violated.json --target-mhz 150", ["pipe-cut [150.0MHz] - PASS | Fmax: 84.4 -> 162.6 MHz", "  #1 [LOGIC] delay=11.4ns cuts=1 -> 162.6 MHz", "  #2 [ROUTE] delay=9.8ns  cuts=1 -> 186.9 MHz"]),
    ("ila-digest", "Zero-dependency Vivado ILA CSV AXI4-Stream capture decoder, stall analyzer, and deadlock detector.", "#a3e635", "Python · zero dependencies · Hardware Debug / ILA", "$ python -m ila_digest decode examples/buggy_stall_axis.csv --max-stall 4", ["ila-digest [AXI4-Stream] - Status: FAIL | Beats: 3 | Stalls: 8", "  [ERROR] ILA_TVALID_DROP: dropped before tready", "  [ERROR] ILA_TDATA_MUTATED: changed while stalled"]),
    ("ddr-arbiter", "Zero-dependency multi-master FPGA DDR3/HP-port arbitration, tail-latency, and starvation simulator.", "#38bdf8", "Python · zero dependencies · DDR3 / QoS / Arbitration", "$ python -m ddr_arbiter sim examples/pynq_z2_hp_contention.json --policy wrr", ["ddr-arbiter [xc7z020 | policy=wrr] - PASS | Util=72.4%", "  cnn_dma_rd  p50=12  p99=68 cyc  GB/s=1.12", "  cnn_dma_wr  p50=18  p99=84 cyc  GB/s=0.42"]),
    ("bitwidth-opt", "Zero-dependency multi-layer neural network mixed-precision (INT4/INT8/INT16) bitwidth allocator.", "#fde047", "Python · zero dependencies · Mixed-Precision / AI", "$ python -m bitwidth_opt optimize examples/fault_v_cnn_dag.json --max-err 1.2", ["bitwidth-opt - Status: PASS | INT8 save: +32.7% | Err: 1.09", "  conv1_stem  INT8  |  conv2_mid  INT8", "  conv3_deep  INT4  |  fc_head    INT8"]),
    ("tcl-gen", "Zero-dependency reproducible Vivado TCL, Yosys synthesis script, and Verilator Makefile generator.", "#c084fc", "Python · zero dependencies · Vivado / Yosys / Verilator", "$ python -m tcl_gen gen examples/dot4_pynq_z2_build.json --backend all --out build", ["tcl-gen gen [xc7z020] - Status: PASS | Top: dot4_accel_top", "  [GEN] build_dot4_accel_top.tcl   (util/timing/power + .bit)", "  [GEN] synth_dot4_accel_top.ys    [GEN] Makefile.dot4_accel_top"]),
    ("synth-diff", "Zero-dependency FPGA PPA regression aggregator merging util-budget, sta-digest, and pwr-budget.", "#fbbf24", "Python · zero dependencies · FPGA PPA Regression", "$ python -m synth_diff trend v1.json v2.json v3.json --html trend.html", ["PPA Trend (3 snapshots) | Pareto: v2_pipelined", "  v1_baseline    LUT=18420  slack=0.412ns  pwr=1482mW", "  v2_pipelined   LUT=17650  slack=0.685ns  pwr=1390mW  PARETO"]),
    ("conv-tiler", "Zero-dependency FPGA CNN Conv2D and GEMM tiling, dataflow (WS/OS/RS), and BRAM/DSP reuse planner.", "#22d3ee", "Python · zero dependencies · CNN / GEMM DSE", "$ python -m conv_tiler plan examples/fault_v_conv2d.json --target pynq-z2", ["conv-tiler [xc7z020 | fault_v_conv2_int8 (int8)] - PASS", "  Best: OS Tm=16 Tn=16 Tr=14 Tc=14 | DSP=128/220 | BRAM36<=140", "  Exports bram-plan compatible JSON buffer specs"]),
]


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = []
    if mono:
        candidates = [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"]
    elif bold:
        candidates = [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
    else:
        candidates = [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    for c in candidates:
        p = Path(c)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_social(name: str, desc: str, accent: str, footer_left: str, cmd: str, out_lines: list[str], out_path: Path) -> None:
    W, H = 1280, 640
    img = Image.new("RGB", (W, H), "#0d1117")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=accent)

    f_org = _load_font(28)
    f_title = _load_font(76, bold=True)
    f_desc = _load_font(27)
    f_mono = _load_font(20, mono=True)
    f_foot_b = _load_font(22, bold=True)
    f_foot = _load_font(22)

    d.text((78, 56), "Ian684 /", fill="#8b949e", font=f_org)
    d.text((78, 96), name, fill="#e6edf3", font=f_title)

    y = 200
    for line in _wrap(d, desc, f_desc, W - 160)[:2]:
        d.text((78, y), line, fill="#c9d1d9", font=f_desc)
        y += 38

    # Terminal panel
    tx0, ty0, tx1, ty1 = 78, 310, W - 78, 540
    d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=16, fill="#161b22", outline="#30363d", width=2)
    for i, col in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        cx = tx0 + 30 + i * 26
        d.ellipse([cx - 8, ty0 + 22, cx + 8, ty0 + 38], fill=col)

    d.text((tx0 + 28, ty0 + 58), cmd, fill="#4ade80", font=f_mono)
    ly = ty0 + 96
    for i, ln in enumerate(out_lines[:3]):
        col = "#60a5fa" if i == 0 else "#e6edf3"
        d.text((tx0 + 28, ly), ln, fill=col, font=f_mono)
        ly += 34

    d.text((78, 574), footer_left, fill=accent, font=f_foot_b)
    right = f"github.com/Ian684/{name}"
    rw = d.textlength(right, font=f_foot)
    d.text((W - 78 - rw, 574), right, fill="#8b949e", font=f_foot)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def make_banner(name: str, desc: str, accent: str, out_path: Path) -> None:
    W, H = 1280, 400
    img = Image.new("RGB", (W, H), "#0d1117")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=accent)
    # Subtle geometric grid on right
    for x in range(880, W, 40):
        d.line([(x, 0), (x, H)], fill="#161b22", width=1)
    for y in range(0, H, 40):
        d.line([(880, y), (W, y)], fill="#161b22", width=1)
    d.rounded_rectangle([920, 120, 1200, 280], radius=16, fill="#161b22", outline=accent, width=2)
    f_chip = _load_font(22, mono=True)
    d.text((956, 172), "schema v1.0", fill=accent, font=f_chip)
    d.text((956, 208), "zero-dep · MIT", fill="#8b949e", font=f_chip)

    f_org = _load_font(26)
    f_title = _load_font(78, bold=True)
    f_desc = _load_font(26)
    d.text((72, 68), "Ian684 / FPGA Acceleration Suite", fill="#8b949e", font=f_org)
    d.text((72, 112), name, fill="#e6edf3", font=f_title)
    y = 224
    for line in _wrap(d, desc, f_desc, 780)[:3]:
        d.text((72, y), line, fill="#c9d1d9", font=f_desc)
        y += 38

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)


def main() -> None:
    for name, desc, accent, foot, cmd, outs in REPOS:
        img_dir = ROOT / name / "docs" / "images"
        make_social(name, desc, accent, foot, cmd, outs, img_dir / "social-preview.png")
        make_banner(name, desc, accent, img_dir / "banner.png")
    print(f"Generated banner.png + social-preview.png for {len(REPOS)} repos.")


if __name__ == "__main__":
    main()
