"""Pass 5A matched introductions with offline decisions and recorded drought forks."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from random import Random
from statistics import mean, median, pstdev

from . import config as c, evolution as evo, policy
from .calibration import prosperity
from .controllers import ecologist, expansionist, random_choice
from .engine import World
from .runs import Recorder, abundance, load_snapshot, verify_recording, write_json

PROTOCOL = "directed-evolution-5a-v1"
ECOLOGY = c.WOLF_PATROL_ECOLOGY
BASELINE_COMMIT = "84531aa76391e5021c5a89c494bb03d24c2a668a"
FOUNDER = "lantern_slug"
WARMUP = 10
DECISION_YEARS = 4
WITHDRAWAL_YEARS = 5
CONTROLLERS = {
    "random": random_choice.choose, "expansionist": expansionist.choose, "ecologist": ecologist.choose,
}
ARMS = ("native_only", "passive", *CONTROLLERS)


def sample(world):
    cells = defaultdict(set)
    prefix_lengths = Counter()
    mature_founders = 0
    for entity in world.entities.values():
        cells[entity.species].add((int(entity.x), int(entity.y)))
        if entity.species == c.FOUNDER:
            prefix_lengths[entity.invested] += 1
            mature_founders += entity.age >= world.maturity(c.FOUNDER)
    return {
        "tick": world.tick, **world.census(),
        "occupied_tiles": {key: len(cells[key]) for key in c.SPECIES},
        "founder_inherited_prefix_lengths": dict(prefix_lengths),
        "mature_founders": mature_founders,
        "carrion": round(sum(world.carcasses.values()), 6),
        "soil_nutrients": round(sum(world.soil), 6),
        "fruit_stock": round(sum(e.fruit or 0. for e in world.entities.values()), 6),
        "mean_land_detritus": round(sum(world.tile(*xy).detritus for xy in world.land) / len(world.land), 6),
        "mean_land_moisture": round(sum(world.tile(*xy).moisture for xy in world.land) / len(world.land), 6),
    }


def intervene(recorder, rng, recent, controller, *, context=None):
    world = recorder.world
    choices = {
        key: option for key, option in policy.options(world).items() if option["channel"] != "behavior"
    }
    observation = {
        "evolution": {"annual_budget": evo.BUDGET, "queued_genome": list(world.evolution.genome)},
        "choices": choices,
        "recent": recent,
    }
    if context is not None:
        observation["research"] = context
    raw = controller(deepcopy(observation), rng) if controller else policy.decision("hold", "Passive control.")
    choice = policy.validate(raw, observation)
    cost = evo.cost(choice.get("investments", []), choices)
    policy.apply(world, choice)
    entry = {
        "observation": observation, "choice": choice, "points_spent": cost,
        "remaining_points": evo.BUDGET-cost, "queue_after": list(world.evolution.genome),
        # The policy RNG is separate from every engine stream, including the historical strategy stream.
        "telemetry": {"strategy": f"pilot_{recorder.strategy}", "api_calls": 0},
    }
    recorder.event("decision", **entry)
    return {"tick": world.tick, **entry}


def segment(path, start, seed, arm, years, *, decisions=False, drought=False, decision_hook=None, observer=None,
            frame_stride=c.YEAR, console=True):
    world = load_snapshot(start)
    if drought:
        world.evolution.scenario = "drought"
        world.evolution.start = world.tick
    elif world.evolution.scenario == "drought":
        # Fixed-biome ecology resumes its ambient weather after the external pulse.
        world.evolution.scenario = "temperate"
        world.weather = world.natural_weather
    world.flows = Counter()
    initial = sample(world)
    recent = {**initial, "births": {}, "deaths": {}}
    rng = Random(f"{PROTOCOL}:{seed}:controller")
    log = []
    if observer is not None:
        observer.step(world)
    with Recorder(path, world, seed, arm, stride=frame_stride, frame_resources=False, console=console) as recorder:
        for _ in range(years):
            if decisions and arm != "native_only":
                if decision_hook is None:
                    log.append(intervene(recorder, rng, recent, CONTROLLERS.get(arm)))
                else:
                    entry = decision_hook(recorder, recent)
                    if entry is not None:
                        log.append(entry)
            for _ in range(c.YEAR):
                recorder.advance()
                if observer is not None:
                    observer.step(world)
            recent = recorder.history[-1]
            recent.update(sample(world))
            recent["resource_flows"] = {
                key: round(value, 6) for key, value in world.flows.items()
                if ":" not in key or key.startswith("food:")
            }
            if observer is not None:
                recent["lineage_observations"] = observer.year(world)
            world.flows.clear()
    return initial, recorder.history, recorder.first_losses, log


def replacement(rows, species):
    births = sum(row["births"].get(species, 0) for row in rows)
    deaths = sum(row["deaths"].get(species, 0) for row in rows)
    return {"births": births, "deaths": deaths, "births_per_death": births/deaths if deaths else None}


def native_outcomes(initial, rows, losses):
    native = {}
    for species in c.NATIVES:
        values = [abundance(row, species) for row in rows]
        rates = replacement(rows, species)
        dry_recovery = []
        previous = [abundance(initial, species), *values]
        for index, row in enumerate(rows[:-3]):
            if sum(event["dry"] for event in row["weather"]) >= 2 and values[index] < .9*previous[index]:
                dry_recovery.append(max(values[index+1:index+4]) >= .8*previous[index])
        ranges = [row["occupied_tiles"][species] for row in rows]
        persisted = initial["population"][species] > 0 and species not in losses and rows[-1]["population"][species] > 0
        thriving, floor, range_floor, volatility = prosperity(
            values, ranges, abundance(initial, species), initial["occupied_tiles"][species],
            rates["births_per_death"], dry_recovery, persisted,
        )
        native[species] = {
            "persisted": persisted,
            "thriving": thriving, "median_abundance": median(values), "median_occupied_tiles": median(ranges),
            "abundance_floor": floor, "range_floor": range_floor, "volatility": volatility,
            "dry_recovery_trials": len(dry_recovery),
            "dry_recovery_share": mean(dry_recovery) if dry_recovery else None, **rates,
        }
    return native


def summarize(initial, rows, losses, has_founders, *, decision_years=DECISION_YEARS):
    native = native_outcomes(initial, rows, losses)
    founder = None
    if has_founders:
        counts = [row["population"][c.FOUNDER] for row in rows]
        elapsed = rows[-1]["tick"] - initial["tick"]
        withdrawal = [row for row in rows if row["tick"] > initial["tick"] + decision_years*c.YEAR]
        rates = replacement(withdrawal, c.FOUNDER)
        persisted = c.FOUNDER not in losses and counts[-1] > 0
        founder = {
            "persisted": persisted, "extinction": losses.get(c.FOUNDER), "final_count": counts[-1],
            "median_count": median(counts), "peak_count": max(initial["population"][c.FOUNDER], *counts),
            "volatility": pstdev(counts)/mean(counts) if mean(counts) else None,
            "decision_phase": replacement(rows[:decision_years], c.FOUNDER),
            "post_intervention": rates,
            "post_intervention_replacement_observed": persisted and rates["births"] > 0
            and rates["births"] >= rates["deaths"],
            "observed_years": elapsed/c.YEAR,
        }
    return {
        "native_persisted": sum(row["persisted"] for row in native.values()),
        "native_thriving": sum(row["thriving"] for row in native.values()),
        "native": native, "founder": founder, "extinctions": losses,
    }


def resilience(ambient, disturbed):
    metrics = {
        **{s: [abundance(row, s) for row in ambient] for s in c.SPECIES},
        **{k: [row[k] for row in ambient] for k in ("mean_land_moisture", "soil_nutrients", "fruit_stock")},
    }
    result = {}
    pulse_close = DECISION_YEARS
    for key, reference in metrics.items():
        measured = [abundance(row, key) if key in c.SPECIES else row[key] for row in disturbed]
        ratio = [value/base if base > 0 else None for value, base in zip(measured, reference)]
        pulse_ratio = ratio[pulse_close]
        result[key] = {
            "pulse_end_ratio_to_ambient": pulse_ratio,
            "years_to_reach_90pct_of_ambient": next(
                (offset for offset, value in enumerate(ratio[pulse_close:]) if value is not None and value >= .90),
                None,
            ) if pulse_ratio is not None else None,
        }
    return result


def prepare_starts(root, seed):
    native = World(seed, ECOLOGY)
    for _ in range(WARMUP*c.YEAR):
        native.step()
        native.events.clear()
    native.evolution = evo.Evolution("temperate", native.tick)
    native_path, introduced_path = root / "native_start.json", root / "introduced_start.json"
    write_json(native_path, native.snapshot())
    introduced = load_snapshot(native_path)
    life = introduced.life
    introduced.streams["life"] = Random(f"{PROTOCOL}:{seed}:founding")
    introduced.introduce(c.SPECTATOR_FOUNDER_COUNT, species=FOUNDER)
    introduced.streams["life"] = life
    write_json(introduced_path, introduced.snapshot())
    return native_path, introduced_path


def run_seed(out, seed, verify):
    root = out / str(seed)
    root.mkdir()
    native_path, introduced_path = prepare_starts(root, seed)
    arms = {}
    for arm in ARMS:
        start = native_path if arm == "native_only" else introduced_path
        work = root / arm
        initial, common, losses, decisions = segment(
            work / "decision_phase", start, seed, arm, DECISION_YEARS, decisions=True)
        fork = work / "decision_phase" / "final.json"
        _, ambient, ambient_losses, _ = segment(work / "ambient", fork, seed, arm, WITHDRAWAL_YEARS)
        _, pulse, pulse_losses, _ = segment(work / "pulse", fork, seed, arm, 1, drought=True)
        _, recovery, recovery_losses, _ = segment(
            work / "recovery", work / "pulse" / "final.json", seed, arm, WITHDRAWAL_YEARS-1)
        disturbed = pulse + recovery
        if verify:
            for name in ("decision_phase", "ambient", "pulse", "recovery"):
                verify_recording(work / name)
        arms[arm] = {
            "initial": initial,
            "decisions": decisions,
            "ambient": summarize(initial, common + ambient, ambient_losses | losses, arm != "native_only"),
            "disturbed": summarize(initial, common + disturbed, recovery_losses | pulse_losses | losses,
                                   arm != "native_only"),
            "resilience": resilience(common + ambient, common + disturbed),
        }
    for arm in ARMS:
        comparison = {}
        for condition in ("ambient", "disturbed"):
            result = arms[arm][condition]
            comparison[condition] = {
                control: {
                    "native_persisted_delta": result["native_persisted"] - arms[control][condition]["native_persisted"],
                    "native_thriving_delta": result["native_thriving"] - arms[control][condition]["native_thriving"],
                    "native_median_abundance_delta": {
                        s: result["native"][s]["median_abundance"] -
                        arms[control][condition]["native"][s]["median_abundance"] for s in c.NATIVES
                    },
                    "founder_final_count_delta_vs_passive": result["founder"]["final_count"] -
                    arms[control][condition]["founder"]["final_count"] if result["founder"]
                    and control == "passive" else None,
                } for control in ("native_only", "passive")
            }
        arms[arm]["comparison"] = comparison
    return {"seed": seed, "replays_verified": verify, "arms": arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--cohort", choices=("development", "evaluation"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--verify", action="store_true", help="Replay every saved segment and check its final hash.")
    args = parser.parse_args()
    if args.jobs < 1 or len(args.seeds) != len(set(args.seeds)):
        parser.error("Use unique seeds and at least one worker.")
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "protocol": PROTOCOL, "baseline_commit": BASELINE_COMMIT, "ecology": ECOLOGY,
        "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]), "cohort": args.cohort, "seeds": args.seeds,
        "founder": FOUNDER, "founder_count": c.SPECTATOR_FOUNDER_COUNT, "warmup_years": WARMUP,
        "decision_years": DECISION_YEARS, "withdrawal_years": WITHDRAWAL_YEARS,
        "decision_budget": evo.BUDGET, "live_api_calls": 0,
    }
    write_json(args.out / "manifest.json", manifest)
    with ProcessPoolExecutor(max_workers=args.jobs) as workers:
        futures = [workers.submit(run_seed, args.out, seed, args.verify) for seed in args.seeds]
        results = [future.result() for future in futures]
    write_json(args.out / "pilot.json", {**manifest, "results": results})


if __name__ == "__main__":
    main()
