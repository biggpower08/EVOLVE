import csv
import gzip
import json

import pytest

from woodland.evolution import SCENARIOS
from woodland.tournament import collect, write_report


def test_tournament_report_preserves_decisions_and_validates_matching(tmp_path):
    for scenario in SCENARIOS:
        folder = tmp_path / scenario
        arm = folder / "42" / "passive"
        arm.mkdir(parents=True)
        row = {
            "scenario": scenario, "seed": 42, "strategy": "passive",
            "status": "unscored", "api_calls": 0, "newcomers_at_end": 25,
            "mean_newcomers": 24.5, "native_disturbance": .02, "native_species_at_end": 9,
            "investment_points": 0, "native_start_hash": "native",
            "introduced_start_hash": "introduced", "weather_sha256": "weather",
        }
        with (folder / "results.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=row)
            writer.writeheader()
            writer.writerow(row)
        (folder / "ranking.json").write_text("[]")
        (arm / "summary.json").write_text('{"tick": 96}')
        with gzip.open(arm / "events.jsonl.gz", "wt", encoding="utf-8") as stream:
            for i in (1, 2):
                decision = {
                    "kind": "decision", "decision": i, "year": i-1, "tick": (i-1)*48,
                    "budget": 4, "points_spent": 0, "telemetry": {"source": "local"},
                    "observation": {"recent": {"population": 24}, "choices": {}},
                    "choice": {"action": "hold", "justification": "Literal </script> text.",
                               "prediction": {"metric": "population", "direction": "same"}},
                }
                outcome = {"kind": "resolution", "decision": i, "population": 25, "actual_direction": "up"}
                stream.write(json.dumps(decision)+"\n"+json.dumps(outcome)+"\n")
    report = write_report(tmp_path, tmp_path / "report.html", 2, [42]).read_text(encoding="utf-8")
    assert "Natural Selection" in report and "Literal \\u003c/script> text." in report
    assert '"held_out":[42]' in report
    assert len(collect(tmp_path, 2)["arms"]) == 4
    with pytest.raises(ValueError, match="Held-out seeds"):
        write_report(tmp_path, tmp_path / "report.html", 2, [999])
    with pytest.raises(ValueError, match="complete decisions"):
        collect(tmp_path, 3)
    with (folder / "results.csv").open("a", newline="", encoding="utf-8") as stream:
        csv.DictWriter(stream, fieldnames=row).writerow(row | {"strategy": "random", "weather_sha256": "wrong"})
    with pytest.raises(ValueError, match="Unmatched start or weather"):
        collect(tmp_path, 2)
