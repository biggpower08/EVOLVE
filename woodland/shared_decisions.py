"""Versioned ecological disclosure and offline participant adapters for Pass 6A."""

from copy import deepcopy
from dataclasses import asdict
import json
from queue import Empty, Queue
from threading import Thread

from . import config as c, evolution as evo, policy

CONTRACT = "woodland-experiment-decision-v1"
PROMPT = "woodland-experiment-prompt-v1"
METRICS = ("slug_population", "native_richness", "glowcap_biomass")
DIRECTIONS = ("up", "down", "same")
MAX_TEXT = 400
MAX_RESPONSE = 8000
PUBLIC_FIELDS = (
    "tick", "population", "biomass", "occupied_tiles", "births", "deaths", "causes", "weather",
    "mature_founders", "founder_inherited_prefix_lengths", "fruit_stock", "carrion",
    "soil_nutrients", "mean_land_detritus", "mean_land_moisture", "resource_flows", "food_web",
    "lineage_observations",
)


def public_year(row):
    result = {key: row[key] for key in PUBLIC_FIELDS if key in row}
    if "food_web" in result:
        food = result["food_web"]
        result["food_web"] = {
            "interactions": [{key: edge[key] for key in ("actor", "source", "interaction", "events", "material", "energy")}
                             for edge in food["interactions"]],
        }
    if "lineage_observations" in result:
        source = result["lineage_observations"]
        result["lineage_observations"] = {key: source[key] for key in (
            "census_phenotype", "survivor_ticks", "survivor_energy_change", "survivor_distance",
            "reachable_food", "reachability_samples", "sampled_behavior", "first_acquired_tick",
        ) if key in source}
    return result


def observe(world, recent, history, decisions, interval):
    choices = {key: option for key, option in policy.options(world).items()
               if option.get("channel") != "behavior"}
    inherited = recent.get("lineage_observations", {}).get("first_acquired_tick", {})
    prefix = recent["founder_inherited_prefix_lengths"]
    purchase_ticks = [entry["tick"] for entry in decisions for _ in entry["choice"]["investments"]]
    genome = world.evolution.genome
    if len(purchase_ticks) != len(genome):
        raise ValueError("Decision ledger does not match the inherited queue")
    return deepcopy({
        "contract": CONTRACT, "tick": world.tick, "decision_number": len(decisions)+1,
        "prediction_target_tick": world.tick+interval*c.YEAR, "remaining_budget": evo.BUDGET,
        "weather_now": asdict(world.weather),
        "evolution": {"annual_budget": evo.BUDGET, "queued_genome": list(genome)},
        "choices": choices, "recent": public_year(recent), "history": [public_year(row) for row in history],
        "acquisitions": [
            {"slot": slot, "trait": trait, "paid_tick": purchase_ticks[slot-1],
             "first_acquired_tick": inherited.get(slot),
             "delay_ticks": inherited[slot]-purchase_ticks[slot-1] if slot in inherited else None,
             "living_carriers": sum(count for p, count in prefix.items() if int(p) >= slot)}
            for slot, trait in enumerate(genome, 1)
        ],
    })


TEXT = {"type": "string", "minLength": 1, "maxLength": MAX_TEXT}


def _object(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


SCHEMA = _object({
    "contract": {"const": CONTRACT},
    "action": {"enum": ["invest", "hold"]},
    "investments": {"type": "array", "maxItems": 4, "uniqueItems": True, "items": {"type": "string"}},
    "problem": TEXT, "benefit": TEXT, "cost": TEXT,
    "alternatives": {"type": "array", "minItems": 1, "maxItems": 4,
                     "items": _object({"action": {"type": "string"}, "reason": TEXT})},
    "prediction": _object({"metric": {"enum": list(METRICS)}, "direction": {"enum": list(DIRECTIONS)}}),
})


def _text(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= MAX_TEXT:
        raise ValueError("Each explanation needs 1 to 400 characters.")
    return " ".join(value.split())


def validate(raw, observation):
    if isinstance(raw, str):
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Response exceeds the contract limit.")
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError):
            raise ValueError("Response must be one JSON object.") from None
    if not isinstance(raw, dict) or raw.keys() != SCHEMA["properties"].keys() or raw["contract"] != CONTRACT:
        raise ValueError("Invalid decision shape or contract version.")
    action, investments, alternatives, prediction = (raw[k] for k in ("action", "investments", "alternatives", "prediction"))
    choices = observation["choices"]
    if action not in ("invest", "hold") or type(investments) is not list or bool(investments) != (action == "invest"):
        raise ValueError("Invest requires purchases. Hold requires an empty list.")
    price = evo.cost(investments, choices)
    if price > observation["remaining_budget"]:
        raise ValueError("Insufficient budget.")
    if not isinstance(alternatives, list) or not 1 <= len(alternatives) <= 4:
        raise ValueError("Describe one to four legal alternatives.")
    cleaned = []
    for entry in alternatives:
        if (not isinstance(entry, dict) or set(entry) != {"action", "reason"} or
                not isinstance(entry["action"], str) or entry["action"] not in choices):
            raise ValueError("An alternative is unavailable or malformed.")
        cleaned.append({"action": entry["action"], "reason": _text(entry["reason"])})
    if (not isinstance(prediction, dict) or set(prediction) != {"metric", "direction"} or
            prediction["metric"] not in METRICS or prediction["direction"] not in DIRECTIONS):
        raise ValueError("Choose a listed prediction metric and direction.")
    return {
        "contract": CONTRACT, "action": action, "investments": list(investments),
        **{key: _text(raw[key]) for key in ("problem", "benefit", "cost")},
        "alternatives": cleaned, "prediction": dict(prediction),
    }, price


def describe(investments=(), *, problem="No directed change.", benefit="Observe natural changes.",
             cost="No points spent.", alternative="hold", reason="Leave inherited traits unchanged.",
             metric="slug_population", direction="same"):
    return {
        "contract": CONTRACT, "action": "invest" if investments else "hold", "investments": list(investments),
        "problem": problem, "benefit": benefit, "cost": cost,
        "alternatives": [{"action": alternative, "reason": reason}],
        "prediction": {"metric": metric, "direction": direction},
    }


def apply_recorded(recorder, observation, choice):
    """Derive the established replay operation from one accepted public choice."""
    operation = policy.decision(choice["action"], choice["benefit"][:240])
    if choice["investments"]:
        operation["investments"] = choice["investments"]
    replay_observation = {key: observation[key] for key in ("evolution", "choices")}
    policy.apply(recorder.world, policy.validate(operation, replay_observation))
    recorder.event("decision", observation=replay_observation, choice=operation,
                   telemetry={"strategy": f"shared_{recorder.strategy}", "api_calls": 0})


def model_prompt(observation):
    return (
        "Choose an inherited intervention for Lantern slugs under the supplied budget. Use only this "
        "observation. State the ecological problem, compare legal alternatives, name the benefit and "
        "cost, and predict the change by the target tick. Hold if evidence is weak. Return one JSON object "
        f"matching the supplied schema. Prompt {PROMPT}.\n"
        + json.dumps(observation, ensure_ascii=False, separators=(",", ":"))
    )


class ModelParticipant:
    """Transport accepts prompt, schema, and timeout and receives no simulator state."""

    def __init__(self, transport, model_id, timeout=2.):
        if timeout <= 0:
            raise ValueError("Timeout must be positive.")
        self.transport, self.model_id, self.timeout = transport, model_id, timeout

    def propose(self, observation):
        queue = Queue(maxsize=1)
        prompt, schema = model_prompt(observation), deepcopy(SCHEMA)

        def invoke():
            try:
                queue.put((True, self.transport(prompt, schema, self.timeout)))
            except Exception:
                queue.put((False, None))

        Thread(target=invoke, daemon=True).start()
        try:
            ok, raw = queue.get(timeout=self.timeout)
        except Empty:
            raise TimeoutError("Provider timed out.") from None
        if not ok:
            raise ValueError("Provider failed to return a response.")
        return raw, {"model": self.model_id, "prompt": PROMPT}


class StopRequests(ValueError):
    """A safe hold boundary for a refused or indeterminate provider request."""


def mock_transport(prompt, schema, timeout):
    observation = json.loads(prompt.split("\n", 1)[1])
    legal = observation["choices"]
    if observation["decision_number"] == 1:
        return "This deliberately exercises a malformed response and retry."
    if "carrion_digest" in legal and observation["recent"].get("carrion", 0.) > 0:
        return json.dumps(describe(
            ("carrion_digest",), problem="The slugs depend heavily on fungi.",
            benefit="Test whether some of the lineage can use carrion.",
            cost="Digestive allocation shifts away from another food.",
            direction="same",
        ))
    return json.dumps(describe())


def resolve(propose, observation, *, attempts=2, on_error=None):
    failures = []
    index = 0
    while attempts is None or index < attempts:
        index += 1
        try:
            raw, metadata = propose(deepcopy(observation))
            choice, price = validate(raw, observation)
            return choice, price, failures, metadata
        except (ValueError, TimeoutError) as exc:
            failures.append({"attempt": index, "kind": type(exc).__name__, "reason": str(exc)})
            if on_error:
                on_error(str(exc))
            if isinstance(exc, (TimeoutError, StopRequests)):
                break
    choice, price = validate(describe(problem="No valid response arrived within the retry policy."), observation)
    return choice, price, failures, {"fallback": "hold"}


def metric_value(row, metric):
    if metric == "slug_population":
        return row["population"][c.FOUNDER]
    if metric == "native_richness":
        return sum(row["population"][species] > 0 for species in c.NATIVES)
    return row["biomass"]["glowcap"]


def score_prediction(entry, future):
    metric = entry["choice"]["prediction"]["metric"]
    previous, current = metric_value(entry["observation"]["recent"], metric), metric_value(future, metric)
    direction = "up" if current > previous else "down" if current < previous else "same"
    return {"metric": metric, "from": previous, "to": current, "actual": direction,
            "target_tick": future["tick"], "correct": direction == entry["choice"]["prediction"]["direction"]}
