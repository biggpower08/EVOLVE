"""Fixed-step ecology. No display, policy, filesystem or network dependencies."""

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict, dataclass, field, fields, replace
import hashlib
from heapq import heappop, heappush
import json
import math
from random import Random

from . import behavior as field_behavior, config as c, evolution as evo, food_web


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
    season: str | None = "Spring"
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
    combat_cooldown: int = 0
    reproductive_cooldown: int = 0
    target: int | None = None
    destination: tuple[float, float] | None = None
    variant_origin: str = ""
    satiety: int = 0
    invested: int = 0
    mind: field_behavior.Mind | None = None
    digestion: tuple[float, ...] | None = None
    fruit: float | None = None
    seed: food_web.Seed | None = None


ENTITY_FIELDS = tuple(item.name for item in fields(Organism))
LEGACY_FIELDS = ("combat_cooldown", "reproductive_cooldown", "target", "destination", "variant_origin")
PREDATORS = frozenset(key for key, spec in c.SPECIES.items()
                      if any(prey in c.SPECIES and prey not in c.PATCHES for prey in spec.diet))
CONTACT_SPECIES = {
    key: tuple(other for other in c.SPECIES if other == key or other in spec.diet or key in c.SPECIES[other].diet)
    for key, spec in c.SPECIES.items()
}


def distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def random_state(value):
    return tuple(random_state(item) for item in value) if isinstance(value, list) else value


class World:
    def __init__(self, seed, ecology=c.DEFAULT_ECOLOGY):
        self.tick = 0
        self.ecology = ecology
        self.rules = c.ECOLOGIES[ecology]
        self.width, self.height = self.rules.size if self.rules else (c.WIDTH, c.HEIGHT)
        self.variant_slots = c.VARIANT_SLOTS
        self.evolution = None
        self.founder_species = None
        self.sandbox = False
        self.weather_override = {}
        self.override_until = 0
        self.flows = None
        self.carcasses = {} if self.ecology in c.DIET_ECOLOGIES else None
        self.streams = {
            label: Random(f"{seed}:{label}") for label in ("terrain", "weather", "life", "strategy")
        }
        terrain = self.streams["terrain"]
        cx, cy = terrain.uniform(10, 29), terrain.uniform(9, 19)
        rx, ry = terrain.uniform(4.2, 6.4), terrain.uniform(3.5, 5.9)
        if (self.width, self.height) != (c.WIDTH, c.HEIGHT):
            cx, cy = cx * self.width / c.WIDTH, cy * self.height / c.HEIGHT
        if self.ecology in c.BIOME_ECOLOGIES:
            from .ecology import biome_tiles
            self.tiles = biome_tiles(self.width, self.height, terrain)
        elif self.rules and self.rules.feedback:
            from .ecology import terrain_tiles
            self.tiles = terrain_tiles(self.width, self.height, cx, cy, rx, ry, terrain)
        else:
            self.tiles = [
                Tile(((x-cx)/rx)**2 + ((y-cy)/ry)**2 < 1,
                     terrain.uniform(.38, .78), terrain.random(), terrain.uniform(.2, .7))
                for y in range(self.height) for x in range(self.width)
            ]
        self.weather = Weather(season=None) if self.ecology in c.BIOME_ECOLOGIES else Weather()
        self.soil = ([.16+.25*tile.cover if not tile.water else 0. for tile in self.tiles]
                     if self.ecology in c.CYCLE_ECOLOGIES else None)
        self.natural_weather = self.weather
        self.entities = {}
        self.next_id = 1
        self.pending = "hold"
        self.slots = 0
        self.events = []
        self._terrain_index()
        reserved = set()
        for species in c.NATIVES:
            spec = c.SPECIES[species]
            field = self.ecology in c.FIELD_ECOLOGIES
            count = spec.initial
            if field:
                low, high, _, _ = c.FIELD_ROSTER[species]
                count = self.life.randint(low, high) if low != high else low
            if self.ecology == c.STUDIO_ECOLOGY:
                count = max(1, round(count*self.rules.founder_scale))
            if species in c.PATCHES:
                cells = self.life.sample([p for p in self.land if self.habitat(species, *p)], count)
            elif (self.width, self.height) == c.REGIONAL_WORLD:
                scale = self.rules.founder_scale
                if self.ecology in c.FOOD_WEB_ECOLOGIES and species in PREDATORS:
                    scale = c.ECOLOGIES[c.SWIMMING_ECOLOGY].founder_scale
                cells = self.regional_animal_cells(species, count if field else round(count*scale), reserved)
            elif self.rules and self.rules.feedback:
                cells = self.spaced_cells(count if self.ecology == c.STUDIO_ECOLOGY else
                                          round(spec.initial*self.rules.founder_scale), reserved)
            else:
                cells = self.life.choices(self.land, k=spec.initial)
            for x, y in cells:
                entity = self.spawn(species, x + .5, y + .5)
                entity.age = self.life.randrange(self.maturity(species) * 2)
        self.events.clear()

    def _terrain_index(self):
        self.land = [
            (i % self.width, i // self.width) for i, tile in enumerate(self.tiles) if not tile.water
        ]
        self.shore = [
            (x + .5, y + .5) for x, y in self.land
            if any(not self.walkable(x + dx, y + dy) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))
                   if 0 <= x + dx < self.width and 0 <= y + dy < self.height)
        ]
        self.water_target = {
            (x, y): min(self.shore, key=lambda p: (p[0]-x-.5)**2 + (p[1]-y-.5)**2)
            for x, y in self.land
        }

    @property
    def life(self):
        return self.streams["life"]

    def tile(self, x, y):
        return self.tiles[int(y) * self.width + int(x)]

    def walkable(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height and not self.tile(x, y).water

    def land_route(self, x, y, tx, ty):
        dx, dy = tx-x, ty-y
        steps = max(1, math.ceil(math.hypot(dx, dy)*2))
        width, height, tiles = self.width, self.height, self.tiles
        for step in range(1, steps+1):
            px, py = x+dx*step/steps, y+dy*step/steps
            if not (0 <= px < width and 0 <= py < height) or tiles[int(py)*width+int(px)].water:
                return False
        return True

    def land_detour(self, x, y, tx, ty, max_steps):
        """Return the next straight waypoint on a bounded walk around water."""
        start, target = (int(x), int(y)), (int(tx), int(ty))
        if start == target or not self.walkable(tx, ty):
            return None
        distances, previous = {start: 0}, {}
        frontier = [(0, 0, start)]
        while frontier:
            _, cost, cell = heappop(frontier)
            if cell == target:
                break
            if cost != distances[cell]:
                continue
            cx, cy = cell
            for neighbor in ((cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)):
                nx, ny = neighbor
                step_cost = cost+1
                estimate = step_cost + abs(nx-target[0]) + abs(ny-target[1])
                if (estimate <= max_steps and step_cost < distances.get(neighbor, math.inf)
                        and self.walkable(nx+.5, ny+.5)):
                    distances[neighbor] = step_cost
                    previous[neighbor] = cell
                    heappush(frontier, (estimate, step_cost, neighbor))
        if target not in previous:
            return None
        path = [target]
        while previous[path[-1]] != start:
            path.append(previous[path[-1]])
        waypoint = None
        for cx, cy in reversed(path):
            candidate = (cx+.5, cy+.5)
            if not self.land_route(x, y, *candidate):
                break
            waypoint = candidate
        return waypoint

    @property
    def version(self):
        if self.evolution:
            return c.EVOLUTION_VERSION
        if not self.rules:
            return 1
        return c.SPATIAL_VERSION if (self.rules.feedback or (self.width, self.height) != (c.WIDTH, c.HEIGHT)) else c.VERSION

    def maturity(self, species):
        scale = self.rules.generation_scale if self.rules and not c.is_patch(species, self.founder_species) else 1.
        return round(c.species_spec(species, self.founder_species).maturity * scale)

    def lifespan(self, species):
        scale = self.rules.generation_scale if self.rules and not c.is_patch(species, self.founder_species) else 1.
        if self.rules and species in PREDATORS:
            scale *= self.rules.carnivore_lifespan
        return int(c.species_spec(species, self.founder_species).lifespan * scale)

    def spaced_cells(self, count, reserved, cells=None):
        if cells is None:
            cells = self.land.copy()
            self.life.shuffle(cells)
        selected = []
        for x, y in cells:
            if (x, y) not in reserved:
                selected.append((x, y))
                reserved.update((x+dx, y+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                if len(selected) == count:
                    return selected
        # An oversized sandbox introduction relaxes the spacing after filling
        # the available habitat. No founder shares an introduction cell.
        used = set(selected)
        selected.extend(p for p in cells if p not in used)
        return selected[:count]

    def habitat(self, species, x, y):
        if species == c.FOUNDER:
            if c.is_fungus(species, self.founder_species):
                return self.walkable(x, y) and self.tile(x, y).cover >= .53 and self.tile(x, y).moisture >= .34
            return self.walkable(x, y) and .32 <= self.tile(x, y).cover < .53
        low, high = c.PATCH_HABITAT[species]
        if self.rules and self.rules.feedback:
            low, high = {"grass": (0., .62), "thorn": (.27, .81), "glowcap": (.51, 1.)}[species]
        return self.walkable(x, y) and low <= self.tile(x, y).cover < high

    def regional_animal_cells(self, species, count, reserved):
        habitats = {"slime": .41, "boar": .55, "beetle": .55, "basilisk": .81, "wolf": .64, "drake": .28}
        cover = habitats[species]
        if self.ecology in c.FOOD_WEB_ECOLOGIES and species == "basilisk":
            cover = .64  # Ambushes near the forest edge, where its prey passes.
        if self.ecology in c.HUNTING_ECOLOGIES and species == "drake":
            cover = .42  # Open hunting grounds near the river rather than the dry interior.
        cells = self.land.copy()
        self.life.shuffle(cells)
        cells.sort(key=lambda p: abs(self.tile(*p).cover-cover) > .14)
        if species in ("boar", "wolf"):
            # Several small groups seed different parts of the woodland.
            field = self.ecology in c.FIELD_ECOLOGIES
            anchors = self.spaced_cells(max(2, count//(5 if field else 8)), reserved.copy(), cells)
            if field:
                cells.sort(key=lambda p: all((p[0]-x)**2+(p[1]-y)**2 > 100 for x, y in anchors))
            else:
                cells.sort(key=lambda p: min((p[0]-x)**2+(p[1]-y)**2 for x, y in anchors))
        return self.spaced_cells(count, reserved, cells)

    def emit(self, kind, entity=None, **details):
        event = {"tick": self.tick, "kind": kind, **details}
        if entity is not None:
            event.update(id=entity.id, species=entity.species)
        self.events.append(event)

    def spawn(self, species, x, y, parent=None):
        if not self.walkable(x, y):
            raise ValueError("Spawn requires walkable land")
        entity = Organism(self.next_id, species, x, y)
        studio = self.ecology == c.STUDIO_ECOLOGY
        traits = c.STUDIO_TRAITS if studio else c.TRAITS
        if studio:
            entity.genes.extend([1.] * (len(traits)-len(c.TRAITS)))
        if self.ecology in c.BEHAVIOR_ECOLOGIES and not c.is_patch(species, self.founder_species):
            entity.mind = field_behavior.Mind(fatigue=(entity.id % 13)*.018)
        self.next_id += 1
        acquired = None
        if parent:
            entity.parent = parent.id
            entity.generation = parent.generation + 1
            entity.genes = [
                max(.65, min(1.45, gene + self.life.uniform(-.08, .08)))
                if self.life.random() < c.MUTATION_CHANCE else gene
                for gene in parent.genes
            ]
            entity.variant = parent.variant
            entity.variant_origin = parent.variant_origin
            if species == c.FOUNDER and not entity.variant:
                if self.slots:
                    entity.variant = self.pending
                    entity.variant_origin = "directed"
                    self.slots -= 1
                elif self.life.random() < c.NATURAL_VARIANT_CHANCE:
                    entity.variant = self.life.choice(VARIANT_KEYS)
                    entity.variant_origin = "natural"
            if species == c.FOUNDER and self.evolution:
                acquired = evo.inherit(self.evolution, parent, entity)
            if self.rules and not c.is_patch(species, self.founder_species):
                entity.energy = self.rules.juvenile_energy
                if studio:
                    entity.energy *= .6+.4*parent.genes[4]
        if self.carcasses is not None and not c.is_patch(species, self.founder_species):
            entity.digestion = food_web.inherit(self, entity, parent)
            if acquired and self.ecology in c.COEVOLUTION_ECOLOGIES:
                entity.digestion = food_web.directed_digestion(entity.digestion, acquired)
        if self.soil is not None and (species == "thorn" or species == c.FOUNDER and self.founder_species == "amberleaf"):
            entity.fruit = 0.
        self.entities[entity.id] = entity
        details = {}
        if self.rules:
            details = {"origin": entity.variant_origin,
                       "mutations": [trait for trait, old, new in zip(traits, parent.genes, entity.genes)
                                     if old != new] if parent else []}
        if acquired:
            details["investment"] = acquired
        self.emit("birth", entity, parent=entity.parent, generation=entity.generation, genes=entity.genes.copy(),
                  variant=entity.variant, x=x, y=y, **details)
        return entity

    def introduce(self, count=c.FOUNDER_COUNT, *, species=None):
        if self.founder_species or any(entity.species == c.FOUNDER for entity in self.entities.values()):
            raise ValueError("Founders already present")
        if type(count) is not int or not 1 <= count <= len(self.land):
            raise ValueError("Founder count must fit the walkable terrain")
        if species is not None:
            if species not in c.FOUNDER_SPECIES or not self.rules or not self.rules.feedback:
                raise ValueError("Founder species requires a supported species and feedback ecology")
            if species == "sporecap" and self.ecology not in c.COEVOLUTION_ECOLOGIES:
                raise ValueError("Sporecap requires the coevolution ecology")
            profile = c.FOUNDER_SPECIES[species]
            food = [(e.x-.5, e.y-.5) for e in self.entities.values() if e.species in profile.spec.diet]
            occupied = {(int(e.x), int(e.y)) for e in self.entities.values() if e.species not in c.PATCHES}
            def suitability(cell):
                x, y = cell
                distance_to_food = min(((x-fx)**2+(y-fy)**2 for fx, fy in food), default=0.)
                cover_gap = abs(self.tile(x, y).cover-profile.cover)
                return cell in occupied, cover_gap + .035*distance_to_food
            cells = self.spaced_cells(count, set(), sorted(self.land, key=suitability))
            self.founder_species = species
        else:
            cells = (self.spaced_cells(count, set()) if self.rules and self.rules.feedback
                     else self.life.sample(self.land, count))
        for x, y in cells:
            founder = self.spawn(c.FOUNDER, x + .5, y + .5)
            founder.age = self.maturity(c.FOUNDER)

    def kill(self, entity, cause, *, carcass_mass=None, **details):
        del self.entities[entity.id]
        if entity.seed:
            self.tile(entity.x, entity.y).detritus += entity.seed.stock
            if self.flows is not None:
                self.flows["seed_to_litter"] += entity.seed.stock
        if entity.fruit:
            self.tile(entity.x, entity.y).detritus += entity.fruit
        if entity.digestion is not None:
            carcass_mass = food_web.edible_mass(entity) if carcass_mass is None else carcass_mass
            food_web.deposit(self, entity, carcass_mass)
            details["carcass_mass"] = round(carcass_mass, 6)
        else:
            self.tile(entity.x, entity.y).detritus += max(0., entity.energy) * .55 + .08
        if self.rules:
            details.update(age=entity.age, x=entity.x, y=entity.y, generation=entity.generation,
                           parent=entity.parent, genes=entity.genes.copy(), origin=entity.variant_origin)
        self.emit("death", entity, cause=cause, variant=entity.variant, **details)

    def _weather_step(self):
        weather_update = (self.tick - 1) % c.STEPS_PER_SEASON == 0
        if self.ecology in c.FIXED_BIOME_ECOLOGIES:
            if self.ecology in c.BEHAVIOR_ECOLOGIES and self.evolution and self.evolution.scenario != "temperate":
                season = c.SEASONS[((self.tick - 1) // c.STEPS_PER_SEASON) % 4]
                self.weather = evo.scenario_weather(self.evolution, self.tick,
                                                    replace(self.natural_weather, season=season))
            if weather_update:
                self.emit("weather", **asdict(self.weather))
            return
        if weather_update:
            rng = self.streams["weather"]
            season = None if self.ecology == c.BIOME_ECOLOGY else c.SEASONS[((self.tick - 1) // c.STEPS_PER_SEASON) % 4]
            dry = rng.random() < (.65 if season == "Summer" else .23)
            rain = rng.random() < (.17 if dry else .55)
            snow = season == "Winter" and rng.random() < .85
            wind = rng.choice(((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)))
            self.natural_weather = Weather(season, dry, rain, snow, wind)
            self.weather = self.natural_weather
        if self.rules and self.weather_override and self.tick < self.override_until:
            self.weather = replace(self.natural_weather, **self.weather_override)
        elif self.rules:
            self.weather = self.natural_weather
            self.weather_override.clear()
        if self.evolution:
            self.weather = evo.scenario_weather(self.evolution, self.tick, self.weather)
        if weather_update:
            self.emit("weather", **asdict(self.weather))
        if self.rules and self.rules.feedback:
            return
        weather = self.weather
        change = (.033 if weather.rain else 0) - (.010 if weather.dry else .003)
        litter = self.rules.litter if self.rules else 0.
        fungal_litter = self.rules.fungal_litter if self.rules else 0.
        cover_litter = 0.
        for tile in self.tiles:
            if not tile.water:
                tile.moisture = min(1., max(.08, tile.moisture + change))
                tile.detritus *= .998
                if litter and tile.cover > .40:
                    increment = (litter * (tile.cover - .40) + (fungal_litter if tile.cover >= .64 else 0.)) * max(
                        .35 if fungal_litter else .25, tile.moisture)
                    added = min(increment, max(0., 1.2 - tile.detritus))
                    tile.detritus += added
                    cover_litter += added
        if self.flows is not None:
            self.flows["canopy_litter"] += cover_litter

    def _patch(self, patch, occupied):
        tile = self.tile(patch.x, patch.y)
        spec = c.SPECIES[patch.species]
        gain = (.24 + .76 * tile.moisture) * (.060 if patch.species == "grass" else .052)
        if patch.species == "glowcap":
            gain = min(gain * patch.genes[5] * spec.ability, tile.detritus * .38)
            tile.detritus -= gain * .36
            if self.flows is not None:
                self.flows["fungal_detritus"] += gain * .36
        elif patch.species == "grass":
            gain *= patch.genes[5] * spec.ability
        if patch.species != "glowcap":
            tile.detritus += gain * .18
        if self.flows is not None:
            self.flows[f"growth_{patch.species}"] += gain
        upkeep = spec.maintenance * patch.genes[1]
        dormancy = (self.rules and self.rules.fungal_dormancy and patch.species == "glowcap"
                    and (tile.moisture < .24 or tile.detritus < .10))
        if self.rules:
            patch.action = "DORMANT" if dormancy else "DECOMPOSE" if patch.species == "glowcap" else "GROW"
        patch.energy = min(1., patch.energy + gain - (upkeep * .42 if dormancy else upkeep))
        cell = (patch.species, int(patch.x), int(patch.y))
        if patch.energy <= .045:
            self.kill(patch, "depletion")
        elif patch.age >= spec.lifespan:
            self.kill(patch, "aging")
        elif not dormancy and patch.age >= spec.maturity and patch.energy >= spec.reproduction * patch.genes[4]:
            # Thorn strength trades seed output for protection. Wind biases fungal dispersal.
            chance = (.12 / patch.genes[5] if patch.species == "thorn" else
                      self.rules.fungal_recruitment if self.rules and patch.species == "glowcap" else .13)
            if self.life.random() >= chance:
                return
            wx, wy = self.weather.wind if patch.species == "glowcap" else (0, 0)
            x = cell[1] + wx + self.life.randint(-1, 1)
            y = cell[2] + wy + self.life.randint(-1, 1)
            if (patch.species, x, y) not in occupied and self.habitat(patch.species, x, y):
                patch.energy -= .25
                child = self.spawn(patch.species, x + .5, y + .5, patch)
                child.energy = .42
                if self.rules:
                    patch.action = "RECRUIT"
                occupied.add((patch.species, x, y))
            return
        else:
            return
        occupied.remove(cell)

    def effects(self, animal):
        if animal.invested and self.evolution:
            return evo.effects(animal.variant, tuple(self.evolution.genome[:animal.invested]))
        return c.VARIANTS[animal.variant or "hold"]

    def behavior(self, animal):
        return self.evolution.behavior if self.evolution and animal.species == c.FOUNDER else {}

    def movement_speed(self, animal):
        speed = c.species_spec(animal.species, self.founder_species).speed * animal.genes[0]
        if animal.mind:
            gait = animal.action
            if self.ecology in c.PURSUIT_ECOLOGIES and gait == "APPROACH":
                gait = "PATROL"
            speed *= field_behavior.movement_scale(animal.species, animal.mind.fatigue, gait)
        if animal.species == "beetle":
            speed /= 1 + c.ability_strength("beetle", self.ecology) * animal.genes[5]
        if self.ecology in c.HUNTING_ECOLOGIES:
            if animal.action == "BOLT":
                speed *= 1.28
            if animal.action == "INTERCEPT":
                speed *= 1.18
            if animal.action == "LUNGE":
                speed *= 1.65 if animal.species == "drake" else 1.30
        variant = self.effects(animal)
        speed *= variant.speed
        if self.evolution and animal.species == c.FOUNDER:
            setting = self.evolution.behavior.get("range")
            speed *= 1.16 if setting == "roam" else .86 if setting == "shelter" else 1.
        if self.snow_at(animal.x, animal.y):
            speed *= variant.snow
        return speed

    def night_vision(self, animal):
        return self.has_investment(animal, "night_vision")

    def has_investment(self, organism, name):
        return (organism.species == c.FOUNDER and self.evolution is not None
                and name in self.evolution.genome[:organism.invested])

    def snow_at(self, x, y):
        return self.weather.snow or (self.ecology in c.BIOME_ECOLOGIES and .46 <= self.tile(x, y).cover < .67)

    def can_swim(self, animal):
        return self.ecology in c.SWIMMING_ECOLOGIES and (
            animal.species == "slime" or animal.species == c.FOUNDER and self.founder_species == "lantern_slug")

    def _move(self, animal, x, y):
        if self.rules:
            animal.destination = (x, y)
        dx, dy = x - animal.x, y - animal.y
        length = math.hypot(dx, dy)
        if not length:
            return
        speed = self.movement_speed(animal)
        if animal.mind:
            dx, dy, speed = field_behavior.steer(animal, self.tick, dx, dy, speed)
            length = math.hypot(dx, dy)
        swimmer = self.can_swim(animal)
        if swimmer and self.tile(animal.x, animal.y).water:
            speed *= .75
        ratio = min(1., speed / length)
        dx, dy = dx * ratio, dy * ratio
        def allowed(dx, dy):
            if swimmer:
                return 0 <= animal.x+dx < self.width and 0 <= animal.y+dy < self.height
            return all(self.walkable(animal.x + dx * part, animal.y + dy * part) for part in (.33, .66, 1))
        if not allowed(dx, dy):
            if not self.rules or not self.rules.edge_steering:
                return
            steps = ((.7071*(dx-dy), .7071*(dx+dy)), (.7071*(dx+dy), .7071*(dy-dx)),
                     (-dy, dx), (dy, -dx))
            match = next(((sx, sy) for sx, sy in steps if allowed(sx, sy)), None)
            if not match:
                return
            dx, dy = match
        animal.x += dx
        animal.y += dy
        if animal.mind:
            animal.mind.motion = dx, dy, self.tick
        if swimmer and self.tile(animal.x, animal.y).water:
            animal.action = "SWIM"
            if not self.walkable(x, y):
                # Continue toward the far bank when a search or escape points into the river.
                run = math.hypot(dx, dy)
                for step in range(1, 13):
                    point = animal.x+step*dx/run, animal.y+step*dy/run
                    if self.walkable(*point):
                        animal.destination = point
                        break
                else:
                    animal.destination = min(self.shore, key=lambda p: (p[0]-animal.x)**2+(p[1]-animal.y)**2)

    def nursery(self, parent):
        rules = self.rules
        if not rules or not rules.dispersal:
            return parent.x, parent.y
        bearing = self.life.random() * math.tau
        candidates = [(parent.x + math.cos(bearing+i*math.pi/4)*rules.dispersal,
                       parent.y + math.sin(bearing+i*math.pi/4)*rules.dispersal) for i in range(8)]
        land = [(x, y) for x, y in candidates if self.walkable(x, y)]
        return max(land, key=lambda point: self.tile(*point).cover, default=(parent.x, parent.y))

    def _hit(self, predator, prey, neighbors):
        species = predator.species
        strength = c.ability_strength(species, self.ecology) * predator.genes[5]
        rules = self.rules
        if rules:
            if predator.combat_cooldown or predator.energy <= rules.attack_energy:
                if self.flows is not None:
                    self.flows[f"hunt:{species}:unaffordable_strike"] += predator.energy <= rules.attack_energy
                predator.action = "STALK"
                return
            predator.action = "ATTACK"
            predator.combat_cooldown = rules.attack_interval
            predator.energy -= rules.attack_energy
            if self.flows is not None:
                self.flows[f"budget:{species}:strike_cost"] += rules.attack_energy
        damage = rules.strike_damage if rules else .24
        if species == "basilisk":
            prey.venom = max(prey.venom, strength)
            damage += .06 if self.tile(predator.x, predator.y).cover > .57 else 0
            if self.ecology in c.FOOD_WEB_ECOLOGIES:
                damage += strength
        if species == "wolf":
            pack = sum(other.species == "wolf" and other.id != predator.id
                       and distance(predator, other) < 3 for other in neighbors)
            damage += strength * pack / (pack + 2)
        use_heat = species == "drake" and (rules or predator.cooldown == 0) and predator.energy > .13
        if use_heat and self.ecology in c.REFUGE_ECOLOGIES:
            armor = 1 + c.ability_strength("beetle", self.ecology) * prey.genes[5] if prey.species == "beetle" else 1.
            defense = self.effects(prey).damage if prey.invested else 1.
            # Use heat when it can shorten a hunt. Normal strikes build toward that opening.
            health = prey.health * armor / defense
            use_heat = damage < health <= damage+strength
        if use_heat:
            damage += strength
            predator.energy -= .085
            if self.flows is not None:
                self.flows[f"budget:{species}:strike_cost"] += .085
            if not rules:
                predator.cooldown = 5
        if prey.species == "beetle":
            damage /= 1 + c.ability_strength("beetle", self.ecology) * prey.genes[5]
            if prey.mind and prey.action == "BRACE":
                damage *= .82
        if prey.species == "boar" and (not rules or distance(predator, prey) < rules.boar_defense_range):
            predator.health -= c.ability_strength("boar", self.ecology) * prey.genes[5]
        if prey.invested:
            damage *= self.effects(prey).damage
        if self.ecology == c.STUDIO_ECOLOGY:
            damage /= prey.genes[c.DEFENSE]
        prey.health -= damage
        if prey.mind:
            prey.mind.remember("danger", prey.x, prey.y, self.tick)
        prey.danger = (prey.x, prey.y, self.tick + 8)
        self.emit("attack", predator, target=prey.id, target_species=prey.species,
                  x=prey.x, y=prey.y, damage=round(damage, 4))
        if prey.health <= 0:
            if predator.digestion is not None:
                food_web.predation(self, predator, prey, neighbors)
                return
            before_meal = predator.energy
            reward = prey.energy * .64 + .29
            surplus = max(0., predator.energy + reward*rules.predator_gain - 1.) if predator.mind else 0.
            predator.energy = min(1., predator.energy + reward * rules.predator_gain) if rules else min(
                1., predator.energy + prey.energy * .64 + .29)
            prey.energy *= .36
            if self.flows is not None:
                self.flows[f"budget:{species}:kill_intake"] += predator.energy-before_meal
            self.kill(prey, "predation", predator=predator.id)
            self.emit("feed", predator, food=prey.species, target=prey.id)
            if predator.mind:
                predator.mind.remember("hunt", predator.x, predator.y, self.tick)
                if species == "wolf" and surplus > .04:
                    for peer in neighbors:
                        if (peer is predator or peer.species != "wolf" or peer.id not in self.entities
                                or distance(predator, peer) >= 3. or peer.energy >= .75):
                            continue
                        portion = min(.75-peer.energy, surplus)
                        peer.energy += portion
                        surplus -= portion
                        peer.satiety = max(peer.satiety, round(portion*30))
                        peer.mind.remember("hunt", prey.x, prey.y, self.tick)
                        self.emit("feed", peer, food=prey.species, target=prey.id, shared=True)
                        if self.flows is not None:
                            self.flows[f"budget:{species}:shared_intake"] += portion
                        if surplus <= .04:
                            break

    def _graze(self, animal, patch):
        resource = (food_web.plant_resource(self, food_web.efficiencies(animal), patch)
                    if animal.digestion is not None else None)
        if resource in (food_web.FRUIT, food_web.SEEDS) and food_web.efficiency(animal, resource) > 0.:
            food_web.eat_fruit(self, animal, patch, resource)
            animal.action = "FEED"
            return
        portion = min(.20, patch.energy * self.rules.graze_fraction) if self.rules else min(.20, patch.energy)
        fungal = c.is_fungus(patch.species, self.founder_species)
        if self.rules and fungal:
            portion *= self.rules.fungal_graze
        patch.energy -= portion
        if animal.digestion is not None:
            quality = food_web.plant_quality(self, patch, resource) if self.soil is not None else 1.
            food_web.transfer(self, animal, resource, portion, patch.species, patch.id, quality=quality)
            animal.action = "FEED"
        else:
            gain = 1.35 if animal.variant == "scavenging" else 1.5
            if self.rules:
                gain = self.effects(animal).food * self.rules.food_gain / 1.5
                animal.action = "FEED"
            animal.energy = min(1., animal.energy + portion * gain)
        if self.flows is not None:
            self.flows[f"grazed_{patch.species}"] += portion
        if patch.species == "thorn":
            animal.health -= c.ability_strength("thorn", self.ecology) * patch.genes[5]
        if self.rules and self.rules.fungal_defense and fungal:
            animal.health -= self.rules.fungal_defense * patch.genes[5]
        if fungal and self.ecology in c.COEVOLUTION_ECOLOGIES:
            animal.health -= food_web.fungal_defense(patch)
        if animal.digestion is None:
            self.emit("feed", animal, food=patch.species, target=patch.id)
        if animal.mind:
            animal.mind.remember("food", patch.x, patch.y, self.tick)
        if patch.energy <= .045:
            self.kill(patch, "grazing", grazer=animal.id)

    def _animal(self, animal, neighbors):
        spec = c.SPECIES[animal.species]
        rules = self.rules
        is_predator = animal.species in PREDATORS
        tile = self.tile(animal.x, animal.y)
        variant = animal.variant
        effects = c.VARIANTS[variant or "hold"]
        upkeep = spec.maintenance * animal.genes[1] * effects.upkeep
        thirst = c.BASE_DEHYDRATION * animal.genes[3] * (1.35 if self.weather.dry else .88)
        thirst *= effects.water
        if self.weather.season == "Summer":
            thirst *= effects.summer_water
        if rules:
            animal.target = animal.destination = None
            if is_predator:
                upkeep *= rules.predator_upkeep
            thirst *= rules.water_use
            animal.combat_cooldown = max(0, animal.combat_cooldown - 1)
            animal.reproductive_cooldown = max(0, animal.reproductive_cooldown - 1)
        animal.energy -= upkeep
        animal.hydration = min(1., animal.hydration - thirst + (.009 if self.weather.rain else 0))
        animal.health -= animal.venom
        animal.venom *= .45
        if not rules:
            animal.cooldown = max(0, animal.cooldown - 1)
        if animal.danger and animal.danger[2] <= self.tick:
            animal.danger = None
        lifespan = int(spec.lifespan * rules.carnivore_lifespan) if rules and is_predator else spec.lifespan
        for cause, dead in (
            ("injury", animal.health <= 0), ("dehydration", animal.hydration <= 0),
            ("starvation", animal.energy <= 0), ("aging", animal.age >= lifespan),
        ):
            if dead:
                self.kill(animal, cause)
                return

        if rules:
            threat, food, density = self.local_scan(animal, neighbors)
        else:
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
            density = sum(gap < c.NURSERY_RADIUS and other.species == animal.species
                          for gap, _, other in contacts)
        shore = self.water_target[int(animal.x), int(animal.y)]
        near_shore = math.hypot(shore[0]-animal.x, shore[1]-animal.y) <= c.WATER_RANGE
        if threat and animal.hydration > .22:
            animal.action = "FLEE"
            if rules:
                animal.target = threat.id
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
        elif animal.age >= spec.maturity and (animal.reproductive_cooldown if rules else animal.cooldown) == 0 and animal.energy >= max(
            c.REPRODUCTION_COST + .15, spec.reproduction * animal.genes[4]
            * (rules.predator_threshold if rules and is_predator else 1.)
        ) and animal.hydration > .67 and density < (
            rules.nursery_density if rules else c.NURSERY_NEIGHBORS
        ) and self.life.random() < (
            rules.predator_recruitment if rules and is_predator else rules.fertile_chance if rules else .24
        ):
            animal.action = "REPRODUCE"
            animal.energy -= c.REPRODUCTION_COST
            if rules:
                animal.reproductive_cooldown = 8 if is_predator else 5
            else:
                animal.cooldown = 5
            self.spawn(animal.species, *self.nursery(animal), animal)
        elif animal.species == "slime" and animal.health < .89 and animal.energy > .4:
            animal.action = "HEAL"
            animal.health = min(1., animal.health + spec.ability * animal.genes[5])
            animal.energy -= .045
        elif animal.energy < .85 and tile.detritus > .12 and ("detritus" in spec.diet or effects.detritus):
            animal.action = "SCAVENGE"
            tile.detritus -= .12
            gain = rules.slime_detritus_gain if rules and animal.species == "slime" else .17
            animal.energy = min(1., animal.energy + gain)
            if self.flows is not None:
                self.flows["animal_detritus"] += .12
            self.emit("feed", animal, food="detritus")
        elif rules and is_predator and rules.carrion_gain and animal.energy < rules.carrion_threshold and tile.detritus > .50:
            animal.action = "SCAVENGE"
            tile.detritus -= rules.carrion_portion
            animal.energy = min(1., animal.energy + rules.carrion_gain)
            if self.flows is not None:
                self.flows["animal_detritus"] += rules.carrion_portion
            self.emit("feed", animal, food="detritus")
        elif food and animal.energy < ((rules.graze_threshold if food.species in c.PATCHES else rules.hunt_threshold)
                                       if rules else (.94 if food.species in c.PATCHES else .72)):
            is_patch = food.species in c.PATCHES
            animal.action = "FORAGE" if is_patch else "HUNT"
            if rules:
                animal.target = food.id
            self._move(animal, food.x, food.y)
            combat = animal.combat_cooldown if rules else animal.cooldown
            attack_range = 1.25 if animal.species == "drake" and not combat else c.FEED_RANGE
            if distance(animal, food) <= attack_range:
                if is_patch:
                    self._graze(animal, food)
                else:
                    pack = [other for other in neighbors if other.id in self.entities] if rules else [
                        other for _, _, other in contacts]
                    self._hit(animal, food, pack)
        elif animal.energy > .86 and animal.health < 1.:
            animal.action = "REST"
            animal.health = min(1., animal.health + .025)
        else:
            animal.action = "EXPLORE"
            angle = self.life.random() * math.tau
            self._move(animal, animal.x + math.cos(angle) * 2, animal.y + math.sin(angle) * 2)

    def local_scan(self, animal, neighbors):
        sense = 5.2 * animal.genes[2]
        caution = 2.4 * animal.genes[2]
        diet = c.SPECIES[animal.species].diet
        threat = food = None
        food_key = (math.inf, 0)
        threat_key = (math.inf, 0)
        density = 0
        for other in neighbors:
            if other.id == animal.id or other.id not in self.entities:
                continue
            gap = distance(animal, other)
            if other.species == animal.species:
                density += gap < c.NURSERY_RADIUS
            elif other.species in diet and gap <= sense and (gap, other.id) < food_key:
                if gap <= sense * self.visibility(other):
                    food, food_key = other, (gap, other.id)
            if gap < caution and (gap, other.id) < threat_key and animal.species in c.SPECIES[other.species].diet:
                threat, threat_key = other, (gap, other.id)
        return threat, food, density

    def visibility(self, entity):
        if self.rules.fungal_defense and entity.species == "glowcap" and entity.energy < .45:
            return .33
        if self.tile(entity.x, entity.y).cover <= .57:
            return 1.
        variant = c.VARIANTS[entity.variant or "hold"]
        refuge = self.rules.basilisk_cover_visibility if entity.species == "basilisk" else 1.
        return variant.visibility * refuge * (self.rules.prey_shelter if entity.species not in c.PATCHES else 1.)

    def step(self):
        self.tick += 1
        self._weather_step()
        if self.rules and self.rules.feedback:
            from .ecology import advance
            advance(self)
            return
        ordered = list(self.entities.values())
        occupied = {(e.species, int(e.x), int(e.y)) for e in ordered if e.species in c.PATCHES}
        for entity in ordered:
            entity.age += 1
            if entity.species in c.PATCHES:
                self._patch(entity, occupied)
        grid = defaultdict(list)
        for entity in self.entities.values():
            cell = (int(entity.x) // 4, int(entity.y) // 4)
            grid[(*cell, entity.species) if self.rules else cell].append(entity)
        local = {}
        for entity in ordered:
            if entity.species in c.PATCHES or entity.id not in self.entities:
                continue
            x, y = int(entity.x) // 4, int(entity.y) // 4
            key = (x, y, entity.species) if self.rules else (x, y)
            if key not in local:
                cells = [(ix, iy) for iy in range(y-2, y+3) for ix in range(x-2, x+3)]
                if self.rules:
                    cells = [(*cell, species) for cell in cells for species in CONTACT_SPECIES[entity.species]]
                local[key] = [other for cell in cells for other in grid.get(cell, ())]
            neighbors = [other for other in local[key]
                         if abs(other.x-entity.x) <= 8 and abs(other.y-entity.y) <= 8]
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

    def entities_state(self):
        rows = [{key: getattr(entity, key) for key in ENTITY_FIELDS} for entity in self.entities.values()]
        version = self.version
        for row in rows:
            row["genes"] = row["genes"].copy()
            if row["digestion"] is None:
                del row["digestion"]
            if row["fruit"] is None:
                del row["fruit"]
            seed = row.pop("seed")
            if seed:
                row["seed"] = asdict(seed)
            mind = row.pop("mind")
            if mind:
                row["mind"] = mind.snapshot()
            if version < c.EVOLUTION_VERSION:
                del row["invested"]
            if version < c.SPATIAL_VERSION:
                del row["satiety"]
        if not self.rules:
            for row in rows:
                for key in LEGACY_FIELDS:
                    del row[key]
        return rows

    def snapshot(self):
        state = {
            "version": self.version, "tick": self.tick, "next_id": self.next_id,
            "weather": asdict(self.weather),
            "tiles": [asdict(tile) for tile in self.tiles],
            "entities": self.entities_state(),
            "random": {label: rng.getstate() for label, rng in self.streams.items()},
            "pending": self.pending, "slots": self.slots,
        }
        if self.rules:
            state.update(ecology=self.ecology, variant_slots=self.variant_slots, sandbox=self.sandbox,
                         natural_weather=asdict(self.natural_weather), override=self.weather_override.copy(),
                         override_until=self.override_until)
        if self.version >= c.SPATIAL_VERSION:
            state.update(width=self.width, height=self.height)
        if self.evolution:
            state["evolution"] = asdict(self.evolution)
        if self.founder_species:
            state["founder_species"] = self.founder_species
        if self.carcasses is not None:
            state["carcasses"] = sorted(self.carcasses.items())
        if self.soil is not None:
            state["soil"] = self.soil.copy()
        return state

    @classmethod
    def restore(cls, state):
        if state["version"] not in (1, c.VERSION, c.SPATIAL_VERSION, c.EVOLUTION_VERSION):
            raise ValueError("Unsupported snapshot version")
        world = cls.__new__(cls)
        world.tick, world.next_id = state["tick"], state["next_id"]
        world.pending, world.slots = state["pending"], state["slots"]
        world.weather = Weather(**state["weather"])
        world.ecology = state.get("ecology", "legacy")
        world.rules = c.ECOLOGIES[world.ecology]
        world.width, world.height = state.get("width", c.WIDTH), state.get("height", c.HEIGHT)
        world.sandbox = state.get("sandbox", False)
        world.variant_slots = state.get("variant_slots", c.VARIANT_SLOTS)
        world.evolution = None
        world.founder_species = state.get("founder_species")
        if world.founder_species is not None and (
                world.founder_species not in c.FOUNDER_SPECIES or not world.rules or not world.rules.feedback
                or (world.founder_species == "sporecap" and world.ecology not in c.COEVOLUTION_ECOLOGIES)):
            raise ValueError("Unsupported founder species or ecology")
        if state["version"] == c.EVOLUTION_VERSION:
            world.evolution = evo.Evolution(**deepcopy(state["evolution"]))
            if not world.rules or not world.rules.feedback or world.evolution.scenario not in evo.SCENARIOS:
                raise ValueError("Unsupported evolution scenario or ecology")
        world.natural_weather = Weather(**state.get("natural_weather", state["weather"]))
        world.weather_override = state.get("override", {}).copy()
        world.override_until = state.get("override_until", 0)
        world.flows = None
        world.carcasses = dict(state.get("carcasses", ())) if world.ecology in c.DIET_ECOLOGIES else None
        world.soil = list(state["soil"]) if world.ecology in c.CYCLE_ECOLOGIES else None
        world.tiles = [Tile(**tile) for tile in state["tiles"]]
        if c.terrain_size(world.tiles) != (world.width, world.height):
            raise ValueError("Snapshot dimensions do not match its terrain")
        world.entities = {}
        for row in state["entities"]:
            values = {**row, "genes": list(row["genes"])}
            if "mind" in row:
                values["mind"] = field_behavior.Mind.restore(row["mind"])
            if "digestion" in row:
                values["digestion"] = tuple(row["digestion"])
            if "seed" in row:
                values["seed"] = food_web.Seed(**{**row["seed"], "genes": tuple(row["seed"]["genes"])})
            world.entities[row["id"]] = Organism(**values)
        world.streams = {label: Random(0) for label in state["random"]}
        for label, value in state["random"].items():
            world.streams[label].setstate(random_state(value))
        world.events = []
        world._terrain_index()
        return world

    def frame(self, resources=False):
        frame = {"tick": self.tick, "weather": asdict(self.weather), **self.census(),
                 "entities": self.entities_state(), "ecology": self.ecology,
                 "size": [self.width, self.height]}
        if self.rules:
            frame["detritus"] = round(sum(tile.detritus for tile in self.tiles if not tile.water), 2)
        if self.founder_species:
            frame["founder_species"] = self.founder_species
        if self.carcasses is not None:
            frame["carrion"] = round(sum(self.carcasses.values()), 3)
        if self.soil is not None:
            frame["soil_nutrients"] = round(sum(self.soil), 3)
        if self.ecology in c.BEHAVIOR_ECOLOGIES and self.evolution:
            frame["founder_behavior"] = self.evolution.behavior.copy()
            for row in frame["entities"]:
                if row["species"] == c.FOUNDER:
                    row["night_vision"] = self.night_vision(self.entities[row["id"]])
        if resources:
            frame["resources"] = [[round(tile.moisture, 3), round(tile.detritus, 3)] for tile in self.tiles]
        return frame


VARIANT_KEYS = tuple(key for key in c.VARIANTS if key != "hold")


def validate_diets():
    for name, spec in c.SPECIES.items():
        invalid = set(spec.diet) - (set(c.SPECIES) | {"detritus"})
        if invalid or name in spec.diet or (name in c.PATCHES and spec.diet):
            raise ValueError(f"Invalid diet configured for {name}")


validate_diets()
