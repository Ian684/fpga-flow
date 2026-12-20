<!-- banner:start -->
<p align="center"><img src="docs/images/banner.png" alt="fpga-flow" width="100%"></p>
<!-- banner:end -->

# fpga-flow

`fpga-flow` is a flexible, zero-dependency Python **interface & orchestrator** that keeps every tool as an **independent standalone repo** and lets you compose **any subset** of all **23 integrated tools**: 10 new FPGA acceleration tools (`accel-roofline`, `bram-plan`, `dma-budget`, `axi-wrap`, `tb-forge`, `rst-audit`, `pwr-budget`, `memmap-lint`, `fpga-bench`, `bit-manifest`) plus 13 existing `Ian684` EDA tools (`fxp-forge`, `csrforge`, `rtl-link`, `clk-plan`, `fsm-audit`, `cdc-audit`, `sdc-lint`, `pinconflict`, `rv-pipe`, `rtl-prove`, `wave-assert`, `util-budget`, `sta-digest`).

Each tool runs in its own subprocess — `fpga-flow` never modifies or absorbs the standalone repos.

### Quick start

```sh
git clone https://github.com/Ian684/fpga-flow.git
cd fpga-flow

# 1. Inspect local workspace & verify all 23 standalone tools are reachable
python -m fpga_flow doctor --workspace ..

# 2. Run ALL 23 standalone tools end-to-end
python -m fpga_flow run --profile with-existing --workspace .. --target pynq-z2 --html .fpga-flow/report_all23.html

# 3. Run any named profile (full, with-existing, p0-core, dse, rtl-audit, verify, ppa, release)
python -m fpga_flow run --profile p0-core --workspace .. --target pynq-z2

# 4. Pick any arbitrary subset by tool name, @tag, stage slice, or exclude
python -m fpga_flow plan --select accel-roofline,dma-budget,@ppa --with-deps
python -m fpga_flow run --from 0 --to 2 --exclude memmap-lint --html report.html

# 5. Scaffold & customize a reusable pipeline config
python -m fpga_flow init --profile with-existing --target xc7z020 --out fpga-flow.json
python -m fpga_flow run --config fpga-flow.json --continue-on-error --format md
```

## Flexible Selection Modes

| Flag | Example | Purpose |
| --- | --- | --- |
| `--profile` | `p0-core`, `dse`, `ppa`, `release`, `full` | Built-in stage combinations |
| `--select` | `accel-roofline,dma-budget,@audit` | Pick exact tools, profiles, or `@tags` |
| `--exclude` | `bit-manifest,@existing` | Drop specific tools or tags |
| `--from` / `--to` | `--from 1 --to 5` or `--from bram-plan` | Run any contiguous slice |
| `--with-deps` | `--select axi-wrap --with-deps` | Auto-include upstream DAG dependencies |
| `--only-available` | `--profile with-existing --only-available` | Skip missing optional tools cleanly |
| `--dry-run` / `plan` | `plan --profile full` | Preview resolved DAG & exact commands |
| `--html` | `--html .fpga-flow/report.html` | Generate standalone dark-theme HTML dashboard |

## Outputs & Common Contract

- Supports `--format text|json|md|html`
- Emits unified `schema_version: "1.0"` JSON summary + per-step JSONs under `.fpga-flow/steps/`
- Includes `xc7z020` / `pynq-z2` (`LUT=53200, FF=106400, BRAM=140, DSP=220, IO=200`), `xc7a35t`, `xc7a100t`, `ice40up5k`, `ecp5-85f`

## Development

Requires Python 3.10 or later; zero third-party dependencies.

```sh
python -m unittest discover -s tests -v
python -m compileall -q fpga_flow tests
```

## License

Copyright © 2026 Ian684. Licensed under the MIT License; see [LICENSE](LICENSE).
