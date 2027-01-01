"""Versioned ecological and experiment parameters."""

from dataclasses import dataclass, replace

VERSION = 2
SPATIAL_VERSION = 3
EVOLUTION_VERSION = 4
WIDTH, HEIGHT = 40, 28
WIDE_WORLD = (80, 56)
REGIONAL_WORLD = (160, 112)
REGIONAL_ECOLOGY = "regional"
BIOME_ECOLOGY = "biomes"
FIXED_BIOME_ECOLOGY = "biomes_fixed"
SPARSE_BIOME_ECOLOGY = "biomes_sparse"
SPECTATOR_ECOLOGY = "biomes_spectator"
SWIMMING_ECOLOGY = "biomes_swimming"
FOOD_WEB_ECOLOGY = "food_web"
TRACKING_ECOLOGY = "food_web_tracking"
REFUGE_ECOLOGY = "food_web_refuges"
HUNTING_ECOLOGY = "food_web_hunting"
BURROW_ECOLOGY = "food_web_burrows"
FIELD_ECOLOGY = "woodland_field"
BEHAVIOR_ECOLOGY = "woodland_behavior"
NUTRITION_ECOLOGY = "woodland_nutrition"
HUNT_ECOLOGY = "woodland_pursuit"
STRIKE_ECOLOGY = "woodland_strike"
AMBUSH_ECOLOGY = "woodland_ambush"
SEARCH_ECOLOGY = "woodland_search"
DIET_ECOLOGY = "woodland_diets"
WEB_ECOLOGY = "woodland_web"
COEVOLUTION_ECOLOGY = "woodland_coevolution"
STABILIZATION_ECOLOGY = "woodland_stabilization"
HABITAT_SEARCH_ECOLOGY = "woodland_habitat_search"
PREY_ACCESS_ECOLOGY = "woodland_prey_access"
TRAIL_SEARCH_ECOLOGY = "woodland_trail_search"
DETOUR_SEARCH_ECOLOGY = "woodland_detour_search"
WOLF_DISPERSAL_ECOLOGY = "woodland_wolf_dispersal"
BASILISK_MEAL_ECOLOGY = "woodland_basilisk_meals"
WOLF_PATROL_ECOLOGY = "woodland_wolf_patrol"
ENERGY_HUNT_ECOLOGY = "woodland_energy_hunt"
STUDIO_ECOLOGY = "woodland_sandbox_7a"
WOLF_PATROL_ECOLOGIES = (WOLF_PATROL_ECOLOGY, ENERGY_HUNT_ECOLOGY, STUDIO_ECOLOGY)
BOAR_DISPERSAL_ECOLOGY = "woodland_boar_dispersal"
FORAGING_ECOLOGY = "woodland_foraging"
BASILISK_MEAL_ECOLOGIES = (BASILISK_MEAL_ECOLOGY, FORAGING_ECOLOGY)
BOAR_DISPERSAL_ECOLOGIES = (BOAR_DISPERSAL_ECOLOGY, FORAGING_ECOLOGY)
WOLF_DISPERSAL_ECOLOGIES = (WOLF_DISPERSAL_ECOLOGY, BASILISK_MEAL_ECOLOGY, *WOLF_PATROL_ECOLOGIES)
DETOUR_SEARCH_ECOLOGIES = (DETOUR_SEARCH_ECOLOGY, *BOAR_DISPERSAL_ECOLOGIES, *WOLF_DISPERSAL_ECOLOGIES)
TRAIL_SEARCH_ECOLOGIES = (TRAIL_SEARCH_ECOLOGY, *DETOUR_SEARCH_ECOLOGIES)
HABITAT_SEARCH_ECOLOGIES = (HABITAT_SEARCH_ECOLOGY, PREY_ACCESS_ECOLOGY)
STABILIZATION_ECOLOGIES = (STABILIZATION_ECOLOGY, *HABITAT_SEARCH_ECOLOGIES)
COEVOLUTION_ECOLOGIES = (COEVOLUTION_ECOLOGY, *STABILIZATION_ECOLOGIES, *TRAIL_SEARCH_ECOLOGIES)
CYCLE_ECOLOGIES = (WEB_ECOLOGY, *COEVOLUTION_ECOLOGIES)
DIET_ECOLOGIES = (DIET_ECOLOGY, *CYCLE_ECOLOGIES)
SEARCH_ECOLOGIES = (SEARCH_ECOLOGY, *DIET_ECOLOGIES)
AMBUSH_ECOLOGIES = (AMBUSH_ECOLOGY, *SEARCH_ECOLOGIES)
STRIKE_ECOLOGIES = (STRIKE_ECOLOGY, *AMBUSH_ECOLOGIES)
PURSUIT_ECOLOGIES = (HUNT_ECOLOGY, *STRIKE_ECOLOGIES)
BEHAVIOR_ECOLOGIES = (BEHAVIOR_ECOLOGY, NUTRITION_ECOLOGY, *PURSUIT_ECOLOGIES)
FIELD_ECOLOGIES = (FIELD_ECOLOGY, *BEHAVIOR_ECOLOGIES)
BURROW_ECOLOGIES = (BURROW_ECOLOGY, *FIELD_ECOLOGIES)
HUNTING_ECOLOGIES = (HUNTING_ECOLOGY, *BURROW_ECOLOGIES)
REFUGE_ECOLOGIES = (REFUGE_ECOLOGY, *HUNTING_ECOLOGIES)
TRACKING_ECOLOGIES = (TRACKING_ECOLOGY, *REFUGE_ECOLOGIES)
FOOD_WEB_ECOLOGIES = (FOOD_WEB_ECOLOGY, *TRACKING_ECOLOGIES)
SWIMMING_ECOLOGIES = (SWIMMING_ECOLOGY, *FOOD_WEB_ECOLOGIES)
FIXED_BIOME_ECOLOGIES = (FIXED_BIOME_ECOLOGY, SPARSE_BIOME_ECOLOGY, SPECTATOR_ECOLOGY, *SWIMMING_ECOLOGIES)
BIOME_ECOLOGIES = (BIOME_ECOLOGY, *FIXED_BIOME_ECOLOGIES)
STEPS_PER_SEASON = 12
YEAR = 4 * STEPS_PER_SEASON
FIELD_REWIND_YEARS = 4
BEHAVIOR_DAY_TICKS = 12
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
FOUNDER = "forager"
FOUNDER_COUNT = 24
SPECTATOR_FOUNDER_COUNT = 14
MUTATION_CHANCE = 0.35
NATURAL_VARIANT_CHANCE = 0.015
VARIANT_SLOTS = 3


@dataclass(frozen=True)
class Species:
    name: str
    color: str
    initial: int
    speed: float
    lifespan: int
    maturity: int
    maintenance: float
    reproduction: float
    diet: tuple[str, ...] = ()
    ability: float = 1.0


SPECIES = {
    "grass": Species("Wild grass", "#a7cb59", 112, 0, 240, 8, .014, .79, ability=1.3),
    "thorn": Species("Thornbush", "#ef8297", 65, 0, 410, 16, .010, .86, ability=.05),
    "glowcap": Species("Glowcap", "#b9a2ff", 60, 0, 192, 12, .018, .82, ability=1.1),
    "slime": Species("Slime", "#81ebbe", 25, .85, 115, 14, .024, .78, ("glowcap", "detritus"), .045),
    "boar": Species("Horned boar", "#eda16a", 23, 1.08, 145, 18, .031, .80, ("grass", "thorn"), .14),
    "beetle": Species("Armored beetle", "#6bcfda", 27, .86, 135, 14, .026, .77, ("grass", "glowcap"), .35),
    "basilisk": Species("Basilisk", "#d4cf7a", 8, 1.03, 158, 33, .017, .89, ("slime", "beetle", FOUNDER), .12),
    "wolf": Species("Direwolf", "#cee0f0", 8, 1.14, 175, 43, .019, .89, ("boar", "slime", FOUNDER), .32),
    "drake": Species("Drake", "#ed7773", 6, 1.02, 207, 50, .017, .91, ("boar", "beetle", "basilisk"), .29),
    FOUNDER: Species("Newcomer", "#ffde89", FOUNDER_COUNT, 1.06, 145, 18, .028, .79, ("thorn", "glowcap"), 1.0),
}
PRODUCERS = ("grass", "thorn")
PATCHES = (*PRODUCERS, "glowcap")
NATIVES = tuple(key for key in SPECIES if key != FOUNDER)

# Opening population range, ability strength in hundredths, and ability name.
FIELD_ROSTER = {
    "grass": (100, 100, 130, "Rapid regrowth"),
    "thorn": (40, 50, 5, "Defensive thorns"),
    "glowcap": (100, 100, 110, "Litter decomposition"),
    "slime": (50, 50, 5, "Regeneration"),
    "boar": (20, 25, 14, "Defensive horns"),
    "beetle": (25, 35, 35, "Armored shell"),
    "basilisk": (8, 12, 12, "Ambush venom"),
    "wolf": (15, 20, 32, "Pack support"),
    "drake": (5, 10, 29, "Heat attack"),
}


def ability_strength(species, ecology):
    if ecology in FIELD_ECOLOGIES and species in FIELD_ROSTER:
        return FIELD_ROSTER[species][2] / 100
    return SPECIES[species].ability


@dataclass(frozen=True)
class FounderSpecies:
    spec: Species
    sprite: str
    cover: float
    litter_yield: float
    niche: str
    kind: str


FOUNDER_SPECIES = {
    "meadow_hare": FounderSpecies(
        Species("Meadow hare", "#ffd28c", FOUNDER_COUNT, 1.25, 122, 14, .031, .77, ("grass",)),
        "forager", .30, .05, "Fast grass grazer. Feeds in clearings and shelters at their edges.", "Small animal"),
    "bramble_boar": FounderSpecies(
        Species("Bramble boar", "#f0ae82", FOUNDER_COUNT, .93, 163, 22, .028, .83, ("thorn",)),
        "boar", .54, .08, "Slow browser with a longer life. Settles among fruiting thornbushes.", "Large animal"),
    "lantern_slug": FounderSpecies(
        Species("Lantern slug", "#a8f4cc", FOUNDER_COUNT, .73, 137, 16, .025, .80, ("glowcap", "detritus")),
        "slime", .75, .17, "Slow fungal feeder. Uses woodland litter and prefers dense cover.", "Small animal"),
    "amberleaf": FounderSpecies(
        Species("Amberleaf", "#f6bf68", FOUNDER_COUNT, 0., 224, 12, .015, .77),
        "thorn", .41, 0., "Rooted wetland producer. Grows from moisture and light, and feeds local grazers.", "Producer"),
    "sporecap": FounderSpecies(
        Species("Sporecap", "#77d1bb", FOUNDER_COUNT, 0., 210, 12, .016, .79),
        "glowcap", .73, 0., "Rooted fungal decomposer. Converts litter into tissue and releases soil nutrients.",
        "Fungus"),
}

DISPLAY_SIZE = {"slime": .72, "beetle": .72, "boar": 1.18, "wolf": 1.12, "drake": 1.36,
                "meadow_hare": .82, "lantern_slug": .68, "bramble_boar": 1.26}


def is_patch(species, founder_species=None):
    return species in PATCHES or species == FOUNDER and founder_species in ("amberleaf", "sporecap")


def is_fungus(species, founder_species=None):
    return species == "glowcap" or species == FOUNDER and founder_species == "sporecap"


def species_spec(species, founder_species=None):
    if species == FOUNDER and founder_species:
        return FOUNDER_SPECIES[founder_species].spec
    return SPECIES[species]


TRAITS = ("speed", "maintenance", "sense", "water", "threshold", "ability")
STUDIO_TRAITS = (*TRAITS, "size", "defense", "aggression")
BODY_SIZE, DEFENSE, AGGRESSION = range(len(TRAITS), len(STUDIO_TRAITS))
REPRODUCTION_COST = .38
FEED_RANGE = .85
WATER_RANGE = 1.12
BASE_DEHYDRATION = .020
NURSERY_RADIUS = 2.8
NURSERY_NEIGHBORS = 3
PATCH_HABITAT = {"grass": (0., .46), "thorn": (.36, .73), "glowcap": (.64, 1.)}


@dataclass(frozen=True)
class Variant:
    label: str
    tradeoff: str
    speed: float = 1.
    water: float = 1.
    summer_water: float = 1.
    upkeep: float = 1.
    visibility: float = 1.
    food: float = 1.5
    snow: float = .66
    detritus: bool = False
    damage: float = 1.


VARIANTS = {
    "water_storage": Variant("Water storage", "20% less water loss / 5% slower", speed=.95, water=.8),
    "camouflage": Variant("Camouflage", "15% harder to detect in cover / 8% more upkeep", upkeep=1.08, visibility=.85),
    "scavenging": Variant("Scavenging", "Can eat detritus / 10% less energy from plants and fungi", food=1.35, detritus=True),
    "insulation": Variant("Insulation", "Half the cold slowdown / 10% more water loss in summer", summer_water=1.1, snow=.83),
    "hold": Variant("Hold", "Let this opportunity expire"),
}


@dataclass(frozen=True)
class Ecology:
    litter: float = .030
    attack_interval: int = 4
    attack_energy: float = .022
    predator_upkeep: float = .60
    hunt_threshold: float = .65
    predator_recruitment: float = .15
    prey_shelter: float = .72
    juvenile_energy: float = .58
    graze_fraction: float = .42
    nursery_density: int = 4
    water_use: float = .86
    food_gain: float = 1.5
    predator_gain: float = 1.
    fertile_chance: float = .24
    fungal_dormancy: bool = False
    carrion_gain: float = 0.
    fungal_litter: float = 0.
    fungal_defense: float = 0.
    predator_threshold: float = 1.
    strike_damage: float = .24
    boar_defense_range: float = 2.
    fungal_graze: float = 1.
    fungal_recruitment: float = .13
    carrion_threshold: float = .28
    carrion_portion: float = .18
    carnivore_lifespan: float = 1.
    graze_threshold: float = .94
    slime_detritus_gain: float = .17
    dispersal: float = 0.
    edge_steering: bool = False
    basilisk_cover_visibility: float = 1.
    size: tuple[int, int] = (WIDTH, HEIGHT)
    feedback: bool = False
    founder_scale: float = 1.
    generation_scale: float = 1.
    density_power: int = 3
    animal_capacity_scale: float = 1.


# At these abundances the per-parent density multiplier falls to one half.
# They are neither minimum populations nor hard limits.
CARRYING_CAPACITIES = {
    "grass": 164, "thorn": 112, "glowcap": 102, "slime": 39, "boar": 38,
    "beetle": 45, "basilisk": 30, "wolf": 30, "drake": 26, FOUNDER: 45,
}


ECOLOGIES = {
    "legacy": None,
    "balanced": Ecology(),
    "shelter": Ecology(litter=.045, attack_interval=5, hunt_threshold=.60, predator_upkeep=.50,
                       predator_recruitment=.14, prey_shelter=.62, nursery_density=5),
    "productive": Ecology(litter=.047, attack_interval=4, hunt_threshold=.64, predator_upkeep=.52,
                           juvenile_energy=.66, graze_fraction=.30, nursery_density=5, water_use=.72),
    "woodland": Ecology(litter=.047, attack_interval=5, attack_energy=.016, hunt_threshold=.55,
                         predator_upkeep=.46, predator_recruitment=.11, juvenile_energy=.63,
                         graze_fraction=.36, water_use=.78, fungal_dormancy=True, carrion_gain=.075,
                         fungal_litter=.015),
    "mosaic": Ecology(litter=.052, attack_interval=5, attack_energy=.012, hunt_threshold=.62,
                      predator_upkeep=.42, predator_recruitment=.14, juvenile_energy=.65,
                      graze_fraction=.32, water_use=.75, fungal_dormancy=True, carrion_gain=.085,
                      fungal_litter=.022),
    "canopy": Ecology(litter=.052, attack_interval=6, attack_energy=.016, hunt_threshold=.79,
                      predator_upkeep=.44, predator_recruitment=.18, juvenile_energy=.62,
                      graze_fraction=.31, water_use=.78, fungal_dormancy=True, carrion_gain=.075,
                      fungal_litter=.022, fungal_defense=.055, predator_threshold=.89, strike_damage=.35,
                      boar_defense_range=.63),
    "refuge": Ecology(litter=.053, attack_interval=5, attack_energy=.016, hunt_threshold=.75,
                      predator_upkeep=.43, predator_recruitment=.20, juvenile_energy=.61,
                      graze_fraction=.31, water_use=.77, fungal_dormancy=True, carrion_gain=.10,
                      fungal_litter=.022, predator_threshold=.79, strike_damage=.28, boar_defense_range=.72,
                      fungal_graze=.50, fungal_recruitment=.19, carrion_threshold=.43,
                      carrion_portion=.15, carnivore_lifespan=1.26),
    "guilds": Ecology(litter=.046, attack_interval=5, attack_energy=.017, hunt_threshold=.72,
                      predator_upkeep=.42, predator_recruitment=.21, juvenile_energy=.62,
                      graze_fraction=.28, water_use=.78, fungal_dormancy=True, carrion_gain=.085,
                      fungal_litter=.021, predator_threshold=.70, strike_damage=.28, boar_defense_range=.52,
                      fungal_graze=.74, fungal_recruitment=.19, carrion_threshold=.37, carrion_portion=.15,
                      carnivore_lifespan=1.17, graze_threshold=.83, slime_detritus_gain=.103, predator_gain=1.15),
}
ECOLOGIES["dispersal"] = replace(ECOLOGIES["mosaic"], dispersal=1.25, edge_steering=True,
                                 predator_threshold=.86, fungal_graze=.70)
ECOLOGIES["understory"] = replace(ECOLOGIES["dispersal"], basilisk_cover_visibility=.48)
ECOLOGIES["wide_control"] = replace(ECOLOGIES["dispersal"], size=WIDE_WORLD)
ECOLOGIES["feedback"] = replace(
    ECOLOGIES["dispersal"], size=WIDE_WORLD, feedback=True, founder_scale=2., generation_scale=2.,
    hunt_threshold=.58, attack_interval=8, attack_energy=.035, strike_damage=.45,
    predator_threshold=.82, juvenile_energy=.56, prey_shelter=.48, dispersal=1.65,
)
ECOLOGIES["feedback_compact"] = replace(ECOLOGIES["feedback"], size=(WIDTH, HEIGHT))
ECOLOGIES["feedback_fast"] = replace(ECOLOGIES["feedback"], generation_scale=1.)
ECOLOGIES["feedback_sparse"] = replace(ECOLOGIES["feedback"], founder_scale=1.)
ECOLOGIES["habitat"] = replace(ECOLOGIES["feedback"], density_power=6)
ECOLOGIES[REGIONAL_ECOLOGY] = replace(ECOLOGIES["habitat"], size=REGIONAL_WORLD)
ECOLOGIES[BIOME_ECOLOGY] = ECOLOGIES[REGIONAL_ECOLOGY]
ECOLOGIES[FIXED_BIOME_ECOLOGY] = ECOLOGIES[BIOME_ECOLOGY]
ECOLOGIES[SPARSE_BIOME_ECOLOGY] = replace(ECOLOGIES[FIXED_BIOME_ECOLOGY], founder_scale=1.5,
                                       animal_capacity_scale=.75)
ECOLOGIES[SPECTATOR_ECOLOGY] = replace(ECOLOGIES[SPARSE_BIOME_ECOLOGY], founder_scale=1.15,
                                     animal_capacity_scale=.58)
ECOLOGIES[SWIMMING_ECOLOGY] = ECOLOGIES[SPECTATOR_ECOLOGY]
ECOLOGIES[FOOD_WEB_ECOLOGY] = replace(
    ECOLOGIES[SWIMMING_ECOLOGY], founder_scale=1.65, animal_capacity_scale=.84,
    hunt_threshold=.78, attack_interval=3, attack_energy=.022, predator_upkeep=.30,
)
ECOLOGIES[TRACKING_ECOLOGY] = ECOLOGIES[FOOD_WEB_ECOLOGY]
ECOLOGIES[REFUGE_ECOLOGY] = ECOLOGIES[TRACKING_ECOLOGY]
ECOLOGIES[HUNTING_ECOLOGY] = ECOLOGIES[REFUGE_ECOLOGY]
ECOLOGIES[BURROW_ECOLOGY] = ECOLOGIES[HUNTING_ECOLOGY]
ECOLOGIES[FIELD_ECOLOGY] = ECOLOGIES[BURROW_ECOLOGY]
ECOLOGIES[BEHAVIOR_ECOLOGY] = ECOLOGIES[FIELD_ECOLOGY]
ECOLOGIES[NUTRITION_ECOLOGY] = ECOLOGIES[BEHAVIOR_ECOLOGY]
ECOLOGIES[HUNT_ECOLOGY] = ECOLOGIES[BEHAVIOR_ECOLOGY]
ECOLOGIES[STRIKE_ECOLOGY] = ECOLOGIES[HUNT_ECOLOGY]
ECOLOGIES[AMBUSH_ECOLOGY] = ECOLOGIES[STRIKE_ECOLOGY]
ECOLOGIES[SEARCH_ECOLOGY] = ECOLOGIES[AMBUSH_ECOLOGY]
ECOLOGIES[DIET_ECOLOGY] = ECOLOGIES[SEARCH_ECOLOGY]
ECOLOGIES[WEB_ECOLOGY] = ECOLOGIES[DIET_ECOLOGY]
ECOLOGIES[COEVOLUTION_ECOLOGY] = ECOLOGIES[WEB_ECOLOGY]
ECOLOGIES[STABILIZATION_ECOLOGY] = ECOLOGIES[COEVOLUTION_ECOLOGY]
ECOLOGIES[HABITAT_SEARCH_ECOLOGY] = ECOLOGIES[STABILIZATION_ECOLOGY]
ECOLOGIES[PREY_ACCESS_ECOLOGY] = ECOLOGIES[HABITAT_SEARCH_ECOLOGY]
ECOLOGIES[TRAIL_SEARCH_ECOLOGY] = ECOLOGIES[COEVOLUTION_ECOLOGY]
ECOLOGIES[DETOUR_SEARCH_ECOLOGY] = ECOLOGIES[TRAIL_SEARCH_ECOLOGY]
ECOLOGIES[WOLF_DISPERSAL_ECOLOGY] = ECOLOGIES[DETOUR_SEARCH_ECOLOGY]
ECOLOGIES[BASILISK_MEAL_ECOLOGY] = ECOLOGIES[WOLF_DISPERSAL_ECOLOGY]
ECOLOGIES[WOLF_PATROL_ECOLOGY] = ECOLOGIES[WOLF_DISPERSAL_ECOLOGY]
ECOLOGIES[ENERGY_HUNT_ECOLOGY] = ECOLOGIES[WOLF_PATROL_ECOLOGY]
ECOLOGIES[STUDIO_ECOLOGY] = replace(ECOLOGIES[WOLF_PATROL_ECOLOGY], size=WIDE_WORLD,
                                   founder_scale=.58, animal_capacity_scale=.58)
ECOLOGIES[BOAR_DISPERSAL_ECOLOGY] = ECOLOGIES[DETOUR_SEARCH_ECOLOGY]
ECOLOGIES[FORAGING_ECOLOGY] = ECOLOGIES[BOAR_DISPERSAL_ECOLOGY]
DEFAULT_ECOLOGY = "habitat"


def terrain_size(tiles):
    if len(tiles) == WIDTH * HEIGHT:
        return WIDTH, HEIGHT
    if len(tiles) == WIDE_WORLD[0] * WIDE_WORLD[1]:
        return WIDE_WORLD
    if len(tiles) == REGIONAL_WORLD[0] * REGIONAL_WORLD[1]:
        return REGIONAL_WORLD
    raise ValueError("Terrain must contain a supported number of tiles")


def region(water, cover, biomes=False):
    """Read a regional tile's habitat from its immutable terrain."""
    if water or .34 <= cover < .46:
        return "Wetland"
    if cover < .34:
        return "Desert" if biomes else "Meadow"
    if cover < .67:
        return "Snowfield" if biomes else "Bramble Thicket"
    return "Forest" if biomes else "Deep Canopy"


@dataclass(frozen=True)
class Preset:
    warmup: int
    interval: int
    decisions: int
    scored: bool


PRESETS = {"smoke": Preset(2, 10, 3, False), "standard": Preset(50, 100, 20, True)}
