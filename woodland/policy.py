"""The decision boundary and optional Gemini transport."""

from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import config as c, evolution as evo

METRICS = ("population", "dehydration_death_share", "carrier_share")
DIRECTIONS = ("up", "down", "same")
PROMPT_VERSION = "woodland-decision-1"


@dataclass(frozen=True)
class Program:
    name: str
    kind: str
    description: str


PROGRAMS = {
    "human": Program("Field Ecologist", "You", "Choose a trait, give a reason, and predict the outcome."),
    "passive": Program("Natural Selection", "Hold", "Lets births, inheritance, and survival shape the population."),
    "random": Program("Wild Card", "Random", "Draws one legal action from a seeded random stream."),
    "heuristic": Program("Habitat Scout", "Rules", "Responds to dry seasons, thirst deaths, and low glowcap biomass."),
    "foraging": Program("Forage Planner", "Rules", "Chooses scavenging when fungi are scarce or starvation is common."),
    "seasonal": Program("Winter Warden", "Rules", "Chooses insulation when snow is frequent in the observed seasons."),
    "mock": Program("Model Proxy", "Synthetic", "Exercises the model decision interface with a synthetic response."),
}
STRATEGIES = (*PROGRAMS, "gemini", "python")

EVOLUTION_PROGRAMS = {
    "expansionist": Program("Expansionist", "Rules", "Invests in recruitment and movement."),
    "preservationist": Program("Preservationist", "Rules", "Prioritizes survival and defense."),
    "specialist": Program("Specialist", "Rules", "Exploits the currently abundant food source."),
    "generalist": Program("Generalist", "Rules", "Builds sensing and moderate costs across conditions."),
    "opportunist": Program("Opportunist", "Rules", "Spends when food surpluses support recruitment."),
    "minimalist": Program("Minimalist", "Rules", "Reduces recurring energy costs."),
    "ecologist": Program("Ecologist", "Rules", "Limits native food competition and range pressure."),
    "adaptive": Program("Adaptive", "Rules", "Responds to the largest recent source of losses."),
}
EVOLUTION_STRATEGIES = ("passive", "random", *EVOLUTION_PROGRAMS, "python")


def options(world):
    founders = [entity for entity in world.entities.values() if entity.species == c.FOUNDER]
    if world.evolution:
        return evo.options(world.evolution, bool(founders),
                           world.ecology in c.BEHAVIOR_ECOLOGIES and not c.is_patch(c.FOUNDER, world.founder_species),
                           web_lineage=(world.founder_species or c.FOUNDER)
                           if world.ecology in c.COEVOLUTION_ECOLOGIES else None)
    eligible = sum(not entity.variant for entity in founders)
    return {
        key: {"label": trait.label,
              "tradeoff": "More energy from understory / 10% less energy from plants and fungi"
              if key == "scavenging" and world.rules and world.rules.feedback else trait.tradeoff,
              "potential_parents": eligible if key != "hold" else 0,
              "slots": world.variant_slots if key != "hold" else 0,
              "prerequisite": "Newborn from a parent without another directed or natural variant"
              if key != "hold" else "Always available"}
        for key, trait in c.VARIANTS.items() if key == "hold" or (
            eligible and world.variant_slots and (
                world.founder_species != "amberleaf" or key in ("water_storage", "insulation")))
    }


def decision(action, justification, metric="population", direction="same"):
    return {"action": action, "justification": justification,
            "prediction": {"metric": metric, "direction": direction}}


def introduction_observation(world):
    census = world.census()
    choices = {}
    for key, profile in c.FOUNDER_SPECIES.items():
        if key == "sporecap" and world.ecology not in c.COEVOLUTION_ECOLOGIES:
            continue
        resources = {food: census["biomass"][food] for food in profile.spec.diet if food in c.PATCHES}
        moisture = [tile.moisture for tile in world.tiles if not tile.water and .34 <= tile.cover < .46] if (
            profile.kind == "Producer") else []
        availability = (sum(moisture)/len(moisture) if moisture else
                        sum(amount/c.CARRYING_CAPACITIES[food] for food, amount in resources.items()))
        if key == "sporecap":
            litter = [tile.detritus for tile in world.tiles if not tile.water and tile.cover >= .53]
            availability = sum(litter)/max(1, len(litter))
        choices[key] = {
            "label": profile.spec.name, "class": profile.kind, "niche": profile.niche, "diet": profile.spec.diet,
            "speed": profile.spec.speed, "maintenance": profile.spec.maintenance,
            "food_biomass": resources,
            "resource_availability": round(availability, 3),
        }
    return {"phase": "choose_species", "year": world.tick//c.YEAR,
            "season": world.weather.season, "choices": choices}


def habitat_choice(observation):
    action = max(observation["choices"], key=lambda key: observation["choices"][key]["resource_availability"])
    entry = observation["choices"][action]
    return decision(action, f"{entry['label']} has the strongest available resource supply.")


def validate(raw, observation):
    fields = {"action", "justification", "prediction"}
    extended = "evolution" in observation and isinstance(raw, dict) and raw.get("action") == "invest"
    if not isinstance(raw, dict) or set(raw) != (fields | {"investments"} if extended else fields):
        raise ValueError("Invalid decision fields")
    action, reason, prediction = raw["action"], raw["justification"], raw["prediction"]
    if extended:
        if evo.cost(raw["investments"], observation["choices"]) == 0:
            raise ValueError("Invest requires at least one purchase")
    elif not isinstance(action, str) or action not in observation["choices"] or (
            "evolution" in observation and action != "hold"):
        raise ValueError("Illegal choice")
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 240:
        raise ValueError("Justification must contain 1 to 240 characters")
    if (not isinstance(prediction, dict) or set(prediction) != {"metric", "direction"}
            or prediction["metric"] not in METRICS or prediction["direction"] not in DIRECTIONS):
        raise ValueError("Invalid prediction")
    clean = decision(action, " ".join(reason.split()), prediction["metric"], prediction["direction"])
    if extended:
        clean["investments"] = raw["investments"].copy()
    return clean


def apply(world, choice):
    action = choice["action"]
    if world.evolution:
        if action == "invest":
            evo.cost(choice["investments"], options(world))
            evo.invest(world.evolution, choice["investments"])
        elif action != "hold":
            raise ValueError("Intervention is unavailable")
        return
    if action not in options(world) or world.slots != 0:
        raise ValueError("Intervention is unavailable")
    world.pending = action
    world.slots = world.variant_slots if action != "hold" else 0


def rule(observation):
    latest = observation["recent"]
    dry_share = latest["dry_share"]
    drought = latest["dehydration_death_share"]
    if "water_storage" in observation["choices"] and (dry_share >= .25 or (drought or 0.) >= .18):
        return decision("water_storage", f"WATER-01 dry share {dry_share:.2f} >= .25 or "
                        f"dehydration share {drought} >= .18", "dehydration_death_share", "down")
    if "scavenging" in observation["choices"] and latest["glowcap_biomass"] < 20.:
        return decision("scavenging", f"FOOD-01 glowcap biomass {latest['glowcap_biomass']:.1f} < 20",
                        "population", "up")
    return decision("hold", f"HOLD-01 dry share {dry_share:.2f}, dehydration share {drought}, "
                    f"glowcap biomass {latest['glowcap_biomass']:.1f}")


def forage_rule(observation):
    deaths = {}
    for row in observation["history"]:
        for cause, count in row["causes"].get(c.FOUNDER, {}).items():
            deaths[cause] = deaths.get(cause, 0) + count
    total = sum(deaths.values())
    starving = deaths.get("starvation", 0) / total if total else 0.
    fungi = observation["recent"]["glowcap_biomass"]
    if "scavenging" in observation["choices"] and (fungi < 12 or starving >= .25):
        return decision("scavenging", f"FORAGE-01 fungi {fungi:.1f} < 12 or starvation {starving:.0%} >= 25%",
                        "population", "up")
    return decision("hold", f"FORAGE-HOLD fungi {fungi:.1f}, starvation {starving:.0%}, or no eligible parents")


def winter_rule(observation):
    weather = [season for row in observation["history"] for season in row["weather"]]
    snowy = sum(season["snow"] for season in weather) / len(weather) if weather else 0.
    if "insulation" in observation["choices"] and snowy >= .18:
        return decision("insulation", f"WINTER-01 snow in {snowy:.0%} of observed seasons (threshold 18%)",
                        "population", "up")
    return decision("hold", f"WINTER-HOLD snow in {snowy:.0%} of observed seasons or no eligible parents")


RULES = {"heuristic": rule, "foraging": forage_rule, "seasonal": winter_rule}


def portfolio(order, observation, reason):
    choices = observation["choices"]
    names = []
    for key in order:
        if key in choices and key != "hold":
            candidate = [*names, key]
            try:
                evo.cost(candidate, choices)
            except ValueError:
                continue
            names = candidate
    result = decision("invest" if names else "hold", reason, "population", "up" if names else "same")
    if names:
        result["investments"] = names
    return result


def evolutionary_rule(strategy, observation):
    info = observation["evolution"]
    recent = observation["recent"]
    mortality = observation["mortality"]
    predation = mortality.get("predation", 0) + mortality.get("injury", 0)
    drought = recent["dry_share"] >= .40
    snowy = info["snow_share"] >= .30
    low_forage = info["understory"] < .53
    wet_patches = recent["glowcap_biomass"] >= 150
    if strategy == "expansionist":
        order = ("fertility", "roam", "speed", "light_frame")
        reason = "Recruit earlier and spread rapidly while paying the movement and upkeep costs."
    elif strategy == "preservationist":
        order = ("water_storage" if drought else "insulation" if snowy else "armor",
                 "cautious", "shelter", "metabolism", "camouflage")
        reason = "Prioritize survival against the observed weather and maintain a cautious range."
    elif strategy == "specialist":
        order = ("browse", "sense", "metabolism") if wet_patches and low_forage else (
            "glean", "scavenging", "metabolism")
        reason = "Prefer fungal and plant patches under scarce understory or specialize in gleaning when it is available."
    elif strategy == "generalist":
        order = ("sense", "metabolism", "camouflage", "fertility", "water_storage")
        reason = "Maintain flexible search, affordable energy use and protection across conditions."
    elif strategy == "opportunist":
        order = ("bold", "fertility", "speed", "roam") if wet_patches or info["understory"] >= .78 else ()
        reason = "Invest in growth only when patches or understory indicate a current surplus."
    elif strategy == "minimalist":
        order = ("metabolism", "shelter", "glean")
        reason = "Spend on lower recurring maintenance and use nearby understory."
    elif strategy == "ecologist":
        order = ("glean", "shelter", "metabolism", "cautious") if info["native_shift"] > .08 else (
            "shelter", "glean")
        reason = "Reduce patch competition and roaming, with extra restraint after native declines."
    elif drought or mortality.get("dehydration", 0) > predation and mortality.get("dehydration", 0) > 0:
        order, reason = ("water_storage", "metabolism", "shelter"), "Observed drought or dehydration favors water retention."
    elif snowy:
        order, reason = ("insulation", "metabolism", "sense"), "Frequent snow favors mobility and lower maintenance."
    elif predation > mortality.get("starvation", 0) and predation > 0:
        order, reason = ("armor", "cautious", "camouflage"), "Injury and predation favor a defensive investment."
    elif low_forage:
        order, reason = ("browse", "sense", "metabolism"), "Scarce understory favors finding and feeding on patches."
    else:
        order, reason = ("fertility", "roam", "sense"), "Available forage favors recruitment and dispersal."
    return portfolio(order, observation, reason)


def choose(strategy, observation, rng, adapter=None):
    started = perf_counter()
    telemetry = {"strategy": strategy, "source": "local", "attempts": 0, "api_calls": 0,
                 "usage": None, "billed_usd": 0., "estimated_usd": 0., "error": None}
    if strategy in ("gemini", "mock"):
        telemetry.update(source="live" if strategy == "gemini" else "synthetic",
                         attempts=1, api_calls=int(strategy == "gemini"), provider="Google",
                         model=adapter.model, prompt_version=PROMPT_VERSION,
                         billed_usd=None if strategy == "gemini" else 0., estimated_usd=None)
    try:
        if observation.get("phase") == "choose_species" and strategy not in ("random", "python", "gemini", "mock"):
            raw = habitat_choice(observation)
        elif strategy == "passive":
            raw = decision("hold", "PASSIVE-01 allows inherited variation and natural selection.")
        elif strategy == "random":
            pool = list(observation["choices"])
            draw = rng.randrange(len(pool))
            if "evolution" in observation:
                order = pool[draw:] + pool[1:draw] if draw else []
                raw = portfolio(order, observation, f"Seeded draw {draw} sets the order of legal investments.")
            else:
                raw = decision(pool[draw], f"RANDOM-01 draw {draw} from {', '.join(pool)}")
        elif strategy in EVOLUTION_PROGRAMS and "evolution" in observation:
            raw = evolutionary_rule(strategy, observation)
        elif strategy in RULES:
            raw = RULES[strategy](observation)
        elif strategy in ("python", "human"):
            try:
                raw = adapter(deepcopy(observation))
            except Exception as error:
                raise ValueError(f"Local policy failed ({type(error).__name__})") from None
        else:
            payload = adapter(deepcopy(observation))
            telemetry["served_model"] = payload.get("modelVersion")
            usage = payload.get("usageMetadata")
            telemetry["usage"] = usage if isinstance(usage, dict) else None
            telemetry["estimated_usd"] = adapter.estimate(telemetry["usage"])
            if adapter.rates:
                telemetry["rate_date"] = adapter.rates["date"]
            parts = payload["candidates"][0]["content"]["parts"]
            raw = json.loads("".join(part["text"] for part in parts if not part.get("thought")))
        validated = validate(raw, observation)
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, OSError) as error:
        # Provider errors can include request details. Record only normalized metadata.
        telemetry["error"] = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
        if observation.get("phase") == "choose_species":
            validated = habitat_choice(observation)
        else:
            validated = decision("hold", "Fallback hold after a rejected or unavailable decision.")
    telemetry["latency_ms"] = round((perf_counter() - started) * 1000, 2)
    return validated, telemetry


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Gemini:
    def __init__(self, model, key="", rates=None, transport=None):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", model):
            raise ValueError("Set GEMINI_MODEL to a Gemini model ID")
        self.model = model
        self._key = key
        self.rates = rates
        self.transport = transport or self.request

    @classmethod
    def local(cls, rates=None):
        values = {}
        path = Path(".env")
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                name, _, value = line.partition("=")
                if name.strip() in {"GEMINI_MODEL", "GEMINI_API_KEY"}:
                    values[name.strip()] = value.strip().strip('"\'')
        key = os.environ.get("GEMINI_API_KEY") or values.get("GEMINI_API_KEY")
        model = os.environ.get("GEMINI_MODEL") or values.get("GEMINI_MODEL")
        if not key or not model:
            raise ValueError("Set GEMINI_API_KEY and GEMINI_MODEL in the local .env")
        return cls(model, key=key, rates=rates)

    def __call__(self, observation):
        prompt = (
            "Choose a woodland game intervention using only this observation. Return a JSON object "
            "with exactly action, justification (max 240 characters), and prediction with metric "
            f"from {METRICS} and direction from {DIRECTIONS}. The legal actions are the keys in choices."
            f"\nObservation:\n{json.dumps(observation)}"
        )
        return self.transport(prompt)

    def request(self, prompt):
        request = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"Content-Type": "application/json", "x-goog-api-key": self._key},
            data=json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                             "generationConfig": {"responseMimeType": "application/json",
                                                  "maxOutputTokens": 1024}}).encode(),
        )
        try:
            with build_opener(NoRedirect).open(request, timeout=20) as response:
                return json.loads(response.read(1_000_001))
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise TimeoutError("Gemini timed out") from None
            raise

    def estimate(self, usage):
        if not self.rates or not usage:
            return None
        counts = [usage.get(field, default) for field, default in (
            ("promptTokenCount", None), ("candidatesTokenCount", None), ("thoughtsTokenCount", 0)
        )]
        if any(type(value) is not int or value < 0 for value in counts):
            return None
        prompt, response, thought = counts
        return round((prompt * self.rates["input"] + (response + thought) * self.rates["output"]) / 1e6, 9)


def mock_transport(prompt):
    observation = json.loads(prompt.split("\nObservation:\n", 1)[1])
    if observation.get("phase") == "choose_species":
        chosen = habitat_choice(observation)
    else:
        action = "camouflage" if "camouflage" in observation["choices"] else "hold"
        chosen = decision(action, "Synthetic response using the observed legal choices.", "carrier_share", "up")
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(chosen)}]}}],
            "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 34}}
