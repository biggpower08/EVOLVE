from dataclasses import asdict
import json
from types import SimpleNamespace

import pytest

from woodland import config as c, food_web
from woodland.calibration import trial
from woodland.engine import World, digest
from woodland.inspection import family, organism_details, species_details
from woodland.policy import Gemini, choose, decision, options
from woodland.runs import Recorder, recorded_human, verify_recording
from woodland.sandbox import Sandbox, compact_world, edit_world, sandbox_command, sandbox_world


HUMAN = {"strategy": "human", "source": "local", "attempts": 0, "api_calls": 0,
         "usage": None, "billed_usd": 0., "estimated_usd": 0., "error": None}


def test_compact_traits_apply_in_scope_inherit_and_replay(tmp_path):
    world = compact_world(42)
    assert (world.width, world.height) == (80, 56)
    assert all(world.census()["population"][key] > 0 for key in c.SPECIES)
    boar = next(entity for entity in world.entities.values() if entity.species == "boar")
    wolf = next(entity for entity in world.entities.values() if entity.species == "wolf")
    path = tmp_path / "compact"
    with Recorder(path, world, 42, "sandbox", console=False) as recorder:
        session = Sandbox(recorder, c.PRESETS["smoke"])
        session.edit("trait", species="boar", id=None, trait="size", delta=.10)
        session.edit("trait", species="wolf", id=wolf.id, trait="aggression", delta=.10)
        session.edit("trait", species="boar", id=boar.id, trait="carrion", delta=.10)
        assert boar.genes[c.BODY_SIZE] == 1.1 and wolf.genes[c.BODY_SIZE] == 1.
        assert wolf.genes[c.AGGRESSION] == 1.1
        assert boar.digestion[food_web.CARRION] == .16
        assert all(entity.genes[c.BODY_SIZE] == 1.1 for entity in world.entities.values() if entity.species == "boar")
        with pytest.raises(ValueError, match="unavailable"):
            session.edit("trait", species="grass", id=None, trait="speed", delta=.10)
        fork = World.restore(world.snapshot())
        parent = fork.entities[boar.id]
        offspring = fork.spawn("boar", parent.x, parent.y, parent)
        assert offspring.genes[c.BODY_SIZE] > 1.
        assert offspring.digestion[food_web.CARRION] >= .115
        for _ in range(4):
            session.advance()
    assert verify_recording(path) == digest(world.snapshot())
    with pytest.raises(ValueError, match="compact sandbox"):
        edit_world(sandbox_world(42, 2), {"operation": "trait", "species": "boar", "trait": "size", "delta": .1})


def test_sandbox_edit_checkpoint_replay_and_isolation(tmp_path):
    world = sandbox_world(42, 2)
    preset = c.Preset(0, 1, 2, False)
    folder = tmp_path / "sandbox"
    with Recorder(folder, world, 42, "sandbox") as recorder:
        session = Sandbox(recorder, preset)
        assert not session.waiting
        session.advance()
        session.edit("spawn", species="boar", count=2, near=[3, 3])
        selected = world.next_id-1
        sandbox_command(session, ["gene", "speed", "1.2"], selected)
        assert world.entities[selected].genes[0] == 1.2
        sandbox_command(session, ["remove"], selected)
        assert selected not in world.entities
        session.edit("weather", kind="snowfall")
        assert world.weather.snow
        session.edit("resources", resource="vegetation", factor=.65)
        session.edit("introduce", count=6)
        assert session.waiting and options(world)["insulation"]["slots"] == 2
        session.submit(decision("insulation", "Test a cold-season intervention"), HUMAN)
        assert world.slots == 2
        for _ in range(7):
            session.advance()
        checkpoint = json.loads(session.save().read_text())
        assert session.start == 1 and checkpoint["world"]["sandbox"] is True
        assert checkpoint["current"]["decision"] == 1
    restored = World.restore(checkpoint["world"])
    assert digest(restored.snapshot()) == verify_recording(folder)
    with Recorder(tmp_path / "resume", restored, 42, "sandbox") as recorder:
        resumed = Sandbox(recorder, c.Preset(**checkpoint["preset"]), checkpoint)
        for _ in range(c.YEAR-7):
            resumed.advance()
        assert resumed.waiting and resumed.outcome["decision"] == 1
    assert verify_recording(tmp_path / "resume")
    with pytest.raises(ValueError, match="human arm"):
        recorded_human(folder)
    with pytest.raises(ValueError, match="unscored"):
        edit_world(World(42), {"operation": "weather", "kind": "drought"})


def test_split_cooldowns_selection_and_observability(monkeypatch):
    world = World(42, "mosaic")
    world.entities.clear()
    world.events.clear()
    predator = world.spawn("drake", 3.5, 3.5)
    prey = world.spawn("boar", 3.5, 3.5)
    world._hit(predator, prey, [prey])
    health = prey.health
    assert predator.combat_cooldown > 0 and predator.reproductive_cooldown == 0
    world._hit(predator, prey, [prey])
    assert health == prey.health
    predator.energy = 1.
    predator.age = c.SPECIES["drake"].maturity
    world.tick = 1
    monkeypatch.setattr(world.life, "random", lambda: 0.)
    world._animal(predator, [prey])
    assert predator.reproductive_cooldown > 0 and predator.combat_cooldown > 0
    birth, death, descendants = family(world.events, predator.id)
    assert birth and not death and len(descendants) == 1
    assert not family(world.events, predator.id, tick=0)[2]
    child = world.entities[descendants[0]]
    assert child.genes != predator.genes and child.parent == predator.id
    observations = dict(organism_details(asdict(predator), world.frame(), (birth, death, descendants)))
    assert "Gen" in observations["Life"] and "Speed" in observations["Movement"]
    assert str(child.id) in observations["Recorded offspring"]
    world.kill(predator, "test_loss")
    assert family(world.events, predator.id)[1]["cause"] == "test_loss"
    assert dict(species_details("drake", world.frame(), [], {}))["Population"] == "1"


def test_asset_manifest_camera_and_select_each_patch(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from woodland import viewer
    from woodland.art import CELL
    world = World(42)
    frame = world.frame(resources=True)
    panel = viewer.Viewer([asdict(tile) for tile in world.tiles], 42)
    try:
        assert panel.assets.ground("grass").get_size() == (16, 16)
        rect = viewer.MAP
        cursor = (430, 320)
        anchor = panel.camera.world(cursor, rect)
        panel.camera.zoom(1, cursor, rect)
        assert panel.camera.world(cursor, rect).distance_to(anchor) < .001
        before = panel.camera.center.copy()
        panel.camera.pan((32, 24))
        assert panel.camera.center != before
        for species in c.PATCHES:
            patch = next(row for row in frame["entities"] if row["species"] == species)
            panel.camera.center.update(patch["x"]*CELL, patch["y"]*CELL)
            point = panel.camera.screen((patch["x"]*CELL, patch["y"]*CELL), rect)
            panel.inspect(point, frame)
            assert panel.selected == patch["id"] and panel.inspector == "organism"
        panel.overlay = viewer.OVERLAYS.index("Moisture")
        panel.draw_map(frame)
    finally:
        viewer.pg.display.quit()
        viewer.pg.font.quit()


def test_calibration_observes_genuine_census_and_model_cost():
    row = trial(42, "mosaic", 1)
    assert row["ticks"] == c.YEAR and row["complete"]
    assert len(row["species"]) == len(c.NATIVES)
    assert row["resource_flows"]["canopy_litter"] > 0
    for species in row["species"]:
        assert species["initial"] + species["births"] - species["deaths"] == species["final"]
    def transport(prompt):
        choice = decision("hold", "Offline provider fixture")
        return {"modelVersion": "gemini-fixture-1",
                "candidates": [{"content": {"parts": [{"text": json.dumps(choice)}]}}],
                "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 10, "thoughtsTokenCount": 5}}
    adapter = Gemini("gemini-fixture", rates={"date": "2026-01-01", "input": 1, "output": 2}, transport=transport)
    _, telemetry = choose("gemini", {"choices": {"hold": {}}}, None, adapter)
    assert telemetry["served_model"] == "gemini-fixture-1" and telemetry["estimated_usd"] == .00013
    assert telemetry["billed_usd"] is None


def test_desktop_sandbox_introduction_waits_for_selected_program(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from woodland import viewer
    pg = viewer.pg
    world = sandbox_world(42, 2)
    path = tmp_path / "editor"
    stages = [
        [pg.event.Event(pg.KEYDOWN, key=pg.K_F2)],
        [pg.event.Event(pg.TEXTINPUT, text="introduce 12"), pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN),
         pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE)],
        [pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(1031, viewer.PROGRAM_TOP + 6*viewer.PROGRAM_HEIGHT + 5)),
         pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=viewer.APPLY.center)],
        [pg.event.Event(pg.QUIT)],
    ]
    monkeypatch.setattr(pg.event, "get", lambda: stages.pop(0))
    monkeypatch.setattr(pg.time, "Clock", lambda: SimpleNamespace(tick=lambda _: 80))
    with Recorder(path, world, 42, "sandbox") as recorder:
        viewer.play(Sandbox(recorder, c.Preset(0, 1, 1, False)), None, 42)
    chosen = [event for event in viewer.read_jsonl(path / "events.jsonl.gz") if event["kind"] == "decision"]
    assert len(chosen) == 1 and chosen[0]["telemetry"]["strategy"] == "mock"
    assert chosen[0]["choice"]["action"] == "camouflage"
    assert verify_recording(path)
