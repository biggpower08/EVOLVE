from collections import Counter
import json

import pytest

from woodland import config as c, food_web as food
from woodland.ecology import disperse_seed, plant_step, select_contact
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


def test_fruit_pays_for_a_seed_and_its_carrier_can_disperse_it():
    world = World(5, c.WEB_ECOLOGY)
    x, y = site(world)
    thorn, boar = world.spawn("thorn", x, y), world.spawn("boar", x, y)
    thorn.energy = .9
    for _ in range(28):
        food.new_fruit(world, thorn)
    assert thorn.fruit == pytest.approx(food.FRUIT_CROP)
    assert thorn.energy+thorn.fruit == pytest.approx(.9)
    allocation = list(boar.digestion)
    allocation[food.FRUIT], allocation[food.LEAVES], allocation[food.ROOTS] = .92, .20, .20
    boar.digestion = tuple(allocation)
    boar.energy = .32
    litter, crop, body = world.tile(x, y).detritus, thorn.fruit, thorn.energy
    world.life.random = lambda: 0.
    world._graze(boar, thorn)
    seed = boar.seed
    assert seed is not None and thorn.energy == body
    assert crop-thorn.fruit == pytest.approx(seed.stock+boar.energy-.32+world.tile(x, y).detritus-litter)
    saved = json.loads(json.dumps(world.snapshot()))
    assert digest(World.restore(saved).snapshot()) == digest(saved)

    world.kill(thorn, "aging")
    occupied = {(organism.species, int(organism.x), int(organism.y)) for organism in world.entities.values()}
    destination = [(cx, cy) for cx, cy in world.land if (cx-x)**2+(cy-y)**2 > 16
                   and world.habitat("thorn", cx, cy) and ("thorn", cx, cy) not in occupied]
    boar.x, boar.y = (value+.5 for value in destination[0])
    world.tick = seed.ready
    counts = Counter(organism.species for organism in world.entities.values())
    disperse_seed(world, boar, occupied, counts)
    child = world.entities[world.next_id-1]
    assert child.parent == thorn.id and child.energy == seed.stock and boar.seed is None
    assert any(event["kind"] == "seed_dispersal" and event["target"] == child.id for event in world.events)


def test_fungi_and_compost_transfer_litter_into_finite_soil():
    world = World(5, c.WEB_ECOLOGY)
    world.flows = Counter()
    x, y = site(world)
    cell = int(y)*world.width+int(x)
    tile = world.tile(x, y)
    tile.detritus, world.soil[cell] = .50, .10
    tile.moisture = .72
    patch = world.spawn("glowcap", x, y)
    patch.energy = .40
    plant_step(world, patch, set(), Counter({"glowcap": 1}))
    growth = world.flows["growth_glowcap"]
    assert growth > 0.
    assert .50-tile.detritus == pytest.approx(growth+world.soil[cell]-.10)
    before = tile.detritus+world.soil[cell]
    food.compost(world, cell, tile)
    assert tile.detritus+world.soil[cell] == pytest.approx(before)
    grass = world.spawn("grass", x, y)
    before = world.soil[cell]
    plant_step(world, grass, set(), Counter({"grass": 1}))
    assert before-world.soil[cell] == pytest.approx(world.flows["plant_soil_uptake"])
