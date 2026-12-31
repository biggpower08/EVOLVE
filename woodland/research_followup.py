"""Pass 5B ambient cohort with adaptive and exact-spend comparisons."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from random import Random
from statistics import mean, stdev

from . import config as c, evolution as evo
from .controllers import adaptive_ecologist as adaptive
from .investment_evidence import audit
from .research_pilot import (
    ARMS, BASELINE_COMMIT, DECISION_YEARS, ECOLOGY, FOUNDER, WARMUP, WITHDRAWAL_YEARS,
    intervene, prepare_starts, segment, summarize,
)
from .runs import verify_recording, write_json

PROTOCOL = "directed-evolution-5b-v1"
BASELINE_5A = "0b4b99bf596b50898d9563446138dc7b651bdf85"
ADAPTIVE = "adaptive_ecologist"
SPEND_CONTROL = "matched_spend_random"
POLICIES = (*ARMS, ADAPTIVE, SPEND_CONTROL)


def decision_hook(seed, arm, schedule=()):
    rng = Random(f"{PROTOCOL}:{seed}:{arm}")
    opening = None

    def decide(recorder, recent):
        nonlocal opening
        if opening is None:
            opening = recent
        history = [opening, *recorder.history[:-1]][-2:] if recorder.history else []
        context = {"history": history, "spend_target": schedule[len(recorder.history)] if schedule else None}
        analysis = {}

        def controller(observation, rng):
            if arm == ADAPTIVE:
                result, report = adaptive.assess(observation)
                analysis.update(report)
                return result
            target = observation["research"]["spend_target"]
            feasible = [names for names, cost in adaptive.portfolios(observation["choices"]) if cost == target]
            analysis.update(target=target, exact_match_available=bool(feasible), feasible_portfolios=len(feasible))
            if not feasible:
                return adaptive.purchase((), "Hold. The target spend has no legal portfolio.")
            names = list(rng.choice(feasible))
            rng.shuffle(names)
            return adaptive.purchase(names, f"Random legal portfolio at the matched target of {target} points.")

        entry = intervene(recorder, rng, recent, controller, context=context)
        recorder.event("portfolio_assessment", assessment=analysis)
        return {**entry, "assessment": analysis}

    return decide


def run_arm(root, start, seed, arm, schedule=(), verify=False, *, decision_years=DECISION_YEARS,
            withdrawal_years=WITHDRAWAL_YEARS, decision_override=None, observer_factory=None):
    work = root / arm
    active_path, withdrawal_path = work / "decision_phase", work / "ambient"
    hook = decision_override or (decision_hook(seed, arm, schedule) if arm in (ADAPTIVE, SPEND_CONTROL) else None)
    initial, active, losses, decisions = segment(
        active_path, start, seed, arm, decision_years, decisions=True, decision_hook=hook,
        observer=observer_factory() if observer_factory else None,
    )
    _, withdrawal, later_losses, _ = segment(
        withdrawal_path, active_path / "final.json", seed, arm, withdrawal_years,
        observer=observer_factory() if observer_factory else None,
    )
    if verify or arm in (ADAPTIVE, SPEND_CONTROL):
        hashes = {folder.name: verify_recording(folder) for folder in (active_path, withdrawal_path)}
    else:
        hashes = {}
    rows = active + withdrawal
    metrics = summarize(initial, rows, later_losses | losses, arm != "native_only", decision_years=decision_years)
    metrics["resource_metrics"] = {
        "mean_fungal_biomass": mean(row["biomass"]["glowcap"] for row in rows),
        "mean_fruit_stock": mean(row["fruit_stock"] for row in rows),
        "mean_carrion_stock": mean(row["carrion"] for row in rows),
        "patch_growth": sum(value for row in rows for key, value in row["resource_flows"].items()
                            if key.startswith("growth_")),
        "carrion_decomposed": sum(row["resource_flows"].get("carrion_decomposed", 0.) for row in rows),
    }
    return {
        "outcomes": metrics, "decisions": decisions, "spend": [entry["points_spent"] for entry in decisions],
        "purchases": audit((active_path, withdrawal_path), decisions), "verified_replay_hashes": hashes,
    }


def run_seed(out, seed, verify):
    root = out / str(seed)
    root.mkdir()
    native, introduced = prepare_starts(root, seed)
    arms = {}
    for arm in POLICIES:
        schedule = arms[ADAPTIVE]["spend"] if arm == SPEND_CONTROL else ()
        arms[arm] = run_arm(root, native if arm == "native_only" else introduced, seed, arm, schedule, verify)
    return {"seed": seed, "spend_matched": arms[SPEND_CONTROL]["spend"] == arms[ADAPTIVE]["spend"], "arms": arms}


def paired_effect(pairs):
    values = [row["difference"] for row in pairs]
    if not values:
        return {"paired": pairs, "mean_difference": None, "sd_of_differences": None, "bootstrap_95": None}
    interval = None
    if len(values) > 1:
        rng = Random(f"{PROTOCOL}:bootstrap")
        draws = sorted(mean(rng.choices(values, k=len(values))) for _ in range(4000))
        interval = [draws[100], draws[3899]]
    return {"paired": pairs, "mean_difference": mean(values),
            "sd_of_differences": stdev(values) if len(values) > 1 else None, "bootstrap_95": interval}


def metric_values(run):
    outcome = run["outcomes"]
    metrics = {name: outcome[name] for name in ("native_persisted", "native_thriving")}
    for species, stats in outcome["native"].items():
        for name in ("median_abundance", "births_per_death", "volatility"):
            metrics[f"{species}.{name}"] = stats[name]
    metrics.update(outcome["resource_metrics"])
    founder = outcome["founder"]
    if founder:
        replacement = founder["post_intervention"]
        metrics.update(
            founder_persisted=int(founder["persisted"]), founder_final_count=founder["final_count"],
            founder_post_births_minus_deaths=replacement["births"]-replacement["deaths"],
            founder_post_births_per_death=replacement["births_per_death"],
            founder_volatility=founder["volatility"],
        )
    return metrics


def compare(results, controller, control, *, exact_spend=False):
    pairs = {}
    eligible = [result for result in results if not exact_spend or result["spend_matched"]]
    for result in eligible:
        left, right = (metric_values(result["arms"][arm]) for arm in (controller, control))
        for name in sorted(left.keys() & right.keys()):
            values = pairs.setdefault(name, [])
            if left[name] is not None and right[name] is not None:
                values.append({"seed": result["seed"], "controller": left[name], "control": right[name],
                               "difference": left[name]-right[name]})
    return {"eligible_seeds": [row["seed"] for row in eligible],
            "metrics": {name: paired_effect(values) for name, values in pairs.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--cohort", choices=("development", "evaluation"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--verify", action="store_true", help="Replay all arms, including baselines.")
    args = parser.parse_args()
    if args.jobs < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error("Use unique seeds and at least one worker.")
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "protocol": PROTOCOL, "baseline_5a": BASELINE_5A, "ecology_commit": BASELINE_COMMIT, "ecology": ECOLOGY,
        "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]), "cohort": args.cohort, "seeds": args.seeds, "arms": POLICIES,
        "founder": FOUNDER, "warmup_years": WARMUP, "decision_years": DECISION_YEARS,
        "withdrawal_years": WITHDRAWAL_YEARS, "annual_budget": evo.BUDGET, "condition": "ambient",
        "live_api_calls": 0,
    }
    write_json(args.out / "manifest.json", manifest)
    with ProcessPoolExecutor(max_workers=args.jobs) as workers:
        futures = [workers.submit(run_seed, args.out, seed, args.verify) for seed in args.seeds]
        results = [task.result() for task in futures]
    write_json(args.out / "followup.json", {
        **manifest, "results": results,
        "policy_comparisons": {
            arm: {control: compare(results, arm, control)
                  for control in (ARMS if arm == ADAPTIVE else ("native_only", "passive"))}
            for arm in (*ARMS[2:], ADAPTIVE)
        },
        "matched_spend_comparison": compare(results, ADAPTIVE, SPEND_CONTROL, exact_spend=True),
    })


if __name__ == "__main__":
    main()
