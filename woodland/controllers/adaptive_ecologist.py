"""Observation-based comparison of inherited portfolios for Pass 5B."""

from itertools import combinations

from .. import config as c, evolution as evo
from ..policy import decision


def portfolios(choices):
    """Enumerate affordable action sets, including hold."""
    yield (), 0
    actions = sorted(choices.keys() - {"hold"})
    for size in range(1, min(evo.BUDGET, len(actions)) + 1):
        for names in combinations(actions, size):
            try:
                yield names, evo.cost(list(names), choices)
            except ValueError:
                continue


def purchase(names, reason):
    if not names:
        return decision("hold", reason)
    return {**decision("invest", reason), "investments": list(names)}


def _signals(recent, history):
    population = recent["population"]
    changes = [row for row in (*history, recent) if row["births"] or row["deaths"]]
    births = sum(row["births"].get(c.FOUNDER, 0) for row in changes)
    deaths = sum(row["deaths"].get(c.FOUNDER, 0) for row in changes)
    causes = {
        cause: sum(row.get("causes", {}).get(c.FOUNDER, {}).get(cause, 0) for row in changes)
        for cause in ("starvation", "predation", "dehydration")
    }
    older = history[0] if history else recent
    native_decline = max(
        0., *[1 - population[s]/max(1, older["population"][s]) for s in c.NATIVES]
    )
    fungus = recent["biomass"]["glowcap"]
    fungi_decline = max(0., 1-fungus/max(1., older["biomass"]["glowcap"]))
    use = {key: 0. for key in ("carrion", "fruit")}
    for edge in recent.get("food_web", {}).get("interactions", ()):
        if edge["actor"] in c.NATIVES and edge["interaction"] in use:
            use[edge["interaction"]] += edge["material"]
    return {
        "recruitment_deficit": max(0., deaths-births)/max(1, deaths),
        "starvation": causes["starvation"]/max(1, deaths),
        "predation": causes["predation"]/max(1, deaths),
        "dehydration": causes["dehydration"]/max(1, deaths),
        "native_decline": native_decline,
        "fungal_pressure": min(1., 3*fungi_decline + max(0., (70-fungus)/70)),
        "carrion_slack": min(1., recent["carrion"]/(2+use["carrion"])),
        "fruit_slack": min(1., recent["fruit_stock"]/(20+use["fruit"])),
        "dry_share": sum(event["dry"] for event in recent.get("weather", ()))/4,
    }


def assess(observation):
    """Return a decision and an auditable ranking of competing observed-state forecasts."""
    recent = observation["recent"]
    s = _signals(recent, observation["research"]["history"])
    pressure = s["native_decline"] + s["fungal_pressure"]
    deficit, hungry = s["recruitment_deficit"], s["starvation"]
    # Relative directional proxies. These are decision weights, not calibrated abundance predictions.
    effects = {
        "fertility": (.10 + .85*deficit - .4*hungry, -.18 - .65*pressure),
        "metabolism": (.09 + .60*hungry, .10 + .28*pressure),
        "sense": (.06 + .47*hungry, -.06 - .26*pressure),
        "speed": (.03 + .30*s["predation"], -.12 - .15*pressure),
        "water_storage": (.02 + .95*s["dehydration"] + .30*s["dry_share"], .02),
        "camouflage": (.03 + .80*s["predation"], -.55*s["predation"]),
        "armor": (-.06 + .95*s["predation"], -.37*s["predation"]),
        "light_frame": (-.04 + .19*s["predation"], -.12),
        "insulation": (-.05, .00),
        "night_vision": (-.01 + .22*hungry, -.04 - .14*pressure),
        "carrion_digest": (.34*s["carrion_slack"] - .16, .40*s["carrion_slack"]*pressure - .20*(1-s["carrion_slack"])),
        "fruit_digest": (.36*s["fruit_slack"] - .17, .30*s["fruit_slack"]*s["fungal_pressure"] - .20*(1-s["fruit_slack"])),
    }
    native_weight = 1. + 1.6*s["native_decline"]
    scores = {key: slug + native_weight*native for key, (slug, native) in effects.items()}
    queue = observation["evolution"]["queued_genome"]
    carriers = recent["founder_inherited_prefix_lengths"]
    inherited = sum(int(prefix)*count for prefix, count in carriers.items())/max(1, sum(carriers.values()))
    backlog = max(0., len(queue)-inherited)
    ranked = []
    for names, cost in portfolios(observation["choices"]):
        ordered = tuple(sorted(names, key=lambda name: (-scores.get(name, 0.), name)))
        forecasts = [effects.get(name, (0., 0.)) for name in ordered]
        weights = [.65**(backlog+index) for index in range(len(ordered))]
        slug = sum(weight*estimate[0] for weight, estimate in zip(weights, forecasts))
        native = sum(weight*estimate[1] for weight, estimate in zip(weights, forecasts))
        ranked.append({
            "investments": list(ordered), "cost": cost, "slug_replacement_proxy": slug,
            "native_prosperity_proxy": native, "priority": slug + native_weight*native - .045*cost,
        })
    ranked.sort(key=lambda entry: (-entry["priority"], entry["cost"], entry["investments"]))
    chosen = ranked[0]
    reason = (
        f"Compared {len(ranked)} portfolios. Proxy changes for replacement and native prosperity "
        f"are {chosen['slug_replacement_proxy']:+.2f} and {chosen['native_prosperity_proxy']:+.2f}; "
        f"mean unacquired queue {backlog:.1f}."
    )
    return purchase(chosen["investments"], reason), {
        "signals": s, "native_weight": native_weight, "mean_unacquired_queue": backlog,
        "candidate_count": len(ranked), "hold": next(row for row in ranked if not row["investments"]),
        "top_candidates": ranked[:5],
    }
