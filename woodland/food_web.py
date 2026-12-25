"""Heritable digestion and finite transfers of edible material."""

from math import hypot

from . import config as c


FOODS = ("meat", "carrion", "fruit", "seeds", "leaves", "roots", "fungi", "insects", "detritus")
MEAT, CARRION, FRUIT, SEEDS, LEAVES, ROOTS, FUNGI, INSECTS, DETRITUS = range(len(FOODS))
LATENT = .06
ACTIVATION = .15
MUTATION_STEP = .045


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


def efficiency(animal, resource):
    return min(1., max(0., (animal.digestion[resource]-ACTIVATION)/.65))


def maintenance(animal):
    # Enzyme capacity shifts between foods; maintaining more active pathways carries a cost.
    return 1.+.017*sum(value > ACTIVATION for value in animal.digestion)


def tissue(animal, patch):
    if patch.species == "glowcap":
        return FUNGI
    return ROOTS if efficiency(animal, ROOTS) > efficiency(animal, LEAVES) else LEAVES


def litter_food(animal):
    return max((INSECTS, FUNGI, DETRITUS), key=lambda resource: animal.digestion[resource])


def edible_mass(animal):
    return .29+.64*max(0., animal.energy)


def transfer(world, animal, resource, amount, food, target=None, **details):
    gain = min(max(0., 1.-animal.energy), amount*efficiency(animal, resource))
    animal.energy += gain
    if animal.species in ("wolf", "basilisk", "drake") and resource != MEAT:
        animal.satiety = max(animal.satiety, round(gain*30))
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
