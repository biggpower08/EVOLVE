"""Favor a viable newcomer niche with limited pressure on native species."""

from .. import config as c
from ..policy import decision, portfolio


def choose(observation, rng):
    recent = observation["recent"]
    if any(recent["population"][s] == 0 for s in c.NATIVES):
        return decision("hold", "A native species is gone. Avoid further competitive investment.")
    if recent["carrion"] >= 1:
        return portfolio(
            ("carrion_digest", "metabolism"),
            observation,
            "Use available carrion and reduce upkeep before investing in competition or recruitment.",
        )
    if recent["deaths"].get(c.FOUNDER, 0) > recent["births"].get(c.FOUNDER, 0):
        return portfolio(
            ("metabolism",), observation,
            "Newcomer deaths exceeded births. Lower food demand without accelerating reproduction.",
        )
    return decision("hold", "No recruitment deficit or substantial carrion stock calls for a change.")
