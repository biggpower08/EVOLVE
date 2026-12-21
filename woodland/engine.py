"""Fixed-step ecology. No display, policy, filesystem or network dependencies."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from random import Random

from . import config as c


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


@dataclass
class Tile:
    water: bool
    moisture: float
    cover: float
    detritus: float


@dataclass(frozen=True)
class Weather:
    season: str = "Spring"
    dry: bool = False
    rain: bool = False
    snow: bool = False
    wind: tuple[int, int] = (0, 0)


@dataclass
class Organism:
    id: int
    species: str
    x: float
    y: float
    age: int = 0
    parent: int | None = None
    generation: int = 0
    genes: list[float] = field(default_factory=lambda: [1.] * len(c.TRAITS))
    variant: str = ""
    energy: float = .75
    hydration: float = 1.
    health: float = 1.
    danger: tuple[float, float, int] | None = None
    venom: float = 0.
    cooldown: int = 0
    action: str = "SPAWN"


def distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def random_state(value):
    return tuple(random_state(item) for item in value) if isinstance(value, list) else value


class World:
    def __init__(self, seed):
        self.tick = 0
        self.streams = {
            label: Random(f"{seed}:{label}") for label in ("terrain", "weather", "life", "strategy")
        }
        terrain = self.streams["terrain"]
        cx, cy = terrain.uniform(10, 29), terrain.uniform(9, 19)
        rx, ry = terrain.uniform(4.2, 6.4), terrain.uniform(3.5, 5.9)
        self.tiles = [
            Tile(((x-cx)/rx)**2 + ((y-cy)/ry)**2 < 1,
                 terrain.uniform(.38, .78), terrain.random(), terrain.uniform(.2, .7))
            for y in range(c.HEIGHT) for x in range(c.WIDTH)
        ]
        self.weather = Weather()
        self.entities = {}
        self.next_id = 1
        self.pending = "hold"
        self.slots = 0
        self.events = []
        self._terrain_index()
        for species in c.NATIVES:
            spec = c.SPECIES[species]
            if species in c.PATCHES:
                cells = self.life.sample([p for p in self.land if self.habitat(species, *p)], spec.initial)
            else:
                cells = self.life.choices(self.land, k=spec.initial)
            for x, y in cells:
                entity = self.spawn(species, x + .5, y + .5)
                entity.age = self.life.randrange(spec.maturity * 2)
        self.events.clear()

    def _terrain_index(self):
        self.land = [
            (i % c.WIDTH, i // c.WIDTH) for i, tile in enumerate(self.tiles) if not tile.water
        ]
        self.shore = [
            (x + .5, y + .5) for x, y in self.land
            if any(not self.walkable(x + dx, y + dy) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))
                   if 0 <= x + dx < c.WIDTH and 0 <= y + dy < c.HEIGHT)
        ]
        self.water_target = {
            (x, y): min(self.shore, key=lambda p: (p[0]-x-.5)**2 + (p[1]-y-.5)**2)
            for x, y in self.land
        }

    @property
    def life(self):
        return self.streams["life"]

    def tile(self, x, y):
        return self.tiles[int(y) * c.WIDTH + int(x)]

    def walkable(self, x, y):
        return 0 <= x < c.WIDTH and 0 <= y < c.HEIGHT and not self.tile(x, y).water

    def habitat(self, species, x, y):
        low, high = c.PATCH_HABITAT[species]
        return self.walkable(x, y) and low <= self.tile(x, y).cover < high

    def emit(self, kind, entity=None, **details):
        event = {"tick": self.tick, "kind": kind, **details}
        if entity is not None:
            event.update(id=entity.id, species=entity.species)
        self.events.append(event)

    def spawn(self, species, x, y, parent=None):
        if not self.walkable(x, y):
            raise ValueError("Spawn requires walkable land")
        entity = Organism(self.next_id, species, x, y)
        self.next_id += 1
        if parent:
            entity.parent = parent.id
            entity.generation = parent.generation + 1
            entity.genes = [
                max(.65, min(1.45, gene + self.life.uniform(-.08, .08)))
                if self.life.random() < c.MUTATION_CHANCE else gene
                for gene in parent.genes
            ]
            entity.variant = parent.variant
            if species == c.FOUNDER and not entity.variant:
                if self.slots:
                    entity.variant = self.pending
                    self.slots -= 1
                elif self.life.random() < c.NATURAL_VARIANT_CHANCE:
                    entity.variant = self.life.choice(tuple(VARIANT_KEYS))
        self.entities[entity.id] = entity
        self.emit("birth", entity, parent=entity.parent, generation=entity.generation,
                  genes=entity.genes, variant=entity.variant, x=x, y=y)
        return entity

    def introduce(self):
        if any(entity.species == c.FOUNDER for entity in self.entities.values()):
            raise ValueError("Founders already present")
        for x, y in self.life.sample(self.land, c.FOUNDER_COUNT):
            founder = self.spawn(c.FOUNDER, x + .5, y + .5)
            founder.age = c.SPECIES[c.FOUNDER].maturity

    def kill(self, entity, cause, **details):
        del self.entities[entity.id]
        self.tile(entity.x, entity.y).detritus += max(0., entity.energy) * .55 + .08
        self.emit("death", entity, cause=cause, variant=entity.variant, **details)

    def _weather_step(self):
        if (self.tick - 1) % c.STEPS_PER_SEASON == 0:
            rng = self.streams["weather"]
            season = c.SEASONS[((self.tick - 1) // c.STEPS_PER_SEASON) % 4]
            dry = rng.random() < (.65 if season == "Summer" else .23)
            rain = rng.random() < (.17 if dry else .55)
            snow = season == "Winter" and rng.random() < .85
            wind = rng.choice(((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)))
            self.weather = Weather(season, dry, rain, snow, wind)
            self.emit("weather", **asdict(self.weather))
        weather = self.weather
        change = (.033 if weather.rain else 0) - (.010 if weather.dry else .003)
        for tile in self.tiles:
            if not tile.water:
                tile.moisture = min(1., max(.08, tile.moisture + change))
                tile.detritus *= .998

    def _patch(self, patch, occupied):
        tile = self.tile(patch.x, patch.y)
        spec = c.SPECIES[patch.species]
        gain = (.24 + .76 * tile.moisture) * (.060 if patch.species == "grass" else .052)
        if patch.species == "glowcap":
            gain = min(gain * patch.genes[5] * spec.ability, tile.detritus * .38)
            tile.detritus -= gain * .36
        elif patch.species == "grass":
            gain *= patch.genes[5] * spec.ability
        if patch.species != "glowcap":
            tile.detritus += gain * .18
        patch.energy = min(1., patch.energy + gain - spec.maintenance * patch.genes[1])
        cell = (patch.species, int(patch.x), int(patch.y))
        if patch.energy <= .045:
            self.kill(patch, "depletion")
        elif patch.age >= spec.lifespan:
            self.kill(patch, "aging")
        elif patch.age >= spec.maturity and patch.energy >= spec.reproduction * patch.genes[4]:
            # Thorn strength trades seed output for protection. Wind biases fungal dispersal.
            chance = .12 / patch.genes[5] if patch.species == "thorn" else .13
            if self.life.random() >= chance:
                return
            wx, wy = self.weather.wind if patch.species == "glowcap" else (0, 0)
            x = cell[1] + wx + self.life.randint(-1, 1)
            y = cell[2] + wy + self.life.randint(-1, 1)
            if (patch.species, x, y) not in occupied and self.habitat(patch.species, x, y):
                patch.energy -= .25
                child = self.spawn(patch.species, x + .5, y + .5, patch)
                child.energy = .42
                occupied.add((patch.species, x, y))
            return
        else:
            return
        occupied.remove(cell)

    def _move(self, animal, x, y):
        dx, dy = x - animal.x, y - animal.y
        length = math.hypot(dx, dy)
        if not length:
            return
        speed = c.SPECIES[animal.species].speed * animal.genes[0]
        if animal.species == "beetle":
            speed /= 1 + c.SPECIES["beetle"].ability * animal.genes[5]
        if animal.variant == "water_storage":
            speed *= .95
        if self.weather.snow:
            speed *= .83 if animal.variant == "insulation" else .66
        ratio = min(1., speed / length)
        dx, dy = dx * ratio, dy * ratio
        if all(self.walkable(animal.x + dx * part, animal.y + dy * part) for part in (.33, .66, 1)):
            animal.x += dx
            animal.y += dy

    def _hit(self, predator, prey, neighbors):
        species = predator.species
        spec = c.SPECIES[species]
        strength = spec.ability * predator.genes[5]
        damage = .24
        if species == "basilisk":
            prey.venom = max(prey.venom, strength)
            damage += .06 if self.tile(predator.x, predator.y).cover > .57 else 0
        if species == "wolf":
            pack = sum(other.species == "wolf" and other.id != predator.id
                       and distance(predator, other) < 3 for other in neighbors)
            damage += strength * pack / (pack + 2)
        if species == "drake" and predator.cooldown == 0 and predator.energy > .13:
            damage += strength
            predator.energy -= .085
            predator.cooldown = 5
        if prey.species == "beetle":
            damage /= 1 + c.SPECIES["beetle"].ability * prey.genes[5]
        if prey.species == "boar":
            predator.health -= c.SPECIES["boar"].ability * prey.genes[5]
        prey.health -= damage
        prey.danger = (prey.x, prey.y, self.tick + 8)
        self.emit("attack", predator, target=prey.id, damage=round(damage, 4))
        if prey.health <= 0:
            predator.energy = min(1., predator.energy + prey.energy * .64 + .29)
            prey.energy *= .36
            self.kill(prey, "predation", predator=predator.id)
            self.emit("feed", predator, food=prey.species, target=prey.id)

    def _graze(self, animal, patch):
        portion = min(.20, patch.energy)
        patch.energy -= portion
        animal.energy = min(1., animal.energy + portion * (1.35 if animal.variant == "scavenging" else 1.5))
        if patch.species == "thorn":
            animal.health -= c.SPECIES["thorn"].ability * patch.genes[5]
        self.emit("feed", animal, food=patch.species, target=patch.id)
        if patch.energy <= .045:
            self.kill(patch, "grazing", grazer=animal.id)

    def _animal(self, animal, neighbors):
        spec = c.SPECIES[animal.species]
        tile = self.tile(animal.x, animal.y)
        variant = animal.variant
        upkeep = spec.maintenance * animal.genes[1] * (1.08 if variant == "camouflage" else 1.)
        thirst = c.BASE_DEHYDRATION * animal.genes[3] * (1.35 if self.weather.dry else .88)
        if variant == "water_storage":
            thirst *= .80
        if variant == "insulation" and self.weather.season == "Summer":
            thirst *= 1.10
        animal.energy -= upkeep
        animal.hydration = min(1., animal.hydration - thirst + (.009 if self.weather.rain else 0))
        animal.health -= animal.venom
        animal.venom *= .45
        animal.cooldown = max(0, animal.cooldown - 1)
        if animal.danger and animal.danger[2] <= self.tick:
            animal.danger = None
        for cause, dead in (
            ("injury", animal.health <= 0), ("dehydration", animal.hydration <= 0),
            ("starvation", animal.energy <= 0), ("aging", animal.age >= spec.lifespan),
        ):
            if dead:
                self.kill(animal, cause)
                return

        # Only local contacts, in a stable order for ties.
        sense = 5.2 * animal.genes[2]
        contacts = sorted(
            ((distance(animal, other), other.id, other) for other in neighbors
             if other.id != animal.id and other.id in self.entities
             and (other.species == animal.species or other.species in spec.diet
                  or animal.species in c.SPECIES[other.species].diet)),
            key=lambda item: (item[0], item[1]),
        )
        threat = next((other for gap, _, other in contacts if gap < 2.4 * animal.genes[2]
                       and animal.species in c.SPECIES[other.species].diet), None)
        food = next((other for gap, _, other in contacts
                     if other.species in spec.diet
                     and gap <= sense * (.85 if other.variant == "camouflage"
                                         and self.tile(other.x, other.y).cover > .57 else 1)), None)
        shore = self.water_target[int(animal.x), int(animal.y)]
        near_shore = math.hypot(shore[0]-animal.x, shore[1]-animal.y) <= c.WATER_RANGE
        if threat and animal.hydration > .22:
            animal.action = "FLEE"
            self._move(animal, 2 * animal.x - threat.x, 2 * animal.y - threat.y)
        elif animal.hydration < .59 and near_shore:
            animal.action = "DRINK"
            animal.hydration = 1.
        elif animal.hydration < .56:
            animal.action = "WATER"
            if animal.danger and animal.hydration > .22:
                x, y, _ = animal.danger
                if math.hypot(shore[0] - x, shore[1] - y) < 2:
                    shore = min(self.shore, key=lambda p: (
                        math.hypot(p[0]-animal.x, p[1]-animal.y)
                        + 8 * (math.hypot(p[0]-x, p[1]-y) < 2)
                    ))
                    animal.action = "AVOID_SHORE"
            self._move(animal, *shore)
        elif animal.age >= spec.maturity and animal.cooldown == 0 and animal.energy >= max(
            c.REPRODUCTION_COST + .15, spec.reproduction * animal.genes[4]
        ) and animal.hydration > .67 and sum(
            gap < c.NURSERY_RADIUS and other.species == animal.species for gap, _, other in contacts
        ) < c.NURSERY_NEIGHBORS and self.life.random() < .24:
            animal.action = "REPRODUCE"
            animal.energy -= c.REPRODUCTION_COST
            animal.cooldown = 5
            self.spawn(animal.species, animal.x, animal.y, animal)
        elif animal.species == "slime" and animal.health < .89 and animal.energy > .4:
            animal.action = "HEAL"
            animal.health = min(1., animal.health + spec.ability * animal.genes[5])
            animal.energy -= .045
        elif animal.energy < .85 and tile.detritus > .12 and ("detritus" in spec.diet or variant == "scavenging"):
            animal.action = "SCAVENGE"
            tile.detritus -= .12
            animal.energy = min(1., animal.energy + .17)
            self.emit("feed", animal, food="detritus")
        elif food and animal.energy < (.94 if food.species in c.PATCHES else .72):
            is_patch = food.species in c.PATCHES
            animal.action = "FORAGE" if is_patch else "HUNT"
            self._move(animal, food.x, food.y)
            attack_range = 1.25 if animal.species == "drake" and not animal.cooldown else c.FEED_RANGE
            if distance(animal, food) <= attack_range:
                if is_patch:
                    self._graze(animal, food)
                else:
                    self._hit(animal, food, [nearby for _, _, nearby in contacts])
        elif animal.energy > .86 and animal.health < 1.:
            animal.action = "REST"
            animal.health = min(1., animal.health + .025)
        else:
            animal.action = "EXPLORE"
            angle = self.life.random() * math.tau
            self._move(animal, animal.x + math.cos(angle) * 2, animal.y + math.sin(angle) * 2)

    def step(self):
        self.tick += 1
        self._weather_step()
        ordered = list(self.entities.values())
        occupied = {(e.species, int(e.x), int(e.y)) for e in ordered if e.species in c.PATCHES}
        for entity in ordered:
            entity.age += 1
            if entity.species in c.PATCHES:
                self._patch(entity, occupied)
        grid = defaultdict(list)
        for entity in self.entities.values():
            grid[int(entity.x) // 4, int(entity.y) // 4].append(entity)
        for entity in ordered:
            if entity.species in c.PATCHES or entity.id not in self.entities:
                continue
            x, y = int(entity.x) // 4, int(entity.y) // 4
            neighbors = [other for iy in range(y-2, y+3) for ix in range(x-2, x+3)
                         for other in grid.get((ix, iy), ())
                         if abs(other.x - entity.x) <= 8 and abs(other.y - entity.y) <= 8]
            self._animal(entity, neighbors)

    def census(self):
        counts = Counter(e.species for e in self.entities.values())
        biomass = Counter()
        carriers = Counter()
        for e in self.entities.values():
            if e.species in c.PATCHES:
                biomass[e.species] += e.energy
            if e.variant:
                carriers[e.variant] += 1
        return {
            "population": {key: counts[key] for key in c.SPECIES},
            "biomass": {key: round(biomass[key], 6) for key in c.PATCHES},
            "carriers": dict(carriers),
        }

    def snapshot(self):
        return {
            "version": c.VERSION, "tick": self.tick, "next_id": self.next_id,
            "weather": asdict(self.weather),
            "tiles": [asdict(tile) for tile in self.tiles],
            "entities": [asdict(e) for e in self.entities.values()],
            "random": {label: rng.getstate() for label, rng in self.streams.items()},
            "pending": self.pending, "slots": self.slots,
        }

    @classmethod
    def restore(cls, state):
        if state["version"] != c.VERSION:
            raise ValueError("Unsupported snapshot version")
        world = cls.__new__(cls)
        world.tick, world.next_id = state["tick"], state["next_id"]
        world.pending, world.slots = state["pending"], state["slots"]
        world.weather = Weather(**state["weather"])
        world.tiles = [Tile(**tile) for tile in state["tiles"]]
        world.entities = {e["id"]: Organism(**e) for e in state["entities"]}
        world.streams = {label: Random(0) for label in state["random"]}
        for label, value in state["random"].items():
            world.streams[label].setstate(random_state(value))
        world.events = []
        world._terrain_index()
        return world

    def frame(self):
        return {"tick": self.tick, "weather": asdict(self.weather), **self.census(),
                "entities": [asdict(e) for e in self.entities.values()]}


VARIANT_KEYS = tuple(key for key in c.VARIANTS if key != "hold")


def validate_diets():
    for name, spec in c.SPECIES.items():
        invalid = set(spec.diet) - (set(c.SPECIES) | {"detritus"})
        if invalid or name in spec.diet or (name in c.PATCHES and spec.diet):
            raise ValueError(f"Invalid diet configured for {name}")


validate_diets()
