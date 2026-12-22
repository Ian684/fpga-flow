"""Unit tests for fpga-flow."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fpga_flow.cli import main
from fpga_flow.config import load_config, scaffold_config, substitute_vars
from fpga_flow.registry import PROFILES, TOOLS, resolve_target
from fpga_flow.render import render_html
from fpga_flow.runner import discover_all, run_pipeline
from fpga_flow.selector import SelectionSpec, select_steps


class TestRegistryAndTarget(unittest.TestCase):
    def test_ten_new_tools_registered(self) -> None:
        new_tools = [n for n, s in TOOLS.items() if s.tier.startswith("new-")]
        self.assertEqual(len(new_tools), 18)
        for name in (
            "accel-roofline",
            "bram-plan",
            "dma-budget",
            "axi-wrap",
            "tb-forge",
            "rst-audit",
            "pwr-budget",
            "memmap-lint",
            "fpga-bench",
            "bit-manifest",
            "conv-tiler",
            "tcl-gen",
            "synth-diff",
            "bitwidth-opt",
            "ddr-arbiter",
            "systolic-gen",
            "pipe-cut",
            "ila-digest",
        ):
            self.assertIn(name, new_tools)

    def test_pynq_z2_alias(self) -> None:
        self.assertEqual(resolve_target("pynq-z2"), "xc7z020")
        self.assertEqual(resolve_target("PYNQ-Z2"), "xc7z020")
        self.assertEqual(resolve_target("arty-a7-35t"), "xc7a35t")


class TestSelector(unittest.TestCase):
    def setUp(self) -> None:
        self.all_new = list(PROFILES["full"])
        self.deps = {n: list(s.depends_on) for n, s in TOOLS.items()}

    def test_select_with_deps_and_order(self) -> None:
        chosen = select_steps(
            self.all_new,
            self.deps,
            SelectionSpec(select=["axi-wrap"], with_deps=True),
        )
        self.assertEqual(chosen, ["accel-roofline", "bram-plan", "dma-budget", "axi-wrap"])

    def test_select_tag_and_exclude(self) -> None:
        chosen = select_steps(
            self.all_new,
            self.deps,
            SelectionSpec(select=["@p0"], exclude=["axi-wrap"]),
        )
        self.assertEqual(chosen, ["accel-roofline", "bram-plan", "dma-budget"])

    def test_slice_by_stage(self) -> None:
        chosen = select_steps(
            self.all_new,
            self.deps,
            SelectionSpec(profile="full", from_ref="0", to_ref="2"),
        )
        self.assertIn("accel-roofline", chosen)
        self.assertIn("axi-wrap", chosen)
        self.assertIn("memmap-lint", chosen)
        self.assertNotIn("pwr-budget", chosen)
        self.assertNotIn("bit-manifest", chosen)

    def test_cycle_detection(self) -> None:
        with self.assertRaises(ValueError):
            select_steps(["a", "b"], {"a": ["b"], "b": ["a"]}, SelectionSpec())


class TestConfigAndRunner(unittest.TestCase):
    def test_scaffold_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "flow.json"
            data = scaffold_config(profile="p0-core", target="pynq-z2", workspace=tmp)
            p.write_text(json.dumps(data), encoding="utf-8")
            cfg = load_config(p)
            self.assertEqual(cfg.target, "xc7z020")
            enabled = [k for k, v in cfg.steps.items() if v.enabled]
            self.assertEqual(set(enabled), {"accel-roofline", "bram-plan", "dma-budget", "axi-wrap"})

    def test_substitute_vars(self) -> None:
        out = substitute_vars("${workspace}/${target}/x", {"workspace": "E:/w", "target": "xc7z020"})
        self.assertEqual(out, "E:/w/xc7z020/x")

    def test_run_synthetic_tool_and_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # Create a tiny mock tool repo matching accel-roofline
            pkg = ws / "accel-roofline" / "accel_roofline"
            pkg.mkdir(parents=True)
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "__main__.py").write_text(
                "import json; print(json.dumps({'schema_version':'1.0','tool':'accel-roofline','status':'pass','metrics':{'gops':12.5},'findings':[],'artifacts':[]}))",
                encoding="utf-8",
            )
            locs = discover_all(ws)
            self.assertTrue(locs["accel-roofline"].available)

            cfg_data = scaffold_config(profile="p0-core", target="xc7z020", workspace=ws)
            cfg_data["steps"]["accel-roofline"]["args"] = []
            cfg_path = ws / "flow.json"
            cfg_path.write_text(json.dumps(cfg_data), encoding="utf-8")
            cfg = load_config(cfg_path)

            summary = run_pipeline(
                cfg,
                ["accel-roofline", "dma-budget"],
                workspace=ws,
                out_dir=ws / "out",
                only_available=True,
            )
            self.assertEqual(summary["metrics"]["pass"], 1)
            self.assertEqual(summary["metrics"]["skipped"], 1)
            self.assertEqual(summary["steps"][0]["metrics"]["gops"], 12.5)
            html_out = render_html(summary)
            self.assertIn("fpga-flow Dashboard", html_out)
            self.assertIn("accel-roofline", html_out)

    def test_cli_plan_dry_run(self) -> None:
        rc = main(["plan", "--select", "accel-roofline,bram-plan", "--format", "json"])
        self.assertEqual(rc, 0)

    def test_cli_setup_dry_run_and_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # Mark one tool present
            pkg = ws / "accel-roofline" / "accel_roofline"
            pkg.mkdir(parents=True)
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            from fpga_flow.setup_cmd import run_setup, render_setup

            res = run_setup(["accel-roofline", "dma-budget"], workspace=ws, dry_run=True)
            self.assertEqual(res["status"], "pass")
            self.assertEqual(res["metrics"]["present"], 1)
            self.assertEqual(res["metrics"]["would_clone"], 1)
            txt = render_setup(res, fmt="text")
            self.assertIn("WOULD-CLONE", txt)
            self.assertIn("git clone --depth 1", txt)
            rc = main(["setup", "--workspace", str(ws), "--select", "accel-roofline,dma-budget", "--dry-run", "--format", "json"])
            self.assertEqual(rc, 0)

    def test_setup_with_lockfile_and_latest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            lock_path = ws / "fpga-flow.lock.json"
            fake_sha = "a" * 40
            lock_path.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "tool": "fpga-flow",
                        "kind": "lockfile",
                        "repos": {
                            "dma-budget": {
                                "commit": fake_sha,
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            from fpga_flow.lock import load_lockfile, render_lock_report, check_lockfile
            from fpga_flow.setup_cmd import run_setup, render_setup

            lock_repos = load_lockfile(lock_path)
            res = run_setup(["dma-budget"], workspace=ws, dry_run=True, lock_repos=lock_repos)
            self.assertTrue(res["inputs"]["locked"])
            self.assertEqual(res["items"][0]["pinned_commit"], fake_sha)
            self.assertIn("--no-checkout", res["items"][0]["command"])
            self.assertIn(fake_sha, res["items"][0]["checkout_command"])
            txt = render_setup(res, fmt="text")
            self.assertIn(fake_sha[:8], txt)

            chk = check_lockfile(ws, lock_repos)
            self.assertEqual(chk["status"], "warn")
            self.assertEqual(chk["metrics"]["missing"], 1)
            self.assertIn("MISSING", render_lock_report(chk, fmt="text"))

            rc_locked = main(
                ["setup", "--workspace", str(ws), "--select", "dma-budget", "--lock", str(lock_path), "--dry-run"]
            )
            self.assertEqual(rc_locked, 0)
            rc_latest = main(
                ["setup", "--workspace", str(ws), "--select", "dma-budget", "--latest", "--dry-run"]
            )
            self.assertEqual(rc_latest, 0)

    def test_bundle_builder(self) -> None:
        import zipfile
        from scripts.build_bundle import build_bundle

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            tool_dir = ws / "accel-roofline" / "accel_roofline"
            tool_dir.mkdir(parents=True)
            (tool_dir / "__init__.py").write_text("", encoding="utf-8")
            (ws / "accel-roofline" / "__pycache__").mkdir()
            (ws / "accel-roofline" / "__pycache__" / "skip.pyc").write_text("x", encoding="utf-8")

            out_zip = ws / "dist" / "fpga-flow-custom.zip"
            manifest = build_bundle(
                workspace=ws,
                selected=["accel-roofline"],
                out_path=out_zip,
                profile_label="custom",
                lock_repos={"accel-roofline": {"commit": "b" * 40}},
            )
            self.assertEqual(manifest["included_tools"], ["accel-roofline"])
            self.assertEqual(manifest["locked_commits"]["accel-roofline"], "b" * 40)
            self.assertTrue(out_zip.is_file())
            with zipfile.ZipFile(out_zip, "r") as zf:
                names = zf.namelist()
                self.assertIn("fpga-flow-custom/BUNDLE_MANIFEST.json", names)
                self.assertIn("fpga-flow-custom/accel-roofline/accel_roofline/__init__.py", names)
                self.assertFalse(any("__pycache__" in n for n in names))


if __name__ == "__main__":
    unittest.main()
