"""Local play, headless experiments and recorded replay."""

from contextlib import ExitStack
from datetime import date, datetime
import argparse
import importlib.util
import json
import math
from pathlib import Path
from random import SystemRandom
import sys

from . import config as c
from .engine import World
from .policy import Gemini, STRATEGIES, mock_transport
from .runs import (
    Recorder, Session, compare, load_snapshot, native_start, recorded_human, simulate, verify_recording, write_json,
)


def positive(raw):
    result = int(raw)
    if result <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def parser():
    root = argparse.ArgumentParser(prog="python -m woodland")
    sub = root.add_subparsers(required=True, dest="command")
    run = sub.add_parser("run", help="record a headless native ecosystem")
    run.add_argument("--seed", type=int, help="reuse a world seed (default: generate one)")
    run.add_argument("--years", type=positive, default=10)
    run.add_argument("--out", type=Path)
    run.add_argument("--resume", type=Path, help="start from a recorded snapshot")
    replay = sub.add_parser("replay", help="open a recording in the desktop viewer")
    replay.add_argument("path", type=Path)
    replay.add_argument("--screenshot", type=Path, help="render the opening frame to a PNG and exit")
    verify = sub.add_parser("verify", help="re-simulate recorded choices and check the final hash")
    verify.add_argument("path", type=Path)
    play = sub.add_parser("play", help="play a live, unscored sandbox with a matched passive arm")
    play.add_argument("--seed", type=int, help="reuse a world seed (default: generate one)")
    play.add_argument("--preset", choices=c.PRESETS, default="smoke")
    play.add_argument("--out", type=Path)
    play.add_argument("--interval", type=positive, help="override the decision interval in years")
    play.add_argument("--decisions", type=positive, help="override the number of decisions")
    benchmark = sub.add_parser("compare", help="run matched headless strategy arms")
    benchmark.add_argument("--seeds", default="42")
    benchmark.add_argument("--strategies", default="passive,random,heuristic,mock")
    benchmark.add_argument("--preset", choices=c.PRESETS, default="smoke")
    benchmark.add_argument("--out", type=Path)
    benchmark.add_argument("--counterfactual", type=positive, help="compare a numbered decision with a hold from the same state")
    benchmark.add_argument("--interval", type=positive, help="override the decision interval for an unscored trial")
    benchmark.add_argument("--decisions", type=positive, help="override the count for an unscored trial")
    benchmark.add_argument("--policy", type=Path, help="trusted Python file exporting decide(observation)")
    benchmark.add_argument("--human-run", type=Path, help="completed human arm for the same seed and schedule")
    benchmark.add_argument("--allow-live", action="store_true", help="explicitly allow live Gemini requests")
    benchmark.add_argument("--rates", type=Path, help="dated USD-per-million model rate table JSON")
    return root


def setup_adapters(args, strategies):
    adapters = {"mock": Gemini("synthetic", transport=mock_transport)}
    if "human" in strategies:
        if not args.human_run:
            raise ValueError("The human strategy requires --human-run")
        adapters["human_summary"], adapters["human"] = recorded_human(args.human_run)
    if "python" in strategies:
        if not args.policy:
            raise ValueError("The python strategy requires --policy")
        spec = importlib.util.spec_from_file_location("woodland_local_policy", args.policy)
        if spec is None or spec.loader is None:
            raise ValueError("Expected a Python policy file")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not callable(getattr(module, "decide", None)):
            raise ValueError("The policy file must export decide(observation)")
        adapters["python"] = module.decide
    if "gemini" in strategies:
        if not args.allow_live:
            raise ValueError("The Gemini strategy requires --allow-live")
        adapter = Gemini.local()
        if args.rates:
            table = json.loads(args.rates.read_text(encoding="utf-8"))
            rates = table["models"][adapter.model]
            day = date.fromisoformat(table["date"])
            for key in ("input", "output"):
                value = rates[key]
                if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                    raise ValueError(f"Invalid Gemini {key} rate")
            adapter.rates = {"date": day.isoformat(), **rates}
        adapters["gemini"] = adapter
    return adapters


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    cli = parser()
    args = cli.parse_args()
    output = getattr(args, "out", None) or Path("runs") / datetime.now().strftime(f"{args.command}-%Y%m%d-%H%M%S-%f")
    try:
        if args.command in ("run", "play") and not getattr(args, "resume", None):
            if args.seed is None:
                args.seed = SystemRandom().randrange(1 << 32)
            print(f"  Woodland seed {args.seed}")
        if args.command == "run":
            world = load_snapshot(args.resume) if args.resume else World(args.seed)
            with Recorder(output, world, None if args.resume else args.seed, "native",
                          max(1, args.years // 20) * c.STEPS_PER_SEASON) as recorder:
                simulate(recorder, args.years)
        elif args.command == "replay":
            from .viewer import replay
            replay(args.path, args.screenshot)
        elif args.command == "verify":
            print(f"Verified {verify_recording(args.path)}")
        elif args.command == "play":
            from .viewer import play
            preset = c.PRESETS[args.preset]
            preset = c.Preset(preset.warmup, args.interval or preset.interval, args.decisions or preset.decisions, False)
            world, warmup, failures = native_start(args.seed, preset, output / "warmup")
            write_json(output / "eligibility.json", {"scored": False, "warmup_failures": failures})
            world.introduce()
            state = world.snapshot()
            with ExitStack() as stack:
                sessions = [
                    Session(stack.enter_context(Recorder(output / arm, World.restore(state), args.seed, arm)),
                            preset, warmup) for arm in ("human", "passive")
                ]
                play(*sessions, args.seed)
        else:
            seeds = list(dict.fromkeys(int(value) for value in args.seeds.split(",")))
            strategies = list(dict.fromkeys(value.strip() for value in args.strategies.split(",")))
            if any(strategy not in STRATEGIES for strategy in strategies):
                raise ValueError(f"Strategies must be among {', '.join(STRATEGIES)}")
            if "human" in strategies and len(seeds) != 1:
                raise ValueError("Compare a human recording against one matching seed at a time")
            preset = c.PRESETS[args.preset]
            if args.interval or args.decisions:
                preset = c.Preset(preset.warmup, args.interval or preset.interval,
                                  args.decisions or preset.decisions, False)
            if args.counterfactual and args.counterfactual > preset.decisions:
                raise ValueError("Counterfactual decision exceeds the decision count")
            compare(seeds, strategies, preset, output, setup_adapters(args, strategies), args.counterfactual)
    except (ValueError, OSError, KeyError) as error:
        cli.exit(2, f"woodland: {error}\n")


if __name__ == "__main__":
    main()
