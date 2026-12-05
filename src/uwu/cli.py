"""Orion CLI (`uwu`).

Subcommands land per milestone. M1: ``doctor`` and ``init`` are real; M2 adds
``mode``, ``gateway``, ``models``; M3 adds ``sandbox``, ``mcp``; M7 adds
``eval``, ``report``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from uwu import __version__
from uwu.config.profiles import (
    get_active_profiles,
    list_available_hardware,
    list_available_modes,
    set_active_profiles,
)
from uwu.doctor import collect, recommend, render_json, render_text, verify_local
from uwu.gateway import (
    gateway_status,
    generate_gateway_config,
    start_gateway_container,
    stop_gateway_container,
    validate_config,
)
from uwu.init import init_project
from uwu.mcp import (
    mcp_add,
    mcp_list,
    mcp_logs,
    mcp_remove,
    mcp_start,
    mcp_stop,
)
from uwu.sandbox import run_sandbox

_STUBS = {
    "eval": "M7",
    "report": "M7",
}


def _cmd_doctor(args: argparse.Namespace) -> int:
    if args.verify_local:
        success, msg = verify_local()
        print(msg)
        return 0 if success else 1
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


def _cmd_mode(args: argparse.Namespace) -> int:
    if args.show:
        mode, hardware = get_active_profiles()
        print(f"mode: {mode}")
        print(f"hardware: {hardware}")
        return 0

    if not args.mode and not args.hardware:
        print("uwu mode: error: specify --mode or --hardware", file=sys.stderr)
        return 1

    current_mode, current_hardware = get_active_profiles()
    new_mode = args.mode or current_mode
    new_hardware = args.hardware or current_hardware

    # Validate
    if new_mode not in list_available_modes():
        print(f"uwu mode: error: unknown mode '{new_mode}'", file=sys.stderr)
        print(f"Available modes: {', '.join(list_available_modes())}")
        return 1
    if new_hardware not in list_available_hardware():
        print(f"uwu mode: error: unknown hardware tier '{new_hardware}'", file=sys.stderr)
        print(f"Available hardware tiers: {', '.join(list_available_hardware())}")
        return 1

    # Set active profiles
    set_active_profiles(new_mode, new_hardware)

    # Regenerate gateway config
    config_path = generate_gateway_config(new_mode, new_hardware)
    print(f"Generated gateway config: {config_path}")

    # Validate config
    valid, output = validate_config(config_path)
    if not valid:
        print(f"Config validation failed: {output}", file=sys.stderr)
        return 1

    # Restart gateway if running
    from uwu.gateway import gateway_container_running

    if gateway_container_running():
        print("Restarting gateway container...")
        stop_gateway_container()
        success, msg = start_gateway_container(config_path, new_hardware)
        print(msg)
        if not success:
            return 1
    else:
        print("Gateway not running. Use 'uwu gateway start' to start it.")

    print(f"Mode: {new_mode}, Hardware: {new_hardware}")
    return 0


def _cmd_gateway(args: argparse.Namespace) -> int:
    if args.action == "status":
        status = gateway_status()
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print(f"Running: {status['running']}")
            print(f"Container: {status['container'] or 'N/A'}")
            print(f"Mode: {status['mode']}")
            print(f"Hardware: {status['hardware']}")
            print(
                f"Config: {status['config_path']} ({'exists' if status['config_exists'] else 'missing'})"
            )
            print(f"Endpoint: {status['endpoint'] or 'N/A'}")
        return 0

    if args.action == "start":
        mode, hardware = get_active_profiles()
        config_path = generate_gateway_config(mode, hardware)
        valid, output = validate_config(config_path)
        if not valid:
            print(f"Config validation failed: {output}", file=sys.stderr)
            return 1
        success, msg = start_gateway_container(config_path, hardware)
        print(msg)
        return 0 if success else 1

    if args.action == "stop":
        success, msg = stop_gateway_container()
        print(msg)
        return 0 if success else 1

    if args.action == "config":
        mode, hardware = get_active_profiles()
        config_path = generate_gateway_config(mode, hardware)
        print(config_path.read_text())
        return 0

    if args.action == "validate":
        mode, hardware = get_active_profiles()
        config_path = generate_gateway_config(mode, hardware)
        valid, output = validate_config(config_path)
        if valid:
            print("Config is valid")
        else:
            print(f"Config validation failed: {output}", file=sys.stderr)
        return 0 if valid else 1

    return 1


def _cmd_models(args: argparse.Namespace) -> int:
    if args.action == "list":
        from uwu.config.profiles import load_hardware_profile

        _mode, hardware = get_active_profiles()
        hw_profile = load_hardware_profile(hardware)
        aliases = hw_profile.get("aliases", {})
        if args.json:
            print(json.dumps(aliases, indent=2))
        else:
            for alias, target in aliases.items():
                ollama_tag = target.get("ollama_tag", target["model"])
                print(f"{alias}: {target['model']} (ollama: {ollama_tag}, ctx={target['context']})")
        return 0

    if args.action == "suggest":
        # Suggest models based on hardware tier (Ollama tags)
        _mode, hardware = get_active_profiles()
        suggestions = {
            "vram-6": {
                "fast": "qwen3:4b",
                "coder": "qwen2.5-coder:7b",
                "embed": "bge-m3",
            },
            "vram-12": {
                "fast": "qwen3:8b",
                "coder": "qwen2.5-coder:14b",
                "heavy": "qwen2.5:14b",
                "embed": "bge-m3",
                "smart": "deepseek-r1:14b",
            },
            "vram-24": {
                "fast": "qwen3:14b",
                "coder": "qwen2.5-coder:32b",
                "heavy": "qwen2.5:32b",
                "embed": "bge-m3",
                "smart": "deepseek-r1:32b",
            },
            "cpu-only": {
                "fast": "qwen3:4b",
                "coder": "qwen2.5-coder:7b",
                "embed": "bge-m3",
            },
        }
        suggested = suggestions.get(hardware, {})
        if args.json:
            print(json.dumps(suggested, indent=2))
        else:
            for alias, model in suggested.items():
                print(f"{alias}: {model}")
        return 0

    if args.action == "pull":
        if not args.model:
            print("uwu models pull: error: specify --model", file=sys.stderr)
            return 1
        # Use llama-swap's model pull or ollama pull
        print(f"Pulling model: {args.model}")
        import subprocess

        try:
            result = subprocess.run(
                ["ollama", "pull", args.model], capture_output=True, text=True, timeout=600
            )
            print(result.stdout)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            return result.returncode
        except FileNotFoundError:
            print("Error: ollama not found in PATH", file=sys.stderr)
            return 1
        except subprocess.TimeoutExpired:
            print("Pull timed out", file=sys.stderr)
            return 1

    if args.action == "bench":
        # Run context-length test and tool-call bench
        print("Running model benchmarks...")
        from uwu.models.bench import run_context_test, run_tool_call_bench

        _mode, hardware = get_active_profiles()
        hw_profile = load_hardware_profile(hardware)
        aliases = hw_profile.get("aliases", {})

        results = {}
        for alias in ["fast", "coder"]:
            if alias in aliases:
                print(f"\n--- Benchmarking {alias} ({aliases[alias]['model']}) ---")
                ctx_result = run_context_test(alias, aliases[alias]["context"])
                results[f"{alias}_context"] = ctx_result
                tool_result = run_tool_call_bench(alias)
                results[f"{alias}_tool_call"] = tool_result

        if args.json:
            print(json.dumps(results, indent=2))
        else:
            for name, result in results.items():
                print(f"{name}: {result}")

        return 0

    return 1


def _cmd_sandbox(args: argparse.Namespace) -> int:
    if args.action == "run":
        if not args.code:
            print("uwu sandbox run: error: specify --code or -c", file=sys.stderr)
            return 1

        # Parse env vars
        env_dict = {}
        for e in args.env:
            if "=" in e:
                key, value = e.split("=", 1)
                env_dict[key] = value

        exit_code, stdout, stderr = run_sandbox(
            code=args.code,
            lang=args.lang,
            cpus=args.cpus,
            mem_gb=args.mem,
            net=args.net,
            allow_write=args.allow_write,
            env=env_dict,
            timeout=args.timeout,
            approve_network=args.approve_network,
        )

        if stdout:
            print(stdout, end="")
        if stderr:
            print(stderr, file=sys.stderr)
        return exit_code

    if args.action == "config":
        from uwu.sandbox import get_sandbox_config

        config = get_sandbox_config()
        if args.json:
            print(json.dumps(config, indent=2))
        else:
            for key, value in config.items():
                print(f"{key}: {value}")
        return 0

    return 1


def _cmd_mcp(args: argparse.Namespace) -> int:
    # Parse env vars
    env_dict = {}
    for e in args.env:
        if "=" in e:
            key, value = e.split("=", 1)
            env_dict[key] = value

    # Parse args string
    args_list = []
    if args.args:
        import shlex

        args_list = shlex.split(args.args)

    if args.action == "add":
        if not args.name or not args.cmd:
            print("uwu mcp add: error: specify NAME and --cmd", file=sys.stderr)
            return 1

        success, msg = mcp_add(
            name=args.name,
            cmd=args.cmd,
            args=args_list,
            env=env_dict,
            lang=args.lang,
            cpus=args.cpus,
            mem_gb=args.mem,
            net=args.net,
            allow_write=args.allow_write,
        )
        print(msg)
        return 0 if success else 1

    if args.action == "remove":
        if not args.name:
            print("uwu mcp remove: error: specify NAME", file=sys.stderr)
            return 1

        success, msg = mcp_remove(args.name)
        print(msg)
        return 0 if success else 1

    if args.action == "list":
        servers = mcp_list()
        if args.json:
            print(json.dumps(servers, indent=2))
        else:
            if not servers:
                print("No MCP servers configured")
            else:
                for name, server in servers.items():
                    status = "running" if server.get("running") else "stopped"
                    print(f"{name} [{status}]: {server['cmd']} {' '.join(server.get('args', []))}")
        return 0

    if args.action == "start":
        if not args.name:
            print("uwu mcp start: error: specify NAME", file=sys.stderr)
            return 1

        success, msg = mcp_start(args.name, approve_network=args.approve_network)
        print(msg)
        return 0 if success else 1

    if args.action == "stop":
        if not args.name:
            print("uwu mcp stop: error: specify NAME", file=sys.stderr)
            return 1

        success, msg = mcp_stop(args.name)
        print(msg)
        return 0 if success else 1

    if args.action == "logs":
        if not args.name:
            print("uwu mcp logs: error: specify NAME", file=sys.stderr)
            return 1

        success, msg = mcp_logs(args.name, lines=args.lines)
        if success:
            print(msg)
        else:
            print(msg, file=sys.stderr)
        return 0 if success else 1

    return 1


def _cmd_stub(name: str, _args: argparse.Namespace) -> int:
    print(f"uwu {name}: not yet implemented (planned {_STUBS[name]}). See PLAN.md.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="uwu", description="Orion workstation CLI")
    parser.add_argument("--version", action="version", version=f"uwu {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    # doctor
    p_doc = sub.add_parser("doctor", help="Check GPU/RAM/session/disk/Docker; recommend tier+mode")
    p_doc.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_doc.add_argument(
        "--verify-local",
        action="store_true",
        help="Prove the local-mode guarantee (M2)",
    )
    p_doc.set_defaults(func=_cmd_doctor)

    # init
    p_init = sub.add_parser("init", help="Create .workstation.yaml, AGENTS.md and folders")
    p_init.add_argument("path", nargs="?", default=".", help="Project directory (default: .)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing files")
    p_init.set_defaults(func=_cmd_init)

    # mode
    p_mode = sub.add_parser("mode", help="Set active mode (local|hybrid) and/or hardware tier")
    p_mode.add_argument("--mode", choices=list_available_modes(), help="Set mode")
    p_mode.add_argument("--hardware", choices=list_available_hardware(), help="Set hardware tier")
    p_mode.add_argument("--show", action="store_true", help="Show current mode and hardware")
    p_mode.set_defaults(func=_cmd_mode)

    # gateway
    p_gateway = sub.add_parser("gateway", help="Manage the model gateway container")
    p_gateway.add_argument("action", choices=["start", "stop", "status", "config", "validate"])
    p_gateway.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_gateway.set_defaults(func=_cmd_gateway)

    # models
    p_models = sub.add_parser("models", help="Manage and benchmark models")
    p_models.add_argument("action", choices=["list", "suggest", "pull", "bench"])
    p_models.add_argument("--model", help="Model name for pull action")
    p_models.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_models.set_defaults(func=_cmd_models)

    # sandbox
    p_sandbox = sub.add_parser("sandbox", help="Ephemeral containers for code execution")
    p_sandbox.add_argument("action", choices=["run", "config"])
    p_sandbox.add_argument("-c", "--code", help="Code to execute (for run action)")
    p_sandbox.add_argument("--lang", choices=["python", "node", "bash"], help="Language runtime")
    p_sandbox.add_argument("--cpus", type=float, help="CPU cores limit")
    p_sandbox.add_argument("--mem", type=float, help="Memory limit in GB")
    p_sandbox.add_argument("--net", choices=["none", "host", "bridge"], help="Network mode")
    p_sandbox.add_argument(
        "--allow-write", action="append", default=[], help="Bind mount paths for writing"
    )
    p_sandbox.add_argument(
        "--env", action="append", default=[], help="Environment variables (KEY=VAL)"
    )
    p_sandbox.add_argument("--timeout", type=int, default=60, help="Execution timeout in seconds")
    p_sandbox.add_argument(
        "--approve-network",
        action="store_true",
        help="Approve host/bridge networking (C5 T3)",
    )
    p_sandbox.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_sandbox.set_defaults(func=_cmd_sandbox)

    # mcp
    p_mcp = sub.add_parser("mcp", help="MCP server management")
    p_mcp.add_argument("action", choices=["add", "remove", "list", "start", "stop", "logs"])
    p_mcp.add_argument("name", nargs="?", help="Server name")
    p_mcp.add_argument("--cmd", help="Command to start the server (for add)")
    p_mcp.add_argument(
        "--args", help="Arguments for the command (space-separated, quote if needed)"
    )
    p_mcp.add_argument(
        "--env",
        action="append",
        default=[],
        help="Env var NAMES to expose (values resolved from .env/host env at "
        "start; KEY=VAL accepted but the value is ignored on add)",
    )
    p_mcp.add_argument("--lang", choices=["python", "node", "bash"], help="Language runtime")
    p_mcp.add_argument("--cpus", type=float, help="CPU cores limit")
    p_mcp.add_argument("--mem", type=float, help="Memory limit in GB")
    p_mcp.add_argument("--net", choices=["none", "host", "bridge"], help="Network mode")
    p_mcp.add_argument(
        "--allow-write", action="append", default=[], help="Bind mount paths for writing"
    )
    p_mcp.add_argument("--lines", type=int, default=100, help="Number of log lines to show")
    p_mcp.add_argument(
        "--approve-network",
        action="store_true",
        help="Approve host/bridge networking (C5 T3)",
    )
    p_mcp.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_mcp.set_defaults(func=_cmd_mcp)

    # Stubs for future milestones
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
