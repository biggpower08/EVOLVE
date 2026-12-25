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

from . import config as c, evolution as evo
from .engine import World
from .policy import EVOLUTION_STRATEGIES, Gemini, STRATEGIES, choose, decision, introduction_observation, mock_transport
from .runs import (
    Recorder, Session, compare, load_snapshot, native_start, recorded_human, simulate, verify_recording, write_json,
)


def positive(raw):
    result = int(raw)
    if result <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def live_arguments(command):
    command.add_argument("--seed", type=int, help="reuse a world seed")
    command.add_argument("--preset", choices=c.PRESETS, default="smoke")
    command.add_argument("--out", type=Path)
    command.add_argument("--interval", type=positive, help="years between interventions")
    command.add_argument("--decisions", type=positive, help="number of interventions")
    command.add_argument("--founders", type=positive)
    command.add_argument("--budget", type=int, default=c.VARIANT_SLOTS, help="newborn slots per intervention")
    command.add_argument("--assets", type=Path, help="local sprite manifest")
    command.add_argument("--screenshot", type=Path, help="capture the opening frame and exit")
    command.add_argument("--controller", choices=STRATEGIES, default="human")
    command.add_argument("--policy", type=Path)
    command.add_argument("--allow-live", action="store_true", help="permit billed Gemini requests")
    command.add_argument("--rates", type=Path)
    command.add_argument("--automatic", action="store_true", help="run the selected controller when a decision is due")


def parser():
    root = argparse.ArgumentParser(prog="python -m woodland")
    sub = root.add_subparsers(dest="command")
    menu = sub.add_parser("menu", help="open the desktop main menu")
    menu.add_argument("--assets", type=Path)
    menu.add_argument("--screenshot", type=Path)
    run = sub.add_parser("run", help="record a headless native ecosystem")
    run.add_argument("--seed", type=int, help="reuse a world seed (default: generate one)")
    run.add_argument("--years", type=positive, default=10)
    run.add_argument("--out", type=Path)
    run.add_argument("--resume", type=Path, help="start from a recorded snapshot")
    run.add_argument("--ecology", choices=c.ECOLOGIES, default=c.DEFAULT_ECOLOGY)
    replay = sub.add_parser("replay", help="open a recording in the desktop viewer")
    replay.add_argument("path", type=Path)
    replay.add_argument("--screenshot", type=Path, help="render the opening frame to a PNG and exit")
    replay.add_argument("--assets", type=Path)
    verify = sub.add_parser("verify", help="re-simulate recorded choices and check the final hash")
    verify.add_argument("path", type=Path)
    play = sub.add_parser("play", help="open a human experiment with a matched passive arm")
    live_arguments(play)
    experiment = sub.add_parser("experiment", help="watch a selected controller run an experiment")
    live_arguments(experiment)
    experiment.set_defaults(controller=None, automatic=True)
    experiment.add_argument("--headless", action="store_true", help="record an offline automated experiment without a window")
    experiment.add_argument("--regional", action="store_true", help="record a 160×112 spectator experiment")
    experiment.add_argument("--food-web", action="store_true", help="use the opt-in coevolution ecology with --regional")
    experiment.add_argument("--scenario", choices=evo.SCENARIOS, help="set the matched environment for --food-web")
    sandbox = sub.add_parser("sandbox", help="edit and save an unrestricted, unscored woodland")
    live_arguments(sandbox)
    sandbox.add_argument("--introduce", action="store_true", help="introduce the population immediately")
    sandbox.add_argument("--resume", type=Path, help="load a sandbox.json checkpoint")
    visual_comparison = sub.add_parser("comparison", help="inspect a completed comparison in Pygame")
    visual_comparison.add_argument("path", type=Path)
    visual_comparison.add_argument("--screenshot", type=Path)
    visual_comparison.add_argument("--assets", type=Path)
    report = sub.add_parser("tournament-report", help="create an offline tournament report from completed comparisons")
    report.add_argument("path", type=Path, help="folder containing the comparison batches")
    report.add_argument("--report", type=Path, help="HTML output path, defaults to report.html inside the batch folder")
    report.add_argument("--rounds", type=positive, default=20)
    report.add_argument("--held-out", help="show a separate standings filter for these seed numbers")
    benchmark = sub.add_parser("compare", help="run matched headless strategy arms")
    benchmark.add_argument("--seeds", default="42")
    benchmark.add_argument("--strategies", help="comma-separated controller names")
    benchmark.add_argument("--preset", choices=c.PRESETS, default="smoke")
    benchmark.add_argument("--out", type=Path)
    benchmark.add_argument("--counterfactual", type=positive, help="compare a numbered decision with a hold from the same state")
    benchmark.add_argument("--interval", type=positive, help="override the decision interval for an unscored trial")
    benchmark.add_argument("--decisions", type=positive, help="override the count for an unscored trial")
    benchmark.add_argument("--policy", type=Path, help="trusted Python file exporting decide(observation)")
    benchmark.add_argument("--human-run", type=Path, help="completed human arm for the same seed and schedule")
    benchmark.add_argument("--native-checkpoint", type=Path,
                           help="branch an unscored comparison from a native calibration checkpoint")
    benchmark.add_argument("--scenario", choices=evo.SCENARIOS,
                           help="enable offline Pass 4 investments and the selected matched environment")
    benchmark.add_argument("--regional", action="store_true",
                           help="compare offline investments in the current spectator ecology")
    benchmark.add_argument("--behavioral", action="store_true",
                           help="use the Pass 4B ecology with --regional")
    benchmark.add_argument("--allow-live", action="store_true", help="explicitly allow live Gemini requests")
    benchmark.add_argument("--rates", type=Path, help="dated USD-per-million model rate table JSON")
    calibration = sub.add_parser("calibrate", help="measure native persistence and prosperity without an introduction")
    calibration.add_argument("--seeds", default="1-4")
    calibration.add_argument("--ecologies", default=c.DEFAULT_ECOLOGY)
    calibration.add_argument("--years", type=positive, default=10)
    calibration.add_argument("--jobs", type=positive, default=4)
    calibration.add_argument("--resume", action="store_true", help="continue checkpoints in the existing output directory")
    calibration.add_argument("--checkpoint-years", type=positive, default=10)
    calibration.add_argument("--budget-seconds", type=positive,
                             help="checkpoint each seed after this many CPU seconds at a year boundary")
    screening = calibration.add_mutually_exclusive_group()
    screening.add_argument("--stop-on-loss", action="store_true", help="short screening at first irreversible loss")
    screening.add_argument("--stop-after-losses", type=int, choices=range(1, len(c.NATIVES)+1),
                           help="stop once this many native lineages are irreversibly lost")
    calibration.add_argument("--out", type=Path)
    return root


def seed_set(raw):
    values = []
    for part in raw.split(","):
        first, sep, last = part.strip().removeprefix("-").partition("-")
        if sep:
            if part.strip().startswith("-") or not 0 <= int(last) - int(first) <= 9999:
                raise ValueError("Seed ranges must be ascending, with at most 10,000 entries")
            values.extend(range(int(first), int(last) + 1))
        else:
            values.append(int(part))
    return list(dict.fromkeys(values))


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


def choose_seed():
    return SystemRandom().randrange(1 << 32)


def run_live(args, output, progress=None):
    from .art import DEFAULT_ATLAS
    from .sandbox import Sandbox, sandbox_world
    from .viewer import play
    preset = c.PRESETS[args.preset]
    preset = c.Preset(preset.warmup, args.interval or preset.interval, args.decisions or preset.decisions, False)
    if not 0 <= args.budget <= 100:
        raise ValueError("Evolutionary budget must be between 0 and 100")
    regional = getattr(args, "regional", False)
    food_web = getattr(args, "food_web", False)
    scenario = getattr(args, "scenario", None)
    if (food_web and (not regional or args.allow_live)) or (scenario and not food_web):
        raise ValueError("Coevolution experiments require --regional and offline execution")
    if args.controller is None:
        args.controller = "passive" if regional else "heuristic"
    founders = args.founders or (c.SPECTATOR_FOUNDER_COUNT if regional else c.FOUNDER_COUNT)
    headless = getattr(args, "headless", False)
    if (headless or regional) and (args.controller in ("human", "gemini") or args.screenshot):
        raise ValueError("Recorded experiments require an offline automated controller")
    adapters = setup_adapters(args, [args.controller]) if args.controller != "human" else {}
    assets = args.assets or DEFAULT_ATLAS
    if args.command != "sandbox":
        print(f"  Native warm-up | {preset.warmup} years")
        if args.screenshot or headless or regional:
            total = c.YEAR*(preset.warmup+preset.interval*preset.decisions)
            ecology = c.COEVOLUTION_ECOLOGY if food_web else c.BURROW_ECOLOGY if regional else c.DEFAULT_ECOLOGY
            warmup_progress = (lambda tick, _: progress(tick, total)) if progress else None
            world, warmup, failures = native_start(args.seed, preset, output / "warmup", warmup_progress, ecology)
        else:
            from .desktop import warmup_window
            result = warmup_window(args.seed, preset, output / "warmup", assets)
            if result is None:
                return
            world, warmup, failures = result
        write_json(output / "eligibility.json", {"scored": False, "warmup_failures": failures})
        if food_web:
            world.evolution = evo.Evolution(scenario or "temperate", world.tick)
            native_state = world.snapshot()
        world.variant_slots = args.budget
        observation = introduction_observation(world)
        if args.controller == "human" and not args.screenshot:
            from .desktop import species_window
            species = species_window(observation, assets)
            if species is None:
                return
            selection = decision(species, "Player selected this species for introduction.")
            telemetry = {"strategy": "human", "source": "local", "api_calls": 0, "error": None,
                         "billed_usd": 0., "estimated_usd": 0.}
        else:
            controller = "passive" if args.controller == "human" else args.controller
            selection, telemetry = choose(controller, observation, world.streams["strategy"], adapters.get(controller))
        species = selection["action"]
        world.introduce(founders, species=species)
        label = c.FOUNDER_SPECIES[species].spec.name
        print(f"  Opening choice | {args.controller} chose {label} | {selection['justification']}")
        state = world.snapshot()
        arm_name = "experiment-passive" if args.controller == "passive" else args.controller
        recording = output / ("observation" if regional else arm_name)
        with ExitStack() as stack:
            sessions = []
            for arm, path in ((arm_name, recording), ("passive", output / "passive")):
                recorder = Recorder(path, World.restore(state), args.seed, arm,
                                    stride=1 if regional and arm == arm_name else c.STEPS_PER_SEASON,
                                    frame_resources=not regional)
                sessions.append(Session(stack.enter_context(recorder), preset, warmup))
            for session in sessions:
                recorder = session.recorder
                cumulative = recorder.cost(telemetry) if recorder.strategy == arm_name else None
                recorder.event("species_choice", choice=selection, observation=observation,
                               telemetry=telemetry, cumulative=cumulative, matched=recorder.strategy != arm_name)
            if headless or regional:
                session, passive = sessions
                while not session.finished:
                    if session.waiting:
                        session.auto(args.controller, adapters.get(args.controller))
                    session.advance(passive)
                    if progress:
                        progress(session.world.tick, total)
            else:
                return play(*sessions, args.seed, assets, args.controller, adapters, args.automatic, args.screenshot,
                            opening={"kind": "species_choice", "choice": selection})
        if food_web:
            with Recorder(output / "native", World.restore(native_state), args.seed, "native", c.YEAR) as native:
                simulate(native, preset.interval*preset.decisions)
        if regional and not headless:
            from .viewer import replay
            replay(recording, assets=assets)
        return recording
    resume, seed, path = args.resume, args.seed, output
    while True:
        checkpoint = json.loads(resume.read_text(encoding="utf-8")) if resume else None
        if checkpoint:
            world = World.restore(checkpoint["world"])
            if not world.sandbox:
                raise ValueError("A sandbox checkpoint is required")
            schedule = c.Preset(**checkpoint["preset"])
            seed = checkpoint["seed"]
        else:
            world = sandbox_world(seed, args.budget)
            schedule = preset
        with Recorder(path, world, seed, "sandbox") as recorder:
            session = Sandbox(recorder, schedule, checkpoint)
            if args.introduce and not checkpoint:
                session.edit("introduce", count=founders)
            action = play(session, None, seed, assets, args.controller, adapters, args.automatic, args.screenshot)
            print(f"  Sandbox checkpoint {session.save()}")
        if not action:
            return
        mode, value = action
        resume = value if mode == "load" else None
        seed = (choose_seed() if value is None else value) if mode == "new" else seed
        path = output.parent / datetime.now().strftime("sandbox-%Y%m%d-%H%M%S-%f")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    cli = parser()
    args = cli.parse_args(argv)
    args.command = args.command or "menu"
    output = getattr(args, "out", None) or Path("runs") / datetime.now().strftime(f"{args.command}-%Y%m%d-%H%M%S-%f")
    try:
        if args.command in ("run", "play", "sandbox", "experiment") and not getattr(args, "resume", None):
            if args.seed is None:
                args.seed = choose_seed()
            print(f"  Woodland seed {args.seed}")
        if args.command == "run":
            world = load_snapshot(args.resume) if args.resume else World(args.seed, args.ecology)
            with Recorder(output, world, None if args.resume else args.seed, "native",
                          max(1, args.years // 20) * c.STEPS_PER_SEASON) as recorder:
                simulate(recorder, args.years)
        elif args.command == "replay":
            from .art import DEFAULT_ATLAS
            from .viewer import replay
            replay(args.path, args.screenshot, args.assets or DEFAULT_ATLAS)
        elif args.command == "menu":
            from .desktop import menu
            menu(getattr(args, "assets", None), getattr(args, "screenshot", None))
        elif args.command == "comparison":
            from .desktop import comparison
            comparison(args.path, args.assets, args.screenshot)
        elif args.command == "verify":
            print(f"Verified {verify_recording(args.path)}")
        elif args.command == "tournament-report":
            from .tournament import write_report
            held_out = seed_set(args.held_out) if args.held_out else []
            print(write_report(args.path, args.report or args.path / "report.html", args.rounds, held_out).resolve())
        elif args.command == "calibrate":
            from .calibration import calibrate
            ecologies = list(dict.fromkeys(args.ecologies.split(",")))
            if not all(name in c.ECOLOGIES for name in ecologies):
                raise ValueError(f"Ecologies are {', '.join(c.ECOLOGIES)}")
            loss_limit = 1 if args.stop_on_loss else args.stop_after_losses or 0
            ranking = calibrate(seed_set(args.seeds), ecologies, args.years, args.jobs, output,
                                loss_limit, args.resume, args.checkpoint_years, args.budget_seconds)
            for row in ranking:
                assessed = row["total"] - row["budget_paused"]
                persistence = (f"{row['persistent']}/{assessed} persistent" if assessed
                               else "persistence pending")
                prosperity = (f"{row['all_nine_thriving']}/{row['complete']} completed trials with all nine thriving"
                              if row["complete"] else "no complete prosperity windows")
                print(f"  {row['ecology']} | {persistence} | {prosperity}")
                if row["budget_paused"]:
                    print(f"    Paused at the CPU budget in {row['budget_paused']}/{row['total']} trials")
                if row["at_least_two_native_losses"]:
                    print(f"    Two or more native losses in {row['at_least_two_native_losses']}/{row['total']} trials")
        elif args.command in ("play", "experiment", "sandbox"):
            run_live(args, output)
        else:
            seeds = seed_set(args.seeds)
            scenario = args.scenario or ("temperate" if args.regional else None)
            defaults = "passive,random,expansionist,preservationist,specialist" if scenario else "passive,random,heuristic,mock"
            strategies = list(dict.fromkeys(value.strip() for value in (args.strategies or defaults).split(",")))
            allowed = EVOLUTION_STRATEGIES if scenario else STRATEGIES
            if any(strategy not in allowed for strategy in strategies):
                raise ValueError(f"Strategies must be among {', '.join(allowed)}")
            if scenario and (args.allow_live or args.preset != "smoke"):
                raise ValueError("Evolution scenarios use offline, unscored comparisons")
            if "human" in strategies and len(seeds) != 1:
                raise ValueError("Compare a human recording against one matching seed at a time")
            preset = c.PRESETS[args.preset]
            if args.interval or args.decisions:
                preset = c.Preset(preset.warmup, args.interval or preset.interval,
                                  args.decisions or preset.decisions, False)
            if args.counterfactual and args.counterfactual > preset.decisions:
                raise ValueError("Counterfactual decision exceeds the decision count")
            compare(seeds, strategies, preset, output, setup_adapters(args, strategies), args.counterfactual,
                    args.native_checkpoint, scenario, regional=args.regional, behavioral=args.behavioral)
    except (ValueError, OSError, KeyError) as error:
        cli.exit(2, f"woodland: {error}\n")


if __name__ == "__main__":
    main()
