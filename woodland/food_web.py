"""Heritable digestion and finite transfers of edible material."""

from dataclasses import dataclass
from math import hypot

from . import config as c


FOODS = ("meat", "carrion", "fruit", "seeds", "leaves", "roots", "fungi", "insects", "detritus")
MEAT, CARRION, FRUIT, SEEDS, LEAVES, ROOTS, FUNGI, INSECTS, DETRITUS = range(len(FOODS))
LATENT = .06
ACTIVATION = .15
MUTATION_STEP = .045
FRUIT_CROP = .24


@dataclass(frozen=True)
class Seed:
    id: int
    species: str
    generation: int
    genes: tuple[float, ...]
    variant: str
    variant_origin: str
    invested: int
    x: float
    y: float
    ready: int
    expires: int
    stock: float


def allocation(**specialties):
    return tuple(specialties.get(food, LATENT) for food in FOODS)


PREDATOR_GUT = allocation(meat=.80, carrion=.43, insects=.17)
GUTS = {
    "wolf": PREDATOR_GUT, "drake": PREDATOR_GUT,
    "basilisk": allocation(meat=.80, carrion=.28, insects=.45),
    "boar": allocation(leaves=.80, fruit=.55, roots=.54, insects=.45),
    "beetle": allocation(fungi=.80, leaves=.73, detritus=.24),
    "slime": allocation(fungi=.80, detritus=.80),
    "meadow_hare": allocation(leaves=.80, seeds=.40, roots=.32),
    "bramble_boar": allocation(leaves=.80, fruit=.70, roots=.37),
    "lantern_slug": allocation(fungi=.80, detritus=.80),
    c.FOUNDER: allocation(leaves=.75, fungi=.75, fruit=.35),
}


def inherit(world, animal, parent):
    if parent is None:
        key = world.founder_species if animal.species == c.FOUNDER else animal.species
        return GUTS.get(key, GUTS[c.FOUNDER])
    inherited = parent.digestion
    if world.life.random() >= c.MUTATION_CHANCE:
        return inherited
    donor, recipient = world.life.sample(range(len(FOODS)), 2)
    ceiling = .42 if animal.species in ("wolf", "basilisk", "drake") and recipient in (LEAVES, ROOTS) else .95
    moved = max(0., min(MUTATION_STEP, inherited[donor]-LATENT, ceiling-inherited[recipient]))
    alleles = list(inherited)
    alleles[donor] -= moved
    alleles[recipient] += moved
    return tuple(alleles)


def assimilation(allele):
    return min(1., max(0., (allele-ACTIVATION)/.65))


def efficiency(animal, resource):
    return assimilation(animal.digestion[resource])


def efficiencies(animal):
    return tuple(map(assimilation, animal.digestion))


def maintenance(animal):
    # Enzyme capacity shifts between foods; maintaining more active pathways carries a cost.
    return 1.+.017*sum(value > ACTIVATION for value in animal.digestion)


def tissue(world, digestibility, patch):
    if c.is_fungus(patch.species, world.founder_species):
        return FUNGI
    return ROOTS if digestibility[ROOTS] > digestibility[LEAVES] else LEAVES


def plant_quality(world, patch, resource):
    quality = .81+.19*patch.genes[5]
    if world.has_investment(patch, "fruiting"):
        quality *= 1.55 if resource == FRUIT else .68 if resource in (LEAVES, ROOTS) else 1.
    if world.ecology == c.STUDIO_ECOLOGY and resource in (LEAVES, ROOTS, FUNGI):
        quality /= patch.genes[c.DEFENSE]
    return .68*quality if patch.species == "thorn" and resource in (LEAVES, ROOTS) else quality


def fungal_defense(patch):
    return .11*max(0., patch.genes[2]-.68)


def plant_resource(world, digestibility, patch):
    resource = tissue(world, digestibility, patch)
    if not patch.fruit:
        return resource
    harvest = min(.20, patch.fruit)
    values = {
        resource: min(.20, patch.energy)*digestibility[resource]*plant_quality(world, patch, resource)
        - (.035 if patch.species == "thorn" else 0.),
        FRUIT: .78*harvest*digestibility[FRUIT]*plant_quality(world, patch, FRUIT),
        SEEDS: .60*harvest*digestibility[SEEDS]*plant_quality(world, patch, SEEDS),
    }
    return max(values, key=values.get)


def litter_food(animal):
    return max((INSECTS, FUNGI, DETRITUS), key=lambda resource: animal.digestion[resource])


def edible_mass(animal):
    mass = .29+.64*max(0., animal.energy)
    return mass*animal.genes[c.BODY_SIZE] if len(animal.genes) > c.BODY_SIZE else mass


def transfer(world, animal, resource, amount, food, target=None, *, quality=1., **details):
    gain = min(max(0., 1.-animal.energy), amount*min(1., efficiency(animal, resource)*quality))
    animal.energy += gain
    if animal.species in ("wolf", "basilisk", "drake") and resource != MEAT:
        duration = round(gain*30)
        if world.ecology in c.BASILISK_MEAL_ECOLOGIES and animal.species == "basilisk" and gain > 0.:
            # Meals arrive after decision-making. The next tick first debits
            # one unit, so count the boundary before the usable meal window.
            duration += 1
        animal.satiety = max(animal.satiety, duration)
    world.tile(animal.x, animal.y).detritus += amount-gain
    source = FOODS[resource]
    if world.flows is not None:
        world.flows[f"food:{animal.species}:{source}:material"] += amount
        world.flows[f"food:{animal.species}:{source}:energy"] += gain
    world.emit("feed", animal, food=food, target=target, resource=source, material=round(amount, 6),
               energy_gain=round(gain, 6), **details)
    return gain


def serving(animal, resource, stock, *, ceiling=1.):
    yield_per_unit = efficiency(animal, resource)
    return min(stock, max(0., ceiling-animal.energy)/yield_per_unit) if yield_per_unit else 0.


def predation(world, predator, prey, neighbors):
    stock = edible_mass(prey)
    portion = serving(predator, MEAT, stock)
    gain = transfer(world, predator, MEAT, portion, prey.species, prey.id) if portion else 0.
    stock -= portion
    if world.flows is not None:
        world.flows[f"budget:{predator.species}:kill_intake"] += gain
    predator.mind.remember("hunt", predator.x, predator.y, world.tick)
    if predator.species == "wolf":
        for peer in neighbors:
            if stock <= 0.:
                break
            if peer is predator or peer.species != "wolf" or hypot(predator.x-peer.x, predator.y-peer.y) >= 3.:
                continue
            portion = serving(peer, MEAT, stock, ceiling=.75)
            if portion <= 0.:
                continue
            gain = transfer(world, peer, MEAT, portion, prey.species, prey.id, shared=True)
            stock -= portion
            peer.satiety = max(peer.satiety, round(gain*30))
            peer.mind.remember("hunt", prey.x, prey.y, world.tick)
            if world.flows is not None:
                world.flows["budget:wolf:shared_intake"] += gain
    world.kill(prey, "predation", predator=predator.id, carcass_mass=stock)


def deposit(world, animal, stock):
    if stock <= 0.:
        return
    cell = int(animal.y)*world.width+int(animal.x)
    world.carcasses[cell] = world.carcasses.get(cell, 0.)+stock
    if world.flows is not None:
        world.flows["carrion_deposited"] += stock


def decay(world):
    for cell, stock in tuple(world.carcasses.items()):
        lost = stock if stock < .02 else stock*.16
        if lost == stock:
            del world.carcasses[cell]
        else:
            world.carcasses[cell] -= lost
        world.tiles[cell].detritus += lost
        if world.flows is not None:
            world.flows["carrion_decomposed"] += lost


def compost(world, cell, tile):
    portion = tile.detritus*(.018+.026*tile.moisture)
    tile.detritus -= portion
    world.soil[cell] += portion
    runoff = max(0., world.soil[cell]-.85)*.20
    world.soil[cell] -= runoff
    if world.flows is not None:
        world.flows["litter_to_soil"] += portion
        world.flows["soil_runoff"] += runoff


def new_fruit(world, plant):
    production = .028*max(0., plant.genes[2]-.65)
    if world.has_investment(plant, "fruiting"):
        production *= 1.55
    allocation = min(FRUIT_CROP-plant.fruit, max(0., plant.energy-.53),
                     production)
    plant.fruit += allocation
    plant.energy -= allocation
    if world.flows is not None:
        world.flows["fruit_investment"] += allocation


def eat_fruit(world, animal, plant, resource):
    portion = min(.20 if resource == FRUIT else .12, plant.fruit)
    plant.fruit -= portion
    reserve = .043+.012*plant.genes[0]
    viability = min(.9, .66*plant.genes[0]/(1.+.55*efficiency(animal, FRUIT)))
    if (resource == FRUIT and animal.seed is None and portion >= 2*reserve
            and world.life.random() < viability):
        animal.seed = Seed(plant.id, plant.species, plant.generation, tuple(plant.genes), plant.variant,
                           plant.variant_origin, plant.invested, plant.x, plant.y,
                           world.tick+4, world.tick+24, reserve)
        portion -= reserve
        world.emit("seed_pickup", animal, parent=plant.id, plant=plant.species, material=round(reserve, 6))
        if world.flows is not None:
            world.flows["seed_carried"] += reserve
    transfer(world, animal, resource, portion, plant.species, plant.id, quality=plant_quality(world, plant, resource))
    animal.mind.remember("food", plant.x, plant.y, world.tick)


def directed_digestion(digestion, investment):
    recipient = {"fruit_digest": FRUIT, "carrion_digest": CARRION}.get(investment)
    if recipient is None:
        return digestion
    donor = max((index for index in range(len(FOODS)) if index != recipient), key=digestion.__getitem__)
    moved = max(0., min(.12, digestion[donor]-LATENT, .95-digestion[recipient]))
    values = list(digestion)
    values[donor] -= moved
    values[recipient] += moved
    return tuple(values)


def turn_soil(world, animal, tile):
    moved = min(.025, .20*tile.detritus)
    tile.detritus -= moved
    cell = int(animal.y)*world.width+int(animal.x)
    world.soil[cell] += moved
    if world.flows is not None:
        world.flows[f"food:{animal.species}:soil_mixed"] += moved


def parasite_feed(world, animal, host):
    portion = min(.055, host.energy-.30)
    host.energy -= portion
    host.health -= .025
    animal.combat_cooldown = 5
    animal.action, animal.target = "FORAGE", host.id
    transfer(world, animal, MEAT, portion, host.species, host.id, interaction="parasitism")
    world.emit("parasitism", animal, target=host.id, target_species=host.species, material=round(portion, 6))


def find_carrion(world, animal):
    if not world.carcasses or efficiency(animal, CARRION) <= 0.:
        return None
    x, y = int(animal.x), int(animal.y)
    best = None
    best_value = 0.
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            cx, cy = x+dx, y+dy
            if not (0 <= cx < world.width and 0 <= cy < world.height):
                continue
            cell = cy*world.width+cx
            portion = serving(animal, CARRION, min(.24, world.carcasses.get(cell, 0.)))
            value = portion*efficiency(animal, CARRION)-.014*hypot(dx, dy)
            if value > best_value and world.land_route(animal.x, animal.y, cx+.5, cy+.5):
                best, best_value = (cell, cx+.5, cy+.5), value
    return best


def scavenge(world, animal, cell):
    stock = world.carcasses[cell]
    portion = serving(animal, CARRION, min(.24, stock))
    if portion <= 0.:
        return
    if portion >= stock:
        del world.carcasses[cell]
    else:
        world.carcasses[cell] -= portion
    transfer(world, animal, CARRION, portion, "carrion")
    animal.mind.remember("food", animal.x, animal.y, world.tick)


def profiles(world):
    sums, counts = {}, {}
    for animal in world.entities.values():
        if animal.digestion is not None:
            values = sums.setdefault(animal.species, [0.]*len(FOODS))
            counts[animal.species] = counts.get(animal.species, 0)+1
            for index in range(len(FOODS)):
                values[index] += efficiency(animal, index)
    return {species: {food: round(total/counts[species], 5) for food, total in zip(FOODS, values)}
            for species, values in sums.items()}
