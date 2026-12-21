"""Run recording, matched experiments and integration scoring."""

from collections import Counter
import csv
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from . import config as c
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
    return World.restore(json.loads(Path(path).read_text(encoding="utf-8")))


def frequency(counts):
    total = sum(counts.values())
    return {key: round(count / total, 5) for key, count in counts.items()} if total else {}


class Recorder:
    def __init__(self, path, world, seed, strategy, stride=c.STEPS_PER_SEASON):
        self.path = path
        self.world = world
        self.stride = stride
        self.strategy = strategy
        self.seed = seed
        self.started = perf_counter()
        self.history = []
        self.peak_population = sum(world.census()["population"].values())
        self.opening = world.census()["population"]
        self.births, self.deaths = Counter(), Counter()
        self.causes, self.birth_variants = {}, {}
        self.weather = []
        self.first_losses = {}
        self.api_calls = 0
        self.billed_usd = self.estimated_usd = 0.
        self.errors = 0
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

    def frame(self):
        if self.last_frame == self.world.tick:
            return
        self.frames.write(json.dumps(self.world.frame(), separators=(",", ":")) + "\n")
        self.last_frame = self.world.tick

    def drain(self):
        last_deaths = {}
        for event in self.world.events:
            self.events.write(json.dumps(event, separators=(",", ":")) + "\n")
            kind = event["kind"]
            if kind == "birth":
                species = event["species"]
                self.births[species] += 1
                counts = self.birth_variants.setdefault(species, Counter())
                counts[event["variant"] or "base"] += 1
            if kind == "death":
                species = event["species"]
                self.deaths[species] += 1
                self.causes.setdefault(species, Counter())[event["cause"]] += 1
                last_deaths[species] = event
            if kind == "weather":
                self.weather.append(event)
        if last_deaths:
            survivors = {entity.species for entity in self.world.entities.values()}
            for species, event in last_deaths.items():
                if species not in self.first_losses and species not in survivors:
                    self.first_losses[species] = {"tick": event["tick"], "last_cause": event["cause"]}
                    self.event("extinction", species=species, last_cause=event["cause"])
                    print(f"  Extinction at tick {event['tick']} | {c.SPECIES[species].name} | {event['cause']}")
        self.world.events.clear()
        self.peak_population = max(self.peak_population, len(self.world.entities))

    def advance(self):
        self.world.step()
        self.drain()
        if self.world.tick % self.stride == 0:
            self.frame()
        if self.world.tick % c.YEAR == 0:
            self.year_end()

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
        }
        for species in c.SPECIES:
            if self.opening[species] + self.births[species] - self.deaths[species] != closing[species]:
                raise RuntimeError(f"Population ledger mismatch for {species} at {self.world.tick}")
        self.history.append(row)
        self.opening = closing
        self.births, self.deaths = Counter(), Counter()
        self.causes, self.birth_variants, self.weather = {}, {}, []
        year = self.world.tick // c.YEAR
        if year <= 10 or year % 10 == 0:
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
                    "version": c.VERSION, "seed": self.seed, "strategy": self.strategy,
                    "start_hash": self.start_hash, "final_hash": final_hash, "tick": self.world.tick,
                    "first_extinctions": self.first_losses, "peak_population": self.peak_population,
                    "seconds": round(perf_counter() - self.started, 3), "api_calls": self.api_calls,
                    "billed_usd": self.billed_usd, "estimated_usd": self.estimated_usd,
                    "decision_errors": self.errors,
                })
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

    @property
    def end(self):
        return self.start + c.YEAR * self.preset.interval * self.preset.decisions

    @property
    def waiting(self):
        return (self.world.tick < self.end and self.current is None
                and self.world.tick == self.start + self.index * c.YEAR * self.preset.interval)

    def observation(self):
        census = self.world.census()
        history = (self.native_history + self.recorder.history)[-self.preset.interval:]
        return {
            "decision": self.index + 1, "year_since_introduction": (self.world.tick - self.start) // c.YEAR,
            "current": census, "recent": metrics(census, history),
            "history": [{key: row[key] for key in ("population", "biomass", "causes", "carriers", "weather")}
                        for row in history[-20:]],
            "previous": self.outcome, "choices": options(self.world),
            "founder_traits": list(c.TRAITS), "founder_foods": c.SPECIES[c.FOUNDER].diet,
        }

    def submit(self, raw, telemetry, observation=None):
        if not self.waiting:
            raise ValueError("No decision is due")
        observation = observation if observation is not None else self.observation()
        choice = validate(raw, observation)
        apply(self.world, choice)
        self.index += 1
        self.current = observation
        self.choice = choice
        self.recorder.event("decision", decision=self.index, observation=observation,
                            choice=choice, telemetry=telemetry, cumulative=self.recorder.cost(telemetry))
        suffix = f" | fallback ({telemetry['error']})" if telemetry["error"] else ""
        print(f"  Decision {self.index:02} | {choice['action']} | {choice['justification']}{suffix}")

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
            after = metrics(self.world.census(), self.recorder.history[-self.preset.interval:])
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
            if passive is not None:
                baseline = metrics(passive.world.census(), passive.recorder.history[-self.preset.interval:])
                self.outcome["passive_after"] = baseline[key]
            self.recorder.event("resolution", **self.outcome)
            print(f"  Resolved {self.index:02} | {key} {before} -> {after_value} | {after['population']} newcomers")
            self.current = None
            self.world.slots = 0
            self.world.pending = "hold"


def simulate(recorder, years):
    recorder.drain()
    for _ in range(years * c.YEAR):
        recorder.advance()


def decision_events(path):
    with gzip.open(path / "events.jsonl.gz", "rt", encoding="utf-8") as file:
        return [event for event in map(json.loads, file) if event["kind"] in ("decision", "resolution")]


def recorded_human(path):
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    if summary["strategy"] != "human":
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


def native_start(seed, preset, out):
    world = World(seed)
    with Recorder(out, world, seed, "warmup") as recorder:
        simulate(recorder, preset.warmup)
    failures = warmup_failures(recorder.history)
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


def verify_recording(path):
    changes = decision_events(path)
    world = load_snapshot(path / "start.json")
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    for event in changes:
        while world.tick < event["tick"]:
            world.step()
            world.events.clear()
        if event["kind"] == "decision":
            if event["telemetry"]["strategy"] == "random":
                world.streams["strategy"].randrange(len(event["observation"]["choices"]))
            apply(world, validate(event["choice"], event["observation"]))
        else:
            world.slots, world.pending = 0, "hold"
    while world.tick < summary["tick"]:
        world.step()
        world.events.clear()
    state_hash = digest(world.snapshot())
    if state_hash != summary["final_hash"]:
        raise ValueError("Recorded run did not reproduce its final state hash")
    return state_hash


def compare(seeds, strategies, preset, out, adapters, counterfactual=0):
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    for seed in seeds:
        root = out / str(seed)
        world, warmup, failures = native_start(seed, preset, root / "warmup")
        write_json(root / "eligibility.json", {"scored": preset.scored, "failures": failures})
        if preset.scored and failures:
            print(f"  Seed {seed} rejected | {', '.join(failures)}")
            rows.extend({"seed": seed, "strategy": strategy, "status": "warmup_rejected",
                         "warmup_failures": " | ".join(failures)} for strategy in strategies)
            continue
        state = world.snapshot()
        years = preset.interval * preset.decisions
        stride = max(1, years // 160) * c.YEAR
        with Recorder(root / "native", World.restore(state), seed, "native", stride) as reference:
            simulate(reference, preset.interval * preset.decisions)
        world.introduce()
        introduced = world.snapshot()
        for strategy in strategies:
            if strategy == "human":
                summary = adapters["human_summary"]
                if (summary["start_hash"] != digest(introduced)
                        or summary["tick"] != world.tick + years * c.YEAR):
                    raise ValueError("Human recording must complete the same seed and decision schedule")
            arm = World.restore(introduced)
            with Recorder(root / strategy, arm, seed, strategy, stride) as recorder:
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
            rows.append({
                "seed": seed, "strategy": strategy,
                "status": status if preset.scored else "unscored",
                "newcomers_at_end": arm.census()["population"][c.FOUNDER],
                "integration_year": integration if preset.scored else None,
                "disturbance": disturbance if preset.scored else None,
                "native_start_hash": reference.start_hash, "introduced_start_hash": recorder.start_hash,
                "final_hash": digest(arm.snapshot()), "api_calls": recorder.api_calls,
                "billed_usd": recorder.billed_usd, "estimated_usd": recorder.estimated_usd,
                "decision_errors": recorder.errors, "weather_sha256": digest([r["weather"] for r in recorder.history]),
                "warmup_failures": " | ".join(failures),
            })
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
