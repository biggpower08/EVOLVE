"""Example player-written policy for `compare --strategies python --policy ...`."""


def decide(observation):
    action = "insulation" if (
        "insulation" in observation["choices"]
        and any(event["snow"] for row in observation["history"][-3:] for event in row["weather"])
    ) else "hold"
    reason = ("Snow occurred in the last three recorded years."
              if action == "insulation" else "No recent snowfall or no eligible carriers.")
    return {"action": action, "justification": reason,
            "prediction": {"metric": "population", "direction": "up" if action == "insulation" else "same"}}
