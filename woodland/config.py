"""Versioned ecological and experiment parameters."""

from dataclasses import dataclass

VERSION = 1
WIDTH, HEIGHT = 40, 28
STEPS_PER_SEASON = 12
YEAR = 4 * STEPS_PER_SEASON
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
FOUNDER = "forager"
FOUNDER_COUNT = 24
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
PATCHES = ("grass", "thorn", "glowcap")
NATIVES = tuple(key for key in SPECIES if key != FOUNDER)
TRAITS = ("speed", "maintenance", "sense", "water", "threshold", "ability")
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


VARIANTS = {
    "water_storage": Variant("Water storage", "20% less water loss / 5% slower"),
    "camouflage": Variant("Camouflage", "15% harder to detect in cover / 8% more upkeep"),
    "scavenging": Variant("Scavenging", "Can eat detritus / 10% less energy from plants and fungi"),
    "insulation": Variant("Insulation", "Half the cold slowdown / 10% more water loss in summer"),
    "hold": Variant("Hold", "Let this opportunity expire"),
}


@dataclass(frozen=True)
class Preset:
    warmup: int
    interval: int
    decisions: int
    scored: bool


PRESETS = {"smoke": Preset(2, 10, 3, False), "standard": Preset(50, 100, 20, True)}
