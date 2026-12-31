import gzip
import json
from types import SimpleNamespace

import pytest

from woodland import config as c, evolution as evo, food_web
from woodland.adaptation_effects import ECOLOGY, FOUNDER, LineageLedger, _death_counts, _forecast_and_purchase
from woodland.investment_evidence import audit
from woodland.runs import write_json


def test_energy_change_and_movement_measure_only_continuing_ticks():
    def slug(identifier, energy, age, x):
        return SimpleNamespace(id=identifier, species=c.FOUNDER, energy=energy, age=age, x=x, y=0.,
                               digestion=food_web.allocation(), genes=[1.]*len(c.TRAITS),
                               hydration=1., invested=1 if identifier == 1 else 0)

    world = SimpleNamespace(entities={1: slug(1, .8, 20, 0.)}, maturity=lambda _: 20,
                            effects=lambda _: c.VARIANTS["hold"])
    observer = LineageLedger()
    observer.step(world)
    world.entities = {1: slug(1, .7, 21, .2), 2: slug(2, .5, 0, .1)}
    observer.step(world)
    summary = observer.year(world)
    assert summary["survivor_ticks"] == {"adult": 1}
    assert summary["survivor_energy_change"]["adult"] == pytest.approx(-.1)
    assert summary["survivor_distance"]["adult"] == pytest.approx(.2)
    assert summary["census_phenotype"]["carriers"]["count"] == 1
    assert observer.year(world)["survivor_ticks"] == {}


def test_death_stages_use_age_at_event(tmp_path):
    with gzip.open(tmp_path / "events.jsonl.gz", "wt", encoding="utf-8") as stream:
        for species, age in ((c.FOUNDER, 19), (c.FOUNDER, 20), ("boar", 22)):
            stream.write(json.dumps({"kind": "death", "age": age, "species": species, "cause": "predation"})+"\n")
    assert _death_counts((tmp_path,), 20) == {"adult": {"predation": 1}, "juvenile": {"predation": 1}}


def test_fixed_purchase_records_forecast_without_delegating_desired_action():
    # Low carrion stock makes the forecast negative. The fixed experiment still assigns the purchase.
    recent = {
        "population": {key: 20 for key in c.SPECIES}, "biomass": {"glowcap": 100},
        "carrion": 0., "fruit_stock": 40., "births": {}, "deaths": {},
        "founder_inherited_prefix_lengths": {0: 20},
    }
    world = SimpleNamespace(
        tick=672, ecology=ECOLOGY, founder_species=FOUNDER, evolution=evo.Evolution("temperate", 480),
        entities={1: SimpleNamespace(species=c.FOUNDER)},
    )
    recorder = SimpleNamespace(world=world, strategy="carrion_digest", history=[], event=lambda *a, **kw: None)
    hook = _forecast_and_purchase(211, "carrion_digest", [recent])
    result = hook(recorder, recent)
    assert result["forecast"]["slug_replacement_proxy"] < 0
    assert result["choice"]["investments"] == ["carrion_digest"] and result["points_spent"] == 2
    assert world.evolution.genome == ["carrion_digest"]
    recorder.history.append(recent)
    assert hook(recorder, recent) is None
    assert world.evolution.genome == ["carrion_digest"]


def test_extinction_stays_in_the_exposure_ledger(tmp_path):
    write_json(tmp_path / "start.json", {"entities": [{"id": 1, "species": c.FOUNDER, "invested": 0}]})
    write_json(tmp_path / "final.json", {"entities": []})
    write_json(tmp_path / "yearly.json", [{
        "tick": 48, "population": {c.FOUNDER: 0}, "founder_inherited_prefix_lengths": {},
    }])
    with gzip.open(tmp_path / "events.jsonl.gz", "wt", encoding="utf-8") as stream:
        for event in ({"kind": "death", "id": 1, "cause": "starvation"}, {"kind": "extinction"}):
            stream.write(json.dumps({**event, "tick": 20, "species": c.FOUNDER})+"\n")
    [result] = audit((tmp_path,), [{"tick": 0, "choice": {"investments": ["armor"]}}])
    assert result["first_acquired_tick"] is None and result["final_carrier_share"] is None
    assert result["deaths_by_group"]["others"] == {"starvation": 1}
