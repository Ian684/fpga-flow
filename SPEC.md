# FPGA Acceleration Suite — Common Contract (`schema_version = "1.0"`)

All 10 new tools in `E:\codex\gemini` and the `fpga-flow` orchestrator share this minimal contract so every tool works **standalone** with zero dependencies AND composes seamlessly inside `fpga-flow`.

## 1. Repository Layout (matching `util-budget` / `fxp-forge`)
- `pyproject.toml` (`requires-python = ">=3.10"`, `dependencies = []`, `[project.scripts]`)
- `LICENSE` (MIT, `Copyright (c) 2026 Ian684`)
- `.gitignore`
- `.github/workflows/ci.yml`
- `PLAN.md`
- `README.md` (banner + quickstart + features + development + license)
- `<pkg>/__init__.py`, `__main__.py`, `cli.py`, domain modules
- `examples/` (realistic sample inputs, including PYNQ-Z2 / Fault-V-inspired DOT4/CNN samples)
- `tests/test_<pkg>.py` (comprehensive `unittest` suite)
- `docs/images/social-preview.png` (1280x640) & `docs/images/banner.png` (1280x400)

## 2. Unified Target Specs (from `util-budget/util_budget/devices.py`)
| Preset | Alias | LUT | FF | BRAM (36Kb) | DSP | IO | Default Fmax (MHz) | Peak BW (GB/s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `xc7z020` | `pynq-z2` | 53,200 | 106,400 | 140 | 220 | 200 | 100.0 | 3.2 (4x HP64 @ 100MHz; DDR3 4.2 peak) |
| `xc7a35t` | `arty-a7-35t` | 20,800 | 41,600 | 50 | 90 | 210 | 100.0 | 1.6 |
| `xc7a100t` | `arty-a7-100t` | 63,400 | 126,800 | 135 | 240 | 210 | 100.0 | 1.6 |
| `ice40up5k` | - | 5,280 | 5,280 | 30 | 8 | 39 | 48.0 | 0.1 |
| `ecp5-85f` | - | 83,640 | 83,640 | 208 | 156 | 365 | 100.0 | 1.6 |

## 3. Unified JSON Envelope (`--format json`)
```json
{
  "schema_version": "1.0",
  "tool": "<repo-name>",
  "command": "<subcommand>",
  "status": "pass",
  "target": "xc7z020",
  "inputs": {},
  "metrics": {},
  "findings": [
    {
      "severity": "INFO|WARNING|ERROR",
      "code": "SHORT_CODE",
      "message": "Human readable explanation",
      "location": "optional file/module/line"
    }
  ],
  "artifacts": []
}
```
- `status`: `"pass"` | `"warn"` | `"fail"`
- Exit codes:
  - `0`: success (or non-strict mode)
  - `1`: parse/input error, or `--strict` failure on ERROR (or WARNING with `--fail-on-warn`)
  - `2`: regression / contract mismatch in `compare` / `diff` / `verify` with `--strict`
- Output formats: `--format text|json|md` (stdout)
- Do NOT require third-party packages. Standard library only.
