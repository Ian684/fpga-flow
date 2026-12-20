"""Tool registry, stages, profiles, and built-in FPGA target presets."""

from __future__ import annotations

from dataclasses import dataclass, field

STAGES: dict[int, str] = {
    0: "Feasibility & Roofline",
    1: "Quantization & Architecture DSE",
    2: "Interface & SoC Integration",
    3: "Static RTL & Constraint Audit",
    4: "Verification & Coverage",
    5: "Implementation & PPA",
    6: "Silicon Calibration & Release",
}

TARGET_PRESETS: dict[str, dict[str, object]] = {
    "xc7z020": {
        "aliases": ["pynq-z2"],
        "board": "PYNQ-Z2 (Zynq-7020)",
        "LUT": 53200,
        "FF": 106400,
        "BRAM": 140,
        "DSP": 220,
        "IO": 200,
        "fmax_mhz": 100.0,
        "peak_bw_gbs": 3.2,
    },
    "xc7a35t": {
        "aliases": ["arty-a7-35t"],
        "board": "Arty A7-35T",
        "LUT": 20800,
        "FF": 41600,
        "BRAM": 50,
        "DSP": 90,
        "IO": 210,
        "fmax_mhz": 100.0,
        "peak_bw_gbs": 1.6,
    },
    "xc7a100t": {
        "aliases": ["arty-a7-100t"],
        "board": "Arty A7-100T",
        "LUT": 63400,
        "FF": 126800,
        "BRAM": 135,
        "DSP": 240,
        "IO": 210,
        "fmax_mhz": 100.0,
        "peak_bw_gbs": 1.6,
    },
    "ice40up5k": {
        "aliases": [],
        "board": "Lattice iCE40UP5K",
        "LUT": 5280,
        "FF": 5280,
        "BRAM": 30,
        "DSP": 8,
        "IO": 39,
        "fmax_mhz": 48.0,
        "peak_bw_gbs": 0.1,
    },
    "ecp5-85f": {
        "aliases": [],
        "board": "Lattice ECP5-85F",
        "LUT": 83640,
        "FF": 83640,
        "BRAM": 208,
        "DSP": 156,
        "IO": 365,
        "fmax_mhz": 100.0,
        "peak_bw_gbs": 1.6,
    },
}

TARGET_ALIASES: dict[str, str] = {
    alias: name
    for name, info in TARGET_PRESETS.items()
    for alias in info.get("aliases", [])  # type: ignore[union-attr]
}


def resolve_target(name: str) -> str:
    key = name.strip().lower()
    return TARGET_ALIASES.get(key, key)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    package: str
    stage: int
    tier: str  # "new-p0", "new-p1", "new-p2", "existing"
    description: str
    default_args: tuple[str, ...] = ()
    depends_on: tuple[str, ...] = ()
    tags: tuple[str, ...] = field(default_factory=tuple)
    script: str | None = None


TOOLS: dict[str, ToolSpec] = {
    # --- 10 new FPGA Acceleration Suite tools ---
    "accel-roofline": ToolSpec(
        name="accel-roofline",
        package="accel_roofline",
        stage=0,
        tier="new-p0",
        description="Roofline & Amdahl feasibility analyzer for FPGA acceleration workloads.",
        default_args=(
            "analyze",
            "${workspace}/accel-roofline/examples/dot4_cnn_workload.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        tags=("new", "p0", "core", "dse", "model", "roofline"),
    ),
    "bram-plan": ToolSpec(
        name="bram-plan",
        package="bram_plan",
        stage=1,
        tier="new-p0",
        description="On-chip BRAM/LUTRAM banking, line-buffer, and fragmentation planner.",
        default_args=(
            "plan",
            "${workspace}/bram-plan/examples/conv_linebuf.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        depends_on=("accel-roofline",),
        tags=("new", "p0", "core", "dse", "memory"),
    ),
    "dma-budget": ToolSpec(
        name="dma-budget",
        package="dma_budget",
        stage=1,
        tier="new-p0",
        description="Host-FPGA AXI/DMA burst, ping-pong buffer, and overlap scheduler.",
        default_args=(
            "analyze",
            "${workspace}/dma-budget/examples/cnn_dma_pynq_z2.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        depends_on=("accel-roofline",),
        tags=("new", "p0", "core", "dse", "dma", "model"),
    ),
    "axi-wrap": ToolSpec(
        name="axi-wrap",
        package="axi_wrap",
        stage=2,
        tier="new-p0",
        description="AXI4-Stream/DMA Verilog wrapper and PYNQ/C driver stub generator.",
        default_args=(
            "check",
            "${workspace}/axi-wrap/examples/dot4_shell_spec.json",
            "--format",
            "json",
        ),
        depends_on=("bram-plan", "dma-budget"),
        tags=("new", "p0", "core", "rtl", "shell", "axi"),
    ),
    "memmap-lint": ToolSpec(
        name="memmap-lint",
        package="memmap_lint",
        stage=2,
        tier="new-p2",
        description="Multi-IP SoC memory map, alignment, IRQ, and C/Py/DTS drift auditor.",
        default_args=(
            "audit",
            "${workspace}/memmap-lint/examples/pynq_z2_soc_map.json",
            "--format",
            "json",
        ),
        depends_on=("axi-wrap",),
        tags=("new", "p2", "audit", "soc", "release"),
    ),
    "rst-audit": ToolSpec(
        name="rst-audit",
        package="rst_audit",
        stage=3,
        tier="new-p1",
        description="Verilog reset domain crossing (RDC), polarity, and init static auditor.",
        default_args=(
            "audit",
            "${workspace}/rst-audit/examples/clean_sync.v",
            "--format",
            "json",
        ),
        tags=("new", "p1", "audit", "rtl", "signoff"),
    ),
    "tb-forge": ToolSpec(
        name="tb-forge",
        package="tb_forge",
        stage=4,
        tier="new-p1",
        description="Boundary test-vector generator, golden diff, and coverage auditor.",
        default_args=(
            "gen",
            "${workspace}/tb-forge/examples/dot4_tb_spec.json",
            "--out",
            "${out_dir}/tb_vectors",
            "--format",
            "json",
        ),
        tags=("new", "p1", "verify", "tb"),
    ),
    "pwr-budget": ToolSpec(
        name="pwr-budget",
        package="pwr_budget",
        stage=5,
        tier="new-p1",
        description="Vivado power and SAIF/VCD switching activity auditor & comparator.",
        default_args=(
            "audit",
            "${workspace}/pwr-budget/examples/vivado_power.rpt",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        tags=("new", "p1", "ppa", "power", "signoff"),
    ),
    "fpga-bench": ToolSpec(
        name="fpga-bench",
        package="fpga_bench",
        stage=6,
        tier="new-p2",
        description="Hardware/sim benchmark runner and Roofline/DMA calibration tool.",
        default_args=(
            "calibrate",
            "${workspace}/fpga-bench/examples/dot4_cnn_bench.json",
            "--roofline",
            "${workspace}/fpga-bench/examples/sample_roofline.json",
            "--dma",
            "${workspace}/fpga-bench/examples/sample_dma.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        depends_on=("accel-roofline", "dma-budget"),
        tags=("new", "p2", "hw", "bench", "release"),
    ),
    "bit-manifest": ToolSpec(
        name="bit-manifest",
        package="bit_manifest",
        stage=6,
        tier="new-p2",
        description="Immutable bitstream/HWH/CSR/driver SHA-256 manifest bundler & verifier.",
        default_args=(
            "pack",
            "${workspace}/bit-manifest/examples/pack_config.json",
            "--out",
            "${out_dir}/release_manifest.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        depends_on=("memmap-lint",),
        tags=("new", "p2", "hw", "release"),
    ),
    # --- Existing Ian684 EDA tools (all wired with real runnable defaults) ---
    "fxp-forge": ToolSpec(
        name="fxp-forge",
        package="fxp_forge",
        stage=1,
        tier="existing",
        description="Fixed-point (Qm.n) quantization analyzer & Verilog LUT generator.",
        default_args=(
            "analyze",
            "--input",
            "${workspace}/fxp-forge/examples/fir_lowpass.json",
            "--qfmt",
            "SQ0.15",
            "--format",
            "json",
        ),
        tags=("existing", "dse", "quant"),
    ),
    "csrforge": ToolSpec(
        name="csrforge",
        package="csrforge",
        stage=2,
        tier="existing",
        description="CSR register map validator & AXI4-Lite/APB3/C/Rust generator.",
        default_args=(
            "check",
            "${workspace}/csrforge/examples/uart_csr.json",
        ),
        tags=("existing", "soc", "axi"),
    ),
    "rtl-link": ToolSpec(
        name="rtl-link",
        package="rtl_link",
        stage=2,
        tier="existing",
        description="Multi-file Verilog hierarchy linker and port-width auditor.",
        default_args=(
            "audit",
            "${workspace}/rtl-link/examples/clean_soc",
            "--format",
            "json",
        ),
        tags=("existing", "rtl"),
    ),
    "clk-plan": ToolSpec(
        name="clk-plan",
        package="clk_plan",
        stage=2,
        tier="existing",
        description="FPGA PLL/MMCM clock tree frequency divider planner.",
        default_args=(
            "pll",
            "--in",
            "100MHz",
            "--out",
            "74.25MHz",
            "25MHz",
            "--format",
            "json",
        ),
        tags=("existing", "clock"),
    ),
    "fsm-audit": ToolSpec(
        name="fsm-audit",
        package="fsm_audit",
        stage=3,
        tier="existing",
        description="Verilog synthesis linter & FSM dead-end/latch auditor.",
        default_args=(
            "check",
            "${workspace}/fsm-audit/examples/clean_uart_fsm.v",
            "--format",
            "json",
        ),
        tags=("existing", "audit", "rtl", "signoff"),
    ),
    "cdc-audit": ToolSpec(
        name="cdc-audit",
        package="cdc_audit",
        stage=3,
        tier="existing",
        description="Clock Domain Crossing (CDC) static auditor.",
        default_args=(
            "audit",
            "${workspace}/cdc-audit/examples/clean_cdc.v",
            "--format",
            "json",
        ),
        tags=("existing", "audit", "rtl", "signoff"),
    ),
    "sdc-lint": ToolSpec(
        name="sdc-lint",
        package="sdc_lint",
        stage=3,
        tier="existing",
        description="SDC/XDC timing constraint static checker.",
        default_args=(
            "check",
            "${workspace}/sdc-lint/examples/clean_soc.sdc",
            "--format",
            "json",
        ),
        tags=("existing", "audit", "signoff"),
    ),
    "pinconflict": ToolSpec(
        name="pinconflict",
        package="pinconflict",
        stage=3,
        tier="existing",
        description="XDC pin collision & I/O standard conflict checker.",
        default_args=(
            "${workspace}/pinconflict/examples/clean.xdc",
            "--format",
            "json",
        ),
        tags=("existing", "audit", "signoff"),
        script="pinconflict.py",
    ),
    "rv-pipe": ToolSpec(
        name="rv-pipe",
        package="rv_pipe",
        stage=4,
        tier="existing",
        description="RV32IM assembler, Golden ISS, and 5-stage pipeline simulator.",
        default_args=(
            "run",
            "${workspace}/rv-pipe/examples/hazards.s",
            "--format",
            "json",
        ),
        tags=("existing", "verify", "sim"),
    ),
    "rtl-prove": ToolSpec(
        name="rtl-prove",
        package="rtl_prove",
        stage=4,
        tier="existing",
        description="Verilog formal equivalence (CEC), BMC, and ATPG engine.",
        default_args=(
            "equiv",
            "${workspace}/rtl-prove/examples/alu_gold.v",
            "${workspace}/rtl-prove/examples/alu_opt.v",
            "--format",
            "json",
        ),
        tags=("existing", "verify", "formal"),
    ),
    "wave-assert": ToolSpec(
        name="wave-assert",
        package="wave_assert",
        stage=4,
        tier="existing",
        description="Offline VCD temporal assertion & bus protocol verifier.",
        default_args=(
            "check",
            "${workspace}/wave-assert/examples/clean_handshake.vcd",
            "--rules",
            "${workspace}/wave-assert/examples/rules.json",
            "--format",
            "json",
        ),
        tags=("existing", "verify"),
    ),
    "util-budget": ToolSpec(
        name="util-budget",
        package="util_budget",
        stage=5,
        tier="existing",
        description="Vivado & Yosys resource utilization budget auditor.",
        default_args=(
            "audit",
            "${workspace}/util-budget/examples/vivado_util.rpt",
            "--device",
            "${target}",
            "--format",
            "json",
        ),
        tags=("existing", "ppa", "signoff"),
    ),
    "sta-digest": ToolSpec(
        name="sta-digest",
        package="sta_digest",
        stage=5,
        tier="existing",
        description="OpenSTA & Vivado timing report summarizer.",
        default_args=(
            "digest",
            "${workspace}/sta-digest/examples/vivado_improved.rpt",
            "--format",
            "json",
        ),
        tags=("existing", "ppa", "signoff"),
    ),
    # --- Additional standalone acceleration & implementation-closure tools ---
    "conv-tiler": ToolSpec(
        name="conv-tiler",
        package="conv_tiler",
        stage=1,
        tier="new-ext",
        description="CNN Conv2D / GEMM loop-tiling and WS/OS/RS dataflow planner.",
        default_args=(
            "plan",
            "${workspace}/conv-tiler/examples/fault_v_conv2d.json",
            "--target",
            "${target}",
            "--format",
            "json",
        ),
        depends_on=("accel-roofline",),
        tags=("new", "ext", "dse", "cnn", "ai"),
    ),
    "tcl-gen": ToolSpec(
        name="tcl-gen",
        package="tcl_gen",
        stage=5,
        tier="new-ext",
        description="Reproducible Vivado TCL, Yosys .ys, and Verilator Makefile generator.",
        default_args=(
            "gen",
            "${workspace}/tcl-gen/examples/dot4_pynq_z2_build.json",
            "--backend",
            "all",
            "--out",
            "${out_dir}/build_scripts",
            "--format",
            "json",
        ),
        tags=("new", "ext", "impl", "vivado", "yosys", "verilator"),
    ),
    "synth-diff": ToolSpec(
        name="synth-diff",
        package="synth_diff",
        stage=5,
        tier="new-ext",
        description="PPA regression aggregator merging util-budget, sta-digest, and pwr-budget.",
        default_args=(
            "trend",
            "${workspace}/synth-diff/examples/v1_baseline.json",
            "${workspace}/synth-diff/examples/v2_pipelined.json",
            "${workspace}/synth-diff/examples/v3_unrolled_bloat.json",
            "--format",
            "json",
        ),
        depends_on=("util-budget", "sta-digest", "pwr-budget"),
        tags=("new", "ext", "ppa", "regression"),
    ),
}

PROFILES: dict[str, list[str]] = {
    "full": [name for name, spec in TOOLS.items() if spec.tier.startswith("new-")],
    "with-existing": list(TOOLS.keys()),
    "p0-core": ["accel-roofline", "bram-plan", "dma-budget", "axi-wrap"],
    "dse": ["accel-roofline", "conv-tiler", "bram-plan", "dma-budget"],
    "rtl-audit": ["rst-audit", "fsm-audit", "cdc-audit", "sdc-lint", "memmap-lint"],
    "verify": ["tb-forge", "rtl-prove", "wave-assert", "rv-pipe"],
    "ppa": ["tcl-gen", "util-budget", "sta-digest", "pwr-budget", "synth-diff"],
    "release": ["memmap-lint", "fpga-bench", "bit-manifest"],
    "custom": [],
}


def ordered_tool_names(names: list[str]) -> list[str]:
    """Sort tools cleanly by stage number then registry order."""
    idx_map = {name: i for i, name in enumerate(TOOLS)}
    unique = list(dict.fromkeys(names))
    return sorted(unique, key=lambda n: (TOOLS[n].stage, idx_map.get(n, 999)) if n in TOOLS else (99, 999))
