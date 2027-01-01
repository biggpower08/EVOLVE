"""Run recording, matched experiments and integration scoring."""

from collections import Counter, deque
import csv
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from . import config as c, evolution as evo, food_web
from .engine import World, digest
from .policy import apply, choose, options, validate


def write_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temp.replace(path)


def save_snapshot(path, world):
    state = world.snapshot()
    write_json(path, state)
    return digest(state)


def load_snapshot(path):
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    return World.restore(state.get("world", state))


def frequency(counts):
    total = sum(counts.values())
    return {key: round(count / total, 5) for key, count in counts.items()} if total else {}


class Recorder:
    def __init__(self, path, world, seed, strategy, stride=c.STEPS_PER_SEASON, frame_resources=True, *, console=True):
        self.path = path
        self.world = world
        self.stride = stride
        self.frame_resources = frame_resources
        self.console = console
        self.strategy = strategy
        self.seed = seed
        self.started = perf_counter()
        self.history = []
        self.peak_population = sum(world.census()["population"].values())
        self.opening = world.census()["population"]
        self.births, self.deaths = Counter(), Counter()
        self.causes, self.birth_variants = {}, {}
        self.death_ages, self.aged_deaths, self.mutated = Counter(), Counter(), Counter()
        self.parents = {}
        self.lineage = deque(maxlen=4096)
        self.weather = []
        self.food_edges = {} if world.carcasses is not None else None
        self.first_losses = {}
        self.api_calls = 0
        self.billed_usd = self.estimated_usd = 0.
        self.errors = 0
        self.predictions = Counter()
        self.last_frame = None
        self.start_hash = None

    def __enter__(self):
        self.path.mkdir(parents=True, exist_ok=False)
        self.start_hash = save_snapshot(self.path / "start.json", self.world)
        write_json(self.path / "terrain.json", [asdict(tile) for tile in self.world.tiles])
        self.frames = gzip.open(self.path / "frames.jsonl.gz", "wt", encoding="utf-8", compresslevel=2)
        self.events = gzip.open(self.path / "events.jsonl.gz", "wt", encoding="utf-8", compresslevel=2)
        self.frame()
        return self

    def event(self, kind, **details):
        self.events.write(json.dumps({"tick": self.world.tick, "kind": kind, **details}, ensure_ascii=True) + "\n")

    def cost(self, telemetry):
        self.api_calls += telemetry["api_calls"]
        self.errors += int(bool(telemetry["error"]))
        for key in ("billed_usd", "estimated_usd"):
            current, new = getattr(self, key), telemetry[key]
            setattr(self, key, round(current + new, 9) if current is not None and new is not None else None)
        return {key: getattr(self, key) for key in ("billed_usd", "estimated_usd", "api_calls")}

    def frame(self, force=False):
        if self.last_frame == self.world.tick and not force:
            return
        self.frames.write(json.dumps(self.world.frame(resources=bool(self.world.rules) and self.frame_resources),
                                     separators=(",", ":")) + "\n")
        self.last_frame = self.world.tick

    def drain(self):
        last_deaths = {}
        for event in self.world.events:
            self.events.write(json.dumps(event, separators=(",", ":")) + "\n")
            kind = event["kind"]
            if self.food_edges is not None and ((kind == "feed" and event.get("resource")) or kind == "seed_dispersal"):
                source = event.get("food") or event["plant"]
                interaction = event.get("interaction") or event.get("resource") or kind
                key = f"{event['species']}:{source}:{interaction}"
                edge = self.food_edges.setdefault(key, {"actor": event["species"], "source": source,
                                                        "interaction": interaction, "events": 0,
                                                        "material": 0., "energy": 0.})
                edge["events"] += 1
                edge["material"] += event["material"]
                edge["energy"] += event.get("energy_gain", 0.)
            if kind == "birth":
                species = event["species"]
                self.births[species] += 1
                counts = self.birth_variants.setdefault(species, Counter())
                counts[event["variant"] or "base"] += 1
                if event.get("mutations"):
                    self.mutated[species] += 1
                if event.get("parent") is not None:
                    self.parents.setdefault(species, set()).add(event["parent"])
                self.lineage.append(event)
            if kind == "death":
                species = event["species"]
                self.deaths[species] += 1
                self.causes.setdefault(species, Counter())[event["cause"]] += 1
                last_deaths[species] = event
                if "age" in event:
                    self.death_ages[species] += event["age"]
                    self.aged_deaths[species] += 1
                self.lineage.append(event)
            if kind == "weather":
                self.weather.append(event)
        if last_deaths:
            survivors = {entity.species for entity in self.world.entities.values()}
            for species, event in last_deaths.items():
                if species not in self.first_losses and species not in survivors:
                    self.first_losses[species] = {"tick": event["tick"], "last_cause": event["cause"]}
                    self.event("extinction", species=species, last_cause=event["cause"])
                    if self.console:
                        print(f"  Extinction at tick {event['tick']} | {c.SPECIES[species].name} | {event['cause']}")
        self.world.events.clear()
        self.peak_population = max(self.peak_population, len(self.world.entities))

    def advance(self):
        self.world.step()
        visible_events = tuple(self.world.events) if self.world.ecology == c.STUDIO_ECOLOGY else None
        self.drain()
        if self.world.tick % self.stride == 0:
            self.frame()
        if self.world.tick % c.YEAR == 0:
            self.year_end()
        return visible_events

    def pending_ledger(self):
        ledger = {
            "opening": self.opening, "births": self.births, "deaths": self.deaths,
            "causes": self.causes, "birth_variants": self.birth_variants, "weather": self.weather,
            "death_ages": self.death_ages, "aged_deaths": self.aged_deaths, "mutated": self.mutated,
            "parents": {species: sorted(identifiers) for species, identifiers in self.parents.items()},
            "first_losses": self.first_losses,
        }
        if self.food_edges is not None:
            ledger["food_edges"] = self.food_edges
        return ledger

    def restore_ledger(self, ledger):
        self.opening = ledger["opening"]
        for name in ("births", "deaths", "death_ages", "aged_deaths", "mutated"):
            setattr(self, name, Counter(ledger[name]))
        for name in ("causes", "birth_variants"):
            setattr(self, name, {species: Counter(counts) for species, counts in ledger[name].items()})
        self.weather = ledger["weather"]
        self.parents = {species: set(identifiers) for species, identifiers in ledger["parents"].items()}
        self.first_losses = ledger["first_losses"]
        if self.food_edges is not None:
            self.food_edges = ledger.get("food_edges", {})

    def year_end(self):
        census = self.world.census()
        closing = census["population"]
        survivors = {}
        gene_totals = {}
        for entity in self.world.entities.values():
            survivors.setdefault(entity.species, Counter())[entity.variant or "base"] += 1
            totals = gene_totals.setdefault(entity.species, [0.] * len(c.TRAITS))
            for index, value in enumerate(entity.genes):
                totals[index] += value
        row = {
            "tick": self.world.tick, **census, "opening": self.opening,
            "births": dict(self.births), "deaths": dict(self.deaths),
            "causes": self.causes, "weather": self.weather,
            "variants_at_birth": {key: frequency(counts) for key, counts in self.birth_variants.items()},
            "survivor_variants": {key: frequency(counts) for key, counts in survivors.items()},
            "survivor_gene_means": {
                key: dict(zip(c.TRAITS, (round(value / closing[key], 5) for value in totals)))
                for key, totals in gene_totals.items()
            },
            "mutation_frequency": {key: self.mutated[key] / self.births[key] for key in self.births}
            if self.world.rules else {},
            "mean_lifespan": {key: self.death_ages[key] / value for key, value in self.aged_deaths.items()},
            "reproductive_parents": {key: len(ids) for key, ids in self.parents.items()},
        }
        for species in c.SPECIES:
            if self.opening[species] + self.births[species] - self.deaths[species] != closing[species]:
                raise RuntimeError(f"Population ledger mismatch for {species} at {self.world.tick}")
        if self.food_edges is not None:
            row["food_web"] = {
                "interactions": list(self.food_edges.values()),
                "digestion": food_web.profiles(self.world),
                "carrion": round(sum(self.world.carcasses.values()), 4),
            }
            if self.world.soil is not None:
                row["food_web"]["soil_nutrients"] = round(sum(self.world.soil), 4)
            self.food_edges = {}
        self.history.append(row)
        if self.world.sandbox and len(self.history) > 240:
            del self.history[0]
        self.opening = closing
        self.births, self.deaths = Counter(), Counter()
        self.causes, self.birth_variants, self.weather = {}, {}, []
        self.death_ages, self.aged_deaths, self.mutated = Counter(), Counter(), Counter()
        self.parents = {}
        year = self.world.tick // c.YEAR
        if self.console and (year <= 10 or year % 10 == 0):
            counts = "  ".join(f"{key} {value}" for key, value in closing.items() if value)
            print(f"  {self.strategy} | year {year:>4} | {counts}")

    def __exit__(self, error_type, error, traceback):
        try:
            if error_type is None:
                self.drain()
                self.frame()
                final_hash = save_snapshot(self.path / "final.json", self.world)
                write_json(self.path / "yearly.json", self.history)
                write_json(self.path / "summary.json", {
                    "version": self.world.version, "seed": self.seed, "strategy": self.strategy,
                    "size": [self.world.width, self.world.height],
                    "start_hash": self.start_hash, "final_hash": final_hash, "tick": self.world.tick,
                    "first_extinctions": self.first_losses, "peak_population": self.peak_population,
                    "seconds": round(perf_counter() - self.started, 3), "api_calls": self.api_calls,
                    "billed_usd": self.billed_usd, "estimated_usd": self.estimated_usd,
                    "decision_errors": self.errors,
                    "sandbox": self.world.sandbox, "ecology": self.world.ecology,
                    "predictions": dict(self.predictions),
                })
                if self.console:
                    print(f"  Saved {self.path} | {final_hash[:12]}")
        finally:
            self.events.close()
            self.frames.close()


def abundance(row, species):
    return row["biomass"][species] if species in c.PATCHES else row["population"][species]


def warmup_failures(history):
    if len(history) < 20:
        return ["less than 20 years of history"]
    early, late = history[-20:-10], history[-10:]
    failures = []
    for species in c.NATIVES:
        first = mean(abundance(row, species) for row in early)
        last = mean(abundance(row, species) for row in late)
        if any(not abundance(row, species) for row in early + late):
            failures.append(f"{species}: extinct in warm-up window")
        elif not first or abs(last / first - 1) > .30:
            failures.append(f"{species}: shifted {last / first - 1:+.0%}" if first else f"{species}: zero baseline")
    return failures


def metrics(row, history):
    count = row["population"][c.FOUNDER]
    deaths = Counter()
    weather = [event for year in history for event in year["weather"]]
    for year in history:
        deaths.update(year["causes"].get(c.FOUNDER, {}))
    dead = sum(deaths.values())
    return {
        "population": count, "dehydration_death_share": deaths["dehydration"] / dead if dead else None,
        "carrier_share": sum(row["carriers"].values()) / count if count else None,
        "dry_share": sum(event["dry"] for event in weather) / len(weather) if weather else 0.,
        "glowcap_biomass": row["biomass"]["glowcap"],
    }


class Session:
    def __init__(self, recorder, preset, native_history):
        self.recorder = recorder
        self.world = recorder.world
        self.preset = preset
        self.native_history = native_history
        self.start = self.world.tick
        self.index = 0
        self.current = None
        self.outcome = None
        self.choice = None
        self.spent = 0

    @property
    def end(self):
        return self.start + c.YEAR * self.preset.interval * self.preset.decisions

    @property
    def finished(self):
        return self.world.tick >= self.end

    @property
    def waiting(self):
        return (self.world.tick < self.end and self.current is None
                and self.world.tick == self.start + self.index * c.YEAR * self.preset.interval)

    def observation(self):
        census = self.world.census()
        history = (self.native_history + self.recorder.history)[-self.preset.interval:]
        causes = Counter()
        for row in history:
            causes.update(row["causes"].get(c.FOUNDER, {}))
        members = [e for e in self.world.entities.values() if e.species == c.FOUNDER]
        genes = {name: round(mean(e.genes[i] for e in members), 3)
                 for i, name in enumerate(c.TRAITS)} if members else {}
        result = {
            "decision": self.index + 1, "year_since_introduction": (self.world.tick - self.start) // c.YEAR,
            "current": census, "recent": metrics(census, history),
            "history": [{key: row[key] for key in ("population", "biomass", "causes", "carriers", "weather")}
                        for row in history[-20:]],
            "previous": self.outcome, "choices": options(self.world),
            "founder_traits": list(c.TRAITS), "founder_foods": c.species_spec(c.FOUNDER, self.world.founder_species).diet,
            "gene_means": genes, "mortality": dict(causes.most_common()),
            "population_delta": len(members) - history[0].get("opening", history[0]["population"]).get(c.FOUNDER, 0)
            if history else 0,
            "weather": asdict(self.world.weather), "evolutionary_budget": self.world.variant_slots,
            "world_size": [self.world.width, self.world.height],
        }
        if self.world.founder_species:
            result["founder_species"] = self.world.founder_species
        evolution = self.world.evolution
        if evolution:
            seasons = [event for row in history for event in row["weather"]]
            native_shift = mean(max(0., 1-abundance(history[-1], key)/max(1., abundance(history[0], key)))
                                for key in c.NATIVES) if history else 0.
            result["evolutionary_budget"] = evo.BUDGET
            result["evolution"] = {
                "version": c.EVOLUTION_VERSION, "scenario": evolution.scenario,
                "behavior": evolution.behavior.copy(), "genome": evolution.genome.copy(),
                "understory": sum(self.world.tile(x, y).detritus for x, y in self.world.land)/len(self.world.land),
                "snow_share": sum(event["snow"] for event in seasons)/len(seasons) if seasons else 0.,
                "native_shift": native_shift,
            }
        return result

    def submit(self, raw, telemetry, observation=None):
        if not self.waiting:
            raise ValueError("No decision is due")
        observation = observation if observation is not None else self.observation()
        choice = validate(raw, observation)
        points = evo.cost(choice.get("investments", []), observation["choices"])
        apply(self.world, choice)
        self.spent += points
        self.index += 1
        self.current = observation
        self.choice = choice
        telemetry = {**telemetry, "validation": "fallback" if telemetry["error"] else "valid"}
        year = self.world.tick / c.YEAR
        spending = {"points_spent": points, "budget": evo.BUDGET} if self.world.evolution else {}
        self.recorder.event("decision", decision=self.index, observation=observation,
                            choice=choice, telemetry=telemetry, cumulative=self.recorder.cost(telemetry),
                            year=year, **spending)
        suffix = f" | fallback ({telemetry['error']})" if telemetry["error"] else ""
        recent = observation["recent"]
        prediction = choice["prediction"]
        print(f"  Decision {self.index:02} | year {year:g} | {telemetry['strategy']} | "
              f"{recent['population']} newcomers, dry {recent['dry_share']:.0%}, fungi {recent['glowcap_biomass']:.1f} | "
              f"{choice['action']} | {choice['justification']} | predict {prediction['metric']} {prediction['direction']} | "
              f"{telemetry.get('latency_ms', 0):g} ms | {telemetry['validation']}{suffix}")
        if telemetry.get("provider"):
            usage = telemetry.get("usage") or {}
            print(f"    {telemetry['source']} {telemetry['provider']} {telemetry.get('served_model') or telemetry['model']} | "
                  f"input {usage.get('promptTokenCount')} output {usage.get('candidatesTokenCount')} "
                  f"reasoning {usage.get('thoughtsTokenCount')} | estimate {telemetry['estimated_usd']} USD "
                  f"billed {telemetry['billed_usd']} USD | cumulative estimate {self.recorder.estimated_usd} USD "
                  f"billed {self.recorder.billed_usd} USD | {telemetry['attempts']} attempt(s)")

    def auto(self, strategy, adapter=None):
        observation = self.observation()
        if observation["current"]["population"][c.FOUNDER]:
            selected, telemetry = choose(strategy, observation, self.world.streams["strategy"], adapter)
        else:
            selected, telemetry = choose("passive", observation, self.world.streams["strategy"])
            telemetry["source"] = "extinct"
        self.submit(selected, telemetry, observation)

    def advance(self, passive=None):
        if self.waiting or self.world.tick >= self.end:
            return
        self.recorder.advance()
        if passive is not None:
            if passive.waiting:
                passive.auto("passive")
            passive.advance()
        if self.world.tick == self.start + self.index * c.YEAR * self.preset.interval:
            opening_tick = self.start + (self.index-1) * c.YEAR * self.preset.interval
            interval_history = [row for row in self.native_history + self.recorder.history
                                if row["tick"] > opening_tick]
            after = metrics(self.world.census(), interval_history[-self.preset.interval:])
            prediction = self.choice["prediction"]
            key = prediction["metric"]
            before = self.current["recent"][key]
            after_value = after[key]
            actual = None if None in (before, after_value) else (
                "same" if abs(after_value - before) < 1e-9 else "up" if after_value > before else "down"
            )
            self.outcome = {
                "decision": self.index, "choice": self.choice["action"], "before": before,
                "after": after_value, "metric": key, "prediction": prediction["direction"],
                "actual_direction": actual, "population": after["population"],
                "carriers": self.world.census()["carriers"], "unused_slots": self.world.slots,
                "native_losses": [s for s in c.NATIVES if not self.world.census()["population"][s]],
            }
            if self.world.evolution:
                names = self.choice.get("investments", [])
                members = [e.invested for e in self.world.entities.values() if e.species == c.FOUNDER]
                inherited = [name for name in names if name not in evo.BEHAVIORS]
                first = len(self.world.evolution.genome) - len(inherited) + 1
                self.outcome["investment_adoption"] = {
                    name: sum(depth >= index for depth in members)
                    for index, name in enumerate(inherited, first)
                }
                self.outcome["behavior"] = self.world.evolution.behavior.copy()
            self.recorder.predictions[
                "unavailable" if actual is None else "correct" if actual == prediction["direction"] else "incorrect"
            ] += 1
            if passive is not None:
                baseline = metrics(passive.world.census(), passive.recorder.history[-self.preset.interval:])
                self.outcome["passive_after"] = baseline[key]
            self.recorder.event("resolution", **self.outcome)
            print(f"  Resolved {self.index:02} | year {self.world.tick/c.YEAR:g} | "
                  f"{key} {before} -> {after_value} ({actual or 'unavailable'}) | "
                  f"{after['population']} newcomers | native losses {', '.join(self.outcome['native_losses']) or 'none'}")
            self.current = None
            self.world.slots = 0
            self.world.pending = "hold"


def simulate(recorder, years, progress=None, stop_on_native_loss=False):
    recorder.drain()
    total = years * c.YEAR
    for step in range(1, total + 1):
        recorder.advance()
        if progress and (step % c.STEPS_PER_SEASON == 0 or step == total):
            progress(step, total)
        if stop_on_native_loss and any(species in recorder.first_losses for species in c.NATIVES):
            break


def decision_events(path):
    with gzip.open(path / "events.jsonl.gz", "rt", encoding="utf-8") as file:
        return [event for event in map(json.loads, file)
                if event["kind"] in ("decision", "resolution", "sandbox_edit")]


def recorded_human(path):
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    if summary["strategy"] != "human" or summary.get("sandbox"):
        raise ValueError("Expected the human arm from a recorded play session")
    decisions = {event["decision"]: event for event in decision_events(path) if event["kind"] == "decision"}
    if any(event["telemetry"]["strategy"] != "human" and event["telemetry"]["source"] != "extinct"
           for event in decisions.values()):
        raise ValueError("A human benchmark arm requires manual Field Ecologist decisions")

    def decide(observation):
        event = decisions.get(observation["decision"])
        if event is None or event["observation"]["year_since_introduction"] != observation["year_since_introduction"]:
            raise ValueError("Missing or misaligned human decision")
        return event["choice"]

    return summary, decide


def native_start(seed, preset, out, progress=None, ecology=c.DEFAULT_ECOLOGY):
    world = World(seed, ecology)
    with Recorder(out, world, seed, "warmup") as recorder:
        simulate(recorder, preset.warmup, progress, stop_on_native_loss=preset.scored)
    interruptions = [f"{species}: irreversible native loss at tick {loss['tick']} ({loss['last_cause']})"
                     for species, loss in recorder.first_losses.items() if species in c.NATIVES]
    failures = interruptions if preset.scored and interruptions else warmup_failures(recorder.history)
    return world, recorder.history, failures


def score(history, native):
    if len(history) != len(native) or any(left["weather"] != right["weather"]
                                          for left, right in zip(history, native)):
        raise RuntimeError("Matched weather or length differs")
    if any(not row["population"][s] for row in native for s in c.NATIVES):
        return "compromised", None, None
    sustained = None
    shifts = []
    for year in range(20, len(history) + 1):
        observed, control = history[year-20:year], native[year-20:year]
        shift = [
            abs(sum(abundance(row, species) for row in observed)
                / sum(abundance(row, species) for row in control) - 1)
            for species in c.NATIVES
        ]
        shifts.extend(shift)
        survivors = all(row["population"][c.FOUNDER] >= 12 and
                        all(row["population"][s] for s in c.NATIVES) for row in observed)
        growth = sum(row["births"].get(c.FOUNDER, 0) - row["deaths"].get(c.FOUNDER, 0) for row in observed)
        if survivors and growth >= 0 and max(shift) <= .30 + 1e-12:
            sustained = sustained or year
        else:
            sustained = None
    status = "integrated" if sustained else "extinct" if history and not history[-1]["population"][c.FOUNDER] else "timeout"
    return status, sustained, mean(shifts) if shifts else None


def verify_recording(path, visit=None, stop=None):
    changes = decision_events(path)
    world = load_snapshot(path / "start.json")
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    end = min(summary["tick"], stop) if stop is not None else summary["tick"]
    for event in changes:
        if event["tick"] > end:
            break
        while world.tick < event["tick"]:
            if visit:
                visit(world)
            world.step()
            world.events.clear()
        if event["kind"] == "decision":
            if event["telemetry"]["strategy"] == "random":
                world.streams["strategy"].randrange(len(event["observation"]["choices"]))
            apply(world, validate(event["choice"], event["observation"]))
        elif event["kind"] == "resolution":
            world.slots, world.pending = 0, "hold"
        else:
            from .sandbox import edit_world
            edit_world(world, event["command"])
            world.events.clear()
    while world.tick < end:
        if visit:
            visit(world)
        world.step()
        world.events.clear()
    state_hash = digest(world.snapshot())
    if end == summary["tick"] and state_hash != summary["final_hash"]:
        raise ValueError("Recorded run did not reproduce its final state hash")
    if visit:
        visit(world)
    return state_hash


def comparison_checkpoint(path, seeds, preset):
    if preset.scored:
        raise ValueError("Native checkpoints are available only for unscored comparisons")
    saved = json.loads(path.read_text(encoding="utf-8"))
    if seeds != [saved.get("seed")] or "stats" not in saved:
        raise ValueError("Select the single seed in the native calibration checkpoint")
    world = World.restore(saved["world"])
    population = world.census()["population"]
    if (world.sandbox or world.evolution or population[c.FOUNDER] or saved["stats"]["first_loss"]
            or any(not population[key] for key in c.NATIVES)):
        raise ValueError("The checkpoint must contain an unedited native woodland with all nine species")
    if world.tick < c.PRESETS["standard"].warmup*c.YEAR or world.tick % c.YEAR:
        raise ValueError("Select a native checkpoint at or beyond a complete year 50")
    return world


def compare(seeds, strategies, preset, out, adapters, counterfactual=0, native_checkpoint=None, scenario=None,
            *, regional=False, behavioral=False):
    if behavioral and not regional:
        raise ValueError("Behavioral comparisons require --regional")
    if regional:
        scenario = scenario or "temperate"
        if (scenario != "temperate" and not behavioral) or preset.scored:
            raise ValueError("Regional comparisons are unscored and require --behavioral for weather scenarios")
    checkpoint_world = comparison_checkpoint(native_checkpoint, seeds, preset) if native_checkpoint else None
    if behavioral and checkpoint_world is not None and checkpoint_world.ecology != c.BEHAVIOR_ECOLOGY:
        raise ValueError("Behavioral comparisons require a Pass 4B checkpoint")
    if regional and checkpoint_world is not None and checkpoint_world.ecology not in c.SWIMMING_ECOLOGIES:
        raise ValueError("Regional comparisons require a checkpoint from a swimming spectator ecology")
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    for seed in seeds:
        root = out / str(seed)
        if checkpoint_world:
            world, warmup, failures = checkpoint_world, [], []
            root.mkdir()
        else:
            ecology = (c.BEHAVIOR_ECOLOGY if behavioral else c.BURROW_ECOLOGY) if regional else c.DEFAULT_ECOLOGY
            world, warmup, failures = native_start(seed, preset, root / "warmup", ecology=ecology)
        write_json(root / "eligibility.json", {"scored": preset.scored, "failures": failures,
                                              "warmup_ticks": world.tick, "required_ticks": preset.warmup*c.YEAR,
                                              "initial_history_available": not bool(native_checkpoint),
                                              "native_checkpoint": str(native_checkpoint) if native_checkpoint else None})
        if preset.scored and failures:
            print(f"  Seed {seed} rejected | {', '.join(failures)}")
            rows.extend({"seed": seed, "strategy": strategy, "status": "warmup_rejected",
                         "warmup_failures": " | ".join(failures)} for strategy in strategies)
            continue
        if scenario:
            if not world.rules or not world.rules.feedback:
                raise ValueError("Evolution scenarios require a Habitat feedback ecology")
            world.evolution = evo.Evolution(scenario, world.tick)
        state = world.snapshot()
        years = preset.interval * preset.decisions
        stride = max(1, years // 160) * c.YEAR
        with Recorder(root / "native", World.restore(state), seed, "native", stride) as reference:
            simulate(reference, preset.interval * preset.decisions)
        if regional:
            world.introduce(c.SPECTATOR_FOUNDER_COUNT, species="lantern_slug")
        else:
            world.introduce()
        introduced = world.snapshot()
        for strategy in strategies:
            if strategy == "human":
                summary = adapters["human_summary"]
                if (summary["start_hash"] != digest(introduced)
                        or summary["tick"] != world.tick + years * c.YEAR):
                    raise ValueError("Human recording must complete the same seed and decision schedule")
            arm = World.restore(introduced)
            arm_stride = max(1, years//20) if regional else stride
            with Recorder(root / strategy, arm, seed, strategy, arm_stride, frame_resources=not regional) as recorder:
                session = Session(recorder, preset, warmup)
                branch = None
                while arm.tick < session.end:
                    if session.waiting:
                        if strategy != "passive" and session.index + 1 == counterfactual:
                            branch = World.restore(arm.snapshot())
                        session.auto(strategy, adapters.get(strategy))
                    session.advance()
                    if branch is not None and session.current is None:
                        outcome = counterfactual_result(root / strategy / "counterfactual", branch, seed,
                                                        preset, session.outcome)
                        recorder.event("counterfactual", **outcome)
                        print(f"  Counterfactual {counterfactual:02} | {outcome['metric']} "
                              f"{outcome['after']} vs hold {outcome['hold_after']}")
                        branch = None
            status, integration, disturbance = score(recorder.history, reference.history)
            if strategy == "human" and digest(arm.snapshot()) != adapters["human_summary"]["final_hash"]:
                raise ValueError("The human recording did not reproduce under the matched schedule")
            if recorder.errors and preset.scored and status != "compromised":
                status, integration = "decision_error", None
            census = arm.census()
            predicted = recorder.predictions["correct"] + recorder.predictions["incorrect"]
            introduced_population = census["population"][c.FOUNDER]
            rows.append({
                "seed": seed, "strategy": strategy,
                "status": status if preset.scored else "unscored",
                "diagnostic_status": None if preset.scored else status,
                "diagnostic_integration_year": None if preset.scored else integration,
                "newcomers_at_end": introduced_population,
                "integration_year": integration if preset.scored else None,
                "disturbance": disturbance if preset.scored else None,
                "native_start_hash": reference.start_hash, "introduced_start_hash": recorder.start_hash,
                "final_hash": digest(arm.snapshot()), "api_calls": recorder.api_calls,
                "billed_usd": recorder.billed_usd, "estimated_usd": recorder.estimated_usd,
                "decision_errors": recorder.errors, "weather_sha256": digest([r["weather"] for r in recorder.history]),
                "warmup_failures": " | ".join(failures),
                "native_species_at_end": sum(census["population"][species] > 0 for species in c.NATIVES),
                "total_extinctions": len(recorder.first_losses),
                "carrier_frequency": sum(census["carriers"].values()) / introduced_population
                if introduced_population else None,
                "prediction_accuracy": recorder.predictions["correct"] / predicted if predicted else None,
                "predictions_evaluated": predicted,
                "seconds": json.loads((recorder.path / "summary.json").read_text(encoding="utf-8"))["seconds"],
            })
            if regional:
                rows[-1].update(ecology=arm.ecology, founder_species=arm.founder_species)
            if scenario:
                yearly = recorder.history
                native_shift = mean(abs(abundance(row, key)-abundance(control, key))/max(1., abundance(control, key))
                                    for row, control in zip(yearly, reference.history) for key in c.NATIVES)
                rows[-1].update(
                    scenario=scenario, investment_points=session.spent,
                    mean_newcomers=round(mean(row["population"][c.FOUNDER] for row in yearly), 3),
                    newcomer_recruits=sum(row["births"].get(c.FOUNDER, 0) for row in yearly),
                    newcomer_deaths=sum(row["deaths"].get(c.FOUNDER, 0) for row in yearly),
                    native_disturbance=round(native_shift, 5),
                    adopted_newcomers=sum(e.invested > 0 for e in arm.entities.values() if e.species == c.FOUNDER),
                    stacked_newcomers=sum(sum(name in evo.ADAPTATIONS for name in arm.evolution.genome[:e.invested]) >= 2
                                          for e in arm.entities.values() if e.species == c.FOUNDER),
                )
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    ranking = []
    if preset.scored:
        for strategy in strategies:
            eligible = [row for row in rows if row["strategy"] == strategy
                        and row["status"] not in ("compromised", "warmup_rejected")]
            success = [row for row in eligible if row["status"] == "integrated"]
            if eligible:
                ranking.append({
                    "strategy": strategy, "eligible": len(eligible), "successes": len(success),
                    "success_rate": len(success) / len(eligible),
                    "median_integration": median(row["integration_year"] for row in success) if success else None,
                    "mean_disturbance": mean(row["disturbance"] for row in eligible),
                })
        ranking.sort(key=lambda row: (-row["success_rate"], row["median_integration"] or float("inf"),
                                      row["mean_disturbance"]))
    write_json(out / "ranking.json", ranking)


def counterfactual_result(path, world, seed, preset, observed):
    with Recorder(path, world, seed, "counterfactual-hold", c.YEAR) as recorder:
        simulate(recorder, preset.interval)
    baseline = metrics(world.census(), recorder.history)
    result = {**observed, "start_hash": recorder.start_hash,
              "hold_after": baseline[observed["metric"]], "hold_carriers": world.census()["carriers"],
              "hold_native_losses": [s for s in c.NATIVES if not world.census()["population"][s]]}
    write_json(path / "comparison.json", result)
    return result
