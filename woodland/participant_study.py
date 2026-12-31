"""Separate terminal experiment and matched offline participant pilot."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path
from random import Random
from statistics import mean

from . import config as c, evolution as evo
from .adaptation_effects import read
from .controllers import adaptive_ecologist, empirical_ecologist
from .engine import digest
from .investment_evidence import audit
from .research_empirical import LocalFeedingLedger
from .research_followup import compare
from .research_pilot import CONTROLLERS, ECOLOGY, FOUNDER, prepare_starts, segment, summarize
from .runs import abundance, verify_recording, write_json
from . import shared_decisions as shared

BASELINE = "15ddb0d92328766eeec9da8527c811abb8591f0d"
PROTOCOL = "shared-participant-pilot-6a-v1"
DEFAULT_ARMS = ("human", "mock_model", "native_only", "passive", "random")
ARMS = (*DEFAULT_ARMS, "expansionist", "ecologist", "adaptive_ecologist", "empirical_ecologist",
        "matched_spend_random")


class SharedLedger(LocalFeedingLedger):
    def __init__(self):
        super().__init__()
        self.behavior = {}
        self.first = {}

    def step(self, world):
        super().step(world)
        sampled = world.tick % 4 == 0
        if not sampled and not world.evolution.genome:
            return
        for animal in world.entities.values():
            if animal.species in c.PATCHES:
                continue
            if animal.species == c.FOUNDER:
                for slot in range(1, animal.invested+1):
                    self.first.setdefault(slot, world.tick)
            if sampled:
                self.behavior.setdefault(animal.species, Counter())[animal.action] += 1

    def year(self, world):
        summary = super().year(world)
        summary.update(sampled_behavior=self.behavior, first_acquired_tick=self.first.copy())
        self.behavior = {}
        return summary


class TerminalParticipant:
    def __init__(self, receive=input, show=print, *, mode="interactive"):
        self.receive, self.show, self.mode = receive, show, mode

    def propose(self, observation):
        recent = observation["recent"]
        self.show(f"Decision {observation['decision_number']} | year {observation['tick']//c.YEAR} | "
                  f"{observation['remaining_budget']} points")
        self.show("Population | " + "  ".join(f"{k} {v}" for k, v in recent["population"].items()))
        self.show("Recent births/deaths | " + "  ".join(
            f"{s} {recent['births'].get(s, 0)}/{recent['deaths'].get(s, 0)}" for s in recent["population"]
        ))
        for name, data in observation["choices"].items():
            self.show(f"  {name} ({data['cost']}) {data.get('tradeoff', '')}")
        full_views = 0
        while True:
            command = self.receive("Buy comma-separated traits, hold, inspect, or behavior: ").strip()
            if command == "inspect":
                self.show(json.dumps(observation, ensure_ascii=False, indent=2))
                full_views += 1
            elif command == "behavior":
                samples = recent.get("lineage_observations", {}).get("sampled_behavior", {})
                self.show(json.dumps(samples, ensure_ascii=False, indent=2) if samples else
                          "No observed behavior window yet. Hold is available.")
            else:
                break
        names = [] if command == "hold" else [s.strip() for s in command.split(",")]
        result = shared.describe(
            names, problem=self.receive("Ecological problem: "), benefit=self.receive("Expected benefit: "),
            cost=self.receive("Expected ecological cost: "),
            alternative=self.receive("One legal alternative to consider: ").strip(),
            reason=self.receive("Why consider that alternative? "),
            metric=self.receive(f"Prediction metric ({', '.join(shared.METRICS)}): ").strip(),
            direction=self.receive("Change by the target year (up/down/same): ").strip(),
        )
        return result, {"human_workflow": self.mode, "full_observation_views": full_views}


def _program(arm, seed, schedule):
    rng = Random(f"{PROTOCOL}:{seed}:{arm}")
    empirical = empirical_ecologist.EmpiricalEcologist() if arm == "empirical_ecologist" else None

    def propose(observation):
        if arm == "passive":
            return shared.describe(), {}
        if arm == "matched_spend_random":
            target = schedule[observation["decision_number"]-1]
            portfolios = [names for names, cost in adaptive_ecologist.portfolios(observation["choices"]) if cost == target]
            names = list(rng.choice(portfolios)) if portfolios else []
            rng.shuffle(names)
            return shared.describe(names, problem=f"Match the assigned {target}-point spend.",
                                   benefit="Sample an affordable portfolio."), {
                                       "spend_target": target, "spend_available": bool(portfolios)}
        history = observation["history"]
        recent = observation["recent"]
        context = {**observation, "research": {"history": history[-2:], "previous": history[-1] if history else recent}}
        reasoning = None
        if arm == "adaptive_ecologist":
            decision, reasoning = adaptive_ecologist.assess(context)
        elif empirical:
            decision, reasoning = empirical.choose(context)
        else:
            decision = CONTROLLERS[arm](context, rng)
        names = decision.get("investments", [])
        tradeoffs = " ".join(observation["choices"][name]["tradeoff"] for name in names)
        alternative = "hold"
        if reasoning and arm == "adaptive_ecologist":
            alternatives = [r["investments"][0] for r in reasoning["top_candidates"]
                            if r["investments"] and r["investments"][0] not in names]
            alternative = alternatives[0] if alternatives else "hold"
        return shared.describe(
            names, problem=(reasoning or {}).get("problem", decision["justification"]),
            benefit=decision["justification"], cost=tradeoffs[:shared.MAX_TEXT] or "No points spent.",
            alternative=alternative, reason="Preserve existing traits." if alternative == "hold" else
            observation["choices"][alternative]["tradeoff"],
            direction=decision["prediction"]["direction"],
        ), {"program": arm, **({"assessment": reasoning} if reasoning is not None else {})}

    return propose


def _arm(root, start, seed, arm, rounds, interval, withdrawal, human=None, schedule=(), model_participant=None):
    output = root / arm
    active, pulse, recovery = (output / name for name in ("decisions", "pulse", "recovery"))
    entries = []
    model = model_participant
    if arm == "mock_model" and model is None:
        model = shared.ModelParticipant(shared.mock_transport, "woodland-deterministic-mock-v1")
    program = human.propose if human else model.propose if model else _program(arm, seed, schedule)
    opening = None

    def decision_hook(recorder, recent):
        nonlocal opening
        if len(recorder.history) % interval:
            return None
        if opening is None:
            opening = recent
        public = shared.observe(
            recorder.world, recent, ([opening, *recorder.history[:-1]][-2:] if recorder.history else []),
            entries, interval,
        )
        choice, spent, failures, metadata = shared.resolve(
            program, public, attempts=None if human else 2, on_error=human.show if human else None,
        )
        if model:
            metadata.update(model=model.model_id, prompt=shared.PROMPT)
            if model_participant is not None:
                metadata.update(model_participant.evidence(public["tick"]))
                recorder.api_calls += metadata["provider_requests"]
        shared.apply_recorded(recorder, public, choice)
        entry = {"tick": public["tick"], "observation": public, "choice": choice, "points_spent": spent,
                 "failures": failures, "participant_metadata": metadata}
        recorder.event("participant_decision", **{key: value for key, value in entry.items() if key != "tick"})
        entries.append(entry)
        return entry

    initial, during, before_losses, _ = segment(
        active, start, seed, arm, rounds*interval, decisions=True, decision_hook=decision_hook,
        observer=SharedLedger(), frame_stride=4, console=False,
    )
    _, disturbed, pulse_losses, _ = segment(pulse, active / "final.json", seed, arm, 1, drought=True, frame_stride=4)
    _, recovered, after_losses, _ = segment(
        recovery, pulse / "final.json", seed, arm, withdrawal-1, frame_stride=4,
    )
    rows = during+disturbed+recovered
    outcomes = summarize(initial, rows, after_losses | pulse_losses | before_losses, arm != "native_only",
                         decision_years=rounds*interval)
    resource_metrics = {
        "mean_fungal_biomass": mean(row["biomass"]["glowcap"] for row in rows),
        "mean_land_moisture": mean(row["mean_land_moisture"] for row in rows),
        "patch_growth": sum(value for row in rows for key, value in row["resource_flows"].items()
                            if key.startswith("growth_")),
        "carrion_decomposed": sum(row["resource_flows"].get("carrion_decomposed", 0.) for row in rows),
    }
    outcomes["resource_metrics"] = resource_metrics
    ecological_edges = Counter()
    for row in rows:
        for edge in row["food_web"]["interactions"]:
            ecological_edges[":".join(edge[k] for k in ("actor", "source", "interaction"))] += edge["material"]
    # A within-arm disturbance trace. It does not isolate the weather effect from natural dynamics.
    resilience = {
        species: {"pre_pulse": abundance(during[-1], species), "pulse_end": abundance(disturbed[-1], species),
                  "recovery_censuses": [abundance(row, species) for row in recovered]}
        for species in c.SPECIES
    }
    at_tick = {row["tick"]: row for row in during}
    for entry in entries:
        entry["prediction_evaluation"] = shared.score_prediction(entry, at_tick[entry["observation"]["prediction_target_tick"]])
    return {
        "outcomes": outcomes, "decisions": entries, "spend": [e["points_spent"] for e in entries],
        "purchases": audit((active, pulse, recovery), entries), "food_web_material": ecological_edges,
        "resilience": resilience, "verified_replay_hashes": {
            phase.name: verify_recording(phase) for phase in (active, pulse, recovery)
        },
    }


def matched_start_hashes(native, introduced):
    """Verify the ecological and RNG state before any participant sees it."""
    original, added = read(native), read(introduced)
    changed = {"entities", "next_id", "founder_species"}
    if (original.get("ecology") != ECOLOGY or added.get("founder_species") != FOUNDER or
            original.get("founder_species") or original.get("evolution", {}).get("genome") != [] or
            {k: v for k, v in original.items() if k not in changed} !=
            {k: v for k, v in added.items() if k not in changed}):
        raise ValueError("Native and introduction starts differ outside founder placement.")
    natives = [row for row in added["entities"] if row["species"] != c.FOUNDER]
    if natives != original["entities"] or len(added["entities"])-len(natives) != c.SPECTATOR_FOUNDER_COUNT:
        raise ValueError("The shared start must add only the standard Lantern slug founders.")
    return digest(original), digest(added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=DEFAULT_ARMS)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--interval-years", type=int, default=1)
    parser.add_argument("--withdrawal-years", type=int, default=4)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--human-script", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 20 or args.interval_years < 1 or args.withdrawal_years < 2 or args.jobs < 1:
        parser.error("Use 1–20 decisions, a positive interval, at least two withdrawal years and one worker.")
    if len(set(args.arms)) != len(args.arms) or args.human_script and "human" not in args.arms:
        parser.error("Use distinct arms and supply a human arm when using a script.")
    if "matched_spend_random" in args.arms and "human" not in args.arms:
        parser.error("Exact-spend Random uses the human arm's schedule.")
    args.out.mkdir(parents=True, exist_ok=False)
    if args.archive:
        source_manifest = read(args.archive / "manifest.json")
        if args.seed not in source_manifest["seeds"] or source_manifest["ecology"] != ECOLOGY:
            parser.error("The archive must contain this seed under Longer Wolf Patrol.")
        for file in ("native_start.json", "introduced_start.json"):
            write_json(args.out / file, read(args.archive / str(args.seed) / file))
        native, introduced = args.out / "native_start.json", args.out / "introduced_start.json"
    else:
        native, introduced = prepare_starts(args.out, args.seed)
    native_hash, intro_hash = matched_start_hashes(native, introduced)
    manifest = {
        "protocol": PROTOCOL, "contract": shared.CONTRACT, "baseline_commit": BASELINE, "seed": args.seed,
        "native_start_hash": native_hash, "introduced_start_hash": intro_hash,
        "ecology": ECOLOGY, "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]), "founder": FOUNDER, "arms": args.arms,
        "rounds": args.rounds, "interval_years": args.interval_years, "withdrawal_years": args.withdrawal_years,
        "schedule": "ambient decisions, one matched drought year, ambient recovery", "annual_budget": evo.BUDGET,
        "live_api_calls": 0,
    }
    write_json(args.out / "manifest.json", manifest)
    arms = {}
    settings = (args.rounds, args.interval_years, args.withdrawal_years)
    if "human" in args.arms:
        terminal = TerminalParticipant()
        if args.human_script:
            answers = iter(read(args.human_script))
            terminal = TerminalParticipant(lambda prompt: next(answers), mode="scripted_pilot")
        try:
            arms["human"] = _arm(args.out, introduced, args.seed, "human", *settings, human=terminal)
        except (EOFError, StopIteration, KeyboardInterrupt):
            parser.exit(2, "Human input ended. The current partial arm is not scored.\n")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        jobs = {
            arm: pool.submit(_arm, args.out, native if arm == "native_only" else introduced, args.seed,
                             arm, *settings, schedule=arms["human"]["spend"] if arm == "matched_spend_random" else ())
            for arm in args.arms if arm != "human"
        }
        arms.update({arm: job.result() for arm, job in jobs.items()})
    match = ("matched_spend_random" in arms and arms["matched_spend_random"]["spend"] == arms["human"]["spend"])
    result = {"seed": args.seed, "arms": arms, "spend_matched": match}
    write_json(args.out / "study.json", {
        **manifest, **result,
        "comparisons": {
            arm: {control: compare((result,), arm, control, exact_spend=control == "matched_spend_random")
                  for control in ("passive", "native_only", "matched_spend_random")
                  if control in arms and (control != "matched_spend_random" or arm == "human")}
            for arm in arms if arm not in ("native_only", "passive", "matched_spend_random")
        },
    })


if __name__ == "__main__":
    main()
