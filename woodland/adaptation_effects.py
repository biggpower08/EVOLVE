"""Pass 5C isolated purchases, descendant evidence and matched ecology contrasts."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import gzip
import json
from math import hypot
from pathlib import Path
from random import Random
from statistics import mean, pstdev

from . import config as c, food_web, policy
from .controllers import adaptive_ecologist
from .investment_evidence import audit
from .research_followup import paired_effect
from .research_pilot import (
    DECISION_YEARS, ECOLOGY, FOUNDER, WARMUP, intervene, native_outcomes,
    prepare_starts, replacement, segment,
)
from .runs import load_snapshot, verify_recording, write_json

PROTOCOL = "isolated-adaptation-5c-v1"
BASELINE = "bb56ad4286818e7097623901370efd10eec6b0c1"
TRAITS = ("metabolism", "fertility", "speed", "armor", "camouflage", "light_frame", "fruit_digest", "carrion_digest")
SCREEN_YEARS = 3
RECOVERY_YEARS = 2
DEVELOPMENT = 211
EVALUATION = (5527, 5563, 5591, 5623)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _mean(values):
    return mean(values) if values else None


class LineageLedger:
    """Measure exposure and reserve changes without instrumenting the ecology engine."""

    def __init__(self):
        self.previous = {}
        self.ticks = Counter()
        self.energy_change = Counter()
        self.distance = Counter()

    def step(self, world):
        mature = world.maturity(c.FOUNDER)
        current = {
            e.id: (e.energy, e.x, e.y, e.age >= mature)
            for e in world.entities.values() if e.species == c.FOUNDER
        }
        for identifier in current.keys() & self.previous.keys():
            energy, x, y, adult = self.previous[identifier]
            new_energy, new_x, new_y, _ = current[identifier]
            stage = "adult" if adult else "juvenile"
            self.ticks[stage] += 1
            self.energy_change[stage] += new_energy-energy
            self.distance[stage] += hypot(new_x-x, new_y-y)
        self.previous = current

    def year(self, world, *, minimum_prefix=1):
        groups = {"carriers": [], "others": []}
        spec = c.FOUNDER_SPECIES[FOUNDER].spec
        for e in world.entities.values():
            if e.species != c.FOUNDER:
                continue
            effect = world.effects(e)
            groups["carriers" if e.invested >= minimum_prefix else "others"].append({
                "energy": e.energy, "hydration": e.hydration,
                "maintenance_factor": e.genes[1]*effect.upkeep*food_web.maintenance(e),
                "base_birth_threshold": .73*spec.reproduction*e.genes[4],
                "movement_capacity": spec.speed*e.genes[0]*effect.speed,
                "strike_damage_multiplier": effect.damage, "cover_visibility_multiplier": effect.visibility,
                "fruit_efficiency": food_web.efficiency(e, food_web.FRUIT),
                "carrion_efficiency": food_web.efficiency(e, food_web.CARRION),
                "fungal_efficiency": food_web.efficiency(e, food_web.FUNGI),
            })
        out = {
            "census_phenotype": {
                key: {"count": len(rows), "means": {m: mean(row[m] for row in rows) for m in rows[0]} if rows else {}}
                for key, rows in groups.items()
            },
            "survivor_ticks": dict(self.ticks), "survivor_energy_change": dict(self.energy_change),
            "survivor_distance": dict(self.distance),
        }
        self.ticks.clear()
        self.energy_change.clear()
        self.distance.clear()
        return out


def _forecast_and_purchase(seed, trait, prior):
    rng = Random(f"{PROTOCOL}:{seed}:fixed")

    def hook(recorder, recent):
        if recorder.history:
            return None
        context = {"history": prior[-3:-1]}
        forecast = {}

        def fixed_choice(observation, ignored_rng):
            if trait not in observation["choices"] or trait == "hold":
                return policy.decision("hold", "Passive control or absent lineage at opening.")
            isolated = {**observation, "choices": {
                key: observation["choices"][key] for key in ("hold", trait)
            }}
            _, comparison = adaptive_ecologist.assess(isolated)
            forecast.update(
                next(row for row in comparison["top_candidates"] if row["investments"]),
                signals=comparison["signals"],
            )
            return adaptive_ecologist.purchase([trait], "One fixed purchase for the matched adaptation study.")

        entry = intervene(recorder, rng, prior[-1], fixed_choice, context=context)
        recorder.event("frozen_singleton_forecast", forecast=forecast)
        return {**entry, "forecast": forecast}

    return hook


def _death_counts(paths, mature):
    counts = {"adult": Counter(), "juvenile": Counter()}
    for path in paths:
        with gzip.open(path / "events.jsonl.gz", "rt", encoding="utf-8") as stream:
            for event in map(json.loads, stream):
                if event["kind"] == "death" and event["species"] == c.FOUNDER:
                    stage = "adult" if event["age"] >= mature else "juvenile"
                    counts[stage][event["cause"]] += 1
    return counts


def outcomes(initial, rows, losses, paths, maturity):
    native = native_outcomes(initial, rows, losses)
    slugs = [row["population"][c.FOUNDER] for row in rows]
    rates = replacement(rows, c.FOUNDER)
    deaths = _death_counts(paths, maturity)
    flows, food, prey_meals, prey_energy = Counter(), Counter(), Counter(), Counter()
    continued, change, moved = Counter(), Counter(), Counter()
    for row in rows:
        for key, value in row["resource_flows"].items():
            flows[key] += value
            if key.startswith(f"food:{c.FOUNDER}:"):
                food[key.split(":", 2)[2]] += value
        for edge in row["food_web"]["interactions"]:
            if edge["source"] == c.FOUNDER and edge["interaction"] == "meat":
                prey_meals[edge["actor"]] += edge["events"]
                prey_energy[edge["actor"]] += edge["energy"]
        ledger = row["lineage_observations"]
        continued.update(ledger["survivor_ticks"])
        change.update(ledger["survivor_energy_change"])
        moved.update(ledger["survivor_distance"])
    exposure = sum(continued.values())
    energy = sum(value for key, value in food.items() if key.endswith(":energy"))
    return {
        "native": native, "native_persisted": sum(x["persisted"] for x in native.values()),
        "native_thriving": sum(x["thriving"] for x in native.values()),
        "slug_persisted": c.FOUNDER not in losses and slugs[-1] > 0,
        "final_count": slugs[-1], "annual_count": slugs, "volatility": pstdev(slugs)/mean(slugs) if mean(slugs) else None,
        "replacement": rates, "deaths_by_stage": deaths, "slug_food": food,
        "native_slug_meals": prey_meals, "native_slug_meal_energy": prey_energy,
        "food_energy_per_continuing_tick": energy/exposure if exposure else None,
        "continuing_tick_energy_change": sum(change.values())/exposure if exposure else None,
        "distance_per_continuing_tick": sum(moved.values())/exposure if exposure else None,
        "survivor_ticks_by_stage": continued,
        "resources": {
            "mean_fungal_biomass": mean(row["biomass"]["glowcap"] for row in rows),
            "mean_fruit_stock": mean(row["fruit_stock"] for row in rows),
            "mean_carrion": mean(row["carrion"] for row in rows),
            "patch_growth": sum(value for key, value in flows.items() if key.startswith("growth_")),
            "carrion_decomposed": flows["carrion_decomposed"],
        },
    }


def _context(start, recent):
    world = load_snapshot(start)
    slugs = [e for e in world.entities.values() if e.species == c.FOUNDER]
    native_food_use = Counter()
    for edge in recent["food_web"]["interactions"]:
        if edge["actor"] in c.NATIVES:
            native_food_use[edge["interaction"]] += edge["material"]
    return {
        "slug_population": len(slugs), "slug_mature": sum(e.age >= world.maturity(c.FOUNDER) for e in slugs),
        "slug_per_occupied_tile": len(slugs)/max(1, recent["occupied_tiles"][c.FOUNDER]),
        "mean_slug_energy": _mean([e.energy for e in slugs]), "mean_slug_hydration": _mean([e.hydration for e in slugs]),
        "fungal_biomass": recent["biomass"]["glowcap"], "fruit_stock": recent["fruit_stock"],
        "carrion": recent["carrion"], "native_food_use": native_food_use,
        "prior_slug_predation_deaths": recent["causes"].get(c.FOUNDER, {}).get("predation", 0),
        "prior_slug_births": recent["births"].get(c.FOUNDER, 0),
        "prior_slug_deaths": recent["deaths"].get(c.FOUNDER, 0),
    }


def run_seed(out, seed, archive, followup, verify):
    root = out / str(seed)
    root.mkdir()
    if archive:
        origin = archive / str(seed) / "passive" / "decision_phase"
        header = read(origin / "summary.json")
        if header["seed"] != seed or header["ecology"] != ECOLOGY or header["strategy"] != "passive":
            raise ValueError("Development checkpoint must come from the matched passive baseline")
        start, prior = origin / "final.json", read(origin / "yearly.json")
    else:
        _, introduced = prepare_starts(root, seed)
        origin = root / "passive_opening"
        _, prior, _, _ = segment(origin, introduced, seed, "passive", DECISION_YEARS)
        start = origin / "final.json"
    world = load_snapshot(start)
    if world.founder_species != FOUNDER or world.evolution.genome or world.tick != (WARMUP+DECISION_YEARS)*c.YEAR:
        raise ValueError("Invalid untreated Lantern slug checkpoint")
    maturity = world.maturity(c.FOUNDER)
    context = _context(start, prior[-1])
    arms = {}
    for trait in ("hold", *TRAITS):
        path = root / trait / "screen"
        initial, rows, losses, choices = segment(
            path, start, seed, trait, SCREEN_YEARS, decisions=True,
            decision_hook=_forecast_and_purchase(seed, trait, prior), observer=LineageLedger(),
        )
        arm = {
            "screen": outcomes(initial, rows, losses, (path,), maturity), "decisions": choices,
            "screen_exposure": audit((path,), choices),
            "replay_hashes": {"screen": verify_recording(path)} if trait in verify else {},
        }
        if followup and trait in ("hold", *followup):
            fork = path / "final.json"
            ambient, pulse, recovery = (root / trait / name for name in ("ambient", "pulse", "recovery"))
            _, natural, natural_losses, _ = segment(
                ambient, fork, seed, trait, 1+RECOVERY_YEARS, observer=LineageLedger())
            _, dry, dry_losses, _ = segment(pulse, fork, seed, trait, 1, drought=True, observer=LineageLedger())
            _, wet, wet_losses, _ = segment(
                recovery, pulse / "final.json", seed, trait, RECOVERY_YEARS, observer=LineageLedger())
            arm.update({
                "ambient": outcomes(initial, rows+natural, natural_losses | losses, (path, ambient), maturity),
                "disturbed": outcomes(initial, rows+dry+wet, wet_losses | dry_losses | losses,
                                      (path, pulse, recovery), maturity),
                "late_replacement": {"ambient": replacement(natural, c.FOUNDER),
                                     "disturbed": replacement(dry+wet, c.FOUNDER)},
                "ambient_exposure": audit((path, ambient), choices),
                "disturbed_exposure": audit((path, pulse, recovery), choices),
            })
            if trait in verify:
                arm["replay_hashes"]["pulse"] = verify_recording(pulse)
                arm["replay_hashes"]["recovery"] = verify_recording(recovery)
        arms[trait] = arm
    return {"seed": seed, "context": context, "arms": arms}


def metrics(outcome):
    replacement = outcome["replacement"]
    return {
        "native_persisted": outcome["native_persisted"], "native_thriving": outcome["native_thriving"],
        "slug_persisted": int(outcome["slug_persisted"]), "final_count": outcome["final_count"],
        "births_minus_deaths": replacement["births"]-replacement["deaths"],
        "births_per_death": replacement["births_per_death"], "volatility": outcome["volatility"],
        "food_energy_per_continuing_tick": outcome["food_energy_per_continuing_tick"],
        "continuing_tick_energy_change": outcome["continuing_tick_energy_change"],
        "distance_per_continuing_tick": outcome["distance_per_continuing_tick"],
        "native_slug_meals": sum(outcome["native_slug_meals"].values()),
        "native_slug_meal_energy": sum(outcome["native_slug_meal_energy"].values()),
        "adult_deaths": sum(outcome["deaths_by_stage"]["adult"].values()),
        "juvenile_deaths": sum(outcome["deaths_by_stage"]["juvenile"].values()),
        **{f"slug_food.{resource}": outcome["slug_food"].get(f"{resource}:material", 0.)
           for resource in ("fruit", "carrion", "fungi", "detritus")},
        **outcome["resources"],
        **{f"native.{key}.median_abundance": row["median_abundance"] for key, row in outcome["native"].items()},
    }


def paired(results, trait, phase):
    buckets = {}
    for result in results:
        treated, passive = (metrics(result["arms"][key][phase]) for key in (trait, "hold"))
        for name, value in treated.items():
            reference = passive[name]
            bucket = buckets.setdefault(name, [])
            if value is not None and reference is not None:
                bucket.append({"seed": result["seed"], "treatment": value, "passive": reference,
                               "difference": value-reference})
    return {name: paired_effect(values) for name, values in buckets.items()}


def disturbance_interaction(results, trait):
    buckets = {}
    for result in results:
        treated, passive = (result["arms"][key] for key in (trait, "hold"))
        td, ta, pd, pa = [metrics(arm[phase]) for arm in (treated, passive) for phase in ("disturbed", "ambient")]
        for name in td:
            buckets.setdefault(name, [])
            if all(values[name] is not None for values in (td, ta, pd, pa)):
                treated_shift, passive_shift = td[name]-ta[name], pd[name]-pa[name]
                buckets[name].append({"seed": result["seed"], "treatment_shift": treated_shift,
                                      "passive_shift": passive_shift, "difference": treated_shift-passive_shift})
    return {name: paired_effect(values) for name, values in buckets.items()}


def _direction(value):
    return (value > 0) - (value < 0)


def forecast_audit(results, trait):
    rows = []
    for result in results:
        arm, control = (result["arms"][key] for key in (trait, "hold"))
        prediction = arm["decisions"][0]["forecast"]
        observed, baseline = (metrics(unit["screen"]) for unit in (arm, control))
        outcomes = {}
        for proxy, metric in (("slug_replacement_proxy", "births_minus_deaths"),
                              ("native_prosperity_proxy", "native_thriving")):
            actual = observed[metric]-baseline[metric]
            estimate = prediction.get(proxy)
            directions = (_direction(estimate), _direction(actual)) if estimate is not None else ()
            agreement = ("unavailable" if not directions else "same" if directions[0] == directions[1] else
                         "opposite" if all(directions) else "one_neutral")
            outcomes[metric] = {"forecast": estimate, "observed_difference": actual, "agreement": agreement}
        rows.append({"seed": result["seed"], "context": result["context"], "signals": prediction.get("signals"),
                     "outcomes": outcomes})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=("development", "evaluation"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archive", type=Path, help="Optional archived Pass 5A development run.")
    parser.add_argument("--followup", choices=TRAITS, nargs="+", default=())
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1 or len(set(args.followup)) != len(args.followup) or len(args.followup) > 2:
        parser.error("Use at least one worker and at most two distinct follow-up traits.")
    if args.archive and args.cohort != "development":
        parser.error("Archive input is reserved for the development cohort.")
    seeds = (DEVELOPMENT,) if args.cohort == "development" else EVALUATION
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "protocol": PROTOCOL, "baseline_commit": BASELINE, "ecology": ECOLOGY, "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]),
        "founder": FOUNDER, "cohort": args.cohort, "seeds": seeds, "traits": TRAITS, "followup": args.followup,
        "purchase_year": WARMUP+DECISION_YEARS, "screen_years": SCREEN_YEARS,
        "recovery_years": RECOVERY_YEARS if args.followup else 0, "live_api_calls": 0,
    }
    write_json(args.out / "manifest.json", manifest)
    with ProcessPoolExecutor(max_workers=args.jobs) as workers:
        futures = [workers.submit(run_seed, args.out, seed, args.archive, args.followup,
                                  {"hold", "light_frame", "fruit_digest", *args.followup}
                                  if index == 0 else set()) for index, seed in enumerate(seeds)]
        results = [future.result() for future in futures]
    write_json(args.out / "effects.json", {
        **manifest, "results": results,
        "screen_effects": {trait: paired(results, trait, "screen") for trait in TRAITS},
        "forecast_audit": {trait: forecast_audit(results, trait) for trait in TRAITS},
        "followup_effects": {trait: {
            **{phase: paired(results, trait, phase) for phase in ("ambient", "disturbed")},
            "disturbance_interaction": disturbance_interaction(results, trait),
        }
                             for trait in args.followup},
    })


if __name__ == "__main__":
    main()
