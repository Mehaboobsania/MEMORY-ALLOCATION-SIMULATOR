"""Command-line interface for the memory-allocation simulator."""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from typing import Optional

from .simulator import MemorySimulator, STRATEGIES


def builtin_scenario(sim: MemorySimulator) -> None:
    """A short demonstration scenario."""
    sim.allocate("A", 30)
    sim.allocate("B", 20)
    sim.allocate("C", 20)
    sim.free("B")
    sim.allocate("D", 15)
    sim.allocate("E", 25)
    sim.free("A")
    sim.free("C")
    sim.allocate("F", 40)


def run_trace(sim: MemorySimulator, lines) -> None:
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = shlex.split(line)
        cmd = parts[0].lower()
        try:
            if cmd in ("alloc", "allocate") and len(parts) == 3:
                name, size = parts[1], int(parts[2])
                ok = sim.allocate(name, size)
                print(f"allocate {name} {size}: {'OK' if ok else 'FAILED'}")
            elif cmd == "free" and len(parts) == 2:
                ok = sim.free(parts[1])
                print(f"free {parts[1]}: {'OK' if ok else 'FAILED'}")
            elif cmd == "compact":
                moved = sim.compact()
                print(f"compact: moved={moved}")
            elif cmd in ("map", "stats", "snapshot", "events"):
                pass  # printed at end; per-command prints handled below
                if cmd == "map":
                    print(sim.render_map())
                elif cmd == "stats":
                    print(json.dumps(sim.stats(), indent=2))
                elif cmd == "snapshot":
                    print(json.dumps(sim.snapshot(), indent=2))
                elif cmd == "events":
                    print(json.dumps(sim.events, indent=2))
            else:
                print(f"? unrecognized line: {line!r}", file=sys.stderr)
        except (ValueError, IndexError) as exc:
            print(f"! error on {line!r}: {exc}", file=sys.stderr)


def shell(sim: MemorySimulator) -> None:
    print("Commands: alloc NAME SIZE | free NAME | map | stats | compact | events | quit")
    while True:
        try:
            line = input("mem> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if line.strip().lower() in ("quit", "exit", "q"):
            return
        if line.strip():
            run_trace(sim, [line])
            # echo current map after mutations
            if line.split()[0].lower() in ("alloc", "allocate", "free", "compact"):
                print(sim.render_map())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="memory-allocation-simulator",
        description="Simulate contiguous memory allocation strategies.",
    )
    p.add_argument("--memory", type=int, default=100, help="total memory units (default: 100)")
    p.add_argument(
        "--strategy",
        choices=STRATEGIES,
        default="first-fit",
        help="allocation strategy (default: first-fit)",
    )
    p.add_argument("--json", action="store_true", help="print final snapshot as JSON")

    sub = p.add_subparsers(dest="mode")

    sub.add_parser("demo", help="run a built-in scenario (default)")
    t = sub.add_parser("trace", help="run a trace file (alloc/free/compact/map/stats)")
    t.add_argument("file", help="trace file path, or '-' for stdin")
    sub.add_parser("shell", help="interactive shell")
    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    sim = MemorySimulator(memory_size=args.memory, strategy=args.strategy)

    mode = args.mode or "demo"

    if mode == "shell":
        shell(sim)
    elif mode == "trace":
        if args.file == "-":
            run_trace(sim, sys.stdin.read().splitlines())
        else:
            with open(args.file, encoding="utf-8") as fh:
                run_trace(sim, fh.read().splitlines())
    else:
        builtin_scenario(sim)

    if args.json:
        print(json.dumps(sim.snapshot(), indent=2))
    else:
        print("\nFinal memory map:", sim.render_map())
        print(json.dumps(sim.stats(), indent=2))
    return 0
