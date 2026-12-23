from collections import Counter
from copy import deepcopy
from dataclasses import asdict
import json
from random import Random
from types import SimpleNamespace

import pytest

from woodland import config as c
from woodland.engine import Weather, World, digest
from woodland.policy import PROGRAMS, Gemini, apply, choose, decision, mock_transport, options
from woodland.runs import Recorder, Session, compare, load_snapshot, recorded_human, score, simulate, verify_recording


def step(world, ticks):
    for _ in range(ticks):
        world.step()
        world.events.clear()


def empty(seed=42):
    world = World(seed, "legacy")
    world.entities.clear()
    return world


def test_seed_lake_bounds_and_snapshot(tmp_path):
    world = World(42)
    assert digest(world.snapshot()) == digest(World(42).snapshot())
    assert digest([asdict(t) for t in world.tiles]) != digest([asdict(t) for t in World(43).tiles])
    lake = {(i % world.width, i // world.width) for i, t in enumerate(world.tiles) if t.water}
    visited, frontier = set(), [next(iter(lake))]
    while frontier:
        x, y = frontier.pop()
        if (x, y) in lake - visited:
            visited.add((x, y))
            frontier.extend(((x+1, y), (x-1, y), (x, y+1), (x, y-1)))
    assert visited == lake and world.shore
    assert all(world.walkable(*position) for position in world.shore)
    with Recorder(tmp_path / "run", world, 42, "test") as recorder:
        simulate(recorder, 1)
    restored = load_snapshot(tmp_path / "run" / "final.json")
    step(world, c.YEAR)
    step(restored, c.YEAR)
    assert digest(world.snapshot()) == digest(restored.snapshot())
    assert all(world.walkable(e.x, e.y) for e in world.entities.values())
    assert verify_recording(tmp_path / "run")


def test_weather_affects_water_movement_and_spores(monkeypatch):
    world = empty()
    x, y = world.land[30]
    animal = world.spawn("boar", x+.5, y+.5)
    world.tick = 2
    clone = World.restore(world.snapshot())
    world.weather = Weather(dry=True)
    clone.weather = Weather(rain=True)
    world._weather_step()
    clone._weather_step()
    assert world.tile(x, y).moisture < clone.tile(x, y).moisture
    world._animal(animal, [])
    clone._animal(clone.entities[animal.id], [])
    assert animal.hydration < clone.entities[animal.id].hydration
    x, y = 3, 3
    animal.x, animal.y = x, y
    other = clone.entities[animal.id]
    other.x, other.y = x, y
    clone.weather = Weather(snow=True)
    world._move(animal, x + 3, y)
    clone._move(other, x + 3, y)
    assert animal.x > other.x > x
    patch = world.spawn("glowcap", 2.5, 2.5)
    patch.energy, patch.age = 1., 50
    world.tile(3, 2).cover = .85
    world.weather = Weather(wind=(1, 0))
    monkeypatch.setattr(world.life, "random", lambda: 0)
    monkeypatch.setattr(world.life, "randint", lambda lo, hi: 0)
    occupied = {("glowcap", 2, 2)}
    world._patch(patch, occupied)
    assert ("glowcap", 3, 2) in occupied


def test_animal_interactions_inheritance_and_memory(monkeypatch):
    world = empty()
    x, y = world.shore[0]
    boar = world.spawn("boar", x, y)
    grass = world.spawn("grass", x, y)
    thorn = world.spawn("thorn", x, y)
    beetle = world.spawn("beetle", x, y)
    wolf = world.spawn("wolf", x, y)
    drake = world.spawn("drake", x, y)
    basilisk = world.spawn("basilisk", x, y)
    slime = world.spawn("slime", x, y)
    world._graze(boar, grass)
    assert grass.energy < .75
    world._graze(boar, thorn)
    assert boar.health < 1
    world._hit(wolf, boar, [wolf, world.spawn("wolf", x, y)])
    assert wolf.health < 1 and boar.danger and boar.health < .71
    world._hit(drake, beetle, [])
    assert drake.cooldown == 5 and drake.energy < .75 and beetle.health > 1 - (.24 + .29)
    world._hit(basilisk, slime, [])
    assert slime.venom > 0
    slime.venom, slime.health = 0, .50
    world._animal(slime, [])
    assert slime.action == "HEAL" and slime.health > .50
    boar.health = .01
    world._hit(wolf, boar, [])
    assert boar.id not in world.entities
    assert any(event["kind"] == "death" and event["cause"] == "predation" for event in world.events)
    parent = world.spawn(c.FOUNDER, 2.5, 2.5)
    shore = world.water_target[2, 2]
    parent.hydration = .48
    parent.danger = (*shore, world.tick + 8)
    world._animal(parent, [])
    assert parent.action == "AVOID_SHORE"
    apply(world, decision("water_storage", "Dry seasons."))
    monkeypatch.setattr(c, "MUTATION_CHANCE", 1.)
    child = world.spawn(c.FOUNDER, parent.x, parent.y, parent)
    assert child.genes != parent.genes
    assert child.parent == parent.id and child.variant == "water_storage" and child.danger is None
    assert not parent.variant and world.slots == 2
    grandchild = world.spawn(c.FOUNDER, child.x, child.y, child)
    assert grandchild.variant == child.variant and world.slots == 2
    assert "water_storage" in options(world)


def test_model_contract_and_fallbacks():
    choices = {"hold": {}, "camouflage": {}}
    observation = {"choices": choices}
    rng = Random(5)
    adapter = Gemini("synthetic", rates={"date": "2026-01-01", "input": 1, "output": 2},
                     transport=mock_transport)
    result, telemetry = choose("mock", observation, rng, adapter)
    assert result["action"] == "camouflage" and telemetry["api_calls"] == 0
    assert telemetry["estimated_usd"] == .000188 and telemetry["source"] == "synthetic"

    def unavailable(prompt):
        raise TimeoutError("sensitive transport details")

    adapter.transport = unavailable
    result, telemetry = choose("mock", observation, rng, adapter)
    assert result["action"] == "hold" and telemetry["error"] == "TimeoutError"
    adapter.transport = lambda prompt: {"candidates": [{"content": {"parts": [{"text": "broken"}]}}]}
    result, telemetry = choose("mock", observation, rng, adapter)
    assert result["action"] == "hold" and telemetry["error"] == "JSONDecodeError"
    assert telemetry["usage"] is None and telemetry["estimated_usd"] is None
    assert observation["choices"] == choices


def test_invasion_programs_have_distinct_rules():
    observation = {
        "choices": {"scavenging": {}, "insulation": {}, "hold": {}},
        "history": [{"causes": {c.FOUNDER: {"starvation": 3, "aging": 1}}, "weather": [{"snow": True}]}],
        "recent": {"glowcap_biomass": 10.},
    }
    for strategy, expected in (("foraging", "scavenging"), ("seasonal", "insulation")):
        assert PROGRAMS[strategy].name
        result, telemetry = choose(strategy, observation, Random(42))
        assert result["action"] == expected and telemetry["api_calls"] == 0
    observation["choices"] = {"hold": {}}
    assert choose("foraging", observation, Random(42))[0]["action"] == "hold"
    assert choose("seasonal", observation, Random(42))[0]["action"] == "hold"


def test_twenty_intervals_and_extinction_stops_model(tmp_path):
    world = empty()
    world.introduce()
    calls = []

    def transport(prompt):
        calls.append(prompt)
        return mock_transport(prompt)

    adapter = Gemini("synthetic", transport=transport)
    world.events.clear()
    with Recorder(tmp_path / "fixture", world, 42, "mock", c.YEAR) as recorder:
        session = Session(recorder, c.Preset(0, 1, 20, False), [])
        while world.tick < session.end:
            if session.waiting:
                session.auto("mock", adapter)
            session.advance()
    assert session.index == 20 and world.tick == c.YEAR * 20
    assert 0 < len(calls) < 20
    verify_recording(tmp_path / "fixture")
    assert len(calls) == len([row for row in recorder.history if row["opening"][c.FOUNDER]])


def test_scoring_requires_sustained_integration():
    base = {
        "population": {key: 25 for key in c.SPECIES},
        "biomass": {key: 30 for key in c.PATCHES}, "weather": [],
        "births": {c.FOUNDER: 2}, "deaths": {c.FOUNDER: 2},
    }
    native = [deepcopy(base) for _ in range(30)]
    arm = deepcopy(native)
    assert score(arm, native) == ("integrated", 20, 0)
    arm[-1]["population"][c.FOUNDER] = 0
    assert score(arm, native)[0] == "extinct"
    arm[-1]["population"][c.FOUNDER] = 25
    arm[-1]["population"]["boar"] = 0
    assert score(arm, native)[0] == "timeout"
    native[-1]["population"]["wolf"] = 0
    assert score(arm, native)[0] == "compromised"
    native[-1]["weather"] = [{"rain": True}]
    with pytest.raises(RuntimeError, match="Matched weather"):
        score(arm, native)


def test_pygame_human_flow_and_replay(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from woodland import viewer
    pg = viewer.pg
    world = World(42)
    world.introduce()
    world.events.clear()
    snapshot = world.snapshot()
    out = tmp_path / "human"
    events = [
        [
            pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(viewer.MODAL.left + 40, 306)),
            pg.event.Event(pg.TEXTINPUT, text="The dry seasons look hard on newborns."),
            pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN),
            *[pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=viewer.SPEED.center) for _ in range(4)],
        ],
    ]
    preset = c.Preset(0, 1, 1, False)
    with monkeypatch.context() as local:
        local.setattr(pg.time, "Clock", lambda: SimpleNamespace(tick=lambda fps: 34))
        local.setattr(pg.event, "get", lambda: events.pop(0) if events else (
            [pg.event.Event(pg.QUIT)] if world.tick >= c.YEAR else []
        ))
        with Recorder(out, world, 42, "human") as human, Recorder(
            tmp_path / "passive", World.restore(snapshot), 42, "passive"
        ) as passive:
            viewer.play(Session(human, preset, []), Session(passive, preset, []), 42)
    saved = list(viewer.read_jsonl(out / "events.jsonl.gz"))
    recorded = next(event for event in saved if event["kind"] == "decision")
    assert recorded["choice"]["action"] == "water_storage"
    assert recorded["choice"]["justification"] == "The dry seasons look hard on newborns."
    assert any(event["kind"] == "resolution" and "passive_after" in event for event in saved)
    assert verify_recording(out)
    image = tmp_path / "frame.png"
    viewer.replay(out, image)
    assert pg.image.load(str(image)).get_size() == viewer.SIZE
    logged_frames = list(viewer.read_jsonl(out / "frames.jsonl.gz"))
    final = json.loads((out / "final.json").read_text(encoding="utf-8"))
    assert logged_frames[-1]["entities"] == final["entities"]
    assert Counter(entity["species"] for entity in final["entities"]) == +Counter(logged_frames[-1]["population"])
    summary, adapter = recorded_human(out)
    compare([42], ["human", "heuristic"], preset, tmp_path / "compare",
            {"human_summary": summary, "human": adapter}, counterfactual=1)


def test_sidebar_controller_can_submit(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from woodland import viewer
    pg = viewer.pg
    world = empty()
    world.introduce()
    world.events.clear()
    out = tmp_path / "sidebar"
    with Recorder(out, world, 42, "human") as recorder:
        session = Session(recorder, c.Preset(0, 1, 1, False), [])
        panel = viewer.Viewer([asdict(tile) for tile in world.tiles], 42)
        obs = session.observation()
        model_button = panel.program_rect(list(PROGRAMS).index("mock"))
        panel.decision_event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=model_button.center), session, obs)
        panel.decision_event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=viewer.APPLY.center), session, obs)
        assert session.choice["action"] == "camouflage"
        assert world.slots == c.VARIANT_SLOTS
        pg.display.quit()
        pg.font.quit()
    event = next(event for event in viewer.read_jsonl(out / "events.jsonl.gz") if event["kind"] == "decision")
    assert event["telemetry"]["source"] == "synthetic"
    assert event["telemetry"]["api_calls"] == 0
    assert verify_recording(out)
