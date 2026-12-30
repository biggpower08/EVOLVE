import json
from collections import Counter
from random import Random
from queue import SimpleQueue

import pytest

from woodland import config as c, evolution as evo
from woodland.ecology import animal_step, biome_tiles, select_contact
from woodland.engine import PREDATORS, World, digest
from woodland.inspection import TrailPoint, activity_notes, regional_census, regional_events, trail_moments
from woodland.policy import (EVOLUTION_STRATEGIES, Gemini, apply, choose, decision, introduction_observation,
                             mock_transport, options, validate)
from woodland.runs import Recorder, Session, decision_events, verify_recording


def investment(*names):
    return {**decision("invest", "Exercise the shared budget."), "investments": list(names)}


def evolving_world(scenario="temperate"):
    world = World(42)
    world.evolution = evo.Evolution(scenario, world.tick)
    return world


def test_one_budget_and_compatibility():
    world = evolving_world()
    assert set(options(world)) == {"hold"}
    world.introduce()
    observation = {"evolution": {}, "choices": options(world)}
    apply(world, validate(investment("cautious", "fertility", "armor"), observation))
    assert world.evolution.behavior == {"risk": "cautious"}
    assert world.evolution.genome == ["fertility", "armor"]
    legal = options(world)
    assert legal["fertility"]["cost"] == 2
    assert "light_frame" not in legal and "bold" in legal
    for names in (("bold", "armor"), ("roam", "shelter"), ("fertility", "camouflage", "sense"),
                  ("fertility", "fertility"), ("arbitrary",), ()):
        with pytest.raises(ValueError):
            validate(investment(*names), {"evolution": {}, "choices": legal})
    with pytest.raises(ValueError):
        evo.cost(["armor", "light_frame"], observation["choices"])


def test_investments_adopt_one_per_generation_with_existing_variants(monkeypatch):
    world = evolving_world()
    world.introduce()
    parent = next(e for e in world.entities.values() if e.species == c.FOUNDER)
    parent.variant = "scavenging"
    initial = parent.genes.copy()
    apply(world, investment("fertility", "armor"))
    apply(world, investment("insulation"))
    monkeypatch.setattr(world.life, "random", lambda: .99)

    for expected in range(1, 4):
        parent = world.spawn(c.FOUNDER, parent.x, parent.y, parent)
        assert parent.invested == expected
        assert parent.variant == "scavenging"
        assert parent.genes[4] == initial[4]-.10
    assert world.effects(parent).damage == .70
    assert world.effects(parent).snow == .83
    assert world.effects(parent).detritus
    snapshot = world.snapshot()
    restored = World.restore(json.loads(json.dumps(snapshot)))
    restored.evolution.genome.append("sense")
    assert world.evolution.genome == ["fertility", "armor", "insulation"]
    assert digest(snapshot) == digest(world.snapshot())


def test_a_saturated_population_can_still_change_behavior():
    world = evolving_world()
    world.introduce()
    world.evolution.genome = [name for name in evo.PHYSIOLOGY for _ in range(3)] + [
        "water_storage", "camouflage", "scavenging", "insulation", "armor"]
    for founder in (e for e in world.entities.values() if e.species == c.FOUNDER):
        founder.variant = "camouflage"
        founder.invested = len(world.evolution.genome)
    choices = options(world)
    assert {entry["channel"] for entry in choices.values()} == {"hold", "behavior"}
    apply(world, investment("cautious", "shelter", "glean"))
    assert "bold" in options(world)


def test_scenario_recovery_cycles_and_pass3_snapshot():
    world = World(42)
    assert world.snapshot()["version"] == c.SPATIAL_VERSION
    assert "invested" not in world.snapshot()["entities"][0]
    assert "evolution" not in world.snapshot()
    dry = evo.Evolution("drought", 0)
    cold = evo.Evolution("winter", 0)
    scarcity = evo.Evolution("scarcity", 0)
    spring = world.weather
    winter = type(spring)(season="Winter")
    assert evo.scenario_weather(dry, 1, spring).dry
    assert evo.scenario_weather(dry, 2*c.YEAR+1, spring) == spring
    assert evo.scenario_weather(cold, 1, winter).snow
    assert evo.forage_capacity(scarcity, 1) < evo.forage_capacity(scarcity, 2*c.YEAR+1)


def test_offline_programs_and_replay(tmp_path):
    world = evolving_world("winter")
    world.introduce()
    world = World.restore(world.snapshot())
    path = tmp_path / "random"
    with Recorder(path, world, 42, "random", c.YEAR) as recorder:
        session = Session(recorder, c.Preset(0, 1, 2, False), [])
        for program in set(EVOLUTION_STRATEGIES) - {"python"}:
            choice, telemetry = choose(program, session.observation(), Random(0))
            assert telemetry["api_calls"] == 0 and not telemetry["error"]
            assert validate(choice, session.observation()) == choice
        while not session.finished:
            if session.waiting:
                session.auto("random")
            session.advance()
    assert verify_recording(path) == digest(world.snapshot())
    from woodland.library import prepare_frames
    from woodland.viewer import describe

    investments = [event for event in decision_events(path)
                   if event["kind"] == "decision" and event["choice"]["action"] == "invest"]
    assert investments and "Decision 01" in describe(investments[0])
    progress = SimpleQueue()
    frames = prepare_frames(path, progress=progress)
    try:
        assert [progress.get_nowait() for _ in range(9)] == list(range(0, 2*c.YEAR+1, c.STEPS_PER_SEASON))
        assert len(frames) == 2*c.YEAR+1
        assert frames[1]["tick"] == 1
        assert any(row["action"] != "SPAWN" for row in frames[1]["entities"])
        assert frames[len(frames)-1]["tick"] == world.tick
    finally:
        frames.close()


def test_opening_species_choice_changes_habitat_and_behavior(tmp_path):
    native = World(42)
    opening = introduction_observation(native)
    assert set(opening["choices"]) == {"meadow_hare", "bramble_boar", "lantern_slug", "amberleaf"}
    seen = []
    for key in opening["choices"]:
        profile = c.FOUNDER_SPECIES[key]
        world = World.restore(native.snapshot())
        choice, telemetry = choose("python", opening, world.streams["strategy"],
                                   lambda observation: decision(key, "Test the selected niche."))
        assert choice["action"] == key and telemetry["error"] is None
        world.introduce(species=choice["action"])
        founders = [e for e in world.entities.values() if e.species == c.FOUNDER]
        cells = {(int(e.x), int(e.y)) for e in founders}
        assert len(cells) == len(founders) == c.FOUNDER_COUNT
        assert all(world.walkable(*cell) for cell in cells)
        cover_gap = sum(abs(world.tile(*cell).cover-profile.cover) for cell in cells)/len(cells)
        assert cover_gap < .15
        seen.append(cells)
        world = World.restore(world.snapshot())
        assert world.frame()["founder_species"] == key
        path = tmp_path / key
        actions = set()
        foods = set()
        with Recorder(path, world, 42, "passive") as recorder:
            for _ in range(24):
                recorder.advance()
                for entity in world.entities.values():
                    if entity.species == c.FOUNDER:
                        actions.add(entity.action)
                        target = world.entities.get(entity.target)
                        if target and entity.action in ("FORAGE", "BROWSE", "GRAZE"):
                            foods.add(target.species)
        if profile.kind == "Producer":
            assert "GROW" in actions and not foods
            assert all((e.x, e.y) in {(x+.5, y+.5) for x, y in cells}
                       for e in world.entities.values() if e.species == c.FOUNDER and e.parent is None)
            assert set(options(world)) <= {"hold", "water_storage", "insulation"}
        else:
            assert actions & {"REST", "SEEK_COVER"}
            assert foods and foods <= set(profile.spec.diet)
        assert verify_recording(path) == digest(world.snapshot())
    assert seen[0] != seen[1] != seen[2]
    choice, telemetry = choose("mock", opening, Random(0), Gemini("synthetic", transport=mock_transport))
    assert choice["action"] in c.FOUNDER_SPECIES and telemetry["api_calls"] == 0 and telemetry["error"] is None


@pytest.mark.parametrize(("ecology", "biomes"), ((c.REGIONAL_ECOLOGY, False), (c.SPECTATOR_ECOLOGY, True)))
def test_regional_world_retains_its_habitats_in_a_snapshot(tmp_path, ecology, biomes):
    world = World(42, ecology)
    assert (world.width, world.height) == (160, 112)
    regions = {c.region(False, tile.cover, biomes) for tile in world.tiles if not tile.water}
    expected = {"Forest", "Desert", "Wetland", "Snowfield"} if biomes else {"Meadow", "Wetland", "Bramble Thicket", "Deep Canopy"}
    assert regions == expected
    restored = World.restore(world.snapshot())
    assert digest(restored.snapshot()) == digest(world.snapshot())
    if biomes:
        population = world.census()["population"]
        assert population["grass"] == c.SPECIES["grass"].initial
        assert population["boar"] == round(1.15*c.SPECIES["boar"].initial)
    path = tmp_path / "regional"
    with Recorder(path, world, 42, "native") as recorder:
        for _ in range(c.STEPS_PER_SEASON+1 if biomes else 4):
            recorder.advance()
            if biomes:
                assert world.weather == restored.weather and world.weather.season is None
    if biomes:
        assert any(tile.cover == .45 and not tile.water for tile in world.tiles)
        snowy = next((i % world.width, i // world.width) for i, tile in enumerate(world.tiles)
                     if c.region(tile.water, tile.cover, True) == "Snowfield")
        assert world.snow_at(*snowy)
    assert verify_recording(path) == digest(world.snapshot())


def test_seeded_biome_layouts_vary_river_edges_and_snow_position():
    width, height = c.REGIONAL_WORLD
    routes = set()
    snow_centers = []
    for seed in range(6):
        tiles = biome_tiles(width, height, Random(seed))
        if seed == 0:
            assert tiles == biome_tiles(width, height, Random(seed))
        edges = (tiles[:width], tiles[-width:], tiles[::width], tiles[width-1::width])
        route = tuple(i for i, edge in enumerate(edges) if any(tile.water for tile in edge))
        assert len(route) >= 2
        routes.add(route)
        fords = [tile for tile in tiles if tile.cover == .45 and not tile.water]
        assert fords
        regions = [c.region(tile.water, tile.cover, True) for tile in tiles]
        assert all(regions.count(name) >= width*height//20 for name in ("Forest", "Desert", "Snowfield"))
        snow = [divmod(i, width) for i, name in enumerate(regions) if name == "Snowfield"]
        snow_centers.append((sum(x for y, x in snow)/len(snow), sum(y for y, x in snow)/len(snow)))
    assert len(routes) >= 3
    for axis, size in enumerate((width, height)):
        positions = [center[axis] for center in snow_centers]
        assert max(positions)-min(positions) > size*.30


def test_region_census_uses_local_food_biomass_and_counts_amberleaf_as_a_patch():
    frame = {"founder_species": "amberleaf", "entities": [
        {"species": "boar", "x": 1., "y": 0., "energy": .6},
        {"species": c.FOUNDER, "x": 2., "y": 0., "energy": .75},
        {"species": "grass", "x": 3., "y": 0., "energy": .5},
        {"species": "wolf", "x": 9., "y": 0., "energy": .9},
    ]}
    animals, patches, biomass = regional_census(frame, lambda x, y: "Wetland" if x < 5 else "Forest", "Wetland")
    assert animals == {"boar": 1}
    assert patches == {c.FOUNDER: 1, "grass": 1}
    assert biomass == {c.FOUNDER: .75, "grass": .5}


def test_regional_event_index_places_old_hunts_at_recorded_targets():
    from woodland.viewer import FrameArchive

    archive = FrameArchive()
    try:
        for tick, x in ((20, 3.), (22, 9.)):
            archive.append({"tick": tick, "population": {"boar": 1},
                            "entities": [{"id": 2, "species": "boar", "x": x, "y": 1.}]})
        strike = {"kind": "attack", "id": 1, "target": 2, "species": "wolf"}
        birth = {"kind": "birth", "id": 3, "species": "boar", "x": 9., "y": 1.}
        death = {"kind": "death", "id": 4, "species": "boar", "x": 3., "y": 1.}
        events = regional_events({19: [birth], 20: [strike], 21: [strike, death], 22: [birth]},
                                 archive, lambda x, y: "Wetland" if x < 5 else "Forest")
        assert events["Wetland", "hunt"] == [{**strike, "x": 3., "y": 1., "target_species": "boar"}]
        assert events["Wetland", "death"] == [death]
        assert events["Forest", "birth"] == [birth]
        assert not events.get(("Forest", "hunt"))
    finally:
        archive.close()


def test_amphibious_species_swim_between_banks_and_other_animals_stay_on_land():
    world = World(2, c.SWIMMING_ECOLOGY)
    cells = ((x, y, dx, dy) for x, y in world.land for dx, dy in ((1,0),(-1,0),(0,1),(0,-1))
             if 0 <= x+3*dx < world.width and 0 <= y+3*dy < world.height
             and world.tile(x+dx, y+dy).water and world.tile(x+2*dx, y+2*dy).water
             and world.walkable(x+3*dx, y+3*dy))
    x, y, dx, dy = next(cells)
    start = x+.5+dx*.3, y+.5+dy*.3
    bank = x+3*dx+.5, y+3*dy+.5
    world.founder_species = "lantern_slug"
    for species in ("slime", c.FOUNDER, "boar"):
        creature = world.spawn(species, *start)
        world._move(creature, *bank)
        if species == "boar":
            assert world.walkable(creature.x, creature.y)
            continue
        assert creature.action == "SWIM" and world.tile(creature.x, creature.y).water
        creature.hydration = .3
        for _ in range(10):
            if world.walkable(creature.x, creature.y):
                break
            animal_step(world, creature, (), Counter({species: 1}), set())
        assert world.walkable(creature.x, creature.y) and creature.hydration == 1.
        assert (creature.x-bank[0])**2+(creature.y-bank[1])**2 < 1.


def test_food_web_predators_feed_on_prey_and_replace_their_populations():
    world = World(5, c.FOOD_WEB_ECOLOGY)
    wolf = next(animal for animal in world.entities.values() if animal.species == "wolf")
    tile = world.tile(wolf.x, wolf.y)
    tile.detritus = .9
    wolf.age, wolf.energy, wolf.hydration = world.maturity("wolf"), .74, 1.
    animal_step(world, wolf, (), Counter({"wolf": 1}), set())
    assert wolf.energy < .74 and tile.detritus == .9
    assert not any(event["kind"] == "birth" or event["kind"] == "feed" for event in world.events)

    world = World(5, c.FOOD_WEB_ECOLOGY)
    for _ in range(2*c.YEAR):
        world.step()
    meals = Counter(event["species"] for event in world.events if event["kind"] == "feed"
                    and event["species"] in PREDATORS and event["food"] in c.SPECIES[event["species"]].diet)
    assert set(meals) == PREDATORS
    assert all(event["food"] in c.SPECIES[event["species"]].diet for event in world.events
               if event["kind"] == "feed" and event["species"] in PREDATORS)
    assert any(event["kind"] == "birth" and event["species"] in PREDATORS and event["parent"]
               and event["mutations"] for event in world.events)
    census = world.census()["population"]
    assert all(census[species] > 0 for species in c.NATIVES)
    assert (sum(census[species] for species in c.PRODUCERS)
            > sum(census[species] for species in ("slime", "boar", "beetle"))
            > sum(census[species] for species in PREDATORS))


def test_tracking_wolf_keeps_its_patrol_course_and_rests_when_sated():
    world = World(5, c.TRACKING_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land if world.land_route(x+.5, y+.5, x+14.5, y+.5))
    wolf = world.spawn("wolf", x, y)
    wolf.energy = .5
    wolf.action, wolf.destination = "PATROL", (x+14, y)
    counts = Counter({"wolf": 1})
    for _ in range(4):
        animal_step(world, wolf, (), counts, set())
        assert wolf.action == "PATROL" and wolf.destination == (x+14, y)
    assert wolf.x > x+4 and wolf.y == y
    wolf.satiety = 8
    position = wolf.x, wolf.y
    animal_step(world, wolf, (), counts, set())
    assert wolf.action == "REST" and (wolf.x, wolf.y) == position


def test_tracking_boar_roots_only_in_woodland_and_draws_down_litter():
    world = World(5, c.TRACKING_ECOLOGY)
    for woodland in (False, True):
        x, y = next((x, y) for x, y in world.land if (world.tile(x, y).cover >= .46) == woodland)
        tile = world.tile(x, y)
        tile.detritus = .9
        boar = world.spawn("boar", x+.5, y+.5)
        boar.energy = .50
        animal_step(world, boar, (), Counter({"boar": 1}), set())
        assert (boar.action == "ROOT") == woodland
        assert (tile.detritus < .9) == woodland


def test_dense_cover_hides_beetles_from_drakes_but_not_basilisks():
    world = World(5, c.REFUGE_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land
                if world.tile(x, y).cover > .66 and world.land_route(x+.5, y+.5, x+4.5, y+.5))
    beetle = world.spawn("beetle", x, y)
    drake = world.spawn("drake", x+4, y)
    basilisk = world.spawn("basilisk", x+4, y)
    counts = Counter({"beetle": 40})
    assert select_contact(world, drake, (beetle,), counts)[1] is None
    assert select_contact(world, basilisk, (beetle,), counts)[1] is beetle
    world.tile(x, y).cover = .55
    assert select_contact(world, drake, (beetle,), counts)[1] is beetle


def test_dry_habitat_drake_leaves_for_water_before_critical_thirst():
    world = World(947, c.REFUGE_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land if world.tile(x, y).moisture <= .32
                and sum((coord-goal)**2 for coord, goal in zip((x+.5, y+.5), world.water_target[x, y])) > 25**2)
    drake = world.spawn("drake", x, y)
    drake.hydration = .59
    animal_step(world, drake, (), Counter({"drake": 1}), set())
    assert drake.action == "WATER"
    assert drake.destination == world.water_target[int(x), int(y)]


def test_drake_saves_its_costly_heat_until_it_can_finish_a_hunt():
    world = World(5, c.REFUGE_ECOLOGY)
    x, y = world.land[0]
    drake = world.spawn("drake", x+.5, y+.5)
    boar = world.spawn("boar", x+.5, y+.5)
    energy = drake.energy
    world._hit(drake, boar, ())
    assert drake.energy == pytest.approx(energy-world.rules.attack_energy)
    assert boar.id in world.entities
    drake.combat_cooldown = 0
    world._hit(drake, boar, ())
    assert boar.id not in world.entities
    strikes = [event["damage"] for event in world.events if event["kind"] == "attack"]
    assert strikes == [.45, .74]


def test_drake_seeks_breeding_space_from_an_adult_rival():
    world = World(5, c.HUNTING_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land
                if world.land_route(x+.5, y+.5, x+4.5, y+.5))
    drake = world.spawn("drake", x+2, y)
    rival = world.spawn("drake", x+4, y)
    world.tile(drake.x, drake.y).moisture = .7
    world.tile(x+1, y).moisture = .7
    drake.age = rival.age = world.maturity("drake")
    drake.energy, drake.satiety = .95, 12
    counts = Counter({"drake": 2})
    world.life.random = lambda: 0.
    animal_step(world, drake, (rival,), counts, set())
    assert drake.action == "TERRITORY" and drake.x < x+2 and counts["drake"] == 2
    animal_step(world, drake, (), counts, set())
    assert drake.action == "REPRODUCE" and counts["drake"] == 3


def test_basilisk_ambushes_from_cover_before_lunging():
    world = World(5, c.HUNTING_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land
                if world.tile(x, y).cover > .66 and world.land_route(x+.5, y+.5, x+3.5, y+.5))
    basilisk = world.spawn("basilisk", x, y)
    beetle = world.spawn("beetle", x+3, y)
    counts = Counter({"basilisk": 1, "beetle": 25})
    world.life.random = lambda: 0.
    animal_step(world, basilisk, (beetle,), counts, set())
    assert basilisk.action == "AMBUSH" and basilisk.x == x and basilisk.target == beetle.id
    animal_step(world, basilisk, (beetle,), counts, set())
    assert basilisk.action == "LUNGE" and basilisk.x > x+1 and basilisk.target == beetle.id


def test_beetle_burrow_breaks_a_pursuit_and_draws_down_finite_litter():
    world = World(5, c.BURROW_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land
                if world.tile(x, y).cover > .66 and world.land_route(x+.5, y+.5, x+1.5, y+.5))
    beetle = world.spawn("beetle", x, y)
    basilisk = world.spawn("basilisk", x+1, y)
    tile = world.tile(x, y)
    tile.detritus = .9
    beetle.energy = .5
    counts = Counter({"beetle": 20, "basilisk": 1})
    assert select_contact(world, basilisk, (beetle,), counts)[1] is beetle
    animal_step(world, beetle, (basilisk,), counts, set())
    assert beetle.action == "BURROW" and beetle.energy > .5 and tile.detritus < .9
    assert select_contact(world, basilisk, (beetle,), counts, beetle.id)[1] is None


def test_field_starts_with_the_configured_roster_and_keeps_frames_in_memory(tmp_path, monkeypatch):
    from woodland.desktop import prepare_field

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(c, "YEAR", 1)
    terrain, seed, frames, events, world = prepare_field(5, lambda *_: None)
    assert seed == 5 and len(terrain) == 160*112
    assert [frame["tick"] for frame in frames] == [0, 1, 2]
    assert world.tick == 2 and all(frame["ecology"] == c.BEHAVIOR_ECOLOGY for frame in frames)
    for kind, (low, high, power, _) in c.FIELD_ROSTER.items():
        assert low <= frames[0]["population"][kind] <= high
        assert c.ability_strength(kind, c.FIELD_ECOLOGY) == power / 100
    assert not any(event["kind"] in ("decision", "species_choice") for event in events)
    assert list(tmp_path.iterdir()) == []


def test_activity_notes_use_the_viewed_tick_and_ignore_shared_meat_as_a_kill():
    events = [
        {"tick": 1, "id": 7, "kind": "abandon", "reason": "exhausted"},
        {"tick": 2, "id": 7, "kind": "feed", "resource": "meat", "target": 3, "shared": True},
        {"tick": 2, "id": 8, "kind": "feed", "resource": "carrion"},
        {"tick": 3, "id": 7, "kind": "feed", "resource": "meat", "target": 4},
    ]
    assert activity_notes(events, 7, 1) == [("Last hunt ended", "Exhausted")]
    assert activity_notes(events, 7, 2) == [("Last hunt ended", "Exhausted"), ("Last food", "meat")]
    assert activity_notes(events, 7, 3) == [("Last hunt ended", "Prey caught"), ("Last food", "meat")]


def test_trail_marks_region_changes_and_feeding_without_inventing_gaps():
    points = [
        TrailPoint(3, 43, 0., 1., "Wetland", "SWIM", None),
        TrailPoint(4, 44, 1., 1., "Snowfield", "FORAGE", 7),
        TrailPoint(5, 45, 2., 1., "Snowfield", "BROWSE", 7, "wild grass"),
        TrailPoint(6, 46, 2., 1., "Snowfield", "FEED", 7, "wild grass"),
        TrailPoint(7, 47, 3., 1., "Snowfield", "HUNT", 8, hunt="Hunted slime"),
        TrailPoint(9, 49, 3., 1., "Forest", "FEED", 9),
    ]
    assert trail_moments(points) == [
        (points[1], "crossing", "Entered Snowfield"),
        (points[2], "food", "Ate wild grass"),
        (points[4], "hunt", "Hunted slime"),
    ]
