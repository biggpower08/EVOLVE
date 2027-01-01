"""Validated, recorded edits that are legal only in a sandbox world."""

from dataclasses import asdict, replace
import math

from . import config as c, food_web
from .engine import PREDATORS, World
from .runs import Session, write_json

WEATHER_EDITS = {
    "natural": {}, "drought": {"dry": True, "rain": False, "snow": False},
    "rainfall": {"dry": False, "rain": True, "snow": False},
    "snowfall": {"snow": True, "rain": False},
    "wind_east": {"wind": (1, 0)}, "wind_west": {"wind": (-1, 0)},
    "wind_north": {"wind": (0, -1)}, "wind_south": {"wind": (0, 1)},
}


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"Value must be between {low} and {high}")
    return value


def editable_traits(world, species):
    if c.is_patch(species, world.founder_species):
        return ("size", "maintenance", "threshold", "defense")
    base = ("size", "speed", "maintenance", "threshold", "sense", "defense")
    return (*base, "aggression") if species in PREDATORS else base


def editable_foods(species):
    return tuple(food for food in food_web.FOODS if food != "meat" or species in PREDATORS or species == "beetle")


def adjust_trait(world, edit):
    if world.ecology != c.STUDIO_ECOLOGY:
        raise ValueError("Direct trait adjustment requires the compact sandbox.")
    species = edit["species"]
    if species not in c.SPECIES:
        raise ValueError("Select a species on the map.")
    selected = edit.get("id")
    targets = [entity for entity in world.entities.values()
               if entity.species == species and (selected is None or entity.id == selected)]
    if not targets:
        raise ValueError("There are no living organisms in this selection.")
    delta = number(edit["delta"], -.10, .10)
    key = edit["trait"]
    if key in editable_traits(world, species):
        index = c.STUDIO_TRAITS.index(key)
        for entity in targets:
            entity.genes[index] = round(max(.65, min(1.45, entity.genes[index]+delta)), 4)
    elif targets[0].digestion is not None and key in editable_foods(species):
        index = food_web.FOODS.index(key)
        for entity in targets:
            values = list(entity.digestion)
            values[index] = round(max(food_web.LATENT, min(.95, values[index]+delta)), 4)
            entity.digestion = tuple(values)
    else:
        raise ValueError("This trait is unavailable for the selected species.")


def edit_world(world, edit):
    if not world.sandbox or not world.rules:
        raise ValueError("World edits require a current unscored sandbox")
    operation = edit["operation"]
    if operation == "introduce":
        world.introduce(edit["count"])
    elif operation == "spawn":
        species, count = edit["species"], edit["count"]
        if species not in c.NATIVES or type(count) is not int or not 1 <= count <= len(world.land):
            raise ValueError("Select a native species and a population that fits the map")
        occupied = {(int(e.x), int(e.y)) for e in world.entities.values() if e.species == species}
        cells = [p for p in world.land if species not in c.PATCHES or p not in occupied]
        if len(cells) < count:
            raise ValueError("There are not enough vacant cells")
        if edit.get("near") is not None:
            x, y = edit["near"]
            number(x, 0, world.width)
            number(y, 0, world.height)
            cells.sort(key=lambda p: (p[0]+.5-x)**2 + (p[1]+.5-y)**2)
            chosen = cells[:count]
        else:
            chosen = world.life.sample(cells, count)
        for x, y in chosen:
            world.spawn(species, x+.5, y+.5)
    elif operation == "weather":
        conditions = WEATHER_EDITS[edit["kind"]]
        world.weather_override = dict(conditions)
        world.override_until = world.tick + 1 + c.STEPS_PER_SEASON if conditions else 0
        world.weather = replace(world.natural_weather, **conditions)
    elif operation == "resources":
        field = edit["resource"]
        if field not in ("moisture", "detritus", "vegetation"):
            raise ValueError("Unknown resource")
        factor = number(edit["factor"], 0., 4.)
        if field == "vegetation":
            for entity in world.entities.values():
                if entity.species in c.PATCHES:
                    entity.energy = min(1., entity.energy * factor)
        else:
            limit = 1. if field == "moisture" else 4.
            for tile in world.tiles:
                if not tile.water:
                    setattr(tile, field, min(limit, getattr(tile, field) * factor))
    elif operation == "trait":
        adjust_trait(world, edit)
    elif operation in ("gene", "remove"):
        entity = world.entities.get(edit["id"])
        if entity is None:
            raise ValueError("Select a living organism")
        if operation == "remove":
            world.kill(entity, "sandbox_removal")
        else:
            index = c.TRAITS.index(edit["trait"])
            entity.genes[index] = number(edit["value"], .65, 1.45)
    else:
        raise ValueError("Unknown sandbox operation")


class Sandbox(Session):
    def __init__(self, recorder, preset, checkpoint=None):
        super().__init__(recorder, preset, [])
        self.introduced = False
        if checkpoint:
            self.introduced = checkpoint["introduced"]
            self.start = checkpoint["start"]
            self.index = checkpoint["index"]
            self.current = checkpoint["current"]
            self.choice = checkpoint["choice"]
            self.outcome = checkpoint["outcome"]
            self.native_history = checkpoint.get("recent", [])
            if checkpoint.get("ledger"):
                self.recorder.restore_ledger(checkpoint["ledger"])

    @property
    def waiting(self):
        return self.introduced and super().waiting

    @property
    def finished(self):
        return False

    def advance(self, passive=None):
        if self.introduced and self.world.tick < self.end:
            super().advance()
        else:
            return self.recorder.advance()

    def edit(self, operation, **payload):
        command = {"operation": operation, **payload}
        if operation == "introduce" and self.introduced and self.world.tick < self.end:
            raise ValueError("This intervention schedule is already running")
        edit_world(self.world, command)
        if operation == "introduce":
            self.introduced = True
            self.start = self.world.tick
            self.index = 0
            self.current = self.choice = self.outcome = None
        self.recorder.event("sandbox_edit", command=command)
        self.recorder.drain()
        self.recorder.frame(force=True)

    def save(self):
        path = self.recorder.path / "sandbox.json"
        write_json(path, {
            "world": self.world.snapshot(), "preset": asdict(self.preset),
            "seed": self.recorder.seed, "introduced": self.introduced, "start": self.start,
            "index": self.index, "current": self.current, "choice": self.choice, "outcome": self.outcome,
            "recent": (self.native_history + self.recorder.history)[-20:],
            "ledger": self.recorder.pending_ledger(),
        })
        return path


def sandbox_world(seed, budget):
    if not 0 <= budget <= 100:
        raise ValueError("Evolutionary budget must be between 0 and 100")
    world = World(seed)
    world.sandbox = True
    world.variant_slots = budget
    return world


def compact_world(seed):
    world = World(seed, c.STUDIO_ECOLOGY)
    world.sandbox = True
    world.introduce(8, species="lantern_slug")
    return world


def sandbox_command(session, words, selected=None):
    command, *arguments = words
    if command == "spawn" and len(arguments) in (2, 4):
        species, count, *point = arguments
        session.edit("spawn", species=species, count=int(count), near=list(map(float, point)) or None)
    elif command == "introduce" and len(arguments) <= 1:
        session.edit("introduce", count=int(arguments[0]) if arguments else c.FOUNDER_COUNT)
    elif command in WEATHER_EDITS and not arguments:
        session.edit("weather", kind=command)
    elif command in ("moisture", "detritus", "vegetation") and len(arguments) == 1:
        session.edit("resources", resource=command, factor=float(arguments[0]))
    elif command == "remove" and len(arguments) <= 1:
        session.edit("remove", id=int(arguments[0]) if arguments else selected)
    elif command == "gene" and len(arguments) in (2, 3):
        trait, value = arguments[-2:]
        session.edit("gene", id=int(arguments[0]) if len(arguments) == 3 else selected,
                     trait=trait, value=float(value))
    else:
        raise ValueError("Use one of the commands shown in Sandbox tools")
