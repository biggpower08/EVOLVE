"""Conservative one-purchase probes informed by the frozen Pass 5C contrasts."""

from math import sqrt
from statistics import mean

from .. import config as c
from .adaptive_ecologist import purchase

# Curated three-year treatment-minus-passive pairs from c001584, in seed order.
# Fields are net slug recruits and the count of thriving natives.
EVIDENCE_COMMIT = "c0015844c7087c28ffc79190352a8f0d861aa940"
EVIDENCE_SEEDS = (5527, 5563, 5591, 5623)
EVIDENCE = {
    "metabolism": ((-1, -1), (0, 1), (-6, 0), (5, -1)),
    "fertility": ((-2, -1), (0, -1), (-3, -1), (9, -2)),
    "speed": ((-2, -1), (0, -1), (-7, -1), (5, 0)),
    "armor": ((-3, -1), (-4, 0), (-6, 0), (4, -1)),
    "camouflage": ((0, -1), (0, 0), (-1, 1), (6, 0)),
    "light_frame": ((1, 1), (-4, 0), (-2, -1), (6, 0)),
    "fruit_digest": ((-3, 0), (-4, 1), (-8, 1), (1, 1)),
    "carrion_digest": ((-2, 1), (-6, 0), (0, -1), (4, 0)),
}
PREDATION_FRACTIONS = (0., 1., 0., 1.)
LIGHT_FRAME_DROUGHT = (-3, -3, -5, -3)
FAMILY = {
    "metabolism": "energy", "fertility": "recruitment", "speed": "movement",
    "armor": "defense", "camouflage": "defense", "light_frame": "movement",
    "fruit_digest": "food_switch", "carrion_digest": "food_switch",
}
PHENOTYPE = {
    "metabolism": "maintenance_factor", "fertility": "base_birth_threshold", "speed": "movement_capacity",
    "armor": "strike_damage_multiplier", "camouflage": "cover_visibility_multiplier",
    "light_frame": "movement_capacity", "fruit_digest": "fruit_efficiency", "carrion_digest": "carrion_efficiency",
}
MIN_EXPOSURE = .35
MIN_OBSERVATION_YEARS = 2


def _clamp(value, low=0., high=1.):
    return min(high, max(low, value))


def _observation(row, previous):
    size = row["population"][c.FOUNDER]
    births, deaths = (row[key].get(c.FOUNDER, 0) for key in ("births", "deaths"))
    causes = row.get("causes", {}).get(c.FOUNDER, {})
    decline = max(_clamp(1-row["population"][s]/max(1, previous["population"][s])) for s in c.NATIVES)
    # This is a local native replacement proxy. The evaluation uses actual prosperity separately.
    native_replacing = sum(row["births"].get(s, 0) >= row["deaths"].get(s, 0)
                           and row["population"][s] > 0 for s in c.NATIVES)
    ledger = row["lineage_observations"]
    groups = ledger["census_phenotype"]
    energy = sum(g["count"]*g["means"].get("energy", 0.) for g in groups.values())/max(1, size)
    hydration = sum(g["count"]*g["means"].get("hydration", 0.) for g in groups.values())/max(1, size)
    flow = row["resource_flows"]
    intake = {food: flow.get(f"food:{c.FOUNDER}:{food}:energy", 0.) for food in ("fruit", "carrion", "fungi", "detritus")}
    ticks = sum(ledger["survivor_ticks"].values())
    return {
        "tick": row["tick"], "count": size, "births": births, "deaths": deaths,
        "net_recruits": births-deaths, "native_replacing": native_replacing, "native_decline": decline,
        "native_lost": [s for s in c.NATIVES if row["population"][s] == 0],
        "predation": causes.get("predation", 0)/max(1, deaths),
        "starvation": causes.get("starvation", 0)/max(1, deaths),
        "dehydration": causes.get("dehydration", 0)/max(1, deaths),
        "mean_energy": energy, "mean_hydration": hydration,
        "reserve_change_per_tick": sum(ledger["survivor_energy_change"].values())/max(1, ticks),
        "food_energy_by_resource": intake, "intake_per_tick": sum(intake.values())/max(1, ticks),
        "dry_share": sum(weather["dry"] for weather in row["weather"])/4,
        "reachable": ledger["reachable_food"],
        "native_food_use": {food: sum(edge["material"] for edge in row["food_web"]["interactions"]
                                    if edge["actor"] in c.NATIVES and edge["interaction"] == food)
                            for food in ("fruit", "carrion", "fungi")},
        "prefix_lengths": row["founder_inherited_prefix_lengths"],
        "latest_slot_phenotype": groups,
    }


def _prior(trait, predation):
    rows = EVIDENCE[trait]
    defense = trait in ("armor", "camouflage", "light_frame")
    weights = [1-.45*abs(predation-p) if defense else 1. for p in PREDATION_FRACTIONS]
    averages = [sum(w*r[i] for w, r in zip(weights, rows))/sum(weights) for i in (0, 1)]
    spread = [sqrt(sum(w*(r[i]-averages[i])**2 for w, r in zip(weights, rows))/sum(weights)) for i in (0, 1)]
    # Shrink small-sample means and keep an uncertainty floor for transfer to a new ecology.
    return [.6*averages[0], .6*averages[1]], [max(1.5, spread[0]/2), max(.35, spread[1]/2)]


class EmpiricalEcologist:
    def __init__(self):
        self.last = None
        self.corrections = {}
        self.purchases = []

    def review(self, recent, previous):
        probe = self.last
        if not probe or probe["review"] is not None or recent["tick"] <= probe["tick"]:
            return None
        if probe["observations"] and recent["tick"] <= probe["observations"][-1]["tick"]:
            return None
        observed = _observation(recent, previous)
        slot = probe["slot"]
        exposure = sum(count for prefix, count in observed["prefix_lengths"].items() if int(prefix) >= slot)
        share = exposure/max(1, observed["count"])
        observed["exposure"] = share
        observed["expressed"] = observed["latest_slot_phenotype"]["carriers"]["means"].get(PHENOTYPE[probe["trait"]])
        observed["years_since_purchase"] = (recent["tick"]-probe["tick"])/c.YEAR
        probe["observations"].append(observed)
        if observed["years_since_purchase"] < MIN_OBSERVATION_YEARS or share < MIN_EXPOSURE or observed["expressed"] is None:
            return None
        settled = [row for row in probe["observations"][-2:] if row["exposure"] >= MIN_EXPOSURE]
        before = probe["before"]
        slug_change = 3*(mean(x["net_recruits"] for x in settled)-before["net_recruits"])
        native_change = mean(x["native_replacing"] for x in settled)-before["native_replacing"]
        food_change = mean(x["intake_per_tick"] for x in settled)-before["intake_per_tick"]
        reserve_change = mean(x["reserve_change_per_tick"] for x in settled)-before["reserve_change_per_tick"]
        family = FAMILY[probe["trait"]]
        old = self.corrections.get(family, (0., 0.))
        forecast = probe["forecast"]
        correction = (
            _clamp(.8*old[0] + .15*(slug_change-forecast["slug"]) +
                   (.25*_clamp(food_change*400., -1., 1.) if family == "food_switch" else 0.), -2., 2.),
            _clamp(.8*old[1] + .15*(native_change-forecast["native"]), -.5, .5),
        )
        self.corrections[family] = correction
        probe["review"] = {"at_tick": recent["tick"], "exposure": share, "slug_before_after_change": slug_change,
                           "native_before_after_change": native_change, "family": family,
                           "intake_per_tick_change": food_change, "net_reserve_per_tick_change": reserve_change,
                           "previous_correction": old, "updated_correction": correction,
                           "basis": "Within-world comparison with low weight. Native endpoint is annual replacement."}
        return probe["review"]

    def choose(self, observation):
        recent = observation["recent"]
        if "lineage_observations" not in recent:
            return purchase((), "Observe one year before buying an adaptation."), {"status": "baseline_observation"}
        previous = observation["research"]["previous"]
        review = self.review(recent, previous)
        o = _observation(recent, previous)
        deficit = _clamp(-o["net_recruits"]/8)
        deficit = max(deficit, _clamp((22-o["count"])/16))
        energetic = max(o["starvation"], _clamp((.79-o["mean_energy"])*5),
                        _clamp(-o["reserve_change_per_tick"]*120))
        moisture_risk = max(o["dry_share"], o["dehydration"], _clamp((.78-o["mean_hydration"])*6))
        problem = max({"recruitment": deficit, "energy": energetic, "predation": o["predation"],
                       "native_decline": o["native_decline"], "moisture": moisture_risk}.items(),
                      key=lambda item: item[1])[0]
        assessment = {"status": "assess", "observed": o, "problem": problem,
                      "evidence_commit": EVIDENCE_COMMIT, "evidence_seeds": EVIDENCE_SEEDS, "review": review,
                      "alternatives": []}
        if not o["count"] or o["native_lost"] or (self.last and self.last["review"] is None):
            assessment["status"] = "waiting_for_expression" if o["count"] and not o["native_lost"] else "lineage_or_native_loss"
            return purchase((), "Hold while the prior probe is unresolved or a lineage is absent."), assessment
        accessibility = {food: _clamp(o["reachable"][food]*5) for food in ("fruit", "carrion")}
        access = {food: access/(1+.065*o["native_food_use"][food]) for food, access in accessibility.items()}
        # Local biology supplies bounded transfer corrections to the measured priors.
        local = {
            "metabolism": (2.6*energetic + .35*deficit, .30*energetic),
            "fertility": (1.6*deficit - 2.*energetic, -.35*o["native_decline"]),
            "speed": (.8*o["predation"] - .9*energetic, -.12*o["native_decline"]),
            "armor": (2.*o["predation"] - 1.2*energetic, -.20*o["predation"]),
            "camouflage": (1.7*o["predation"] - .9*energetic, -.24*o["predation"]),
            "light_frame": (.4*o["predation"] + moisture_risk*mean(LIGHT_FRAME_DROUGHT), -.17*o["predation"]),
            "fruit_digest": (2.4*access["fruit"] - 1.9*(1-access["fruit"]) - energetic, .4*access["fruit"]),
            "carrion_digest": (2.0*access["carrion"] - 1.6*(1-access["carrion"]) - energetic, .3*access["carrion"]),
        }
        already = {entry["trait"] for entry in self.purchases}
        for trait, option in observation["choices"].items():
            if trait == "hold":
                continue
            option_record = {"trait": trait, "points": option["cost"], "biological_tradeoff": option["tradeoff"]}
            if trait not in EVIDENCE or trait in already:
                assessment["alternatives"].append({**option_record, "eligible": False,
                                                   "reason": "No isolated prior at this dose."})
                continue
            prior, uncertainty = _prior(trait, o["predation"])
            correction = self.corrections.get(FAMILY[trait], (0., 0.))
            slug, native = (prior[i]+local[trait][i]+correction[i] for i in (0, 1))
            supported_access = (not trait.endswith("_digest") or
                                o["reachable"][trait.split("_")[0]] >= .08)
            viable = slug >= 0 or (o["count"] >= 24 and o["net_recruits"] + slug/3 >= 2 and native > .20)
            bounded_native_cost = native >= -.30 or (deficit > .65 and native >= -.60 and o["native_decline"] < .25)
            eligible = viable and bounded_native_cost and supported_access
            priority = (1.+deficit)*slug/4 + (1.3+o["native_decline"])*native
            priority -= .22*uncertainty[0]/4 + .22*uncertainty[1] + .04*option["cost"]
            assessment["alternatives"].append({
                **option_record, "eligible": eligible, "priority": priority, "slug": slug, "native": native,
                "prior_pairs": EVIDENCE[trait], "shrunk_prior": prior, "context_adjustment": local[trait],
                "within_world_adjustment": correction, "uncertainty": uncertainty,
                "checks": {"reachable_food": supported_access, "slug_viability": viable,
                           "native_cost": bounded_native_cost},
            })
        candidates = [a for a in assessment["alternatives"] if a["eligible"] and a["priority"] >= .16]
        selected = max(candidates, key=lambda row: (row["priority"], row["trait"]), default=None)
        assessment["selected"] = selected
        assessment["hold_reference"] = {"slug": 0., "native": 0., "priority": 0.}
        if not selected:
            return purchase((), "Hold. No supported adaptation cleared the joint ecological margin."), assessment
        trait = selected["trait"]
        probe = {"trait": trait, "tick": recent["tick"], "slot": len(observation["evolution"]["queued_genome"])+1,
                 "before": o, "forecast": selected, "observations": [], "review": None}
        self.last = probe
        self.purchases.append(probe)
        return purchase((trait,), f"Probe {trait} for {problem}. Observe inheritance before the next purchase."), assessment
