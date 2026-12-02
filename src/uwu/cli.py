"""Orion CLI (`uwu`). Skeleton — subcommands land in M1+."""

from __future__ import annotations

import argparse

from uwu import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="uwu", description="Orion workstation CLI")
    parser.add_argument("--version", action="version", version=f"uwu {__version__}")
    parser.parse_args(argv)
    print("uwu: Orion CLI skeleton (M0). See PLAN.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
