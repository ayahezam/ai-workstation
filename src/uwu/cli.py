"""Orion CLI (`uwu`).

Subcommands land per milestone. M1: ``doctor`` and ``init`` are real; the rest
are placeholders that print where they will land.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from uwu import __version__
from uwu.doctor import collect, recommend, render_json, render_text
from uwu.init import init_project

_STUBS = {
    "mode": "M2",
    "gateway": "M2",
    "models": "M2",
    "sandbox": "M3",
    "mcp": "M3",
    "eval": "M7",
    "report": "M7",
}


def _cmd_doctor(args: argparse.Namespace) -> int:
    if args.verify_local:
        # Nonzero until M2: a verify command must never report success it did not
        # achieve (a caller could treat exit 0 as "local guarantee holds").
        print(
            "uwu doctor --verify-local: error: not yet implemented (M2).",
            file=sys.stderr,
        )
        return 2
    report = collect()
    rec = recommend(report)
    if args.json:
        print(render_json(report, rec))
    else:
        print(render_text(report, rec))
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.path)
    for action in init_project(root, force=args.force):
        print(action)
    print(f"uwu init: done in {root}")
    return 0


def _cmd_stub(name: str, _args: argparse.Namespace) -> int:
    print(f"uwu {name}: not yet implemented (planned {_STUBS[name]}). See PLAN.md.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="uwu", description="Orion workstation CLI")
    parser.add_argument("--version", action="version", version=f"uwu {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_doc = sub.add_parser("doctor", help="Check GPU/RAM/session/disk/Docker; recommend tier+mode")
    p_doc.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_doc.add_argument(
        "--verify-local",
        action="store_true",
        help="Prove the local-mode guarantee (stub until M2)",
    )
    p_doc.set_defaults(func=_cmd_doctor)

    p_init = sub.add_parser("init", help="Create .workstation.yaml, AGENTS.md and folders")
    p_init.add_argument("path", nargs="?", default=".", help="Project directory (default: .)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing files")
    p_init.set_defaults(func=_cmd_init)

    for name, milestone in _STUBS.items():
        p = sub.add_parser(name, help=f"Placeholder ({milestone})")
        p.set_defaults(func=lambda a, n=name: _cmd_stub(n, a))

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
