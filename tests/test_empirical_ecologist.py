from woodland import config as c, evolution as evo
from woodland.controllers.empirical_ecologist import EmpiricalEcologist


def observation(year, *, net=-3, share=0, accessible=0., queue=(), native_replacing=True):
    population = {s: 40 for s in c.SPECIES}
    population[c.FOUNDER] = 40
    carriers = round(40*share)
    recent = {
        "tick": year*c.YEAR, "population": population,
        "births": {**{s: int(native_replacing) for s in c.NATIVES}, c.FOUNDER: 12+net},
        "deaths": {**{s: 1 for s in c.NATIVES}, c.FOUNDER: 12},
        "causes": {c.FOUNDER: {"predation": 10, "aging": 2}},
        "resource_flows": {"food:forager:fungi:energy": 30.}, "weather": [],
        "food_web": {"interactions": []}, "carrion": 500., "fruit_stock": 500.,
        "founder_inherited_prefix_lengths": {0: 40-carriers, 1: carriers},
        "lineage_observations": {
            "census_phenotype": {
                "carriers": {"count": carriers, "means": {"energy": .85, "hydration": .85,
                                                         "cover_visibility_multiplier": .85}},
                "others": {"count": 40-carriers, "means": {"energy": .85, "hydration": .85}},
            },
            "reachable_food": {"fruit": accessible, "carrion": accessible},
            "survivor_ticks": {"adult": 1500}, "survivor_energy_change": {},
        },
    }
    return {"recent": recent, "research": {"previous": {"population": population}},
            "evolution": {"queued_genome": list(queue)},
            "choices": evo.options(evo.Evolution("temperate", 0, genome=list(queue)), True, web_lineage="lantern_slug")}


def test_probe_waits_for_observed_expression_and_records_revision():
    controller = EmpiricalEcologist()
    choice, record = controller.choose(observation(11))
    assert choice["investments"] == ["camouflage"]
    assert record["selected"]["prior_pairs"]
    choice, record = controller.choose(observation(12, share=.5, queue=("camouflage",)))
    assert choice["action"] == "hold" and record["status"] == "waiting_for_expression"
    choice, record = controller.choose(observation(13, net=-9, share=.64, queue=("camouflage",),
                                                   native_replacing=False))
    assert record["review"]["updated_correction"][0] < 0
    assert record["review"]["updated_correction"][1] < 0
    assert controller.purchases[0]["observations"][-1]["expressed"] == .85
    assert "camouflage" not in choice.get("investments", ())


def test_reachable_food_and_viable_headroom_change_eligibility():
    _, dry = EmpiricalEcologist().choose(observation(11, net=15, accessible=0.))
    _, wet = EmpiricalEcologist().choose(observation(11, net=15, accessible=.08))
    entries = [next(a for a in case["alternatives"] if a["trait"] == "fruit_digest") for case in (dry, wet)]
    assert not entries[0]["checks"]["reachable_food"]
    assert entries[1]["checks"]["reachable_food"]
    assert entries[1]["slug"] < 0 and entries[1]["native"] > 0 and entries[1]["eligible"]
