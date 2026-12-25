from collections import Counter
import json

import pytest

from woodland import config as c, food_web as food
from woodland.ecology import select_contact
from woodland.engine import World, digest
from woodland.runs import Recorder, verify_recording


def site(world):
    return next((x+.5, y+.5) for x, y in world.land
                if world.land_route(x+.5, y+.5, x+1.5, y+.5))


def test_digestion_mutates_gradually_and_conserves_allocation():
    world = World(5, c.DIET_ECOLOGY)
    x, y = site(world)
    wolf = world.spawn("wolf", x, y)
    opening = sum(wolf.digestion)
    world.life.random = lambda: 0.
    world.life.sample = lambda sequence, count: [food.MEAT, food.LEAVES]
    child = wolf
    for generation in range(3):
        parent = child
        child = world.spawn("wolf", x, y, parent)
        assert child.digestion[food.LEAVES]-parent.digestion[food.LEAVES] == pytest.approx(food.MUTATION_STEP)
        assert sum(child.digestion) == pytest.approx(opening)
        assert (food.efficiency(child, food.LEAVES) > 0.) == (generation == 2)
    grass = world.spawn("grass", x+1, y)
    assert select_contact(world, wolf, (grass,), Counter())[0] is None
    assert select_contact(world, child, (grass,), Counter())[0] is grass
    assert food.efficiency(child, food.MEAT) < food.efficiency(wolf, food.MEAT)


def test_carcass_meals_and_decay_debit_the_same_stock():
    world = World(5, c.DIET_ECOLOGY)
    x, y = site(world)
    prey = world.spawn("boar", x, y)
    wolf = world.spawn("wolf", x+.1, y)
    wolf.energy = .85
    tile = world.tile(x, y)
    litter = tile.detritus
    edible = food.edible_mass(prey)
    food.predation(world, wolf, prey, ())
    cell = next(iter(world.carcasses))
    assert prey.id not in world.entities
    assert world.carcasses[cell]+tile.detritus-litter+wolf.energy-.85 == pytest.approx(edible)

    scavenger = world.spawn("basilisk", x, y)
    scavenger.energy = .30
    stock, litter = world.carcasses[cell], tile.detritus
    food.scavenge(world, scavenger, cell)
    remaining = stock-.24
    assert world.carcasses[cell] == pytest.approx(remaining)
    assert remaining+tile.detritus-litter+scavenger.energy-.30 == pytest.approx(stock)
    litter = tile.detritus
    food.decay(world)
    assert world.carcasses[cell]+tile.detritus-litter == pytest.approx(remaining)


def test_diet_carcasses_and_genotypes_round_trip_in_replays(tmp_path):
    world = World(5, c.DIET_ECOLOGY)
    individual = world.spawn("boar", *site(world))
    world.kill(individual, "aging")
    path = tmp_path / "diet"
    with Recorder(path, world, 5, "native", stride=1) as recorder:
        for _ in range(4):
            recorder.advance()
        payload = json.loads(json.dumps(world.snapshot()))
        restored = World.restore(payload)
        assert digest(restored.snapshot()) == digest(payload)
    assert verify_recording(path) == digest(world.snapshot())
