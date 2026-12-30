import gzip
import json
from types import SimpleNamespace

from woodland import config as c, evolution as evo
from woodland.controllers import adaptive_ecologist as adaptive
from woodland.investment_evidence import audit
from woodland.research_followup import ADAPTIVE, SPEND_CONTROL, compare, decision_hook
from woodland.runs import write_json


def test_observed_dehydration_and_native_decline_change_priority():
    recent = {
        "population": {key: 20 for key in c.SPECIES}, "biomass": {"glowcap": 120},
        "carrion": 0, "fruit_stock": 0, "births": {c.FOUNDER: 3}, "deaths": {c.FOUNDER: 8},
        "causes": {c.FOUNDER: {"dehydration": 8}}, "founder_inherited_prefix_lengths": {0: 20},
    }
    recent["population"]["drake"] = 2
    older = {**recent, "population": {key: 20 for key in c.SPECIES}, "births": {}, "deaths": {}}
    all_choices = evo.options(evo.Evolution("temperate", 0), True, web_lineage="lantern_slug")
    observation = {
        "evolution": {"queued_genome": []},
        "choices": {key: all_choices[key] for key in ("hold", "fertility", "water_storage", "carrion_digest")},
        "recent": recent, "research": {"history": [older]},
    }
    decision, report = adaptive.assess(observation)
    assert decision["investments"] == ["water_storage"]
    assert report["candidate_count"] > 3 and report["signals"]["native_decline"] == .9
    assert report["hold"]["priority"] == 0


def test_spend_control_retains_unavailable_match_in_ledger():
    world = SimpleNamespace(
        entities={}, ecology="woodland_wolf_patrol", founder_species="lantern_slug", tick=48,
        evolution=evo.Evolution("temperate", 0),
    )
    recorder = SimpleNamespace(world=world, strategy=SPEND_CONTROL, history=[], event=lambda *args, **kwargs: None)
    result = decision_hook(2, SPEND_CONTROL, [3])(recorder, {})
    assert result["choice"]["action"] == "hold" and result["points_spent"] == 0
    assert result["assessment"] == {"target": 3, "exact_match_available": False, "feasible_portfolios": 0}


def test_repeat_purchase_slots_are_tracked_independently(tmp_path):
    def row(identifier, invested):
        return {"id": identifier, "species": c.FOUNDER, "invested": invested,
                "genes": [1., 1.-.1*invested, 1., 1., 1.]}

    write_json(tmp_path / "start.json", {"entities": [row(1, 0)]})
    write_json(tmp_path / "final.json", {"entities": [row(1, 0), row(2, 1), row(3, 2)]})
    write_json(tmp_path / "yearly.json", [{
        "tick": 48, "population": {c.FOUNDER: 3}, "founder_inherited_prefix_lengths": {0: 1, 1: 1, 2: 1},
    }])
    events = [
        {"kind": "birth", "id": 2, "parent": 1, "tick": 10, "investment": "metabolism"},
        {"kind": "birth", "id": 3, "parent": 2, "tick": 20, "investment": "metabolism"},
        {"kind": "feed", "id": 2, "tick": 30, "resource": "fungi", "material": 2.},
    ]
    with gzip.open(tmp_path / "events.jsonl.gz", "wt", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps({**event, "species": c.FOUNDER}) + "\n")
    decisions = [{"tick": tick, "choice": {"investments": ["metabolism"]}} for tick in (0, 12)]
    first, second = audit([tmp_path], decisions)
    assert (first["first_acquired_tick"], second["first_acquired_tick"]) == (10, 20)
    assert (first["final_carrier_share"], second["final_carrier_share"]) == (2/3, 1/3)
    assert first["feeding_material"]["carriers"]["fungi"] == second["feeding_material"]["others"]["fungi"] == 2
    assert first["final_expression"]["carriers"]["count"] == 2


def test_effects_keep_seed_pairs_and_exclude_unmatched_spending():
    def result(seed, matched, advantage):
        def arm(thriving):
            return {"outcomes": {"native_thriving": thriving, "native_persisted": 9,
                                 "native": {}, "resource_metrics": {}, "founder": None}}
        return {"seed": seed, "spend_matched": matched, "arms": {
            ADAPTIVE: arm(7 + advantage), SPEND_CONTROL: arm(7),
        }}

    rows = [result(2, True, 2), result(3, False, -1), result(4, True, 0)]
    compared = compare(rows, ADAPTIVE, SPEND_CONTROL, exact_spend=True)
    assert compared["eligible_seeds"] == [2, 4]
    assert compared["metrics"]["native_thriving"]["mean_difference"] == 1
    assert compared["metrics"]["native_thriving"]["bootstrap_95"] == [0, 2]
    assert compared == compare(rows, ADAPTIVE, SPEND_CONTROL, exact_spend=True)
