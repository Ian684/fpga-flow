"""End-to-end PL bitstream smoke test for fpga-flow on PYNQ-ZU (192.168.3.1).

Runs:
1. Verifies fpga-flow CLI / doctor / workspace discovery on host (Windows PC) or ZU.
2. Loads a real synthesized PL bitstream (default: AccelScope x1_split16 ZU overlay)
   and verifies IP dictionary + live 512-beat hardware BIST execution.
"""
import argparse
import json
import os
import subprocess
import sys

def run_host_check(repo_dir: str) -> dict:
    r = subprocess.run(
        [sys.executable, "-m", "fpga_flow", "doctor", "--workspace", os.path.dirname(repo_dir)],
        cwd=repo_dir,
        capture_output=True,
        text=True,
    )
    return {
        "exit_code": r.returncode,
        "stdout_tail": r.stdout[-1200:] if r.stdout else "",
        "stderr_tail": r.stderr[-400:] if r.stderr else "",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bit", default="/home/xilinx/jupyter_notebooks/accelscope_verify/accelscope_zu.bit")
    ap.add_argument("--addr", type=lambda x: int(x, 0), default=0xA0000000)
    ap.add_argument("--host-only", action="store_true")
    args = ap.parse_args()

    if args.host_only:
        print(json.dumps(run_host_check(r"E:\Codex\gemini\fpga-flow"), indent=2))
        return

    from pynq import MMIO, Overlay

    ov = Overlay(args.bit)
    ips = list(ov.ip_dict.keys())
    mmio = MMIO(args.addr, 0x1000)
    # Soft reset, set bist_len=512, start back-to-back BIST
    mmio.write(0x00, 1)
    mmio.write(0x00, 0)
    mmio.write(0x14, 512)
    mmio.write(0x00, 0x04)

    import time
    t0 = time.monotonic()
    st = 0
    while time.monotonic() - t0 < 2.0:
        st = mmio.read(0x24)
        if st & 0x2:
            break
        time.sleep(0.001)

    in_cnt = mmio.read(0x18)
    out_cnt = mmio.read(0x1C)
    err_cnt = mmio.read(0x20)
    cycles = mmio.read(0x2C)
    print(json.dumps({
        "board": "PYNQ-ZU",
        "bitstream": args.bit,
        "ip_dict": ips,
        "in_count": in_cnt,
        "out_count": out_cnt,
        "err_count": err_cnt,
        "cycles": cycles,
        "pass": bool(st & 0x4) and in_cnt == 512 and out_cnt == 512 and err_cnt == 0,
    }, indent=2))


if __name__ == "__main__":
    main()
