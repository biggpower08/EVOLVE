from random import Random
from types import SimpleNamespace

import pytest

from woodland import config as c, evolution as evo
from woodland.controllers import random_choice
from woodland.engine import World, digest
from woodland.research_pilot import ECOLOGY, FOUNDER, intervene, sample


@pytest.fixture
def pilot_world():
    world = World(211, ECOLOGY)
    world.evolution = evo.Evolution("temperate", world.tick)
    world.introduce(2, species=FOUNDER)
    return world


def recorder(world):
    return SimpleNamespace(world=world, strategy="test", event=lambda *args, **kwargs: None)


def purchase(name):
    return {
        "action": "invest", "investments": [name], "justification": "Exercise one pilot purchase.",
        "prediction": {"metric": "population", "direction": "same"},
    }


def test_pilot_rejects_behavior_even_if_policy_mutates_its_observation(pilot_world):
    def illegal(observation, rng):
        observation["choices"]["roam"] = {"cost": 1, "channel": "behavior"}
        return purchase("roam")

    before = digest(pilot_world.snapshot())
    with pytest.raises(ValueError):
        intervene(recorder(pilot_world), Random(2), sample(pilot_world), illegal)
    assert digest(pilot_world.snapshot()) == before


def test_purchase_queues_inheritance_without_editing_live_animals_or_rng(pilot_world):
    before = pilot_world.snapshot()
    result = intervene(recorder(pilot_world), Random(2), sample(pilot_world),
                       lambda observation, rng: purchase("carrion_digest"))
    after = pilot_world.snapshot()
    assert after["evolution"]["genome"] == ["carrion_digest"]
    assert result["points_spent"] == 2
    for key in before.keys() - {"evolution"}:
        assert before[key] == after[key]
    founder = next(e for e in pilot_world.entities.values() if e.species == c.FOUNDER)
    child = pilot_world.spawn(c.FOUNDER, founder.x, founder.y, parent=founder)
    assert child.invested == 1
    assert child.digestion != founder.digestion
    assert founder.invested == 0
    native = next(e for e in pilot_world.entities.values() if e.species == "slime")
    assert pilot_world.spawn(native.species, native.x, native.y, parent=native).invested == 0


def test_seeded_random_controller_does_not_consume_world_rng(pilot_world):
    twin = World.restore(pilot_world.snapshot())
    result = intervene(recorder(pilot_world), Random(41), sample(pilot_world), random_choice.choose)
    repeated = intervene(recorder(twin), Random(41), sample(twin), random_choice.choose)
    assert result == repeated
    assert digest(pilot_world.snapshot()) == digest(twin.snapshot())
