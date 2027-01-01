"""Resource and recruitment feedback for the current agent-based ecology."""

from collections import Counter, defaultdict
import math

from . import config as c
from . import behavior as field_behavior
from . import food_web as nutrition
from .engine import PREDATORS, Tile, distance
from .evolution import forage_capacity

CELL_SIZE = 5
FOOD_WEB_HUNT_REACH = 16
WOLF_APPROACH_RANGE = 4.2
RENEWAL_SPAN = 4
HABITAT_FOOD = {
    "slime": (.15, .55), "boar": (.14, .34), "beetle": (.15, .46),
    "basilisk": (.15, .70), "wolf": (.14, .50), "drake": (.14, .36),
    c.FOUNDER: (.10, .56),
}
HUNTER_DIETS = {key: tuple(prey for prey in spec.diet if prey not in c.PATCHES and prey != "detritus")
                for key, spec in c.SPECIES.items()}
PATCH_DIETS = {key: tuple(plant for plant in spec.diet if plant in c.PATCHES)
               for key, spec in c.SPECIES.items()}
DANGERS = {key: frozenset(hunter for hunter in PREDATORS if key in HUNTER_DIETS[hunter])
           for key in c.SPECIES}
NEAR_SPECIES = {key: {key, *HUNTER_DIETS[key], *PATCH_DIETS[key], *DANGERS[key]} for key in c.SPECIES}
HUNTING_CONTACTS = {
    **NEAR_SPECIES,
    "drake": NEAR_SPECIES["drake"] | {"slime"},
    "slime": NEAR_SPECIES["slime"] | {"drake"},
}


def terrain_tiles(width, height, cx, cy, rx, ry, rng):
    phase = rng.uniform(0., math.tau)
    regional = (width, height) == c.REGIONAL_WORLD
    if regional:
        rx, ry = rx*2.3, ry*2.3
    scale = 3 if regional else 1
    hills = [(rng.uniform(0, width), rng.uniform(0, height), rng.uniform(5, 13)*scale)
             for _ in range(round(width*height/(350*scale*scale)))]
    tiles = []
    for y in range(height):
        for x in range(width):
            dx, dy = (x-cx)/(1.4*rx), (y-cy)/(1.3*ry)
            angle = math.atan2(dy, dx)
            rim = 1. + .14*math.sin(3*angle+phase) + .09*math.cos(5*angle-phase)
            water = dx*dx + dy*dy < rim*rim
            woodland = max(math.exp(-((x-hx)**2+(y-hy)**2)/radius**2) for hx, hy, radius in hills)
            clearing = .10*math.cos(x*.32/scale + math.sin(y*.39/scale))
            cover = min(.99, max(.02, .11 + .76*woodland + clearing + rng.uniform(-.06, .06)/scale))
            shore_distance = math.hypot(dx, dy)-rim
            if regional:
                if 0 <= shore_distance < .22 + .08*math.sin(4*angle+phase):
                    cover = .40 + .03*math.cos(6*angle)
                elif .34 <= cover < .46:
                    cover = .33 if cover < .40 else .46
            moisture = min(.92, .34 + .30*cover + .20*math.exp(-.45*abs(math.hypot(dx, dy)-1))
                           + (.14 if regional and c.region(water, cover) == "Wetland" else 0))
            tiles.append(Tile(water, moisture, cover, .23+.51*cover))
    return tiles


def river_terrain(width, height, rng):
    def edge(side):
        fraction = rng.uniform(.18, .82)
        if side in (0, 2):
            return fraction*(width-1), 0 if side == 0 else height-1
        return 0 if side == 1 else width-1, fraction*(height-1)

    start, end = (edge(side) for side in rng.sample(range(4), 2))
    dx, dy = end[0]-start[0], end[1]-start[1]
    length = math.hypot(dx, dy)
    phase = rng.uniform(0, math.tau)
    amplitude = rng.uniform(15, 27)
    water, bank, fords = set(), set(), set()
    crossings = (rng.uniform(.25, .40), rng.uniform(.60, .75))
    steps = 2*(width+height)
    for step in range(steps+1):
        t = step/steps
        bend = math.sin(math.pi*t)*(amplitude*math.sin(math.tau*t+phase)+5*math.sin(5*math.pi*t-phase))
        x = min(width-1, max(0, start[0]+dx*t-dy/length*bend))
        y = min(height-1, max(0, start[1]+dy*t+dx/length*bend))
        bed = 2.7+.85*math.sin(3*math.pi*t+phase)
        floodplain = bed+2.3+1.5*(1+math.sin(4*math.pi*t-phase))
        at_ford = any(abs(t-crossing)*length < .65 for crossing in crossings)
        radius = math.ceil(floodplain)
        for iy in range(max(0, math.floor(y)-radius), min(height, math.floor(y)+radius+2)):
            for ix in range(max(0, math.floor(x)-radius), min(width, math.floor(x)+radius+2)):
                gap = (ix-x)**2+(iy-y)**2
                if gap <= floodplain**2:
                    bank.add((ix, iy))
                if gap <= bed**2:
                    water.add((ix, iy))
                if at_ford and gap <= (bed+1.3)**2:
                    fords.add((ix, iy))
    fords &= water
    return water-fords, bank, fords


def biome_tiles(width, height, rng):
    water, bank, fords = river_terrain(width, height, rng)
    phase = rng.uniform(0., math.tau)
    anchors = []
    for i in range(3):
        angle = phase+i*math.tau/3+rng.uniform(-.20, .20)
        radius = rng.uniform(.26, .38)
        anchors.append((.5+radius*math.cos(angle), .5+radius*math.sin(angle), rng.uniform(.90, 1.12)))
    tiles = []
    for y in range(height):
        for x in range(width):
            point = (x, y)
            wet = point in water
            texture = .5+.3*math.sin(x*.16+math.sin(y*.12+phase))+.14*math.cos(y*.23-phase)
            if point in fords:
                cover, moisture = .45, .76
            elif point in bank:
                cover, moisture = .36+.07*texture, .62+.22*texture
            else:
                u = x/width+.06*math.sin(y*.076+phase)
                v = y/height+.075*math.cos(x*.051-phase)
                region = min(range(3), key=lambda i: anchors[i][2]*(
                    (u-anchors[i][0])**2+(v-anchors[i][1])**2))
                base, spread, humidity = ((.10, .22, .22), (.47, .18, .49), (.69, .30, .59))[region]
                cover, moisture = base+spread*texture, humidity+.15*texture
            tiles.append(Tile(wet, moisture, cover, .23+.51*cover))
    return tiles


def density_factor(count, capacity, power=3):
    ratio = count / max(1., capacity)
    crowding = ratio*ratio*ratio if power == 3 else ratio**power
    return 1. / (1. + crowding)


def prey_availability(count, capacity, food_web=False):
    ratio = count / capacity
    availability = ratio*ratio / (.38**2 + ratio*ratio)
    # Dispersed prey become disproportionately harder to find in refuges.
    return availability**3 if food_web else availability


def carrying_capacity(world, species):
    capacity = c.CARRYING_CAPACITIES[species]
    if c.is_patch(species, world.founder_species):
        return capacity
    scale = world.rules.animal_capacity_scale
    if world.ecology in c.FOOD_WEB_ECOLOGIES and species in PREDATORS:
        scale = c.ECOLOGIES[c.SWIMMING_ECOLOGY].animal_capacity_scale
    return capacity*scale


def renew(world):
    weather = world.weather
    water_delta = .18 if weather.rain else -.12 if weather.dry else -.025
    fixed = world.ecology in c.FIXED_BIOME_ECOLOGIES
    if fixed:
        water_delta = -.045 if world.ecology in c.BEHAVIOR_ECOLOGIES and weather.dry else 0.
    produced = 0.
    forage = forage_capacity(world.evolution, world.tick)
    for cell, tile in enumerate(world.tiles):
        if tile.water:
            continue
        # Deep woodland holds soil moisture between rainfall events.
        retained = (.16 + .41*tile.cover) if not weather.dry else (.10 + .28*tile.cover)
        if fixed:
            retained = .22 if tile.cover < .34 else .78 if tile.cover < .46 else .51 if tile.cover < .67 else .67
        elif world.ecology == c.BIOME_ECOLOGY and tile.cover < .34:
            retained *= .62
        tile.moisture = min(1., max(.02, tile.moisture + water_delta + .10*(retained - tile.moisture)))
        capacity = (.39 + .65*tile.cover + .40*tile.moisture)*forage
        increment = .10*(capacity-tile.detritus)
        tile.detritus += increment
        produced += max(0., increment)
        if world.soil is not None:
            nutrition.compost(world, cell, tile)
    if world.flows is not None:
        world.flows["canopy_litter"] += produced
    if world.carcasses:
        nutrition.decay(world)


def plant_step(world, plant, occupied, counts):
    species = plant.species
    tile = world.tile(plant.x, plant.y)
    spec = c.species_spec(species, world.founder_species)
    water = tile.moisture
    canopy = tile.cover
    fertile = world.soil is not None
    fungal = c.is_fungus(species, world.founder_species)
    soil_cell = int(plant.y)*world.width+int(plant.x)
    if fertile:
        water = min(1., water*(.82+.18*plant.genes[3]))
    if fungal:
        water *= .74 + .5*canopy
    if species == c.FOUNDER and (plant.variant == "water_storage" or
                                 world.ecology in c.COEVOLUTION_ECOLOGIES and world.has_investment(plant, "water_storage")):
        water = min(1., water*1.24)
    dormant = fertile and water < .23 and plant.energy < .44
    capacity = .51 + .49*min(1., water*1.36)
    studio = world.ecology == c.STUDIO_ECOLOGY
    if studio:
        capacity = min(1., capacity*plant.genes[c.BODY_SIZE])
    growth = .28*plant.energy*(1.-plant.energy/capacity)*plant.genes[5]
    if fungal and world.has_investment(plant, "saprotrophy"):
        growth *= 1.22
    if world.ecology in c.FIELD_ECOLOGIES and species in ("grass", "glowcap"):
        growth *= c.ability_strength(species, world.ecology)
    if species == c.FOUNDER and world.snow_at(plant.x, plant.y):
        insulated = (plant.variant == "insulation" or
                     world.ecology in c.COEVOLUTION_ECOLOGIES and world.has_investment(plant, "insulation"))
        growth *= .84 if insulated else .64
    if dormant:
        growth = min(0., growth)
    if fungal and growth > 0:
        if fertile:
            growth = min(growth, .68*tile.detritus)
            consumed = growth/.68
            tile.detritus -= consumed
            world.soil[soil_cell] += consumed-growth
            if world.flows is not None:
                world.flows["fungal_litter_uptake"] += consumed
                world.flows["fungal_mineral_release"] += consumed-growth
        else:
            growth = min(growth, .32*tile.detritus)
            tile.detritus -= .28*growth
    elif fertile and growth > 0:
        growth = min(growth, world.soil[soil_cell]/.24)
        uptake = .24*growth
        world.soil[soil_cell] -= uptake
        tile.moisture = max(.02, tile.moisture-.09*growth)
        if world.flows is not None:
            world.flows["plant_soil_uptake"] += uptake
    if world.flows is not None and growth > 0:
        world.flows[f"growth_{species}"] += growth
    upkeep = (.12 if dormant else .32)*spec.maintenance*plant.genes[1]
    if studio:
        upkeep *= .8+.2*plant.genes[c.BODY_SIZE]+.15*max(0., plant.genes[c.DEFENSE]-1.)
    if world.ecology in c.COEVOLUTION_ECOLOGIES and not dormant:
        defense = .003*plant.genes[5] if species == "thorn" else .06*nutrition.fungal_defense(plant) if fungal else 0.
        upkeep += defense
        if world.flows is not None and defense:
            world.flows[f"plant_defense_{species}"] += defense
    plant.energy = min(1., plant.energy + growth - upkeep)
    cell = (species, int(plant.x), int(plant.y))
    if plant.energy <= .045 or plant.age >= spec.lifespan:
        occupied.remove(cell)
        counts[species] -= 1
        world.kill(plant, "depletion" if plant.energy <= .045 else "aging")
        return
    plant.action = "DORMANT" if dormant else "DECOMPOSE" if fungal else "GROW"
    if dormant:
        return
    if plant.fruit is not None and plant.age >= spec.maturity:
        nutrition.new_fruit(world, plant)
    patch_capacity = c.CARRYING_CAPACITIES[species]
    if studio:
        patch_capacity *= .44
    if (plant.age < spec.maturity or plant.energy < .63*spec.reproduction*plant.genes[4]
            or world.life.random() >= .47*density_factor(counts[species], patch_capacity, world.rules.density_power)):
        return
    wx, wy = world.weather.wind if fungal else (0, 0)
    span = max(1, round(2*plant.genes[0])) if fertile else 2
    x, y = cell[1]+wx+world.life.randint(-span, span), cell[2]+wy+world.life.randint(-span, span)
    child_cell = (species, x, y)
    if child_cell not in occupied and world.habitat(species, x, y):
        investment = .17*plant.genes[4] if fertile else .17
        plant.energy -= investment
        plant.action = "RECRUIT"
        child = world.spawn(species, x+.5, y+.5, plant)
        child.energy = investment if fertile else .40
        if fertile and world.flows is not None:
            world.flows["local_seed_investment"] += investment
        occupied.add(child_cell)
        counts[species] += 1


def disperse_seed(world, animal, occupied, counts):
    seed = animal.seed
    if seed is None or seed.ready > world.tick:
        return
    x, y = int(animal.x), int(animal.y)
    cell = (seed.species, x, y)
    viable = (world.tick < seed.expires and math.hypot(animal.x-seed.x, animal.y-seed.y) >= 3.
              and cell not in occupied and world.habitat(seed.species, x, y))
    if not viable and world.tick < seed.expires:
        return
    animal.seed = None
    if world.flows is not None:
        world.flows["seed_attempts" if viable else "seed_expired"] += 1
    if viable and world.life.random() < seed_establishment(world, seed, x, y, occupied, counts):
        child = world.spawn(seed.species, x+.5, y+.5, seed)
        child.energy = seed.stock
        occupied.add(cell)
        counts[seed.species] += 1
        world.emit("seed_dispersal", animal, parent=seed.id, target=child.id, plant=seed.species,
                   x=child.x, y=child.y, material=round(seed.stock, 6))
        if world.flows is not None:
            world.flows["seed_germinated"] += seed.stock
    else:
        world.tile(animal.x, animal.y).detritus += seed.stock
        if world.flows is not None:
            world.flows["seed_to_litter"] += seed.stock


def seed_establishment(world, seed, x, y, occupied, counts):
    if world.ecology in c.COEVOLUTION_ECOLOGIES:
        neighbors = sum((seed.species, x+dx, y+dy) in occupied
                        for dy in range(-2, 3) for dx in range(-2, 3))
        return density_factor(neighbors, 4., 3)
    return density_factor(counts[seed.species], c.CARRYING_CAPACITIES[seed.species], world.rules.density_power)


def sense_radius(species, ecology, gene):
    reach = FOOD_WEB_HUNT_REACH if ecology in c.FOOD_WEB_ECOLOGIES and species in PREDATORS else 5.2
    if ecology in c.BEHAVIOR_ECOLOGIES and species == "wolf":
        reach = 19.
    if (ecology in c.TRACKING_ECOLOGIES and species == "boar"
            or ecology in c.REFUGE_ECOLOGIES and species == "beetle"):
        reach = 8.
    if ecology in c.HUNTING_ECOLOGIES and species == "beetle":
        reach = 11.
    return reach*gene


def pursuit_score(world, animal, prey, squared, availability):
    # Travel and strikes both consume energy. Treat full-size prey and a long approach
    # as a commitment even when they are plainly visible.
    gap = math.sqrt(squared)
    strikes = max(1., prey.health/world.rules.strike_damage)
    risky = prey.species == "boar"
    travel_cost = gap*(.009 if risky else .006)
    strike_cost = strikes*(world.rules.attack_energy + (.035 if risky else .006))
    value = (.29 + .64*prey.energy) * (.55 + .45*availability)
    return (.025 + travel_cost + strike_cost)/value


def affordable_hunt(world, animal, prey, carcass, food, upkeep):
    """Estimate near-term returns using the same local contacts as the food selector."""
    reach = DRAKE_STRIKE_RANGE if animal.species == "drake" else c.FEED_RANGE
    gap = distance(animal, prey)
    speed = world.movement_speed(animal)
    approach = math.ceil(max(0., gap-reach)/speed)
    strikes = max(1, math.ceil(prey.health/world.rules.strike_damage))
    duration = max(1, approach + 1 + (strikes-1)*world.rules.attack_interval)
    cost = duration*upkeep + strikes*world.rules.attack_energy
    mind = animal.mind
    success = .85 - .35*mind.fatigue
    for key, factor in (("hunt", 1.15), ("failed hunt", .70)):
        point = mind.recalled(key, world.tick, animal.genes[2])
        if point and math.hypot(prey.x-point[0], prey.y-point[1]) < 3.:
            success *= factor
    gain = min(1., nutrition.edible_mass(prey)*nutrition.efficiency(animal, nutrition.MEAT))*success
    if animal.energy <= cost and (approach or animal.energy <= world.rules.attack_energy):
        return False

    alternative = 0.
    if carcass:
        cell, x, y = carcass
        travel = math.ceil(max(0., math.hypot(x-animal.x, y-animal.y)-c.FEED_RANGE)/speed)
        meal = nutrition.serving(animal, nutrition.CARRION, min(.24, world.carcasses[cell]))
        alternative = max(0., meal*nutrition.efficiency(animal, nutrition.CARRION)/(travel+1)-upkeep)
    if food and distance(animal, food) <= c.FEED_RANGE:
        digestibility = nutrition.efficiencies(animal)
        resource = nutrition.plant_resource(world, digestibility, food)
        stock = food.fruit if resource in (nutrition.FRUIT, nutrition.SEEDS) else food.energy*world.rules.graze_fraction
        meal = min(.20, stock)*digestibility[resource]*nutrition.plant_quality(world, food, resource)
        alternative = max(alternative, meal-upkeep)
    # A hungry animal with no profitable fallback can try a marginal target.
    tolerance = upkeep if not alternative and animal.energy < .45 else 0.
    return (gain-cost+tolerance)/duration >= alternative


def select_contact(world, animal, near, counts, previous_target=None):
    species = animal.species
    food_web = world.ecology in c.FOOD_WEB_ECOLOGIES
    tracking = world.ecology in c.TRACKING_ECOLOGIES
    refuges = world.ecology in c.REFUGE_ECOLOGIES
    hunting = world.ecology in c.HUNTING_ECOLOGIES
    burrows = world.ecology in c.BURROW_ECOLOGIES
    paced = world.ecology in c.PURSUIT_ECOLOGIES
    choose_land_food = tracking and species == "boar" or refuges and species == "beetle"
    patches, prey, threats = PATCH_DIETS[species], HUNTER_DIETS[species], DANGERS[species]
    if hunting and species == "drake" and animal.energy < .52:
        prey = (*prey, "slime")
    elif hunting and species == "slime":
        threats = threats | {"drake"}
    if species == c.FOUNDER and world.founder_species:
        patches = c.FOUNDER_SPECIES[world.founder_species].spec.diet
    rooted_founder = c.is_patch(c.FOUNDER, world.founder_species)
    if rooted_founder:
        prey = tuple(key for key in prey if key != c.FOUNDER)
        if species in ("boar", "beetle"):
            patches = (*patches, c.FOUNDER)
    digestion = nutrition.efficiencies(animal) if animal.digestion is not None else None
    if digestion is not None:
        patches = (*c.PATCHES, c.FOUNDER) if rooted_founder else c.PATCHES
    reach = sense_radius(species, world.ecology, animal.genes[2])
    if animal.mind:
        _, light = field_behavior.daylight(world.tick)
        reach *= field_behavior.perception(species, animal.mind.fatigue, animal.action == "SLEEP", light,
                                           world.weather.rain or world.weather.snow,
                                           world.night_vision(animal))
    reach_sq = reach*reach
    seeking_prey = (not animal.satiety and animal.energy < hunt_threshold(world, animal)
                    and (digestion is None or digestion[nutrition.MEAT] > 0.))
    hunting_metrics = world.flows if seeking_prey and species in PREDATORS else None
    wolf_scan = hunting_metrics is not None and species == "wolf" and animal.age >= world.maturity(species)
    visible_prey = False
    food = target = danger = None
    best_food = best_target = best_danger = math.inf
    risk = world.behavior(animal).get("risk")
    danger_range = min(1.45*animal.genes[2], 1.9)
    danger_range *= 1.55 if risk == "cautious" else .60 if risk == "bold" else 1.
    if animal.mind:
        danger_range *= (.65 if animal.action == "SLEEP" else 1.)*(1.-.20*animal.mind.fatigue)
    density = 0
    failed = animal.mind.recalled("failed hunt", world.tick, animal.genes[2]) if animal.mind and seeking_prey else None
    prey_odds = {}
    for other in near:
        if other is animal or other.id not in world.entities:
            continue
        key = other.species
        if key != species and key not in patches and key not in threats and not (seeking_prey and key in prey):
            continue
        dx, dy = other.x-animal.x, other.y-animal.y
        squared = dx*dx + dy*dy
        if key == species:
            density += squared < 10.24
        elif key in patches and squared < reach_sq and other.energy > .13:
            resource = nutrition.plant_resource(world, digestion, other) if digestion else None
            digestibility = digestion[resource] if digestion else 1.
            if digestion and world.ecology == c.STUDIO_ECOLOGY:
                digestibility *= nutrition.plant_quality(world, other, resource)
            if not digestibility:
                continue
            score = squared/(.12 + digestibility*other.energy)**2
            if tracking and species == "boar" and key == "thorn":
                score *= 1.6
            if refuges and species == "beetle" and world.tile(other.x, other.y).cover > .66:
                score *= .55
            if score < best_food and (not choose_land_food or world.land_route(animal.x, animal.y, other.x, other.y)):
                best_food, food = score, other
        elif key in prey and seeking_prey and squared < reach_sq:
            if world.ecology == c.ENERGY_HUNT_ECOLOGY and previous_target and other.id != previous_target:
                continue
            cover = world.tile(other.x, other.y).cover
            if hunting and species == "drake" and key == "slime" and cover >= .46:
                continue
            if (burrows and species == "drake" and key == "basilisk"
                    and other.health > .62 and animal.energy > .30):
                continue
            visibility = world.effects(other).visibility
            if cover > .66:
                if burrows and other.action == "BURROW":
                    continue
                visibility *= world.rules.prey_shelter
                if refuges and species == "drake" and key in ("beetle", "basilisk"):
                    if hunting:
                        continue
                    visibility *= .35
            if other.action == "HIDE":
                visibility *= .45 if hunting and key == "beetle" else .76
            if other.mind and other.action == "SLEEP":
                visibility *= 1.18
            if squared < (reach*visibility)**2:
                if wolf_scan:
                    visible_prey = True
                if key not in prey_odds:
                    prey_odds[key] = prey_availability(counts[key], carrying_capacity(world, key), food_web)
                availability = prey_odds[key]
                score = (pursuit_score(world, animal, other, squared, availability) if paced
                         else (squared+.8)/max(.01, availability))
                if food_web and key in PREDATORS:
                    score *= 2
                if animal.mind:
                    score *= .62+.38*other.health
                    if species == "drake":
                        score /= .72+.38*other.energy
                    elif species == "basilisk" and other.venom > .02:
                        score *= .72
                    if failed and (other.x-failed[0])**2+(other.y-failed[1])**2 < 9.:
                        score *= 1.55
                if tracking and other.id == previous_target:
                    score = .63*score if animal.digestion else -1
                if score < best_target:
                    if not tracking or world.land_route(animal.x, animal.y, other.x, other.y):
                        best_target, target = score, other
                    elif hunting_metrics is not None:
                        hunting_metrics[f"hunt:{species}:route_rejections"] += 1
        elif key in threats and not other.satiety and other.energy < hunt_threshold(world, other):
            pursuing = hunting and species in ("boar", "beetle") and other.target == animal.id
            if (paced and pursuing and other.action == "APPROACH"
                    and world.tile(other.x, other.y).cover >= .55):
                # An approaching animal in cover has not exposed itself with a rush.
                pursuing = False
            alert = 3.2*animal.genes[2] if pursuing else danger_range
            if squared < alert**2 and squared < best_danger:
                best_danger, danger = squared, other
    if wolf_scan:
        hunting_metrics["hunt:wolf:adult_hungry_scans"] += 1
        hunting_metrics["hunt:wolf:adult_visible_scans"] += visible_prey
        hunting_metrics["hunt:wolf:adult_reachable_scans"] += target is not None
    return food, target, danger, density


def prey_track(world, animal, near):
    """Find a recent reachable prey track without turning it into a hunt target."""
    foods = HUNTER_DIETS[animal.species]
    if animal.species == "drake" and animal.energy < .52:
        foods = (*foods, "slime")
    reach = 1.5*sense_radius(animal.species, world.ecology, animal.genes[2])
    best, distance_limit = None, reach
    blocked, blocked_distance = None, reach
    for prey in near:
        if (prey.species not in foods or prey.id not in world.entities or prey.action == "BURROW"
                or not prey.mind or not prey.mind.motion):
            continue
        dx, dy, tick = prey.mind.motion
        if world.tick-tick > field_behavior.MEMORY_LIFETIME["trail"]:
            continue
        x, y = prey.x-dx, prey.y-dy
        gap = math.hypot(x-animal.x, y-animal.y)
        if 1. < gap < distance_limit:
            if world.land_route(animal.x, animal.y, x, y):
                best, distance_limit = (x, y), gap
            elif gap < blocked_distance:
                blocked, blocked_distance = (x, y), gap
    if best is None and blocked is not None and world.ecology in c.DETOUR_SEARCH_ECOLOGIES:
        # Reserve enough energy for feeding after reaching the other bank.
        steps = min(80, int(max(0., animal.energy-.08)/.007))
        return world.land_detour(animal.x, animal.y, *blocked, steps)
    return best


def hunt_threshold(world, animal):
    if world.ecology == c.STUDIO_ECOLOGY:
        return min(.90, world.rules.hunt_threshold+.28*(animal.genes[c.AGGRESSION]-1.))
    return world.rules.hunt_threshold


def patrol(world, animal, previous_destination, near=()):
    guided = world.ecology in c.SEARCH_ECOLOGIES and animal.species in PREDATORS
    habitat_search = world.ecology in c.HABITAT_SEARCH_ECOLOGIES and animal.species == "wolf"
    searching = (world.ecology in c.STABILIZATION_ECOLOGIES and animal.species == "wolf"
                 and animal.energy < (.68 if habitat_search else .52))
    continue_route = previous_destination and (animal.action == "PATROL" or guided and animal.action == "RECOVER")
    detouring = world.ecology in c.DETOUR_SEARCH_ECOLOGIES
    near_end = (not detouring or not continue_route
                or math.dist((animal.x, animal.y), previous_destination) <= world.movement_speed(animal))
    if (world.ecology in c.TRAIL_SEARCH_ECOLOGIES and animal.species in ("wolf", "drake")
            and animal.energy < .70 and near_end):
        track = prey_track(world, animal, near)
        if track is not None:
            animal.action = "PATROL"
            world._move(animal, *track)
            return
    if continue_route:
        x, y = previous_destination
        dx, dy = x-animal.x, y-animal.y
        if math.hypot(dx, dy) > world.movement_speed(animal) and world.land_route(animal.x, animal.y, x, y):
            animal.action = "PATROL"
            world._move(animal, x, y)
            return
        bearing = math.atan2(dy, dx) + world.life.uniform(-.55, .55)
    elif searching and animal.mind.motion and world.tick-animal.mind.motion[2] <= c.BEHAVIOR_DAY_TICKS:
        dx, dy, _ = animal.mind.motion
        bearing = math.atan2(dy, dx) + world.life.uniform(-.55, .55)
    else:
        bearing = world.life.uniform(-math.pi, math.pi)
    animal.action = "PATROL"
    # Carry a heading across multiple ticks. Change course before reaching water or the map edge.
    strides = (8, 4) if world.ecology == c.STUDIO_ECOLOGY else (14, 7)
    def routes():
        for turn in (0, .8, -.8, 1.6, -1.6, math.pi):
            dx, dy = math.cos(bearing+turn), math.sin(bearing+turn)
            for stride in strides:
                x, y = animal.x+stride*dx, animal.y+stride*dy
                if world.land_route(animal.x, animal.y, x, y):
                    yield x, y, turn

    candidates = routes()
    if guided:
        preferred = .42 if searching and habitat_search else field_behavior.PROFILE[animal.species][1]
        def quality(route):
            x, y, turn = route
            tile = world.tile(x, y)
            if world.ecology in c.WOLF_PATROL_ECOLOGIES and animal.species == "wolf":
                # Without a fresh trail, cover more ground before resampling habitat.
                return (.25*tile.moisture - .25*abs(tile.cover-preferred)
                        + .50*math.cos(turn) + .012*math.hypot(x-animal.x, y-animal.y))
            if searching and habitat_search:
                # Sample a shoreline gradient at reachable endpoints. The cue
                # levels off by the bank so wolves can patrol along the corridor.
                shore = world.water_target[int(x), int(y)]
                inland = max(0., math.hypot(x-shore[0], y-shore[1])-6.)
                return tile.moisture - abs(tile.cover-preferred) - .07*inland + .18*math.cos(turn)
            score = tile.moisture - .5*abs(tile.cover-preferred) + .18*math.cos(turn)
            if searching:
                score += .03*math.hypot(x-animal.x, y-animal.y)
            return score
        destination = max(candidates, key=quality, default=None)
    else:
        destination = next(candidates, None)
    if destination:
        world._move(animal, *destination[:2])
    else:
        animal.action = "REST"


PURSUIT_ACTIONS = ("HUNT", "STALK", "ATTACK", "AMBUSH", "LUNGE", "INTERCEPT", "APPROACH", "TRACK")
DRAKE_STRIKE_RANGE = 1.16


def pursuit_deadline(world, animal, prey):
    chase_ticks = round(13*animal.genes[5])
    if world.ecology in c.STABILIZATION_ECOLOGIES and animal.species == "wolf":
        # A distant contact spends part of the hunt walking into sprint range.
        # Charge that time once. Fatigue and lost contact can still end the hunt.
        gap = max(0., distance(animal, prey)-WOLF_APPROACH_RANGE)
        chase_ticks += min(chase_ticks, math.ceil(gap/world.movement_speed(animal)))
    return world.tick+chase_ticks


def lunge_reaches(world, animal, prey, gap, strike_range):
    _, _, stride = field_behavior.steer(animal, world.tick, prey.x-animal.x, prey.y-animal.y,
                                         world.movement_speed(animal))
    return gap <= stride + strike_range


def consume_litter(world, animal, tile, yield_energy, preferred_cover):
    suitability = .53 + .47*(1.-abs(tile.cover-preferred_cover))
    portion = min(.15, tile.detritus)
    if animal.digestion is not None:
        resource = nutrition.litter_food(animal)
        portion *= suitability
        if nutrition.efficiency(animal, resource) <= 0.:
            return
        tile.detritus -= portion
        nutrition.transfer(world, animal, resource, portion, nutrition.FOODS[resource])
        animal.mind.remember("food", animal.x, animal.y, world.tick)
        if world.flows is not None:
            world.flows["animal_detritus"] += portion
        return
    tile.detritus -= portion
    animal.energy = min(1., animal.energy + portion/.15 * yield_energy * suitability)
    if world.flows is not None:
        world.flows["animal_detritus"] += portion
    if animal.mind:
        animal.mind.remember("food", animal.x, animal.y, world.tick)


ANIMAL_REPRODUCTION_COST = .25
REPRODUCTIVE_GATES = ("maturity", "cooldown", "energy", "hydration", "health",
                      "territory", "fatigue", "satiety", "parent_reserve")


def territorial_rival(world, animal, near, hunting):
    if hunting and animal.species == "drake" and animal.age >= world.maturity("drake"):
        reach = 11.*(.85+.15*animal.genes[5] if animal.mind else 1.)
        return next((peer for peer in near if peer.species == "drake" and peer is not animal
                     and peer.id in world.entities and peer.age >= world.maturity("drake")
                     and distance(animal, peer) < reach), None)
    return None


def reproductive_blocks(world, animal, threshold, rival, predator):
    needs_reserve = predator and world.ecology == c.NUTRITION_ECOLOGY
    return ((animal.age < world.maturity(animal.species)) | (bool(animal.reproductive_cooldown) << 1)
            | ((animal.energy <= threshold) << 2) | ((animal.hydration < .50) << 3)
            | ((animal.health <= .42) << 4) | ((rival is not None) << 5)
            | ((animal.mind is not None and animal.mind.fatigue >= .83) << 6)
            | ((predator and not needs_reserve and not animal.satiety) << 7)
            | ((needs_reserve and animal.energy-ANIMAL_REPRODUCTION_COST < threshold) << 8))


def animal_step(world, animal, near, counts, occupied):
    species = animal.species
    mind = animal.mind
    profile = c.FOUNDER_SPECIES.get(world.founder_species) if species == c.FOUNDER else None
    spec = profile.spec if profile else c.SPECIES[species]
    effects = world.effects(animal)
    tile = world.tile(animal.x, animal.y)
    weather = world.weather
    predator = species in PREDATORS
    food_web = world.ecology in c.FOOD_WEB_ECOLOGIES
    tracking = world.ecology in c.TRACKING_ECOLOGIES
    refuges = world.ecology in c.REFUGE_ECOLOGIES
    hunting = world.ecology in c.HUNTING_ECOLOGIES
    burrows = world.ecology in c.BURROW_ECOLOGIES
    paced = world.ecology in c.PURSUIT_ECOLOGIES and predator
    energy_hunt = predator and world.ecology == c.ENERGY_HUNT_ECOLOGY
    shelter_forager = refuges and species == "beetle"
    upkeep_scale = (world.rules.predator_upkeep if food_web else .54) if predator else .58
    upkeep = spec.maintenance*animal.genes[1]*effects.upkeep*upkeep_scale
    studio = world.ecology == c.STUDIO_ECOLOGY
    if studio:
        upkeep *= .65+.35*animal.genes[c.BODY_SIZE]+.20*max(0., animal.genes[c.DEFENSE]-1.)
    behavior = world.behavior(animal)
    movement = behavior.get("range")
    upkeep *= 1.16 if movement == "roam" else .88 if movement == "shelter" else 1.
    if animal.digestion is not None:
        upkeep *= nutrition.maintenance(animal)
    phase = None
    if mind:
        phase, _ = field_behavior.daylight(world.tick)
        upkeep *= field_behavior.physiology(animal, weather, world.snow_at(animal.x, animal.y),
                                           world.tick if paced else None,
                                           sustained_walk=paced and world.ecology in c.SEARCH_ECOLOGIES
                                           and animal.action == "PATROL")
        if world.flows is not None:
            world.flows["behavior_upkeep"] += upkeep
            world.flows["fatigue_sum"] += mind.fatigue
            world.flows["behavior_ticks"] += 1
            world.flows["sleep_ticks"] += animal.action == "SLEEP"
            world.flows[f"sleep:{species}:{phase}:ticks"] += 1
            world.flows[f"sleep:{species}:{phase}:occupied"] += animal.action == "SLEEP"
    swimming = tile.water and world.can_swim(animal)
    previous_destination = animal.destination
    thirst = c.BASE_DEHYDRATION*animal.genes[3]*effects.water*(1.06 if weather.dry else .58)
    if weather.season == "Summer" or world.ecology in c.BIOME_ECOLOGIES and tile.cover < .34:
        thirst *= effects.summer_water
    animal.energy -= upkeep
    if predator and world.flows is not None:
        world.flows[f"budget:{species}:upkeep"] += upkeep
    animal.hydration = min(1., animal.hydration-thirst+(.012 if weather.rain else 0.))
    if swimming:
        animal.hydration = 1.
    animal.health -= animal.venom
    animal.venom *= .43
    animal.combat_cooldown = max(0, animal.combat_cooldown-1)
    animal.reproductive_cooldown = max(0, animal.reproductive_cooldown-1)
    animal.satiety = max(0, animal.satiety-1)
    previous_target = animal.target
    previous_action = animal.action
    pursuit = previous_target if tracking and previous_action in PURSUIT_ACTIONS else None
    if paced and pursuit not in world.entities:
        pursuit = None
    animal.target = animal.destination = None
    if animal.danger and animal.danger[2] <= world.tick:
        animal.danger = None
    if animal.health <= 0 or animal.hydration <= 0 or animal.energy <= 0 or animal.age >= world.lifespan(species):
        cause = ("injury" if animal.health <= 0 else "dehydration" if animal.hydration <= 0
                 else "starvation" if animal.energy <= 0 else "aging")
        counts[species] -= 1
        world.kill(animal, cause)
        return

    threshold = .73*spec.reproduction*animal.genes[4]
    predator_reproduction = food_web and predator
    flows = world.flows
    if flows is not None:
        rival = territorial_rival(world, animal, near, hunting)
        blocks = reproductive_blocks(world, animal, threshold, rival, predator_reproduction)
        repro = f"repro:{species}:"
        flows[f"{repro}before:{blocks}"] += 1

    if swimming:
        shore = previous_destination or min(world.shore, key=lambda p: (p[0]-animal.x)**2+(p[1]-animal.y)**2)
        animal.action = "SWIM"
        world._move(animal, *shore)
        return

    food, prey, threat, density = select_contact(world, animal, near, counts, pursuit)
    if mind and species in ("wolf", "boar"):
        group = [other for other in near if other.species == species and other is not animal
                 and other.id in world.entities and distance(animal, other) <= 6*animal.genes[2]]
        mind.group = min((other.id for other in group), default=None)
        if mind.group is not None:
            mind.group = min(mind.group, animal.id)
        if threat is None:
            warning = next((other for other in group if other.action in ("FLEE", "BOLT") and other.target
                            and distance(animal, other) <= 3.5), None)
            if warning:
                possible = world.entities.get(warning.target)
                if possible and distance(animal, possible) <= 5.:
                    threat = possible
    if threat and animal.hydration > .30:
        if mind:
            mind.remember("danger", threat.x, threat.y, world.tick)
            if previous_action == "SLEEP":
                world.emit("wake", animal, reason="danger", target=threat.id)
            if species == "boar" and animal.health > .65 and animal.energy > .65 and distance(animal, threat) < 1.35:
                guarding = any(peer.parent == animal.id and peer.age < world.maturity(species)
                               and distance(animal, peer) < 2.3 for peer in near if peer.id in world.entities)
                if guarding:
                    animal.action, animal.target = "DEFEND", threat.id
                    animal.energy -= .025
                    threat.health -= .55*c.ability_strength(species, world.ecology)*animal.genes[5]
                    world.emit("defend", animal, target=threat.id)
                    return
        if burrows and shelter_forager and tile.cover > .66 and animal.energy > .25:
            animal.action = "BURROW"
            if mind:
                mind.home = (animal.x, animal.y)
            if animal.energy < .60 and tile.detritus > .13:
                yield_energy, preferred_cover = HABITAT_FOOD[species]
                consume_litter(world, animal, tile, yield_energy*.38, preferred_cover)
                if animal.digestion is None:
                    world.emit("feed", animal, food="litter fungi")
            return
        if mind and species == "beetle" and distance(animal, threat) < .8:
            animal.action, animal.target = "BRACE", threat.id
            return
        if hunting and shelter_forager and tile.cover > .66 and animal.energy > .35:
            animal.action = "HIDE"
            return
        animal.action, animal.target = "FLEE", threat.id
        if hunting and species == "boar" and previous_action not in ("BOLT", "FLEE"):
            animal.action = "BOLT"
            animal.energy -= .006
        x, y = 2*animal.x-threat.x, 2*animal.y-threat.y
        if shelter_forager:
            nearby = [(animal.x+dx, animal.y+dy) for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))]
            cover = world.tile(animal.x, animal.y).cover
            safe = [(tx, ty) for tx, ty in nearby
                    if world.walkable(tx, ty) and world.tile(tx, ty).cover > max(.66, cover)
                    and math.hypot(tx-threat.x, ty-threat.y) > distance(animal, threat)]
            x, y = max(safe, key=lambda point: world.tile(*point).cover, default=(x, y))
        world._move(animal, x, y)
        return
    if animal.hydration < .64 or refuges and tile.moisture <= .32:
        shore = world.water_target[int(animal.x), int(animal.y)]
        shore_distance = math.hypot(animal.x-shore[0], animal.y-shore[1])
        if animal.hydration < .64 and (tile.moisture > .32 or shore_distance <= c.WATER_RANGE):
            animal.action = "DRINK"
            if tile.moisture > .32:
                tile.moisture -= .027
                animal.hydration = min(1., animal.hydration+.32)
            else:
                animal.hydration = 1.
            if mind:
                mind.remember("water", animal.x, animal.y, world.tick)
            return
        water_threshold = .37
        water_reach = 20.*animal.genes[2] if mind else math.inf
        if refuges:
            travel = max(0., min(shore_distance, water_reach)-c.WATER_RANGE)/world.movement_speed(animal)
            water_threshold += travel*thirst
        if animal.hydration < water_threshold:
            animal.action = "WATER"
            known = mind.recalled("water", world.tick, animal.genes[2]) if mind else None
            hazard = mind.recalled("danger", world.tick) if mind else animal.danger
            if known and (not hazard or math.dist(known[:2], hazard[:2]) >= 3.) and (
                    math.dist((animal.x, animal.y), known[:2]) <= min(18., shore_distance+4.)
                    and world.land_route(animal.x, animal.y, *known[:2])):
                shore = known[:2]
            elif mind and shore_distance > water_reach:
                waypoint = previous_destination if previous_action == "SEARCH_WATER" else None
                if (not waypoint or math.dist((animal.x, animal.y), waypoint) < 1.
                        or not world.land_route(animal.x, animal.y, *waypoint)):
                    waypoint = field_behavior.damp_waypoint(world, animal)
                if waypoint:
                    animal.action = "SEARCH_WATER"
                    world._move(animal, *waypoint)
                else:
                    patrol(world, animal, previous_destination)
                return
            if hazard and math.hypot(shore[0]-hazard[0], shore[1]-hazard[1]) < 2:
                candidates = world.shore if not mind else [p for p in world.shore
                                                           if math.dist((animal.x, animal.y), p) <= water_reach]
                shore = min(candidates, key=lambda p: math.hypot(animal.x-p[0], animal.y-p[1])
                            + 6*(math.hypot(p[0]-hazard[0], p[1]-hazard[1]) < 2), default=shore)
                animal.action = "AVOID_SHORE"
            world._move(animal, *shore)
            return
    if mind:
        trail = mind.recalled("trail", world.tick, animal.genes[2])
        if (species == "wolf" and pursuit and prey is None and pursuit in world.entities
                and mind.commitment > world.tick and mind.fatigue <= .93 and trail
                and math.dist((animal.x, animal.y), trail[:2]) > .75
                and world.land_route(animal.x, animal.y, *trail[:2])):
            animal.action, animal.target = "TRACK", pursuit
            world._move(animal, *trail[:2])
            return
        striking_range = DRAKE_STRIKE_RANGE if species == "drake" else c.FEED_RANGE
        gap = distance(animal, prey) if paced and prey is not None else math.inf
        can_strike = gap <= striking_range and not animal.combat_cooldown
        expired = pursuit and (prey is None or mind.commitment <= world.tick or mind.fatigue > .93 and not can_strike)
        if expired and pursuit in world.entities:
            mind.remember("failed hunt", animal.x, animal.y, world.tick)
            animal.action = "ABANDON"
            animal.energy -= .006
            reason = "exhausted" if mind.fatigue > .93 else "lost contact" if prey is None else "time limit"
            world.emit("abandon", animal, target=pursuit, target_species=world.entities[pursuit].species,
                       reason=reason, x=animal.x, y=animal.y)
            return
        if paced and not energy_hunt and not pursuit and mind.fatigue > .62 and animal.energy > .22 and (
                prey is None or distance(animal, prey) > 3.):
            if world.ecology in c.SEARCH_ECOLOGIES and previous_action in ("PATROL", "RECOVER"):
                animal.destination = previous_destination
            animal.action = "RECOVER"
            return
        if not pursuit and field_behavior.choose_rest(world, animal, tile, phase, behavior, previous_action):
            if flows is not None:
                flows[f"{repro}rest:{animal.action}:{blocks}"] += 1
            if animal.action == "WAKE":
                world.emit("wake", animal, reason="needs or recovered")
            return
    habitat_capacity = carrying_capacity(world, species)*(.76+.36*tile.moisture)
    pressure = density_factor(counts[species]+2*density, habitat_capacity, world.rules.density_power)
    if flows is None:
        rival = territorial_rival(world, animal, near, hunting)
        blocks = reproductive_blocks(world, animal, threshold, rival, predator_reproduction)
    else:
        flows[f"{repro}reached:{blocks}"] += 1
    if not blocks and world.life.random() < .28*pressure/world.rules.generation_scale:
        if flows is not None:
            flows[f"{repro}birth"] += 1
        animal.action = "REPRODUCE"
        animal.energy -= ANIMAL_REPRODUCTION_COST*(animal.genes[4] if studio else 1.)
        animal.reproductive_cooldown = round(5*world.rules.generation_scale)
        world.spawn(species, *world.nursery(animal), animal)
        counts[species] += 1
        return
    if animal.digestion is not None and animal.energy < .78 and not pursuit:
        if (world.ecology in c.COEVOLUTION_ECOLOGIES and species == "beetle" and not animal.combat_cooldown
                and nutrition.efficiency(animal, nutrition.MEAT) >= .22):
            host = next((other for other in near if other.species == "boar" and other.id in world.entities
                         and other.energy > .30 and other.health > .35 and distance(animal, other) <= .65), None)
            if host:
                nutrition.parasite_feed(world, animal, host)
                return
        carcass = nutrition.find_carrion(world, animal)
        if energy_hunt and prey and not affordable_hunt(world, animal, prey, carcass, food, upkeep):
            if flows is not None:
                flows[f"hunt:{species}:commitment_rejected"] += 1
            prey = None
        if carcass and (prey is None or not energy_hunt and distance(animal, prey) > 2.2):
            cell, x, y = carcass
            animal.action = "SCAVENGE"
            world._move(animal, x, y)
            if math.hypot(animal.x-x, animal.y-y) <= c.FEED_RANGE:
                nutrition.scavenge(world, animal, cell)
            return
        if not energy_hunt and food and prey and distance(animal, food) <= c.FEED_RANGE and distance(animal, prey) > 2.2:
            prey = None
    if energy_hunt and not pursuit and not prey and mind.fatigue > .62 and animal.energy > .22 and not food:
        if previous_action in ("PATROL", "RECOVER"):
            animal.destination = previous_destination
        animal.action = "RECOVER"
        return
    if prey and (food_web or not animal.combat_cooldown):
        availability = prey_availability(counts[prey.species], carrying_capacity(world, prey.species), food_web)
        # The local scan has already found an exposed, reachable target. At
        # sprint range, a wolf can act on that contact before it disappears.
        close_opportunity = (world.ecology == c.PREY_ACCESS_ECOLOGY and species == "wolf"
                             and distance(animal, prey) <= WOLF_APPROACH_RANGE)
        if prey.id == pursuit or close_opportunity or world.life.random() < availability:
            if previous_action not in PURSUIT_ACTIONS or previous_target != prey.id:
                if animal.digestion and pursuit and pursuit != prey.id:
                    world.emit("switch_prey", animal, previous=pursuit, target=prey.id, target_species=prey.species)
                if flows is not None:
                    flows[f"hunt:{species}:start_distance"] += distance(animal, prey)
                    flows[f"hunt:{species}:start_fatigue"] += mind.fatigue if mind else 0.
                world.emit("hunt", animal, target=prey.id, target_species=prey.species,
                           x=animal.x, y=animal.y)
                if mind:
                    mind.commitment = pursuit_deadline(world, animal, prey)
            animal.action, animal.target = "HUNT", prey.id
            if mind and species == "wolf":
                mind.remember("trail", prey.x, prey.y, world.tick)
            gap = distance(animal, prey)
            if paced and gap > (WOLF_APPROACH_RANGE if species == "wolf" else 4.8):
                animal.action = "APPROACH"
            elif mind and species == "wolf" and not paced and not pursuit and gap > 3.:
                animal.action = "APPROACH"
            elif world.ecology in c.AMBUSH_ECOLOGIES and species == "basilisk" and tile.cover > .66:
                if gap > c.FEED_RANGE and not animal.combat_cooldown:
                    animal.action = "LUNGE"
                    if animal.energy > .12 and lunge_reaches(world, animal, prey, gap, c.FEED_RANGE):
                        animal.energy -= .009
                    else:
                        motion = prey.mind.motion if prey.mind else None
                        approaching = motion and motion[2] >= world.tick-1 and (
                            motion[0]*(prey.x-animal.x) + motion[1]*(prey.y-animal.y) < 0.)
                        if not pursuit and gap <= 3. and approaching:
                            animal.action = "AMBUSH"
                            return
                        animal.action = "APPROACH"
            elif hunting and species == "basilisk" and tile.cover > .66 and 2.2 < gap < 4.8:
                if previous_action != "AMBUSH":
                    animal.action = "AMBUSH"
                    return
                animal.action = "LUNGE"
                animal.energy -= .009
            elif hunting and species == "drake":
                animal.action = "STALK"
                if DRAKE_STRIKE_RANGE < gap:
                    if world.ecology in c.STRIKE_ECOLOGIES:
                        animal.action = "APPROACH"
                        if not animal.combat_cooldown and animal.energy > .22:
                            animal.action = "LUNGE"
                            if lunge_reaches(world, animal, prey, gap, DRAKE_STRIKE_RANGE):
                                animal.energy -= .014
                            else:
                                animal.action = "APPROACH"
                    elif gap < 4.8 and not animal.combat_cooldown and animal.energy > .22:
                        animal.action = "LUNGE"
                        animal.energy -= .014
            x, y = prey.x, prey.y
            if hunting and species == "wolf" and prey.action in ("BOLT", "FLEE") and prey.destination:
                tx, ty = prey.destination
                if paced:
                    stride = math.hypot(tx-prey.x, ty-prey.y)
                    lead = min(1., world.movement_speed(prey)/stride) if stride else 0.
                    tx, ty = prey.x + (tx-prey.x)*lead, prey.y + (ty-prey.y)*lead
                if (not paced or gap <= WOLF_APPROACH_RANGE) and gap > 1.6 and world.land_route(animal.x, animal.y, tx, ty):
                    animal.action = "INTERCEPT"
                    animal.energy -= .006
                    x, y = tx, ty
            world._move(animal, x, y)
            if not animal.combat_cooldown and distance(animal, prey) <= (
                    DRAKE_STRIKE_RANGE if species == "drake" else c.FEED_RANGE):
                world._hit(animal, prey, [other for other in near if other.id in world.entities])
                if prey.id not in world.entities:
                    counts[prey.species] -= 1
                    animal.satiety = 28 if hunting and species == "drake" and prey.species == "boar" else 18
            return
    diet = behavior.get("diet")
    rooting = tracking and species == "boar" and tile.cover >= .46 and animal.energy < .58
    fungal_cover = .51 if hunting else .66
    litter_fungi = shelter_forager and tile.cover > fungal_cover and animal.energy < .60
    can_glean = not food_web or not predator and ("detritus" in spec.diet or effects.detritus)
    if animal.digestion is not None:
        can_glean = nutrition.efficiency(animal, nutrition.litter_food(animal)) >= .30
    glean_first = can_glean and diet == "glean" and tile.detritus > .13 and animal.energy < .77
    close_food = (food and (tracking and species == "boar" or shelter_forager or
                            distance(animal, food) < (3.7 if diet == "browse" else 2.8)))
    if close_food and not glean_first and animal.energy < .78:
        animal.action, animal.target = "FORAGE", food.id
        world._move(animal, food.x, food.y)
        if distance(animal, food) <= c.FEED_RANGE:
            world._graze(animal, food)
            if profile:
                animal.action = "GRAZE" if food.species == "grass" else "BROWSE"
            if food.id not in world.entities:
                counts[food.species] -= 1
                occupied.discard((food.species, int(food.x), int(food.y)))
        return
    if (can_glean or rooting or litter_fungi) and animal.energy < .77 and tile.detritus > .13:
        yield_energy, preferred_cover = HABITAT_FOOD[species]
        if rooting:
            yield_energy *= .45
        if litter_fungi:
            yield_energy *= .38
        if profile:
            yield_energy, preferred_cover = profile.litter_yield, profile.cover
        if effects.detritus:
            yield_energy *= 1.25
        consume_litter(world, animal, tile, yield_energy, preferred_cover)
        animal.action = "ROOT" if rooting else "SCAVENGE" if litter_fungi or effects.detritus or species == "slime" else "GLEAN"
        if rooting and world.ecology in c.COEVOLUTION_ECOLOGIES:
            nutrition.turn_soil(world, animal, tile)
        if litter_fungi and animal.digestion is None:
            world.emit("feed", animal, food="litter fungi")
        elif animal.digestion is None and world.tick % 4 == animal.id % 4:
            world.emit("feed", animal, food="litter invertebrates" if rooting else "understory")
        return
    if animal.health < .95 and animal.energy > .39:
        animal.action = "HEAL" if species == "slime" else "REST"
        animal.health = min(1., animal.health + (c.ability_strength(species, world.ecology)*animal.genes[5]
                                                if species == "slime" else .028))
        if species == "slime":
            animal.energy -= .035
    elif food and animal.energy < .83:
        animal.action, animal.target = "FORAGE", food.id
        world._move(animal, food.x, food.y)
    elif mind and not rival and field_behavior.guide_idle(world, animal, near, tile, previous_action, previous_destination):
        return
    elif hunting and rival and animal.energy >= .61:
        animal.action, animal.target = "TERRITORY", rival.id
        world._move(animal, 2*animal.x-rival.x, 2*animal.y-rival.y)
    elif tracking and predator and not (refuges and species == "basilisk"
                                        and animal.energy >= .61 and animal.hydration >= .50):
        if animal.satiety or animal.energy >= hunt_threshold(world, animal):
            animal.action = "REST"
            animal.energy += .45*upkeep
        else:
            patrol(world, animal, previous_destination, near if prey is None else ())
    elif (profile or studio and not predator or world.width == c.REGIONAL_WORLD[0] and species in ("beetle", "basilisk")) and (
            animal.energy >= .61 and animal.hydration >= .50):
        # Satisfied animals save energy close to their preferred cover.
        preferred = profile.cover if profile else .70 if species == "beetle" else .84
        cover = min(.92, preferred+.20) if world.snow_at(animal.x, animal.y) else preferred
        x, y = int(animal.x), int(animal.y)
        nearby = [(x+dx+.5, y+dy+.5) for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))
                  if world.walkable(x+dx+.5, y+dy+.5)]
        best = min(nearby, key=lambda p: abs(world.tile(*p).cover-cover), default=(animal.x, animal.y))
        if abs(world.tile(*best).cover-cover)+.08 < abs(tile.cover-cover):
            animal.action = "SEEK_COVER"
            world._move(animal, *best)
        else:
            animal.action = "HIDE" if not profile and tile.cover > .66 else "REST"
            animal.energy += .45*upkeep
    else:
        if (world.width == c.REGIONAL_WORLD[0] and species in ("boar", "wolf")
                and not (tracking and animal.energy < .83)
                and not (food_web and predator and animal.energy < world.rules.hunt_threshold)):
            group = [peer for peer in near if peer.species == species and peer is not animal
                     and peer.id in world.entities and 2.4 < distance(animal, peer) < 7.]
            if group:
                animal.action = "REGROUP"
                world._move(animal, sum(peer.x for peer in group)/len(group),
                            sum(peer.y for peer in group)/len(group))
                return
        waypoint = previous_destination if food_web and animal.action == "EXPLORE" else None
        animal.action = "EXPLORE"
        if waypoint and world.walkable(*waypoint) and math.hypot(animal.x-waypoint[0], animal.y-waypoint[1]) > 1:
            start = (animal.x, animal.y)
            world._move(animal, *waypoint)
            if start == (animal.x, animal.y):
                animal.destination = None
        else:
            bearing = world.life.random()*math.tau
            stride = 3.5 if studio else 6 if food_web else 2
            world._move(animal, animal.x+stride*math.cos(bearing), animal.y+stride*math.sin(bearing))


def advance(world):
    if (world.tick-1) % RENEWAL_SPAN == 0:
        renew(world)
    ordered = list(world.entities.values())
    counts = Counter(entity.species for entity in ordered)
    founder = world.founder_species
    occupied = {(e.species, int(e.x), int(e.y)) for e in ordered if c.is_patch(e.species, founder)}
    for entity in ordered:
        entity.age += 1
        if c.is_patch(entity.species, founder):
            plant_step(world, entity, occupied, counts)
    grid = defaultdict(list)
    cell_size = 12 if world.ecology in c.FOOD_WEB_ECOLOGIES else CELL_SIZE
    for entity in world.entities.values():
        grid[int(entity.x)//cell_size, int(entity.y)//cell_size].append(entity)
    neighborhoods = {}
    relevant = {}
    for entity in ordered:
        if not c.is_patch(entity.species, founder) and entity.id in world.entities:
            key = x, y = (int(entity.x)//cell_size, int(entity.y)//cell_size)
            if key not in neighborhoods:
                neighborhoods[key] = [other for dy in range(-2, 3) for dx in range(-2, 3)
                                      for other in grid.get((x+dx, y+dy), ())]
            group = (*key, entity.species)
            if group not in relevant:
                contacts = HUNTING_CONTACTS if world.ecology in c.HUNTING_ECOLOGIES else NEAR_SPECIES
                wanted = contacts[entity.species]
                if entity.species == c.FOUNDER and world.founder_species:
                    wanted = {c.FOUNDER, *DANGERS[c.FOUNDER], *c.FOUNDER_SPECIES[world.founder_species].spec.diet}
                elif founder == "amberleaf" and entity.species in ("boar", "beetle"):
                    wanted = wanted | {c.FOUNDER}
                if entity.digestion is not None:
                    wanted = wanted | set(c.PATCHES)
                    if c.is_patch(c.FOUNDER, founder):
                        wanted.add(c.FOUNDER)
                    if world.ecology in c.COEVOLUTION_ECOLOGIES and entity.species == "beetle":
                        wanted.add("boar")
                relevant[group] = [other for other in neighborhoods[key] if other.species in wanted]
            previous = entity.action
            observe = world.flows is not None and entity.species in PREDATORS
            if observe:
                x0, y0, energy0 = entity.x, entity.y, entity.energy
            animal_step(world, entity, relevant[group], counts, occupied)
            if entity.seed and entity.id in world.entities:
                disperse_seed(world, entity, occupied, counts)
            if observe and entity.id in world.entities:
                budget = f"budget:{entity.species}:{entity.action}"
                world.flows[f"{budget}:ticks"] += 1
                world.flows[f"{budget}:distance"] += math.hypot(entity.x-x0, entity.y-y0)
                world.flows[f"{budget}:net"] += entity.energy-energy0
                if entity.mind:
                    world.flows[f"{budget}:fatigue"] += entity.mind.fatigue
            if entity.mind and previous != entity.action and entity.id in world.entities:
                entity.mind.recent = (*entity.mind.recent[-3:], (world.tick, entity.action))
