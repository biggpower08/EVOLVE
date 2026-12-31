"""Pass 5D matched evaluation for an empirical adaptive controller."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from random import Random

from . import config as c, evolution as evo
from .adaptation_effects import LineageLedger, read
from .controllers.empirical_ecologist import EVIDENCE_COMMIT, EVIDENCE_SEEDS, EmpiricalEcologist
from .research_followup import POLICIES, SPEND_CONTROL, compare, run_arm
from .research_pilot import ECOLOGY, FOUNDER, WARMUP, intervene, prepare_starts
from .runs import write_json

PROTOCOL = "empirical-adaptive-5d-v1"
EMPIRICAL = "empirical_ecologist"
ARMS = (*(arm for arm in POLICIES if arm not in ("ecologist", SPEND_CONTROL)), EMPIRICAL, SPEND_CONTROL)
ACTIVE = 5
WITHDRAWAL = 7
DEVELOPMENT = (211,)
EVALUATION = (5711, 5743, 5779)


class LocalFeedingLedger(LineageLedger):
    """Quarterly samples of locally reachable food, independent of digestive activation."""

    def __init__(self):
        super().__init__()
        self.visits = Counter()
        self.sampled = 0

    def step(self, world):
        super().step(world)
        if world.tick % c.STEPS_PER_SEASON:
            return
        sites = {
            "fruit": [(e.x, e.y) for e in world.entities.values() if (e.fruit or 0.) >= .06],
            "carrion": [(cell % world.width+.5, cell // world.width+.5)
                        for cell, stock in world.carcasses.items() if stock >= .06],
        }
        for entity in world.entities.values():
            if entity.species != c.FOUNDER:
                continue
            self.sampled += 1
            for food, radius in (("fruit", 4.), ("carrion", 2.)):
                self.visits[food] += any(
                    (x-entity.x)**2 + (y-entity.y)**2 <= radius**2 and
                    world.land_route(entity.x, entity.y, x, y) for x, y in sites[food]
                )

    def year(self, world):
        outcome = super().year(world, minimum_prefix=max(1, len(world.evolution.genome)))
        outcome["reachable_food"] = {food: self.visits[food]/max(1, self.sampled) for food in ("fruit", "carrion")}
        outcome["reachability_samples"] = self.sampled
        self.visits.clear()
        self.sampled = 0
        return outcome


def empirical_hook(seed, controller):
    rng = Random(f"{PROTOCOL}:{seed}:controller")
    opening = None

    def decide(recorder, recent):
        nonlocal opening
        if opening is None:
            opening = recent
        previous = recorder.history[-2] if len(recorder.history) >= 2 else opening
        assessment = {}

        def choose(observation, rng):
            choice, reasoning = controller.choose(observation)
            assessment.update(reasoning)
            return choice

        # Competitor rules receive their original observations. This policy sees the same
        # annual census plus its non-causal read-only local field measurements.
        context = {"previous": {key: previous[key] for key in ("tick", "population")}}
        entry = intervene(recorder, rng, recent, choose, context=context)
        recorder.event("empirical_assessment", assessment=assessment)
        return {**entry, "assessment": assessment}

    return decide


def run_seed(out, seed, archived_start, verify):
    root = out / str(seed)
    root.mkdir()
    if archived_start:
        native, introduced = (archived_start / str(seed) / f"{phase}_start.json"
                              for phase in ("native", "introduced"))
    else:
        native, introduced = prepare_starts(root, seed)
    arms = {}
    for arm in ((EMPIRICAL, SPEND_CONTROL) if archived_start else ARMS):
        controller = EmpiricalEcologist() if arm == EMPIRICAL else None
        schedule = arms[EMPIRICAL]["spend"] if arm == SPEND_CONTROL else ()
        result = run_arm(
            root, native if arm == "native_only" else introduced, seed, arm, schedule,
            verify=verify and arm in (EMPIRICAL, "passive"), decision_years=ACTIVE, withdrawal_years=WITHDRAWAL,
            decision_override=empirical_hook(seed, controller) if controller else None,
            observer_factory=LocalFeedingLedger if controller else None,
        )
        if controller:
            path = root / arm
            active = read(path / "decision_phase" / "yearly.json")
            withdrawal = read(path / "ambient" / "yearly.json")
            for previous, current in zip((active[-2], active[-1], *withdrawal[:-1]), (active[-1], *withdrawal)):
                controller.review(current, previous)
            result["probe_history"] = controller.purchases
        arms[arm] = result
    return {"seed": seed, "spend_matched": arms[SPEND_CONTROL]["spend"] == arms[EMPIRICAL]["spend"], "arms": arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", required=True, choices=("development", "evaluation"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--archive", type=Path, help="Pass 5A development folder for a two-arm checkout.")
    args = parser.parse_args()
    if args.jobs < 1 or (args.archive and args.cohort == "evaluation"):
        parser.error("Use at least one worker. Archived checkpoints are only for development.")
    seeds = DEVELOPMENT if args.cohort == "development" else EVALUATION
    arms = (EMPIRICAL, SPEND_CONTROL) if args.archive else ARMS
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "protocol": PROTOCOL, "evidence_commit": EVIDENCE_COMMIT, "evidence_seeds": EVIDENCE_SEEDS,
        "seeds": seeds, "arms": arms, "cohort": args.cohort, "ecology": ECOLOGY, "founder": FOUNDER,
        "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]), "annual_budget": evo.BUDGET, "warmup_years": WARMUP,
        "decision_years": ACTIVE, "withdrawal_years": WITHDRAWAL, "condition": "ambient", "live_api_calls": 0,
    }
    write_json(args.out / "manifest.json", manifest)
    with ProcessPoolExecutor(max_workers=args.jobs) as workers:
        tasks = [workers.submit(run_seed, args.out, seed, args.archive, index == 0) for index, seed in enumerate(seeds)]
        results = [task.result() for task in tasks]
    write_json(args.out / "empirical.json", {
        **manifest, "results": results,
        "policy_comparisons": {arm: compare(results, EMPIRICAL, arm) for arm in arms
                               if arm not in (EMPIRICAL, SPEND_CONTROL)},
        "matched_spend_comparison": compare(results, EMPIRICAL, SPEND_CONTROL, exact_spend=True),
    })


if __name__ == "__main__":
    main()
