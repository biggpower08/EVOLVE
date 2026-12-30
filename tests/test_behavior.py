from collections import Counter
import json

from woodland import behavior, config as c, evolution
from woodland.calibration import animal_diagnostics
from woodland.ecology import affordable_hunt, animal_step, patrol, prey_track, pursuit_deadline, select_contact
from woodland.engine import World, digest
from woodland.policy import apply, decision, options, validate
from woodland.runs import Recorder, verify_recording


def ground(world):
    return next((x+.5, y+.5) for x, y in world.land
                if world.tile(x, y).moisture > .37
                and world.land_route(x+.5, y+.5, x+5.5, y+.5))


def test_hunt_commitment_uses_reserves_and_nearby_carrion():
    world = World(5, c.ENERGY_HUNT_ECOLOGY)
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    prey = world.spawn("boar", x+5., y)
    wolf.energy, prey.energy = .4, .8
    wolf.mind.fatigue = .1
    wolf.digestion = (.8, .8, *wolf.digestion[2:])
    assert affordable_hunt(world, wolf, prey, None, None, .006)

    cell = int(y)*world.width+int(x)
    world.carcasses[cell] = .24
    assert not affordable_hunt(world, wolf, prey, (cell, x, y), None, .006)

    wolf.energy = .08
    assert not affordable_hunt(world, wolf, prey, None, None, .006)
    prey.x = x+.2
    prey.health = .2
    assert affordable_hunt(world, wolf, prey, None, None, .006)


def test_distant_wolf_approach_gets_one_bounded_travel_allowance():
    world = World(5, c.STABILIZATION_ECOLOGY)
    world.tick = 4
    x, y = ground(world)
    wolf, prey = world.spawn("wolf", x, y), world.spawn("slime", x+5., y)
    wolf.energy = .55
    world.life.random = lambda: 0.
    counts = Counter({"wolf": 1, "slime": 35})
    close = world.spawn("slime", x+1., y)
    assert pursuit_deadline(world, wolf, close) == world.tick+13
    assert world.tick+13 < pursuit_deadline(world, wolf, prey) <= world.tick+26

    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.action == "APPROACH" and wolf.target == prey.id
    deadline = wolf.mind.commitment
    world.tick += 1
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.target == prey.id and wolf.mind.commitment == deadline
    world.tick = deadline
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.action == "ABANDON"


def test_wolf_can_act_on_close_prey_without_the_population_search_roll():
    world = World(5, c.PREY_ACCESS_ECOLOGY)
    world.tick = 4
    x, y = ground(world)
    prey = world.spawn("boar", x+5., y)
    world.life.random = lambda: .99
    counts = Counter({"wolf": 1, "boar": 1})

    for profile, gap, pursues in ((c.PREY_ACCESS_ECOLOGY, 3., True),
                                   (c.PREY_ACCESS_ECOLOGY, 5., False),
                                   (c.HABITAT_SEARCH_ECOLOGY, 3., False)):
        world.ecology = profile
        wolf = world.spawn("wolf", prey.x-gap, y)
        wolf.energy = .55
        animal_step(world, wolf, (prey,), counts, set())
        assert (wolf.target == prey.id) == pursues


def test_hungry_wolf_patrol_continues_recent_motion_on_walkable_ground():
    world = World(5, c.STABILIZATION_ECOLOGY)
    world.tick = 8
    wolf = world.spawn("wolf", 40.5, 40.5)
    wolf.energy = .45
    wolf.action = "RECOVER"
    wolf.mind.motion = (1., 0., world.tick-1)
    world.life.uniform = lambda low, high: (low+high)/2
    world.land_route = lambda x, y, tx, ty: ty == y and 0 < tx-x <= 7
    destination = wolf.x+7, wolf.y

    patrol(world, wolf, None)

    assert wolf.action == "PATROL" and wolf.destination == destination


def test_hungry_wolf_uses_shoreline_cue_only_on_walkable_patrol_legs(monkeypatch):
    world = World(5, c.HABITAT_SEARCH_ECOLOGY)
    wolf = world.spawn("wolf", 40.5, 40.5)
    wolf.energy = .60
    wolf.mind.motion = (1., 0., world.tick)
    west, east = (33.5, 40.5), (47.5, 40.5)
    for x, y in (west, east):
        tile = world.tile(x, y)
        tile.cover, tile.moisture = .42, .52
        world.water_target[int(x), int(y)] = (20.5, 40.5)
    monkeypatch.setattr(world.life, "uniform", lambda low, high: (low+high)/2)
    reachable = {west, east}
    monkeypatch.setattr(world, "land_route", lambda x, y, tx, ty: (tx, ty) in reachable)
    monkeypatch.setattr(world, "_move", lambda animal, x, y: setattr(animal, "destination", (x, y)))

    patrol(world, wolf, None)
    assert wolf.destination == west

    reachable.remove(west)
    patrol(world, wolf, None)
    assert wolf.destination == east


def test_hungry_predator_follows_recent_reachable_tracks_without_starting_hunt(monkeypatch):
    world = World(5, c.TRAIL_SEARCH_ECOLOGY)
    world.tick = 10
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    wolf.energy = .55
    prey = world.spawn("boar", x+4., y)
    prey.mind.motion = (.5, 0., 9)
    track = (x+3.5, y)
    assert prey_track(world, wolf, (prey,)) == track

    patrol(world, wolf, None, (prey,))

    assert wolf.action == "PATROL" and wolf.destination == track and wolf.target is None
    prey.mind.motion = (.5, 0., 6)
    assert prey_track(world, wolf, (prey,)) is None
    prey.mind.motion = (.5, 0., 9)
    monkeypatch.setattr(world, "land_route", lambda *_: False)
    assert prey_track(world, wolf, (prey,)) is None


def test_wolf_search_prefers_long_walkable_legs_and_falls_back(monkeypatch):
    world = World(5, c.WOLF_PATROL_ECOLOGY)
    wolf = world.spawn("wolf", 40.5, 40.5)
    wolf.energy = .45
    short, long = (47.5, 40.5), (54.5, 40.5)
    for point, moisture in ((short, .7), (long, .6)):
        tile = world.tile(*point)
        tile.cover, tile.moisture = .63, moisture
    reachable = {short, long}
    monkeypatch.setattr(world.life, "uniform", lambda *_: 0.)
    monkeypatch.setattr(world, "land_route", lambda x, y, tx, ty: (tx, ty) in reachable)
    monkeypatch.setattr(world, "_move", lambda animal, x, y: setattr(animal, "destination", (x, y)))

    patrol(world, wolf, None)
    assert wolf.destination == long
    reachable.remove(long)
    patrol(world, wolf, None)
    assert wolf.destination == short
    reachable.add(long)
    world.ecology = c.WOLF_DISPERSAL_ECOLOGY
    patrol(world, wolf, None)
    assert wolf.destination == short


def test_predator_track_detour_stays_on_land_and_respects_budget():
    world = World(5, c.DETOUR_SEARCH_ECOLOGY)
    for y in range(39, 44):
        for x in range(38, 45):
            world.tile(x, y).water = x == 41 and y <= 42
    start, end = (39.5, 40.5), (43.5, 40.5)
    assert not world.land_route(*start, *end)
    assert world.land_detour(*start, *end, 4) is None

    waypoint = world.land_detour(*start, *end, 10)

    assert waypoint and waypoint != end and world.land_route(*start, *waypoint)
    assert world.land_detour(*waypoint, *end, 10)


def test_fed_young_wolf_can_leave_a_crowded_pack(monkeypatch):
    world = World(5, c.WOLF_DISPERSAL_ECOLOGY)
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    peers = [world.spawn("wolf", x+gap, y) for gap in (1., 2.)]
    for animal in (wolf, *peers):
        animal.age = world.maturity("wolf")
    wolf.energy, wolf.hydration = .75, .80
    monkeypatch.setattr(world, "land_route", lambda *_: True)
    monkeypatch.setattr(world, "_move", lambda animal, tx, ty: setattr(animal, "destination", (tx, ty)))

    assert behavior.leave_pack(world, wolf, peers, "REST", None)
    assert wolf.action == "PATROL" and wolf.destination[0] < x
    wolf.energy = .59
    assert not behavior.leave_pack(world, wolf, peers, "REST", None)


def test_boar_dispersal_profile_reuses_same_species_waypoint(monkeypatch):
    world = World(5, c.BOAR_DISPERSAL_ECOLOGY)
    x, y = ground(world)
    boar = world.spawn("boar", x, y)
    peers = [world.spawn("boar", x+gap, y) for gap in (1., 2.)]
    wolf = world.spawn("wolf", x+.25, y)
    for animal in (boar, wolf, *peers):
        animal.age = world.maturity(animal.species)
    boar.energy, boar.hydration = .70, .80
    tile = world.tile(x, y)
    monkeypatch.setattr(world, "land_route", lambda *_: True)
    monkeypatch.setattr(world, "_move", lambda animal, tx, ty: setattr(animal, "destination", (tx, ty)))

    assert not behavior.guide_idle(world, boar, (peers[0], wolf), tile, "REST", None)
    assert behavior.guide_idle(world, boar, (*peers, wolf), tile, "REST", None)
    assert boar.action == "PATROL" and boar.destination[0] < x
    world.ecology = c.FORAGING_ECOLOGY
    assert behavior.guide_idle(world, boar, (*peers, wolf), tile, "REST", None)

    world.ecology = c.DETOUR_SEARCH_ECOLOGY
    assert not behavior.guide_idle(world, boar, peers, tile, "REST", None)


def test_sleep_recovers_fatigue_and_threat_interrupts_it():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    world.tick = 10
    x, y = ground(world)
    boar = world.spawn("boar", x, y)
    world.tile(x, y).cover = .70
    boar.energy, boar.mind.fatigue = .9, .72
    counts = Counter({"boar": 1})
    animal_step(world, boar, (), counts, set())
    assert boar.action == "SLEEP" and boar.mind.home == (x, y)
    fatigue = boar.mind.fatigue
    animal_step(world, boar, (), counts, set())
    assert boar.action == "SLEEP" and boar.mind.fatigue < fatigue
    wolf = world.spawn("wolf", x+.25, y)
    animal_step(world, boar, (wolf,), counts, set())
    assert boar.action in ("FLEE", "BOLT") and boar.target == wolf.id
    assert boar.mind.recalled("danger", world.tick)[:2] == (wolf.x, wolf.y)
    assert any(event["kind"] == "wake" and event["reason"] == "danger" for event in world.events)


def test_wolf_persists_in_a_hunt_then_abandons_lost_prey():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    world.tick = 4
    x, y = ground(world)
    wolf, prey = world.spawn("wolf", x, y), world.spawn("boar", x+4, y)
    for offset in range(5):
        world.tile(x+offset, y).moisture = .7
    wolf.energy = .65
    world.life.random = lambda: 0.
    counts = Counter({"wolf": 1, "boar": 25})
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.action == "APPROACH" and wolf.target == prey.id and wolf.mind.commitment > world.tick
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.target == prey.id
    assert sum(e["kind"] == "hunt" for e in world.events) == 1
    animal_step(world, wolf, (), counts, set())
    assert wolf.action == "TRACK" and wolf.target == prey.id
    world.tick += 4
    animal_step(world, wolf, (), counts, set())
    assert wolf.action == "ABANDON"
    assert wolf.mind.recalled("failed hunt", world.tick)
    assert any(event["kind"] == "abandon" and event["target"] == prey.id for event in world.events)


def test_exhausted_hungry_wolf_can_recover_before_the_next_hunt():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    wolf.energy, wolf.mind.fatigue = .40, .97
    counts = Counter({"wolf": 1})
    animal_step(world, wolf, (), counts, set())
    assert wolf.action == "RECOVER"
    fatigue = wolf.mind.fatigue
    animal_step(world, wolf, (), counts, set())
    assert wolf.mind.fatigue < fatigue


def test_predator_birth_reserve_is_independent_of_meal_timer():
    for ecology in c.BEHAVIOR_ECOLOGIES:
        world = World(5, ecology)
        world.flows = Counter()
        world.life.random = lambda: 0.
        wolf = world.spawn("wolf", *ground(world))
        wolf.age = world.maturity("wolf")
        wolf.energy, wolf.hydration = .97, 1.
        animal_step(world, wolf, (), Counter({"wolf": 1}), set())
        report = animal_diagnostics(world.flows)["wolf"]
        if ecology == c.NUTRITION_ECOLOGY:
            assert wolf.action == "REPRODUCE" and wolf.energy > .65 and not wolf.satiety
            assert report["repro:birth"] == 1
        else:
            assert wolf.action != "REPRODUCE"
            assert report["repro:reached:satiety"] == 1


def test_diagnostics_count_overlapping_blocks_before_rest():
    world = World(5, c.NUTRITION_ECOLOGY)
    world.flows = Counter()
    wolf = world.spawn("wolf", *ground(world))
    wolf.age = world.maturity("wolf")
    wolf.energy, wolf.hydration, wolf.mind.fatigue = .70, 1., .94
    wolf.satiety, wolf.reproductive_cooldown = 8, 3
    animal_step(world, wolf, (), Counter({"wolf": 1}), set())
    report = animal_diagnostics(world.flows)["wolf"]
    assert wolf.action == "RECOVER"
    assert report["repro:before:cooldown+fatigue+parent_reserve"] == 1
    assert report["repro:rest:RECOVER:cooldown+fatigue+parent_reserve"] == 1
    assert not any(key.startswith("repro:reached") for key in report)


def test_pursuit_prefers_attainable_meal_over_risky_prey():
    world = World(5, c.HUNT_ECOLOGY)
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    boar = world.spawn("boar", x+1.5, y)
    slime = world.spawn("slime", x+3.5, y)
    for prey in (boar, slime):
        prey.health, prey.energy = .8, .8
    wolf.energy = .65
    contacts = (boar, slime)
    counts = Counter({"wolf": 1, "boar": 28, "slime": 28})
    assert select_contact(world, wolf, contacts, counts)[1] is slime
    assert select_contact(world, wolf, contacts, counts, previous_target=boar.id)[1] is boar


def test_hungry_wolf_recovers_before_starting_a_long_pursuit():
    world = World(5, c.HUNT_ECOLOGY)
    world.tick = 3
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    prey = world.spawn("slime", x+4.5, y)
    wolf.mind.fatigue, wolf.energy = .64, .56
    world.tile(x, y).moisture = .70
    world.life.random = lambda: 0.
    counts = Counter({"wolf": 1, "slime": 28})
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.action == "RECOVER" and wolf.target is None
    world.tick += 1
    animal_step(world, wolf, (prey,), counts, set())
    assert wolf.action == "APPROACH" and wolf.target == prey.id


def test_paced_exertion_tracks_distance_actually_traveled():
    world = World(5, c.HUNT_ECOLOGY)
    wolf = world.spawn("wolf", *ground(world))
    wolf.action = "INTERCEPT"
    wolf.mind.fatigue = .35
    behavior.physiology(wolf, world.weather, False, 8)
    stopped = wolf.mind.fatigue
    wolf.mind.motion = (1., 0., 7)
    wolf.mind.fatigue = .35
    behavior.physiology(wolf, world.weather, False, 8)
    assert stopped < .35 < wolf.mind.fatigue


def test_drake_lunges_only_when_it_can_reach_a_strike_this_tick():
    world = World(5, c.STRIKE_ECOLOGY)
    world.tick = 3
    x, y = ground(world)
    drake = world.spawn("drake", x, y)
    boar = world.spawn("boar", x+4., y)
    drake.energy = .65
    world.life.random = lambda: 0.
    counts = Counter({"drake": 1, "boar": 28})
    animal_step(world, drake, (boar,), counts, set())
    assert drake.action == "APPROACH" and drake.target == boar.id
    assert drake.energy > .63
    boar.x = drake.x + 1.65
    world.tick += 1
    animal_step(world, drake, (boar,), counts, set())
    assert drake.action == "ATTACK"
    assert boar.health < 1. and drake.energy < .63


def test_basilisk_waits_once_then_closes_before_lunging():
    world = World(5, c.AMBUSH_ECOLOGY)
    world.tick = 3
    x, y = ground(world)
    basilisk = world.spawn("basilisk", x, y)
    prey = world.spawn("slime", x+2.6, y)
    prey.mind.motion = (-.4, 0., 2)
    basilisk.energy = .65
    world.tile(x, y).cover = .8
    world.life.random = lambda: 0.
    counts = Counter({"basilisk": 1, "slime": 30})
    animal_step(world, basilisk, (prey,), counts, set())
    assert basilisk.action == "AMBUSH" and basilisk.x == x
    world.tick += 1
    animal_step(world, basilisk, (prey,), counts, set())
    assert basilisk.action == "APPROACH" and basilisk.x > x
    assert basilisk.energy > .63 and basilisk.target == prey.id


def test_habitat_search_chooses_a_reachable_patch_and_resumes_after_recovery():
    world = World(5, c.SEARCH_ECOLOGY)
    x, y = 60.5, 40.5
    for ty in range(25, 56):
        for tx in range(45, 76):
            tile = world.tile(tx, ty)
            tile.water, tile.moisture, tile.cover = False, .22, .63
    world.tile(70, 50).moisture = .85
    wolf = world.spawn("wolf", x, y)
    world.life.uniform = lambda *_: 0.
    patrol(world, wolf, None)
    chosen = wolf.destination
    assert world.tile(*chosen).moisture == .85
    assert world.land_route(x, y, *chosen)
    wolf.action = "RECOVER"
    patrol(world, wolf, chosen)
    assert wolf.destination == chosen and wolf.action == "PATROL"


def test_thirsty_animal_searches_locally_when_shore_is_out_of_reach():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    x, y = next((x+.5, y+.5) for x, y in world.land
                if (x+.5-world.water_target[x, y][0])**2+(y+.5-world.water_target[x, y][1])**2 > 25**2
                and world.land_route(x+.5, y+.5, x+6.5, y+.5))
    world.tile(x, y).moisture = .1
    boar = world.spawn("boar", x, y)
    boar.hydration = .45
    animal_step(world, boar, (), Counter({"boar": 1}), set())
    assert boar.action == "SEARCH_WATER"
    assert boar.destination != world.water_target[int(x), int(y)]


def test_burst_steering_reuses_recent_motion():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    wolf = world.spawn("wolf", *ground(world))
    wolf.mind.motion = (1., 0., 6)
    wolf.action = "INTERCEPT"
    dx, dy, speed = behavior.steer(wolf, 7, 0., 6., 1.2)
    assert dx > 0 and dy > dx and speed == 1.2
    assert behavior.steer(wolf, 9, 0., 6., 1.2) == (0., 6., .98)


def test_meal_creates_memory_and_nearby_wolves_form_a_local_group():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    world.tick = 4
    x, y = ground(world)
    wolf = world.spawn("wolf", x, y)
    peer = world.spawn("wolf", x+1, y)
    prey = world.spawn("boar", x+.35, y)
    prey.health, wolf.energy, peer.energy = .08, .64, .45
    energy_available = wolf.energy+peer.energy+(prey.energy*.64+.29)*world.rules.predator_gain
    counts = Counter({"wolf": 2, "boar": 30})
    world.life.random = lambda: 0.
    animal_step(world, wolf, (peer, prey), counts, set())
    assert wolf.mind.group == wolf.id
    assert prey.id not in world.entities and wolf.satiety
    assert peer.energy > .45 and wolf.energy+peer.energy <= energy_available
    assert any(event.get("shared") and event["id"] == peer.id for event in world.events)
    assert wolf.mind.recalled("hunt", world.tick)
    assert wolf.mind.recalled("hunt", world.tick+60) is None


def test_clock_and_night_vision_use_existing_investment_and_inheritance():
    world = World(5, c.BEHAVIOR_ECOLOGY)
    world.evolution = evolution.Evolution("temperate", 0)
    world.introduce(1, species="meadow_hare")
    parent = next(row for row in world.entities.values() if row.species == c.FOUNDER)
    parent.mind.remember("food", parent.x, parent.y, 0)
    choices = options(world)
    choice = {**decision("invest", "Use darkness"), "investments": ["night_active", "night_vision"]}
    apply(world, validate(choice, {"evolution": {}, "choices": choices}))
    child = world.spawn(c.FOUNDER, parent.x, parent.y, parent=parent)
    assert behavior.schedule(c.FOUNDER, world.behavior(child)) == "Night"
    assert not world.night_vision(parent) and world.night_vision(child)
    assert world.effects(child).upkeep > world.effects(parent).upkeep
    assert not child.mind.memories and child.mind.home is None
    assert "night_active" not in evolution.options(world.evolution, True)


def test_behavior_replays_and_all_species_remain_present_in_a_short_trial(tmp_path):
    world = World(5, c.BEHAVIOR_ECOLOGY)
    path = tmp_path / "behavior"
    with Recorder(path, world, 5, "native", stride=c.YEAR) as recorder:
        for _ in range(2*c.YEAR):
            recorder.advance()
        saved = json.loads(json.dumps(world.snapshot()))
        restored = World.restore(saved)
        assert digest(saved) == digest(restored.snapshot())
        assert all(world.census()["population"][species] for species in c.NATIVES)
    assert verify_recording(path) == digest(world.snapshot())
