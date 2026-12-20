"""Allow execution via `python -m fpga_flow`."""

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
