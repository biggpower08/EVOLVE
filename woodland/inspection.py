"""Descriptions of actual organism state and recorded ancestry."""

from collections import Counter, defaultdict
from statistics import mean
from typing import NamedTuple

from . import config as c
from . import behavior as field_behavior
from . import food_web
from .ecology import PURSUIT_ACTIONS, sense_radius
from .engine import PREDATORS

BEHAVIOR = {
    "APPROACH": "Closes quietly before pursuing a visible animal",
    "TRACK": "Follows the last place it saw its prey",
    "ABANDON": "Ends a hunt after losing the target or running low on stamina",
    "RECOVER": "Stops briefly to regain enough stamina to move or hunt safely",
    "SLEEP": "Recovers stamina and health with reduced awareness",
    "WAKE": "Returns to activity after resting or an interruption",
    "RETURN_SHELTER": "Returns to a nearby resting place before sleeping",
    "FOLLOW_SCENT": "Revisits a remembered foraging or hunting location",
    "SEEK_DAMP": "Moves toward nearby damp ground and litter",
    "SEARCH_WATER": "Searches local damp ground for water beyond sensory reach",
    "FOLLOW_PARENT": "Stays near a parent it can still see",
    "DEFEND": "Uses its horns to protect its nearby offspring",
    "BRACE": "Presents its armored shell when a predator gets too close",
    "SPAWN": "Newly introduced or recruited",
    "GROW": "Converts sunlight and moisture into biomass",
    "DECOMPOSE": "Consumes local detritus to grow",
    "DORMANT": "Suppresses metabolism when moisture or substrate is scarce",
    "RECRUIT": "A mature patch spread to a nearby habitat",
    "FLEE": "Detected a nearby predator",
    "BOLT": "Makes an initial escape burst at an energy cost",
    "DRINK": "Rehydrates at the shore",
    "WATER": "Seeks the nearest shore as hydration falls",
    "AVOID_SHORE": "Avoids a recently remembered danger location",
    "REPRODUCE": "Had sufficient energy, maturity, water and space",
    "HEAL": "Uses stored slime energy to recover health",
    "SCAVENGE": "Consumes detritus in the current cell",
    "GLEAN": "Feeds on the finite understory food reserve in the current cell",
    "ROOT": "Roots for invertebrates in woodland litter when plants are out of reach",
    "FORAGE": "Moves toward edible vegetation or fungi",
    "HUNT": "Tracks prey selected by perception and appetite",
    "STALK": "Tracks prey while closing in or waiting to strike again",
    "AMBUSH": "Waits in cover for a chance to strike the tracked prey",
    "LUNGE": "Spends energy to close the final gap to prey",
    "INTERCEPT": "Cuts toward the direction a fleeing animal is headed",
    "TERRITORY": "Moves away from another adult drake before breeding",
    "ATTACK": "Strikes prey within feeding range",
    "FEED": "Consumes a portion of the target patch",
    "REST": "Rests while food reserves are sufficient",
    "GRAZE": "Eats grass from the current patch",
    "BROWSE": "Eats from a nearby shrub or fungus patch",
    "SEEK_COVER": "Moves toward cover suited to its species and the weather",
    "HIDE": "Stays in dense cover to reduce detection by predators",
    "BURROW": "Shelters below dense litter and can feed on its fungi while hidden",
    "REGROUP": "Moves toward nearby members of its own species",
    "SWIM": "Crosses the river toward land and rehydrates in the water",
    "EXPLORE": "Searches when no higher-priority action applies",
    "PATROL": "Searches a land route for prey and keeps its heading until the next turn",
}
SPECIAL = dict(zip(c.SPECIES, (
    "Rapid regrowth", "Defensive thorns", "Spore dispersal", "Energy-funded healing", "Defensive horns",
    "Armor shell", "Ambush venom", "Pack support", "Heat attack", "Generalist",
)))


def family(events, identifier, tick=None):
    birth = death = None
    children = []
    for event in events:
        if tick is not None and event["tick"] > tick:
            continue
        if event["kind"] == "birth":
            if event["id"] == identifier:
                birth = event
            if event.get("parent") == identifier:
                children.append(event["id"])
        elif event["kind"] == "death" and event["id"] == identifier:
            death = event
    return birth, death, children


def traits_text(genes):
    return ", ".join(f"{name} {value:.2f}" for name, value in zip(c.TRAITS, genes))


def activity_notes(events, identifier, tick):
    hunt = meal = None
    for event in reversed(events):
        if event.get("id") != identifier or event["tick"] > tick:
            continue
        if event["kind"] == "abandon" and hunt is None:
            hunt = event["reason"].capitalize()
        elif event["kind"] == "feed":
            if meal is None:
                meal = event.get("resource") or event.get("food")
            if (hunt is None and event.get("resource") == "meat" and event.get("target") is not None
                    and not event.get("shared")):
                hunt = "Prey caught"
        if hunt and meal:
            break
    return [(name, detail) for name, detail in (("Last hunt ended", hunt), ("Last food", meal)) if detail]


def food_notes(row, events, tick):
    lines = []
    if row.get("digestion"):
        lines.append(("Digestive efficiency", " · ".join(
            f"{food} {food_web.assimilation(value):.0%}" for food, value in zip(food_web.FOODS, row["digestion"]))))
        feeds = [event for event in events if event["kind"] == "feed" and event.get("resource")
                 and event.get("id") == row["id"] and tick-c.YEAR <= event["tick"] <= tick]
        if feeds:
            chosen = Counter(event["resource"] for event in feeds).most_common(3)
            lines.append(("Observed food choices", " · ".join(f"{resource} {count}" for resource, count in chosen)))
            meal = feeds[-1]
            lines.append(("Latest meal", f"{meal['food']} · {meal['material']:.3f} material · +{meal['energy_gain']:.3f} energy"))
    if row.get("seed"):
        seed = row["seed"]
        lines.append(("Seed carried", f"{seed['species']} from #{seed['id']} · {seed['stock']:.3f} material"))
    if row.get("fruit") is not None:
        lines.append(("Fruit and seeds", f"{row['fruit']:.2f} crop biomass · seed coat {row['genes'][0]:.2f}"))
        propagated = sum(event["kind"] == "seed_dispersal" and event.get("parent") == row["id"]
                         and event["tick"] <= tick for event in events)
        lines.append(("Recorded dispersed offspring", str(propagated)))
    return lines


def organism_details(row, frame, lineage, *, snowfield=False):
    founder = frame.get("founder_species") if row["species"] == c.FOUNDER else None
    spec = c.species_spec(row["species"], founder)
    field = c.FIELD_ROSTER.get(row["species"]) if frame.get("ecology") in c.FIELD_ECOLOGIES else None
    strength = (field[2] / 100 if field else spec.ability)*row["genes"][5]
    special = f"{field[3]} · power {round(100*strength)}" if field else f"{SPECIAL[row['species']]} · strength {strength:.2f}"
    rules = c.ECOLOGIES.get(frame.get("ecology", "legacy"))
    birth, death, children = lineage
    variant = c.VARIANTS[row.get("variant") or "hold"]
    patch = c.is_patch(row["species"], founder)
    age = row.get("age")
    scale = rules.generation_scale if rules and not patch else 1.
    lifespan = int(spec.lifespan*scale*(rules.carnivore_lifespan if rules and row["species"] in PREDATORS else 1.))
    age_text = f"{age}/{lifespan} ticks" if age is not None else f"unavailable/{lifespan} ticks"
    lines = [
        ("Life", f"Generation {row.get('generation', '—')} · age {age_text}"),
        ("Resources", f"Health {row.get('health', 0):.2f} · energy {row.get('energy', 0):.2f}"),
    ]
    if death:
        lines.append(("Recorded death", f"{death['cause']} · tick {death['tick']}"))
    if not patch and not death:
        speed = spec.speed * row["genes"][0]
        if row["species"] == "beetle":
            speed /= 1 + strength
        speed *= variant.speed * (variant.snow if frame["weather"]["snow"] or snowfield else 1.)
        if row.get("mind"):
            speed *= field_behavior.movement_scale(row["species"], row["mind"]["fatigue"], row["action"])
        reach = sense_radius(row["species"], frame.get("ecology"), row["genes"][2])
        lines.extend([
            ("Movement", f"Speed {speed:.2f} cells/tick · senses {reach:.2f} cells"),
            ("Needs", f"Hunger {1-row['energy']:.2f} · hydration {row['hydration']:.2f}"),
        ])
    action = row.get("action", "SPAWN")
    lines.append(("Behavior", f"{action} · {BEHAVIOR.get(action, 'No rule explanation recorded')}"))
    mind = row.get("mind")
    if mind and not death:
        tick = frame["tick"]
        settings = frame.get("founder_behavior", {}) if row["species"] == c.FOUNDER else {}
        schedule = field_behavior.schedule(row["species"], settings)
        lines.append(("Activity rhythm", f"{schedule} · {field_behavior.daylight(tick)[0]} now"))
        if mind["home"]:
            x, y = mind["home"]
            lines.append(("Shelter", f"Preferred rest site at {x:.0f}, {y:.0f}"))
        if mind["group"] is not None:
            lines.append(("Nearby group", f"Local group around #{mind['group']}"))
        memories = [f"{kind} {p[0]:.0f},{p[1]:.0f}"
                    for kind, p in mind["memories"].items()
                    if tick-p[2] < field_behavior.MEMORY_LIFETIME[kind]*row["genes"][2]]
        if memories:
            lines.append(("Remembered places", " · ".join(memories)))
        if mind["recent"]:
            lines.append(("Recent activity", " → ".join(name.replace("_", " ").title() for _, name in mind["recent"])))
        tendencies = field_behavior.tendencies(row["genes"])
        lines.append(("Behavioral tendencies", " · ".join(f"{name} {value:.2f}" for name, value in tendencies.items())))
    target_id = row.get("target")
    target = next((candidate for candidate in frame["entities"] if candidate["id"] == target_id), None) if target_id else None
    target_name = (f"{c.species_spec(target['species'], frame.get('founder_species')).name} #{target_id}"
                   if target else f"#{target_id}" if target_id else "")
    if row.get("destination"):
        x, y = row["destination"]
        lines.append(("Target", f"{target_name+' · ' if target_name else ''}x {x:.1f}, y {y:.1f}"))
    elif target_name:
        lines.append(("Target", target_name))
    if age is not None and not death:
        threshold = spec.reproduction * row["genes"][4]
        if rules and rules.feedback:
            threshold *= .73
        elif rules and row["species"] in PREDATORS:
            threshold *= rules.predator_threshold
        cooldown = row.get("reproductive_cooldown", row.get("cooldown", 0))
        maturity = round(spec.maturity*scale)
        if age < maturity:
            repro = f"Immature · matures at {maturity} ticks"
        elif cooldown:
            repro = f"Recovering for {cooldown} more ticks"
        elif row["energy"] < threshold or (not patch and row["hydration"] <= (.50 if rules and rules.feedback else .67)):
            repro = "Energy or hydration is below the recruitment threshold"
        elif row["species"] in PREDATORS and frame.get("ecology") in c.FOOD_WEB_ECOLOGIES and not row.get("satiety"):
            repro = ("Predators need a substantial recent meal" if row.get("digestion") else
                     "Predators need a recent meal from a successful hunt")
        elif action == "DORMANT":
            repro = "Dormant patches cannot recruit"
        else:
            repro = "Mature and fueled · subject to local space and chance"
        lines.append(("Reproduction", repro))
    lines.extend([
        ("Ecological niche", c.FOUNDER_SPECIES[founder].niche) if founder else
        ("Special trait", special),
        ("Genetic attributes", traits_text(row["genes"])),
        ("Founder baseline", traits_text([1.] * len(c.TRAITS))),
        ("Lineage", f"Parent #{row['parent']}" if row.get("parent") is not None else "Founder or ancestry unavailable"),
        ("Recorded offspring", ", ".join(f"#{child}" for child in children[-18:]) or "None in the available events"),
    ])
    if row.get("variant"):
        origin = row.get("variant_origin") or row.get("origin") or (birth or {}).get("origin") or "unrecorded"
        lines.append(("Variant", f"{variant.label} · {origin} origin"))
    if birth and birth.get("mutations"):
        lines.append(("Changed at birth", ", ".join(birth["mutations"])))
    if row.get("danger"):
        lines.append(("Learned behavior", "Remembers a recent danger spot until its memory expires"))
    return lines


def species_details(key, frame, yearly, extinctions):
    members = [e for e in frame["entities"] if e["species"] == key]
    stats = next((row for row in reversed(yearly) if row["tick"] <= frame["tick"]), {})
    causes = stats.get("causes", {}).get(key, {})
    variants = Counter(row.get("variant") or "base" for row in members)
    geography = Counter()
    width, height = frame.get("size", (c.WIDTH, c.HEIGHT))
    for row in members:
        horizontal = "west" if row["x"] < width / 2 else "east"
        vertical = "north" if row["y"] < height / 2 else "south"
        geography[vertical + horizontal] += 1
    genetics = [mean(row["genes"][i] for row in members) for i in range(len(c.TRAITS))] if members else []
    lifespan = stats.get("mean_lifespan", {}).get(key)
    mutation = stats.get("mutation_frequency", {}).get(key)
    parents = stats.get("reproductive_parents", {}).get(key)
    loss = extinctions.get(key)
    return [
        ("Population", str(len(members))),
        ("Recorded year", f"{stats.get('births', {}).get(key, 0)} births · {stats.get('deaths', {}).get(key, 0)} deaths"
         if stats else "Complete a year to obtain rates"),
        ("Mortality", ", ".join(f"{cause} {number}" for cause, number in causes.items()) or "No recorded deaths"),
        ("Average lifespan", f"{lifespan:.1f} ticks across recorded deaths" if lifespan is not None else "Unavailable"),
        ("Current mean genes", traits_text(genetics) if genetics else "Unavailable"),
        ("Starting genes", traits_text([1.] * len(c.TRAITS))),
        ("Variant frequencies", ", ".join(f"{name} {count/len(members):.0%}" for name, count in variants.items())
         or "No living carriers"),
        ("Mutation frequency", f"{mutation:.0%} of that year's births" if mutation is not None else "Unavailable"),
        ("Reproductive success", f"{parents} distinct parents with offspring over the last recorded year"
         if parents is not None else "Unavailable"),
        ("Geography", ", ".join(f"{sector} {count}" for sector, count in geography.items()) or "No living population"),
        ("Extinction", f"Tick {loss['tick']} · {loss['last_cause']}" if loss and loss["tick"] <= frame["tick"] else "None recorded"),
    ]
def regional_census(frame, region_at, region):
    animals, patches, biomass = Counter(), Counter(), Counter()
    founder = frame.get("founder_species")
    for row in frame["entities"]:
        if region_at(row["x"], row["y"]) != region:
            continue
        species = row["species"]
        if c.is_patch(species, founder):
            patches[species] += 1
            biomass[species] += row["energy"]
        else:
            animals[species] += 1
    return animals, patches, biomass


def regional_events(life_events, frames, region_at):
    """Index located events once, recovering old strikes from exact-tick samples."""
    indexed = defaultdict(list)
    history = getattr(frames, "history", frames)
    if not history:
        return indexed
    frame_indices = {row["tick"]: i for i, row in enumerate(history)}
    start, end = history[0]["tick"], history[-1]["tick"]
    for tick, events in sorted(life_events.items()):
        if not start <= tick <= end:
            continue
        positions = {row["id"]: row for row in events if "x" in row and row["kind"] == "death"}
        if any(event["kind"] == "attack" and "x" not in event for event in events) and tick in frame_indices:
            positions.update({row["id"]: row for row in frames[frame_indices[tick]]["entities"]})
        for event in events:
            if event["kind"] == "attack" and "x" not in event:
                target = positions.get(event["target"])
                location = target or positions.get(event["id"])
                if not location:
                    continue
                event = {**event, "x": location["x"], "y": location["y"],
                         "target_species": target["species"] if target else None}
            if "x" not in event or "y" not in event:
                continue
            name = region_at(event["x"], event["y"])
            if name is not None:
                kind = "hunt" if event["kind"] in ("attack", "abandon") else event["kind"]
                indexed[name, kind].append(event)
    return indexed


class TrailPoint(NamedTuple):
    index: int
    tick: int
    x: float
    y: float
    region: str | None
    action: str
    target: int | None
    food: str | None = None
    hunt: str | None = None


FEEDING_ACTIONS = frozenset(("FEED", "GRAZE", "BROWSE", "GLEAN", "SCAVENGE", "ROOT"))


def trail_moments(points):
    """Identify changes between adjacent saved samples of one animal."""
    moments = []
    for before, after in zip(points, points[1:]):
        if after.index != before.index + 1:
            continue
        if before.region and after.region and before.region != after.region:
            moments.append((after, "crossing", f"Entered {after.region}"))
        if after.action in FEEDING_ACTIONS and (
                before.action not in FEEDING_ACTIONS or before.target != after.target
                or before.food != after.food and after.food is not None):
            moments.append((after, "food", f"Ate {after.food}" if after.food else "Found food"))
        if after.hunt:
            moments.append((after, "hunt", after.hunt))
        elif after.action == "HUNT" and (
                before.action not in PURSUIT_ACTIONS or before.target != after.target):
            moments.append((after, "hunt", "Started hunting"))
    return moments
