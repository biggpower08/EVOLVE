"""Short-term animal objectives layered over the fixed-step ecosystem."""

from dataclasses import dataclass, field
from math import atan2, cos, hypot, sin

from . import config as c


# Behavioral cycles are compressed and independent of simulated season length.
LIGHT = (.54, .75, .91, 1., 1., 1., .92, .75, .56, .41, .34, .40)
PHASE = ("Dawn", "Dawn", *("Daylight",)*5, "Dusk", "Dusk", *("Night",)*3)
PROFILE = {
    "wolf": ("Twilight", .63, 1.10),
    "basilisk": ("Night", .83, 1.25),
    "drake": ("Daylight", .42, .82),
    "boar": ("Daylight", .70, .90),
    "beetle": ("Night", .80, 1.2),
    "slime": ("Moisture-led", .42, 1.10),
    c.FOUNDER: ("Flexible", .60, 1.),
}
EFFORT = {"BOLT": .10, "LUNGE": .10, "ATTACK": .09, "INTERCEPT": .08,
          "HUNT": .052, "FLEE": .065, "FORAGE": .038, "PATROL": .038}
HUNT_LOCOMOTION = ("APPROACH", "STALK", "TRACK", "HUNT", "INTERCEPT", "LUNGE", "PATROL")
WALK_EFFORT = .023
MEMORY_LIFETIME = {"food": 48, "water": 84, "danger": 18, "hunt": 42, "failed hunt": 24, "trail": 3}
REST_GATES = ("hunger", "thirst", "venom", "recent_danger", "below_fatigue_threshold", "emergency_recovery")


@dataclass
class Mind:
    fatigue: float = 0.
    home: tuple[float, float] | None = None
    memories: dict[str, tuple[float, float, int]] = field(default_factory=dict)
    commitment: int = 0
    group: int | None = None
    recent: tuple[tuple[int, str], ...] = ()
    motion: tuple[float, float, int] | None = None

    def remember(self, kind, x, y, tick):
        self.memories[kind] = (x, y, tick)

    def recalled(self, kind, tick, aptitude=1.):
        point = self.memories.get(kind)
        if point and tick-point[2] < MEMORY_LIFETIME[kind]*aptitude:
            return point
        return None

    def snapshot(self):
        return {"fatigue": self.fatigue, "home": self.home, "memories": self.memories.copy(),
                "commitment": self.commitment, "group": self.group, "recent": self.recent,
                "motion": self.motion}

    @classmethod
    def restore(cls, saved):
        return cls(saved["fatigue"], tuple(saved["home"]) if saved["home"] is not None else None,
                   {key: tuple(point) for key, point in saved["memories"].items()},
                   saved["commitment"], saved["group"], tuple(tuple(item) for item in saved["recent"]),
                   tuple(saved["motion"]) if saved.get("motion") is not None else None)


def daylight(tick):
    phase = (tick % c.BEHAVIOR_DAY_TICKS)*len(LIGHT)//c.BEHAVIOR_DAY_TICKS
    return PHASE[phase], LIGHT[phase]


def schedule(species, settings):
    if species == c.FOUNDER and settings.get("clock") == "night_active":
        return "Night"
    if species == c.FOUNDER and settings.get("clock") == "day_active":
        return "Daylight"
    return PROFILE[species][0]


def tendencies(genes):
    speed, upkeep, sense, water, threshold, ability = genes
    return {"caution": (sense+water)/2, "aggression": ability, "curiosity": (sense+speed)/2,
            "risk tolerance": (ability+1/water)/2, "territoriality": ability,
            "sociability": (sense+threshold)/2, "persistence": (ability+1/upkeep)/2,
            "sleep sensitivity": sense, "exploration": speed}


def movement_scale(species, fatigue, action):
    pace = .78 if action in ("STALK", "APPROACH") else 1.08 if species == "wolf" and action in (
        "HUNT", "INTERCEPT") else 1.
    return pace*(1.-.17*fatigue)


def steer(animal, tick, dx, dy, speed):
    length = hypot(dx, dy)
    previous = animal.mind.motion
    burst = animal.action in ("BOLT", "LUNGE", "FLEE", "INTERCEPT")
    acceleration = .98 if burst else .86
    if not previous or previous[2] != tick-1:
        return dx, dy, min(speed, acceleration)
    vx, vy, _ = previous
    old_speed = hypot(vx, vy)
    speed = min(speed, old_speed+acceleration)
    if burst and length > speed and old_speed > .15:
        # Preserve some momentum during fast turns. Close destinations still resolve directly.
        dx, dy = .82*dx+.18*vx*length/old_speed, .82*dy+.18*vy*length/old_speed
    return dx, dy, speed


def perception(species, fatigue, asleep, light, adverse=False, adapted=False):
    night = PROFILE[species][2]
    modifier = .58+.42*light if night <= 1 else .93+.07*light
    if adapted:
        modifier += .20*(1.-light)
    if asleep:
        modifier *= .58
    return modifier*(.80 if adverse else 1.)*(1.-(.12 if species == "wolf" else .20)*fatigue)


def physiology(animal, weather, cold, tick=None, *, sustained_walk=False):
    mind = animal.mind
    action = animal.action
    if action == "SLEEP":
        mind.fatigue = max(0., mind.fatigue-.24)
        return .63
    if action == "RECOVER":
        mind.fatigue = max(0., mind.fatigue-.17)
        return .84
    if action in ("REST", "HIDE", "BURROW", "AMBUSH", "WAKE"):
        mind.fatigue = max(0., mind.fatigue-.085)
        return 1.
    effort = WALK_EFFORT if sustained_walk else EFFORT.get(action, WALK_EFFORT)
    if tick is not None and action in HUNT_LOCOMOTION:
        motion = mind.motion
        stride = hypot(*motion[:2]) if motion and motion[2] == tick-1 else 0.
        # The gait sets the cost per unit distance. Standing near prey still costs upkeep.
        pace = c.SPECIES[animal.species].speed*animal.genes[0]
        effort *= .20 + .80*min(1., stride/pace)
    effort += .013 if weather.dry or weather.snow or cold else 0.
    load = effort-WALK_EFFORT if tick is not None else effort
    mind.fatigue = min(1., max(0., mind.fatigue+load*animal.genes[1]))
    return 1.+.35*effort


def choose_rest(world, animal, tile, phase, settings, previous):
    mind = animal.mind
    species = animal.species
    clock = schedule(species, settings)
    off_hours = (phase == "Night" if clock == "Daylight" else phase == "Daylight" if clock == "Night"
                 else phase in ("Daylight", "Night") if clock == "Twilight"
                 else tile.moisture < .36 if clock == "Moisture-led" else phase == "Night")
    hungry = animal.energy < (.62 if species in ("wolf", "drake", "basilisk") else .49)
    wounded = bool(animal.danger and animal.danger[2] > world.tick+5)
    interrupted = hungry or animal.hydration < .50 or animal.venom > .025 or wounded
    exhausted = mind.fatigue >= .90 or previous == "RECOVER" and mind.fatigue > .56
    wants_rest = mind.fatigue >= (.41 if off_hours else .79)
    if world.flows is not None:
        awake = f"rest:{species}:{'off' if off_hours else 'active'}"
        blocks = (hungry | ((animal.hydration < .50) << 1) | ((animal.venom > .025) << 2)
                  | (wounded << 3) | ((not wants_rest) << 4) | (exhausted << 5))
        world.flows[f"{awake}:{blocks}"] += 1
        if previous == "SLEEP":
            world.flows[f"{awake}:asleep"] += 1
            world.flows[f"{awake}:interrupted"] += interrupted
            world.flows[f"{awake}:recovered"] += not interrupted and mind.fatigue <= .10
    if exhausted and animal.energy > .15 and animal.hydration >= .35 and previous != "SLEEP":
        animal.action = "RECOVER"
        return True
    if previous == "SLEEP" and (interrupted or mind.fatigue <= .10):
        animal.action = "WAKE"
        return True
    if interrupted:
        return False
    if previous == "SLEEP" or wants_rest:
        if previous == "SLEEP":
            animal.action = "SLEEP"
            animal.health = min(1., animal.health+.010)
            return True
        if mind.home and (.9 < hypot(animal.x-mind.home[0], animal.y-mind.home[1]) <= 8
                          and mind.fatigue < .93 and world.land_route(animal.x, animal.y, *mind.home)):
            animal.action = "RETURN_SHELTER"
            world._move(animal, *mind.home)
            return True
        preferred = PROFILE[species][1]
        x, y = int(animal.x), int(animal.y)
        candidates = [(x+dx+.5, y+dy+.5) for dx, dy in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2))
                      if world.land_route(animal.x, animal.y, x+dx+.5, y+dy+.5)]
        pocket = min(candidates, key=lambda p: abs(world.tile(*p).cover-preferred), default=(animal.x, animal.y))
        if abs(world.tile(*pocket).cover-preferred)+.09 < abs(tile.cover-preferred) and mind.fatigue < .93:
            mind.home = pocket
            animal.action = "RETURN_SHELTER"
            world._move(animal, *pocket)
        else:
            mind.home = (animal.x, animal.y)
            animal.action = "SLEEP"
        return True
    return False


def leave_pack(world, animal, near, previous, destination):
    maturity = world.maturity(animal.species)
    if (not maturity <= animal.age < maturity+c.YEAR//2 or animal.energy < .60
            or animal.hydration < .65 or animal.mind.fatigue > .55):
        return False
    x, y = animal.x, animal.y
    waypoint = None
    if (previous == "PATROL" and destination and hypot(x-destination[0], y-destination[1]) > 1.
            and world.land_route(x, y, *destination)):
        waypoint = destination
    else:
        adults = [peer for peer in near if peer is not animal and peer.species == animal.species
                  and peer.id in world.entities and peer.age >= maturity and (peer.x-x)**2+(peer.y-y)**2 < 36.]
        if len(adults) >= 2:
            dx = x-sum(peer.x for peer in adults)/len(adults)
            dy = y-sum(peer.y for peer in adults)/len(adults)
            bearing = atan2(dy, dx)
            leg = 9. if world.ecology == c.STUDIO_ECOLOGY else 18.
            for turn in (0., .6, -.6, 1.2, -1.2):
                candidate = (x+leg*cos(bearing+turn), y+leg*sin(bearing+turn))
                if world.land_route(x, y, *candidate):
                    waypoint = candidate
                    break
    if waypoint is None:
        return False
    animal.action = "PATROL"
    world._move(animal, *waypoint)
    return True


def guide_idle(world, animal, near, tile, previous, destination):
    mind = animal.mind
    species = animal.species
    disperses = ((species == "wolf" and world.ecology in c.WOLF_DISPERSAL_ECOLOGIES)
                 or (species == "boar" and world.ecology in c.BOAR_DISPERSAL_ECOLOGIES))
    if disperses and leave_pack(world, animal, near, previous, destination):
        return True
    if species == "boar" and animal.parent and animal.age < world.maturity(species) and animal.energy > .67:
        parent = next((peer for peer in near if peer.id == animal.parent and peer.id in world.entities), None)
        if parent and 2.8 < hypot(animal.x-parent.x, animal.y-parent.y) <= 6.:
            if world.land_route(animal.x, animal.y, parent.x, parent.y):
                animal.action, animal.target = "FOLLOW_PARENT", parent.id
                world._move(animal, parent.x, parent.y)
                return True
    if previous == "FOLLOW_SCENT" and destination and hypot(animal.x-destination[0], animal.y-destination[1]) > 1.:
        if world.land_route(animal.x, animal.y, *destination):
            animal.action = previous
            world._move(animal, *destination)
            return True
    elif previous == "FOLLOW_SCENT" and destination:
        for kind in ("food", "hunt"):
            if kind in mind.memories and mind.memories[kind][:2] == destination:
                del mind.memories[kind]
    if animal.energy < .68:
        key = "hunt" if species in ("wolf", "drake", "basilisk") else "food"
        point = mind.recalled(key, world.tick, animal.genes[2])
        limit = 11. if world.ecology == c.STUDIO_ECOLOGY else 19.
        if point and 1.5 < hypot(animal.x-point[0], animal.y-point[1]) < limit:
            if world.land_route(animal.x, animal.y, point[0], point[1]):
                animal.action = "FOLLOW_SCENT"
                world._move(animal, point[0], point[1])
                return True
    if species == "slime" and (tile.moisture < .38 or animal.energy < .66):
        x, y = int(animal.x), int(animal.y)
        candidates = [(x+dx+.5, y+dy+.5) for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
                      if world.walkable(x+dx+.5, y+dy+.5)]
        def quality(point):
            candidate = world.tile(*point)
            return candidate.moisture + .5*candidate.detritus
        point = max(candidates, key=quality)
        if quality(point) > tile.moisture+.5*tile.detritus+.08:
            animal.action = "SEEK_DAMP"
            world._move(animal, *point)
            return True
    if species in ("wolf", "boar") and animal.energy > .74 and mind.fatigue < .65:
        peer = next((other for other in near if other.species == species and other is not animal
                     and other.id in world.entities and 3.6 < hypot(animal.x-other.x, animal.y-other.y)
                     < 6.5*animal.genes[2]), None)
        if peer and world.land_route(animal.x, animal.y, peer.x, peer.y):
            animal.action, animal.target = "REGROUP", peer.id
            world._move(animal, peer.x, peer.y)
            return True
    return False


def damp_waypoint(world, animal):
    x, y = int(animal.x), int(animal.y)
    points = [(x+dx+.5, y+dy+.5) for dx, dy in ((6, 0), (-6, 0), (0, 6), (0, -6),
                                               (4, 4), (-4, 4), (4, -4), (-4, -4))
              if world.land_route(animal.x, animal.y, x+dx+.5, y+dy+.5)]
    return max(points, key=lambda point: world.tile(*point).moisture, default=None)
