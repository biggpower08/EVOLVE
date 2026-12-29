from collections import Counter
import json

import pytest

from woodland import config as c, evolution, food_web as food
from woodland.ecology import animal_step, disperse_seed, plant_step, seed_establishment, select_contact
from woodland.engine import World, digest
from woodland.policy import apply, decision, introduction_observation, options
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


@pytest.mark.parametrize(("lineage", "investment", "other"), (
    ("amberleaf", "fruiting", "saprotrophy"),
    ("sporecap", "saprotrophy", "fruiting"),
    ("meadow_hare", "fruit_digest", "fruiting"),
))
def test_coevolution_investments_only_reach_eligible_founder_newborns(lineage, investment, other):
    world = World(5, c.COEVOLUTION_ECOLOGY)
    assert "sporecap" in introduction_observation(world)["choices"]
    world.evolution = evolution.Evolution("temperate", 0)
    world.introduce(1, species=lineage)
    parent = next(entity for entity in world.entities.values() if entity.species == c.FOUNDER)
    assert investment in options(world) and other not in options(world)
    apply(world, {**decision("invest", "Test offspring allocation"), "investments": [investment]})
    native = world.spawn("thorn", *site(world))
    child = world.spawn(c.FOUNDER, parent.x, parent.y, parent=parent)
    assert world.has_investment(child, investment)
    assert not world.has_investment(native, investment) and not world.has_investment(parent, investment)
    if lineage == "amberleaf":
        parent.energy = child.energy = .90
        parent.genes, child.genes = [1.]*len(c.TRAITS), [1.]*len(c.TRAITS)
        food.new_fruit(world, parent)
        food.new_fruit(world, child)
        assert child.fruit > parent.fruit and child.fruit+child.energy == pytest.approx(.90)
        for _ in range(24):
            food.new_fruit(world, child)
        carrier = world.spawn("boar", child.x, child.y)
        carrier.energy = .4
        world.life.random = lambda: 0.
        world._graze(carrier, child)
        assert carrier.seed and carrier.seed.id == child.id and carrier.energy > .4
    elif lineage == "sporecap":
        assert child.digestion is None and c.is_fungus(child.species, world.founder_species)
        legacy = World(5, c.SEARCH_ECOLOGY)
        assert "sporecap" not in introduction_observation(legacy)["choices"]
        with pytest.raises(ValueError, match="Sporecap requires"):
            legacy.introduce(1, species="sporecap")
    else:
        assert child.digestion[food.FRUIT] > parent.digestion[food.FRUIT]
        assert sum(child.digestion) == pytest.approx(sum(parent.digestion))


def test_parasitic_meal_debits_a_living_host_and_leaves_it_alive():
    world = World(5, c.COEVOLUTION_ECOLOGY)
    x, y = site(world)
    beetle, boar = world.spawn("beetle", x, y), world.spawn("boar", x+.4, y)
    beetle.digestion = food.allocation(meat=.55, fungi=.58, leaves=.35)
    beetle.energy = .38
    boar.energy = .70
    counts = Counter({"beetle": 1, "boar": 1})
    animal_step(world, beetle, (boar,), counts, set())
    event = next(event for event in world.events if event["kind"] == "parasitism")
    assert event["material"] == pytest.approx(.70-boar.energy)
    assert boar.id in world.entities and boar.health < 1. and beetle.energy > .38


def test_seed_escape_reduces_local_competition_and_defense_costs_biomass():
    world = World(5, c.COEVOLUTION_ECOLOGY)
    world.flows = Counter()
    x, y = site(world)
    patch = world.spawn("glowcap", x, y)
    patch.genes[2] = 1.40
    tile = world.tile(x, y)
    tile.moisture = .7
    before = patch.energy
    plant_step(world, patch, set(), Counter({"glowcap": 1}))
    defense = world.flows["plant_defense_glowcap"]
    assert defense > 0.
    assert patch.energy == pytest.approx(before+world.flows["growth_glowcap"]-.32*c.SPECIES["glowcap"].maintenance-defense)
    slime = world.spawn("slime", x, y)
    world._graze(slime, patch)
    assert slime.health <= 1.-food.fungal_defense(patch)

    seed = food.Seed(4, "thorn", 0, (1.,)*len(c.TRAITS), "", "", 0, x, y, 4, 24, .06)
    crowded = {("thorn", cx, cy) for cx in range(22, 27) for cy in range(22, 27)}
    counts = Counter(thorn=400)
    assert seed_establishment(world, seed, 24, 24, crowded, counts) < .10
    assert seed_establishment(world, seed, 50, 50, crowded, counts) == 1.


def test_counted_basilisk_snack_remains_active_at_next_decision():
    world = World(5, c.BASILISK_MEAL_ECOLOGY)
    x, y = site(world)
    basilisk = world.spawn("basilisk", x, y)
    basilisk.age = world.maturity("basilisk")
    basilisk.digestion = food.allocation(insects=.45)
    world.life.random = lambda: .99

    for profile, expected in ((c.BASILISK_MEAL_ECOLOGY, 2), (c.FORAGING_ECOLOGY, 2),
                              (c.WOLF_DISPERSAL_ECOLOGY, 1), (c.BOAR_DISPERSAL_ECOLOGY, 1)):
        world.ecology = profile
        basilisk.energy, basilisk.satiety = .64, 0
        assert food.transfer(world, basilisk, food.INSECTS, .10, "litter") == pytest.approx(.046153846)
        assert basilisk.satiety == expected
        world.flows = Counter()
        animal_step(world, basilisk, (), Counter({"basilisk": 1}), set())
        assert world.flows["repro:basilisk:before:0"] == (expected == 2)
