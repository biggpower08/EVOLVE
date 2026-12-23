from collections import Counter
from dataclasses import asdict
import json

import pytest

from woodland import config as c
from woodland.calibration import trial
from woodland.ecology import animal_step, density_factor, prey_availability, renew, select_contact
from woodland.engine import World, digest
from woodland.runs import comparison_checkpoint, write_json


def test_world_dimensions_age_and_spacing_restore():
    wide = World(42, "habitat")
    snapshot = wide.snapshot()
    assert (wide.width, wide.height) == (80, 56)
    assert snapshot["version"] == 3 and len(snapshot["tiles"]) == 4480
    animals = [e for e in wide.entities.values() if e.species not in c.PATCHES]
    assert all(max(abs(e.x-o.x), abs(e.y-o.y)) >= 2 for index, e in enumerate(animals)
               for o in animals[index+1:])
    compact = World(42, "dispersal")
    assert compact.snapshot()["version"] == 2 and (compact.width, compact.height) == (40, 28)
    assert wide.maturity("wolf") == compact.maturity("wolf") * 2
    assert wide.movement_speed(animals[0]) == compact.movement_speed(animals[0])
    restored = World.restore(json.loads(json.dumps(snapshot)))
    wide.step()
    restored.step()
    assert digest(wide.snapshot()) == digest(restored.snapshot())


def test_hunting_switches_to_abundant_prey_and_satiates(monkeypatch):
    world = World(42, "habitat")
    world.entities.clear()
    wolf = world.spawn("wolf", 3.5, 3.5)
    rare = world.spawn("boar", 4.1, 3.5)
    common = world.spawn("slime", 5., 3.5)
    counts = Counter(wolf=1, boar=1, slime=45)
    wolf.energy = .35
    assert 0 < prey_availability(1, 40) < prey_availability(30, 40)
    assert density_factor(3, 35, 6) > density_factor(35, 35, 6) > density_factor(100, 35, 6)
    assert select_contact(world, wolf, [rare, common], counts)[1] is common
    common.x = wolf.x + .5
    common.health = .01
    monkeypatch.setattr(world.life, "random", lambda: 0.)
    animal_step(world, wolf, [rare, common], counts, set())
    assert common.id not in world.entities
    assert wolf.satiety and wolf.combat_cooldown and not wolf.reproductive_cooldown
    assert select_contact(world, wolf, [rare], counts)[1] is None
    pursuit, strike = (event for event in world.events if event["kind"] in ("hunt", "attack"))
    assert pursuit["kind"] == "hunt" and (pursuit["x"], pursuit["y"]) == (3.5, 3.5)
    assert strike["kind"] == "attack" and (strike["x"], strike["y"]) == (common.x, common.y)
    assert pursuit["target_species"] == strike["target_species"] == "slime"


def test_finite_resources_and_extinction_without_respawn():
    world = World(42, "habitat")
    for entity in list(world.entities.values()):
        if entity.species == "drake":
            world.kill(entity, "test_loss")
    tile = world.tile(*world.land[0])
    tile.detritus = 100.
    renew(world)
    assert tile.detritus < 100.
    for _ in range(24):
        world.step()
        world.events.clear()
    assert not world.census()["population"]["drake"]


def test_calibration_checkpoint_extends_without_changing_history(tmp_path):
    path = tmp_path / "world.json"
    first = trial(42, "habitat", 1, checkpoint=path, checkpoint_years=1)
    assert first["persistent"]
    second = trial(42, "habitat", 2, checkpoint=path)
    direct = trial(42, "habitat", 2)
    assert second["species"] == direct["species"]
    assert second["annual_resources"] == direct["annual_resources"]
    assert json.loads(path.read_text())["world"]["tick"] == 2*c.YEAR


def test_native_checkpoint_comparisons_require_unedited_year_fifty(tmp_path):
    path = tmp_path / "checkpoint.json"
    world = World(42, "habitat")
    saved = {"seed": 42, "world": world.snapshot(), "stats": {"first_loss": {}}}
    write_json(path, saved)
    with pytest.raises(ValueError, match="year 50"):
        comparison_checkpoint(path, [42], c.PRESETS["smoke"])
    saved["world"]["tick"] = 50*c.YEAR
    write_json(path, saved)
    assert comparison_checkpoint(path, [42], c.PRESETS["smoke"]).tick == 50*c.YEAR
    with pytest.raises(ValueError, match="unscored"):
        comparison_checkpoint(path, [42], c.PRESETS["standard"])
    saved["stats"]["first_loss"] = {"wolf": 100}
    write_json(path, saved)
    with pytest.raises(ValueError, match="unedited native woodland"):
        comparison_checkpoint(path, [42], c.PRESETS["smoke"])


def test_render_scale_and_panels_do_not_edit_the_world(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from woodland import viewer
    from woodland.art import CELL, inverse_color, status_icon
    pg = viewer.pg
    world = World(42, "feedback_sparse")
    frame = world.frame()
    panel = viewer.Viewer([asdict(tile) for tile in world.tiles], 42)
    try:
        assert panel.landscape.size == (80*CELL, 56*CELL)
        boar = next(row for row in frame["entities"] if row["species"] == "boar")
        sprite, _ = panel.assets.creature(boar, 0, False)
        assert sprite.get_width() == 12
        assert panel.assets.creature(boar, 0, False, zoom=2.)[0].get_width() == 24
        assert panel.assets.sprite(*panel.assets.creatures["boar"]["idle"][0]).get_width() == 32
        assert panel.assets.portrait("boar").get_size() == (15, 15)
        panel.shortcut(pg.K_v, None, frame)
        assert viewer.OVERLAYS[panel.overlay] == "Species"
        panel.shortcut(pg.K_v, None, frame)
        assert viewer.OVERLAYS[panel.overlay] == "Off"
        before = digest(world.snapshot())
        panel.shortcut(pg.K_TAB, None, frame)
        assert panel.map_rect().width > viewer.MAP.width
        panel.shortcut(pg.K_g, None, frame)
        assert panel.graph_open and panel.map_rect().height < viewer.MAP.height
        panel.shortcut(pg.K_HOME, None, frame)
        rect = panel.map_rect()
        assert panel.camera.scale == min(rect.w / (80*CELL), rect.h / (56*CELL))
        panel.draw_chrome(frame, [], 0., "test", [], "", False)
        assert inverse_color(c.SPECIES["boar"].color) == (18, 94, 149)
        assert status_icon("heart", 7).get_at((3, 3)) != status_icon("meat", 7).get_at((3, 3))
        for color in (c.SPECIES["boar"].color, c.SPECIES["grass"].color, (18, 94, 149)):
            mask = pg.mask.from_threshold(panel.screen.subsurface(rect), pg.Color(color), (1, 1, 1, 255))
            assert mask.count() > 5
        following = {**frame, "tick": frame["tick"]+1,
                     "entities": [{**row, "x": row["x"]+.5} if row["id"] == boar["id"] else row
                                  for row in frame["entities"]]}
        panel.draw_map(frame, (following, .5))
        assert panel.draw_positions[boar["id"]] == (boar["x"]+.25, boar["y"])
        assert digest(world.snapshot()) == before
    finally:
        pg.display.quit()
        pg.font.quit()
