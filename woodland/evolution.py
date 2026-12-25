"""Pass 4 investment rules and deterministic environmental trials."""

from collections import Counter
from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import prod

from . import config as c

SCENARIOS = ("temperate", "drought", "winter", "scarcity")
BUDGET = 4


@dataclass
class Evolution:
    scenario: str
    start: int
    behavior: dict = field(default_factory=dict)
    genome: list = field(default_factory=list)


# Reversible settings are charged whenever the controller changes a dial.
BEHAVIORS = {
    "cautious": ("risk", "Flee from predators sooner"),
    "bold": ("risk", "Stay near food longer when predators approach"),
    "roam": ("range", "Explore farther at higher energy cost"),
    "shelter": ("range", "Explore less and use less energy while moving"),
    "browse": ("diet", "Prioritize plant and fungal patches"),
    "glean": ("diet", "Prioritize nearby understory forage"),
    "day_active": ("clock", "Favor daylight activity and rest at night"),
    "night_active": ("clock", "Favor dark activity and rest in daylight"),
}
PHYSIOLOGY = {
    "speed": (0, .10, "Faster movement with higher energy demand"),
    "metabolism": (1, -.10, "Lower maintenance at the cost of slower movement"),
    "sense": (2, .12, "Longer sensory range with higher upkeep"),
    "fertility": (4, -.10, "Lower breeding threshold with higher upkeep"),
}
ADAPTATIONS = {
    "water_storage": c.VARIANTS["water_storage"],
    "camouflage": c.VARIANTS["camouflage"],
    "scavenging": replace(c.VARIANTS["scavenging"],
                          tradeoff="25% more energy from understory / 10% less from plants and fungi"),
    "insulation": c.VARIANTS["insulation"],
    "armor": c.Variant("Armor", "30% less strike damage / slower and higher upkeep",
                       speed=.88, upkeep=1.10, damage=.70),
    "light_frame": c.Variant("Light frame", "15% faster / 20% higher strike damage",
                             speed=1.15, upkeep=1.06, damage=1.20),
    "night_vision": c.Variant("Night vision", "Better sight in dim light / 10% higher upkeep",
                               upkeep=1.10),
}
INCOMPATIBLE = {"armor": "light_frame", "light_frame": "armor"}
WEB_ADAPTATIONS = {
    "fruiting": ("amberleaf", "Invest more biomass in nutritious fruit and leave tougher, less nutritious foliage"),
    "saprotrophy": ("sporecap", "Process litter faster and compete for the same organic stock"),
    "fruit_digest": ("animal", "Shift digestive capacity from the strongest alternative toward fruit"),
    "carrion_digest": ("animal", "Shift digestive capacity from the strongest alternative toward carrion"),
}


def options(evolution, living, behavioral=False, *, web_lineage=None):
    legal = {"hold": {"label": "Hold", "cost": 0, "channel": "hold"}}
    if not living:
        return legal
    levels = Counter(evolution.genome)
    rooted = web_lineage in ("amberleaf", "sporecap")
    for name, (dial, description) in BEHAVIORS.items():
        if rooted or dial == "clock" and not behavioral:
            continue
        if evolution.behavior.get(dial) != name:
            legal[name] = {"label": name.replace("_", " ").title(), "channel": "behavior", "cost": 1,
                           "group": dial, "tradeoff": description}
    for name, (_, delta, description) in PHYSIOLOGY.items():
        if rooted and name not in ("metabolism", "fertility"):
            continue
        if levels[name] < 3:
            legal[name] = {"label": name.title(), "channel": "physiology", "cost": 1+levels[name],
                           "delta": delta, "tradeoff": description}
    for name, adaptation in ADAPTATIONS.items():
        if name == "night_vision" and not behavioral:
            continue
        if (rooted and name not in ("water_storage", "insulation")) or (web_lineage is not None and name == "scavenging"):
            continue
        if not levels[name] and not levels[INCOMPATIBLE.get(name)]:
            legal[name] = {"label": adaptation.label, "channel": "adaptation", "cost": 2,
                           "conflicts": INCOMPATIBLE.get(name), "tradeoff": adaptation.tradeoff}
    if web_lineage is not None:
        lineage = web_lineage if rooted else "animal"
        for name, (eligible, description) in WEB_ADAPTATIONS.items():
            if lineage == eligible and not levels[name]:
                legal[name] = {"label": name.replace("_", " ").title(), "channel": "adaptation", "cost": 2,
                               "tradeoff": description}
    return legal


def cost(names, choices):
    if type(names) is not list or not all(isinstance(name, str) for name in names):
        raise ValueError("Investments must be a list of names")
    if len(names) != len(set(names)) or any(name == "hold" or name not in choices for name in names):
        raise ValueError("Unknown or repeated investment")
    groups = [choices[name]["group"] for name in names if "group" in choices[name]]
    if len(groups) != len(set(groups)) or any(choices[name].get("conflicts") in names for name in names):
        raise ValueError("Incompatible investments")
    total = sum(choices[name]["cost"] for name in names)
    if total > BUDGET:
        raise ValueError("Insufficient evolutionary budget")
    return total


def invest(evolution, names):
    for name in names:
        if name in BEHAVIORS:
            evolution.behavior[BEHAVIORS[name][0]] = name
        else:
            evolution.genome.append(name)


def inherit(evolution, parent, child):
    child.invested = parent.invested
    if child.invested < len(evolution.genome):
        name = evolution.genome[child.invested]
        child.invested += 1
        if name in PHYSIOLOGY:
            index, delta, _ = PHYSIOLOGY[name]
            child.genes[index] = max(.65, min(1.45, child.genes[index]+delta))
        return name


@lru_cache(maxsize=256)
def effects(legacy, acquired):
    names = set(acquired) & ADAPTATIONS.keys()
    if legacy:
        names.add(legacy)
    active = [ADAPTATIONS[name] for name in ADAPTATIONS if name in names]
    base = c.VARIANTS["hold"]
    levels = Counter(acquired)
    return replace(
        base,
        speed=prod(a.speed for a in active)*(.96**levels["metabolism"]),
        water=prod(a.water for a in active),
        summer_water=prod(a.summer_water for a in active),
        upkeep=prod(a.upkeep for a in active)*1.05**(levels["speed"]+levels["sense"]+levels["fertility"]),
        visibility=prod(a.visibility for a in active),
        food=base.food*prod(a.food/base.food for a in active),
        snow=max((a.snow for a in active), default=base.snow),
        detritus=any(a.detritus for a in active),
        damage=prod(a.damage for a in active),
    )


def scenario_weather(evolution, tick, weather):
    year = (tick-1-evolution.start)//c.YEAR
    if year % 4 >= 2:
        return weather
    if evolution.scenario == "drought" and weather.season in ("Spring", "Summer"):
        return replace(weather, dry=True, rain=False)
    if evolution.scenario == "winter" and weather.season in ("Autumn", "Winter"):
        return replace(weather, snow=True, rain=False)
    return weather


def forage_capacity(evolution, tick):
    if evolution and evolution.scenario == "scarcity" and (tick-1-evolution.start)//c.YEAR % 4 < 2:
        return .43
    return 1.
