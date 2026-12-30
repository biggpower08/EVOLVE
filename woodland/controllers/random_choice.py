"""Uniform draw from affordable inherited actions and hold."""

from ..policy import decision


def choose(observation, rng):
    action = rng.choice(sorted(observation["choices"]))
    if action == "hold":
        return decision("hold", "The seeded uniform draw selected hold.")
    return {
        **decision("invest", f"The seeded uniform draw selected {action}."),
        "investments": [action],
    }
