#!/usr/bin/env python3
"""Thin entry point; each module remains directly executable."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MODULES = {
    "install": ROOT / "install/docker-compose/install.py",
    "admin": ROOT / "mcp/management/bootstrap.py",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in MODULES:
        print("Usage: python3 starter.py {install|admin} [module arguments]")
        print("  install --help   Prepare/start/inspect a Compose environment")
        print("  admin --help    Initialize the management MCP in a running gateway")
        return 0 if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help") else 2
    return subprocess.call([sys.executable, str(MODULES[sys.argv[1]]), *sys.argv[2:]])


if __name__ == "__main__":
    sys.exit(main())
