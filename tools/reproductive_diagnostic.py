"""Run paired reproductive diagnostics from saved native calibration checkpoints."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
from statistics import mean, pstdev
from tempfile import TemporaryDirectory
from unittest.mock import patch

from woodland import calibration, config as c, ecology
from woodland.engine import World, digest


TERRITORY = 1 << ecology.REPRODUCTIVE_GATES.index("territory")
SATIETY = 1 << ecology.REPRODUCTIVE_GATES.index("satiety")
PARENT_RESERVE = 1 << ecology.REPRODUCTIVE_GATES.index("parent_reserve")


def fork(checkpoint, years, mode):
    saved = json.loads(checkpoint.read_text(encoding="utf-8"))
    start = saved["world"]["tick"]
    if start % c.YEAR or saved["ecology"] not in c.BEHAVIOR_ECOLOGIES:
        raise ValueError("The diagnostic requires a year-end behavioral calibration checkpoint")
    fertility = defaultdict(Counter)
    life = defaultdict(Counter)
    annual = []
    annual_ages = []
    newborns = {}
    parent_followup = []
    original_blocks = ecology.reproductive_blocks
    restore = World.restore

    def observe_blocks(world, animal, threshold, rival, predator):
        original = original_blocks(world, animal, threshold, rival, predator)
        stage = age_class(world, animal.species, animal.age)
        row = fertility[f"{animal.species}/{stage}"]
        row["ticks"] += 1
        row["energy"] += animal.energy
        row["health"] += animal.health
        row["hydration"] += animal.hydration
        row["fatigue"] += animal.mind.fatigue
        row["cooldown_ticks"] += animal.reproductive_cooldown
        row["satiety_ticks"] += animal.satiety
        row[f"mask:{original}"] += 1
        if animal.species != "drake":
            return original
        if mode == "reserve":
            original &= ~SATIETY
            if animal.energy - ecology.ANIMAL_REPRODUCTION_COST < threshold:
                original |= PARENT_RESERVE
        if mode == "territory":
            original &= ~TERRITORY
        return original

    def observed_world(state):
        world = restore(state)
        step = world.step

        def sample():
            annual.append(world.census()["population"])
            ages = Counter()
            for animal in world.entities.values():
                if animal.species in c.NATIVES and animal.species not in c.PATCHES:
                    ages[f"{animal.species}/{age_class(world, animal.species, animal.age)}"] += 1
            annual_ages.append(ages)

        def observe_step():
            step()
            for event in world.events:
                species = event.get("species")
                if species not in c.NATIVES or species in c.PATCHES:
                    continue
                kind = event["kind"]
                if kind == "birth":
                    parent = world.entities.get(event.get("parent"))
                    newborns[event["id"]] = species
                    life[species]["births"] += 1
                    life[species]["birth_energy_spent"] += ecology.ANIMAL_REPRODUCTION_COST
                    parent_followup.append((event["parent"], species, world.tick + c.YEAR))
                    if parent:
                        life[species]["observed_parents"] += 1
                        life[species]["parent_energy_after_birth"] += parent.energy
                elif kind == "death":
                    stage = age_class(world, species, event["age"])
                    life[species][f"death:{stage}:{event['cause']}"] += 1
                    if newborns.pop(event["id"], None):
                        followup = ("newborn_died_before_maturity" if stage == "juvenile"
                                    else "newborn_died_on_maturity_tick")
                        life[species][followup] += 1
                elif kind == "feed":
                    animal = world.entities.get(event["id"])
                    if animal:
                        stage = age_class(world, species, animal.age)
                        life[species][f"food:{stage}:{event.get('resource', 'unknown')}"] += event.get("energy_gain", 0.)
            for identifier, species in tuple(newborns.items()):
                animal = world.entities.get(identifier)
                if animal and animal.age >= world.maturity(species):
                    life[species]["newborn_reached_maturity"] += 1
                    del newborns[identifier]
            for index in range(len(parent_followup)-1, -1, -1):
                identifier, species, followup = parent_followup[index]
                if identifier not in world.entities:
                    life[species]["parent_died_within_year"] += 1
                elif world.tick >= followup:
                    life[species]["parent_alive_one_year_later"] += 1
                else:
                    continue
                del parent_followup[index]
            if world.tick % c.YEAR == 0:
                sample()

        sample()
        world.step = observe_step
        return world

    with TemporaryDirectory() as directory:
        path = Path(directory) / "checkpoint.json"
        path.write_text(json.dumps(saved), encoding="utf-8")
        with patch.object(ecology, "reproductive_blocks", observe_blocks), patch.object(World, "restore", observed_world):
            result = calibration.trial(saved["seed"], saved["ecology"], start // c.YEAR + years, checkpoint=path)
        final = json.loads(path.read_text(encoding="utf-8"))
    for species, row in life.items():
        row["newborn_still_juvenile"] = sum(key == species for key in newborns.values())
        row["parent_followup_incomplete"] = sum(key == species for _, key, _ in parent_followup)
        if row["births"] != sum(row[key] for key in (
                "parent_alive_one_year_later", "parent_died_within_year", "parent_followup_incomplete")):
            raise ValueError(f"Parent follow-up does not reconcile for {species}")
        if row["births"] != sum(row[key] for key in (
                "newborn_reached_maturity", "newborn_died_before_maturity",
                "newborn_died_on_maturity_tick", "newborn_still_juvenile")):
            raise ValueError(f"Newborn cohort does not reconcile for {species}")
    flow_delta = {key: value - saved["stats"]["flows"].get(key, 0)
                  for key, value in final["stats"]["flows"].items()}
    volatility = {species: pstdev(values) / mean(values) if mean(values) else None
                  for species in c.NATIVES if (values := [year[species] for year in annual[1:]])}
    return {
        "seed": saved["seed"], "profile": saved["ecology"], "mode": mode, "start": start,
        "initial_hash": digest(saved["world"]), "final_hash": digest(final["world"]),
        "fertility": fertility, "life": life, "annual": annual, "annual_ages": annual_ages, "volatility": volatility,
        "flows": flow_delta, "result": result,
    }


def age_class(world, species, age):
    if age < world.maturity(species):
        return "juvenile"
    return "late-adult" if 4 * age >= 3 * world.lifespan(species) else "adult"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoints", nargs="+", type=Path)
    parser.add_argument("--years", type=int, default=10, choices=range(1, 11), metavar="1-10")
    parser.add_argument("--modes", nargs="+", choices=("control", "reserve", "territory"),
                        default=("control", "reserve", "territory"))
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        work = {pool.submit(fork, checkpoint, args.years, mode): f"{checkpoint.stem}-{mode}.json"
                for checkpoint in args.checkpoints for mode in args.modes}
        for future in as_completed(work):
            result = future.result()
            name = work[future]
            (args.out / name).write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(name, result["annual"][-1]["drake"], flush=True)


if __name__ == "__main__":
    main()
