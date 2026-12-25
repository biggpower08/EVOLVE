"""Example player-written policy for `compare --strategies python --policy ...`."""


def decide(observation):
    if observation.get("phase") == "choose_species":
        choices = observation["choices"]
        action = max(choices, key=lambda key: choices[key]["resource_availability"]/choices[key]["maintenance"])
        return {"action": action, "justification": "Choose the strongest food supply relative to daily upkeep.",
                "prediction": {"metric": "population", "direction": "up"}}
    if "evolution" in observation:
        choices = observation["choices"]
        budget = observation["evolutionary_budget"]
        priorities = ("cautious", "sense", "camouflage")
        if observation["recent"]["dry_share"] > .40:
            priorities = ("shelter", "water_storage", "metabolism")
        elif "night_active" in choices and "night_vision" in choices:
            priorities = ("night_active", "night_vision", "cautious")
        ecology = next((name for name in ("fruiting", "saprotrophy", "fruit_digest", "carrion_digest")
                        if name in choices), None)
        if ecology:
            priorities = (ecology, *priorities)
        investments = []
        for name in priorities:
            if name in choices and choices[name]["cost"] <= budget:
                investments.append(name)
                budget -= choices[name]["cost"]
        if investments:
            return {"action": "invest", "investments": investments,
                    "justification": "Fund a complementary behavioral and inherited response to recent conditions.",
                    "prediction": {"metric": "population", "direction": "up"}}
        return {"action": "hold", "justification": "Retain the current portfolio.",
                "prediction": {"metric": "population", "direction": "same"}}
    action = "insulation" if (
        "insulation" in observation["choices"]
        and any(event["snow"] for row in observation["history"][-3:] for event in row["weather"])
    ) else "hold"
    reason = ("Snow occurred in the last three recorded years."
              if action == "insulation" else "No recent snowfall or no eligible carriers.")
    return {"action": action, "justification": reason,
            "prediction": {"metric": "population", "direction": "up" if action == "insulation" else "same"}}
