"""Prioritize rapid newcomer recruitment and competitive efficiency."""

from ..policy import portfolio


def choose(observation, rng):
    return portfolio(
        ("fertility", "metabolism", "sense", "fruit_digest", "light_frame", "speed"),
        observation,
        "Prioritize recruitment, then lower maintenance and improve access to food.",
    )
