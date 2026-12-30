"""Repeatable, display-free measurements of the native fantasy ecosystem."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
from dataclasses import asdict
import json
from statistics import mean, median, pstdev
from time import perf_counter, process_time

from . import config as c, food_web
from .behavior import REST_GATES
from .ecology import REPRODUCTIVE_GATES
from .engine import PREDATORS, World
from .runs import write_json


def animal_diagnostics(flows):
    """Decode exact failure sets, including overlapping gates, for headless reports."""
    diagnostics = {}
    for key, count in flows.items():
        category, _, tail = key.partition(":")
        if category not in ("repro", "rest", "sleep", "hunt", "budget", "food"):
            continue
        species, _, measure = tail.partition(":")
        series, _, suffix = measure.rpartition(":")
        if suffix.isdecimal():
            gates = REPRODUCTIVE_GATES if category == "repro" else REST_GATES
            mask = int(suffix)
            failed = "+".join(gate for bit, gate in enumerate(gates) if mask & (1 << bit))
            measure = f"{series}:{failed or 'clear'}"
        diagnostics.setdefault(species, {})[f"{category}:{measure}"] = count
    for counts in diagnostics.values():
        counts["repro:lottery_miss"] = counts.get("repro:reached:clear", 0)-counts.get("repro:birth", 0)
    return diagnostics


def prosperity(measures, ranges, initial_measure, initial_range, replacement, recovered, persisted):
    """Apply the native prosperity criteria to a completed observation window."""
    abundance_floor = max(2., .30*initial_measure)
    range_floor = max(2., .20*initial_range)
    volatility = pstdev(measures)/mean(measures) if measures and mean(measures) else None
    thriving = (persisted and median(measures) >= abundance_floor and median(ranges) >= range_floor
                and replacement is not None and replacement >= .90 and volatility is not None
                and volatility <= .55 and (not recovered or mean(recovered) >= .50))
    return thriving, abundance_floor, range_floor, volatility


def trial(seed, ecology, years, loss_limit=0, checkpoint=None, checkpoint_years=10, budget_seconds=None):
    started = perf_counter()
    cpu_started = process_time()
    saved = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint and checkpoint.is_file() else {}
    if saved and (saved["seed"] != seed or saved["ecology"] != ecology or saved["world"]["ecology"] != ecology):
        raise ValueError("Checkpoint belongs to a different native trial")
    world = World.restore(saved["world"]) if saved else World(seed, ecology)
    if world.tick > years*c.YEAR:
        raise ValueError("The requested horizon predates the saved checkpoint")
    prior = saved.get("stats", {})
    world.flows = Counter(prior.get("flows", {}))
    counts = Counter(entity.species for entity in world.entities.values())
    births, deaths, age, attacks, prey_kills = [Counter(prior.get(name, {})) for name in
                                               ("births", "deaths", "age", "attacks", "prey_kills")]
    causes = {species: Counter(prior.get("causes", {}).get(species, {})) for species in c.NATIVES}
    first_loss = prior.get("first_loss", {})
    initial = world.census()
    samples = prior.get("samples", {species: [counts[species]] for species in c.NATIVES})
    biomass = prior.get("biomass", {species: [initial["biomass"][species]] for species in c.PATCHES})
    ranges = prior.get("ranges", {species: [len({(int(e.x), int(e.y)) for e in world.entities.values()
                                                 if e.species == species})] for species in c.NATIVES})
    recruitment = prior.get("recruitment", {species: [0] for species in c.NATIVES})
    mortality = prior.get("mortality", {species: [0] for species in c.NATIVES})
    dry_weather = prior.get("dry_weather", [0])
    resource_samples = prior.get("resource_samples", [])
    crowded, sampled, animal_ticks = (prior.get(key, 0) for key in ("crowded", "sampled", "animal_ticks"))
    peak = prior.get("peak", len(world.entities))
    active_seconds, active_ticks, annual_dry = (prior.get(key, 0) for key in ("active_seconds", "active_ticks", "annual_dry"))
    previous_duration = prior.get("seconds", 0.)
    previous_cpu = prior.get("cpu_seconds", 0.)

    def save():
        if checkpoint is None:
            return
        stats = {
            "flows": world.flows, "births": births, "deaths": deaths, "age": age,
            "attacks": attacks, "prey_kills": prey_kills, "causes": causes, "first_loss": first_loss,
            "samples": samples, "biomass": biomass, "ranges": ranges, "recruitment": recruitment,
            "mortality": mortality, "dry_weather": dry_weather, "resource_samples": resource_samples,
            "crowded": crowded, "sampled": sampled, "animal_ticks": animal_ticks, "peak": peak,
            "active_seconds": active_seconds, "active_ticks": active_ticks, "annual_dry": annual_dry,
            "seconds": previous_duration+perf_counter()-started, "cpu_seconds": previous_cpu+process_time()-cpu_started,
        }
        write_json(checkpoint, {"seed": seed, "ecology": ecology, "world": world.snapshot(), "stats": stats})

    for _ in range(world.tick, years * c.YEAR):
        if loss_limit and len(first_loss) >= loss_limit:
            break
        tick_start = perf_counter()
        world.step()
        if not first_loss:
            active_seconds += perf_counter() - tick_start
            active_ticks += 1
        dead_this_tick = set()
        for event in world.events:
            kind = event["kind"]
            if kind == "weather":
                annual_dry += event["dry"]
                continue
            species = event["species"]
            if kind == "birth":
                counts[species] += 1
                births[species] += 1
            elif kind == "death":
                counts[species] -= 1
                deaths[species] += 1
                causes[species][event["cause"]] += 1
                age[species] += event.get("age", 0)
                dead_this_tick.add(species)
                if event["cause"] == "predation":
                    prey_kills[species] += 1
                if event["cause"] == "starvation" and species in PREDATORS:
                    stage = "juvenile" if event.get("age", 0) < world.maturity(species) else "adult"
                    world.flows[f"hunt:{species}:starvation:{stage}"] += 1
            elif kind == "attack":
                attacks[species] += 1
            elif species in PREDATORS:
                if kind in ("hunt", "abandon", "switch_prey"):
                    world.flows[f"hunt:{species}:{kind}"] += 1
                    if kind == "abandon":
                        world.flows[f"hunt:{species}:abandon:{event['reason']}"] += 1
                elif (kind == "feed" and event.get("resource", "meat") == "meat"
                      and event.get("target") and event.get("food") not in c.PATCHES):
                    source = "shared" if event.get("shared") else "kill"
                    world.flows[f"hunt:{species}:meal:{source}"] += 1
        for species in dead_this_tick:
            if not counts[species]:
                first_loss.setdefault(species, world.tick)
        world.events.clear()
        peak = max(peak, len(world.entities))
        animal_ticks += sum(counts[s] for s in c.NATIVES if s not in c.PATCHES)
        if world.tick % c.YEAR == 0:
            concentrations = {species: set() for species in c.NATIVES}
            for entity in world.entities.values():
                concentrations[entity.species].add((int(entity.x), int(entity.y)))
            observed = world.census()
            resource_samples.append({
                "biomass": observed["biomass"],
                "mean_detritus": round(sum(tile.detritus for tile in world.tiles if not tile.water)/len(world.land), 4),
                "mean_moisture": round(sum(tile.moisture for tile in world.tiles if not tile.water)/len(world.land), 4),
            })
            if world.carcasses is not None:
                resource_samples[-1].update(carrion=round(sum(world.carcasses.values()), 5),
                                            digestion=food_web.profiles(world))
            if world.soil is not None:
                resource_samples[-1].update(soil_nutrients=round(sum(world.soil), 5),
                                            fruit=round(sum(entity.fruit or 0. for entity in world.entities.values()), 5))
            for species in c.NATIVES:
                samples[species].append(counts[species])
                ranges[species].append(len(concentrations[species]))
                recruitment[species].append(births[species])
                mortality[species].append(deaths[species])
                if species in c.PATCHES:
                    biomass[species].append(observed["biomass"][species])
            dry_weather.append(annual_dry)
            annual_dry = 0
            cells = Counter((int(e.x), int(e.y)) for e in world.entities.values() if e.species not in c.PATCHES)
            crowded += sum(count for count in cells.values() if count >= 4)
            sampled += sum(cells.values())
            if checkpoint and world.tick % (checkpoint_years*c.YEAR) == 0:
                save()
                print(f"  Checkpoint {ecology} seed {seed} | year {world.tick//c.YEAR} | {9-len(first_loss)}/9 natives",
                      flush=True)
            if budget_seconds is not None and process_time()-cpu_started >= budget_seconds:
                break
    save()
    total_ticks = world.tick
    runtime = previous_duration + perf_counter() - started
    complete = total_ticks == years * c.YEAR
    late_years = min(50, years)
    species_rows = []
    for species in c.NATIVES:
        present = mean(samples[species])
        values = biomass.get(species, samples[species])
        late = values[-late_years:] if complete else []
        late_count = median(samples[species][-late_years:]) if complete else None
        late_measure = median(late) if late else None
        late_ranges = median(ranges[species][-late_years:]) if complete else None
        birth_window = recruitment[species][-1] - recruitment[species][-late_years-1] if complete else None
        death_window = mortality[species][-1] - mortality[species][-late_years-1] if complete else None
        replacement = birth_window / death_window if death_window else None
        recovered = []
        if complete:
            for index in range(max(1, len(values)-late_years), len(values)-3):
                if dry_weather[index] >= 2 and values[index] < values[index-1]*.90:
                    recovered.append(max(values[index+1:index+4]) >= values[index-1]*.8)
        thriving, abundance_floor, range_floor, volatility = prosperity(
            late, ranges[species][-late_years:], values[0], ranges[species][0],
            replacement, recovered, complete and species not in first_loss)
        species_rows.append({
            "species": species, "initial": samples[species][0], "final": counts[species],
            "mean": round(present, 3),
            "volatility": round(pstdev(samples[species]) / present, 4) if present else None,
            "births": births[species], "deaths": deaths[species],
            "births_per_year": round(births[species] * c.YEAR / total_ticks, 3),
            "deaths_per_year": round(deaths[species] * c.YEAR / total_ticks, 3),
            "births_per_death": round(births[species] / deaths[species], 3) if deaths[species] else None,
            "attacks": attacks[species], "predation_deaths": prey_kills[species],
            "starvation": causes[species]["starvation"], "dehydration": causes[species]["dehydration"],
            "causes": dict(causes[species]),
            "mean_death_age": round(age[species] / deaths[species], 3) if ecology != "legacy" and deaths[species] else None,
            "first_loss_tick": first_loss.get(species), "annual_population": samples[species],
            "late_median_population": late_count, "late_median_measure": round(late_measure, 3)
            if late_measure is not None else None,
            "late_abundance_threshold": round(abundance_floor, 3), "late_occupied_cells": late_ranges,
            "late_range_threshold": round(range_floor, 3), "late_replacement": replacement,
            "late_volatility": volatility, "drought_recovery_trials": len(recovered),
            "drought_recovery": mean(recovered) if recovered else None, "thriving": thriving if complete else None,
        })
    predators = sum(row["mean"] for row in species_rows if row["species"] in PREDATORS)
    prey = sum(row["mean"] for row in species_rows if row["species"] not in c.PATCHES
               and row["species"] not in PREDATORS)
    return {
        "seed": seed, "ecology": ecology, "ticks": total_ticks, "complete": complete,
        "size": [world.width, world.height],
        "persistent": not first_loss and complete,
        "native_losses": len(first_loss),
        "stop_reason": "horizon" if complete else
        "native_losses" if loss_limit and len(first_loss) >= loss_limit else "cpu_budget",
        "thriving_species": sum(row["thriving"] is True for row in species_rows) if complete else None,
        "prosperity_window_years": late_years,
        "first_loss_tick": min(first_loss.values(), default=None), "peak": peak,
        "seconds": round(runtime, 4), "fully_populated_seconds": round(active_seconds, 4),
        "cpu_seconds": round(previous_cpu + process_time() - cpu_started, 4),
        "fully_populated_ticks": active_ticks, "mean_animals": round(animal_ticks / total_ticks, 3),
        "predator_prey_ratio": round(predators / prey, 4) if prey else None,
        "crowding_share": round(crowded / sampled, 4) if sampled else None,
        "resource_flows": {key: round(amount, 3) for key, amount in world.flows.items() if ":" not in key},
        "animal_diagnostics": animal_diagnostics(world.flows),
        "annual_resources": resource_samples,
        "species": species_rows,
    }


def calibrate(seeds, ecologies, years, jobs, out, loss_limit=0, resume=False, checkpoint_years=10, budget_seconds=None):
    started = perf_counter()
    plan_path = out / "plan.json"
    profiles = {name: asdict(c.ECOLOGIES[name]) if c.ECOLOGIES[name] else None for name in ecologies}
    plan = {"seeds": seeds, "profiles": profiles}
    if resume:
        existing = json.loads(plan_path.read_text(encoding="utf-8"))
        if json.dumps(existing, sort_keys=True) != json.dumps(plan, sort_keys=True):
            raise ValueError("Resume requires the same seeds and ecology parameters")
    else:
        out.mkdir(parents=True, exist_ok=False)
        write_json(plan_path, plan)
    checkpoints = out / "checkpoints"
    checkpoints.mkdir(exist_ok=True)
    work = [(seed, ecology, years, loss_limit, checkpoints/f"{ecology}-{seed}.json", checkpoint_years, budget_seconds)
            for ecology in ecologies for seed in seeds]
    results = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(trial, *item) for item in work]
        for future in as_completed(futures):
            row = future.result()
            results.append(row)
            status = ("persistent" if row["persistent"] else
                      f"checkpoint year {row['ticks']//c.YEAR}" if row["stop_reason"] == "cpu_budget"
                      else f"loss tick {row['first_loss_tick']}")
            print(f"  {row['ecology']} seed {row['seed']} | {status} | {row['seconds']} s", flush=True)
    results.sort(key=lambda row: (ecologies.index(row["ecology"]), row["seed"]))
    ranking = []
    for ecology in ecologies:
        group = [row for row in results if row["ecology"] == ecology]
        ranking.append({
            "ecology": ecology, "persistent": sum(row["persistent"] for row in group), "total": len(group),
            "complete": sum(row["complete"] for row in group),
            "budget_paused": sum(row["stop_reason"] == "cpu_budget" for row in group),
            "all_nine_thriving": sum(row["thriving_species"] == 9 for row in group),
            "at_least_eight_thriving": sum((row["thriving_species"] or 0) >= 8 for row in group),
            "at_least_eight_persistent": sum(row["complete"] and row["native_losses"] <= 1 for row in group),
            "at_least_two_native_losses": sum(row["native_losses"] >= 2 for row in group),
            "mean_first_loss_capped": round(mean(row["first_loss_tick"] or row["ticks"] for row in group), 2),
            "mean_final_species": round(mean(sum(s["final"] > 0 for s in row["species"]) for row in group), 2),
        })
    ranking.sort(key=lambda row: (-row["persistent"], -row["mean_first_loss_capped"], -row["mean_final_species"]))
    write_json(out / "calibration.json", {
        "years": years, "target": .80, "seeds": seeds, "stop_on_loss": loss_limit == 1,
        "stop_after_losses": loss_limit or None,
        "cpu_budget_per_seed": budget_seconds,
        "prosperity": {"window_years": min(50, years), "abundance_fraction": .30, "range_fraction": .20,
                       "late_replacement": .90, "max_volatility": .55, "min_tested_drought_recovery": .50},
        "profiles": profiles,
        "elapsed": round(perf_counter() - started, 3), "ranking": ranking, "trials": results,
    })
    fields = [key for key in results[0]["species"][0] if key not in ("causes", "annual_population")]
    with (out / "species.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["ecology", "seed", *fields], extrasaction="ignore")
        writer.writeheader()
        for trial_row in results:
            writer.writerows({"ecology": trial_row["ecology"], "seed": trial_row["seed"], **row}
                             for row in trial_row["species"])
    return ranking
