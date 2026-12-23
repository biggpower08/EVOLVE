"""Build a standalone tournament report from finished comparison recordings."""

import csv
import gzip
import json
from pathlib import Path
import re

from . import config as c
from .evolution import SCENARIOS
from .policy import EVOLUTION_PROGRAMS, EVOLUTION_STRATEGIES, PROGRAMS

REPORTED_EVENTS = re.compile(r'"kind"\s*:\s*"(decision|resolution|extinction)"')
REPORT_DATA_TAG = '<script type="application/json" id="tournament-data">'


def read_report(path):
    _, marker, contents = path.read_text(encoding="utf-8").partition(REPORT_DATA_TAG)
    payload, end, _ = contents.partition("</script>")
    if not marker or not end:
        raise ValueError("Expected an exported Woodland tournament report")
    return json.loads(payload)


def arm_results(folder, row, rounds):
    path = folder / row["seed"] / row["strategy"]
    decisions, outcomes = {}, {}
    extinct = None
    with gzip.open(path / "events.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            if not REPORTED_EVENTS.search(line):
                continue
            event = json.loads(line)
            kind = event["kind"]
            if kind == "decision":
                choice = event["choice"]
                observation = event["observation"]
                decisions[event["decision"]] = {
                    "tick": event["tick"], "year": event["year"], "action": choice["action"],
                    "reason": choice["justification"], "points": event["points_spent"],
                    "budget": event["budget"], "source": event["telemetry"]["source"],
                    "prediction": choice["prediction"], "before": observation["recent"]["population"],
                    "purchases": [observation["choices"][key]["label"] for key in choice.get("investments", [])],
                }
            elif kind == "resolution":
                outcomes[event["decision"]] = {
                    "after": event["population"], "direction": event["actual_direction"],
                    "adoption": event.get("investment_adoption", {}), "behavior": event.get("behavior", {}),
                }
            elif kind == "extinction" and event["species"] == c.FOUNDER and extinct is None:
                extinct = event["tick"]
    required = set(range(1, rounds+1))
    if set(decisions) != required or set(outcomes) != required:
        raise ValueError(f"{path} does not contain {rounds} complete decisions")
    start = decisions[1]["tick"]
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    ticks = summary["tick"] - start
    end = int(row["newcomers_at_end"])
    if bool(end) == (extinct is not None) or ticks <= 0 or ticks % (rounds*c.YEAR):
        raise ValueError(f"Inconsistent survival or round length in {path}")
    if any(decisions[i]["tick"] != start+(i-1)*(ticks//rounds) for i in required):
        raise ValueError(f"Unexpected decision timing in {path}")
    return {
        "strategy": row["strategy"], "seed": int(row["seed"]), "scenario": row["scenario"],
        "growth": float(row["mean_newcomers"]), "end": end, "native": float(row["native_disturbance"]),
        "survived": int(end > 0), "years_alive": ((extinct-start) if extinct is not None else ticks)/c.YEAR,
        "native_alive": int(row["native_species_at_end"]), "years": ticks//c.YEAR,
        "points": int(row["investment_points"]),
        "decisions": [decisions[i] | outcomes[i] for i in range(1, rounds+1)],
        "path": path.as_posix(),
    }


def collect(root, rounds):
    arms = []
    seen = set()
    matches = {}
    for file in sorted(root.rglob("results.csv")):
        if not (file.parent / "ranking.json").is_file():
            continue
        with file.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            if (row.get("scenario") not in SCENARIOS or row["strategy"] not in EVOLUTION_STRATEGIES
                    or not row["seed"].removeprefix("-").isdigit() or row["api_calls"] != "0"
                    or row["status"] != "unscored"):
                raise ValueError(f"Expected an offline evolution comparison in {file}")
            key = (row["scenario"], row["seed"], row["strategy"])
            if key in seen:
                raise ValueError(f"Duplicate tournament arm {key}")
            seen.add(key)
            hashes = tuple(row[field] for field in ("native_start_hash", "introduced_start_hash", "weather_sha256"))
            if matches.setdefault(key[:2], hashes) != hashes:
                raise ValueError(f"Unmatched start or weather for {key}")
            arms.append(arm_results(file.parent, row, rounds))
    seeds = sorted({arm["seed"] for arm in arms})
    if not arms:
        raise ValueError(f"No completed comparisons in {root}")
    groups = {(scenario, seed): {a["strategy"] for a in arms if a["scenario"] == scenario and a["seed"] == seed}
              for scenario in SCENARIOS for seed in seeds}
    strategies = [key for key in EVOLUTION_STRATEGIES if any(a["strategy"] == key for a in arms)]
    if not all(keys == set(strategies) for keys in groups.values()) or len({a["years"] for a in arms}) != 1:
        raise ValueError("Expected matching seeds, strategies and durations across all four conditions")
    names = {key: program.name for key, program in (PROGRAMS | EVOLUTION_PROGRAMS).items()}
    names["python"] = "Custom Python"
    return {"rounds": rounds, "seeds": seeds, "strategies": strategies, "names": names,
            "years": arms[0]["years"], "arms": arms}


def write_report(root, output, rounds, held_out=()):
    data = collect(root, rounds)
    data["held_out"] = sorted(set(held_out))
    if not set(data["held_out"]) <= set(data["seeds"]):
        raise ValueError("Held-out seeds must be present in the tournament")
    # Escape angle brackets in JSON so a policy justification cannot close the script tag.
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("tournament.html").read_text(encoding="utf-8")
    text = template.replace("__TOURNAMENT_DATA__", payload)
    output.write_text(text, encoding="utf-8")
    return output
