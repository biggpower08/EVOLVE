"""Reconstruct purchased trait exposure from saved birth, food and census records."""

from collections import Counter
import gzip
import json
from statistics import mean

from . import config as c, evolution as evo, food_web


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _prefixes(snapshot):
    return {row["id"]: row["invested"] for row in snapshot["entities"] if row["species"] == c.FOUNDER}


def _expression(snapshot, purchase):
    trait = purchase["trait"]
    if trait in evo.PHYSIOLOGY:
        index = evo.PHYSIOLOGY[trait][0]
        metric = c.TRAITS[index]
        field = "genes"
    elif trait in ("fruit_digest", "carrion_digest"):
        index = food_web.FRUIT if trait == "fruit_digest" else food_web.CARRION
        metric, field = f"{food_web.FOODS[index]} allocation", "digestion"
    else:
        return None
    groups = {"carriers": [], "others": []}
    for row in snapshot["entities"]:
        if row["species"] == c.FOUNDER:
            group = "carriers" if row["invested"] >= purchase["slot"] else "others"
            groups[group].append(row[field][index])
    return {"metric": metric, **{
        group: {"count": len(values), "mean": mean(values) if values else None} for group, values in groups.items()
    }}


def audit(segments, decisions):
    purchases = []
    for entry in decisions:
        previous = len(purchases)
        for index, name in enumerate(entry["choice"].get("investments", []), start=previous):
            purchases.append({
                "slot": index + 1, "trait": name, "purchased_tick": entry["tick"], "first_acquired_tick": None,
                "points": entry.get("observation", {}).get("choices", {}).get(name, {}).get("cost"),
                "new_acquisitions": 0, "births_with_trait": 0, "annual_exposure": [],
                "feeding_material": {"carriers": Counter(), "others": Counter()},
                "births_by_parent": Counter(), "deaths_by_group": {"carriers": Counter(), "others": Counter()},
            })
    if not purchases:
        return []
    for segment in segments:
        living = _prefixes(_read(segment / "start.json"))
        with gzip.open(segment / "events.jsonl.gz", "rt", encoding="utf-8") as stream:
            for event in map(json.loads, stream):
                kind = event["kind"]
                if event.get("species") != c.FOUNDER or kind not in ("birth", "death", "feed"):
                    continue
                identifier, tick = event["id"], event["tick"]
                if kind == "birth":
                    inherited = living[event["parent"]]
                    prefix = inherited + bool(event.get("investment"))
                    living[identifier] = prefix
                    if prefix > inherited:
                        acquired = purchases[inherited]
                        if acquired["trait"] != event["investment"] or acquired["purchased_tick"] >= tick:
                            raise ValueError("Recorded investment disagrees with the purchased queue")
                        acquired["new_acquisitions"] += 1
                        acquired["first_acquired_tick"] = acquired["first_acquired_tick"] or tick
                    for purchase in purchases:
                        if purchase["purchased_tick"] < tick:
                            purchase["births_with_trait"] += purchase["slot"] <= prefix
                            group = "carriers" if purchase["slot"] <= inherited else "others"
                            purchase["births_by_parent"][group] += 1
                elif kind == "death" or (kind == "feed" and event.get("resource")):
                    prefix = living.pop(identifier) if kind == "death" else living[identifier]
                    for purchase in purchases:
                        if purchase["purchased_tick"] < tick:
                            group = "carriers" if purchase["slot"] <= prefix else "others"
                            if kind == "death":
                                purchase["deaths_by_group"][group][event["cause"]] += 1
                            else:
                                purchase["feeding_material"][group][event["resource"]] += event["material"]
        final_snapshot = _read(segment / "final.json")
        if living != _prefixes(final_snapshot):
            raise ValueError("Reconstructed descendant prefixes disagree with the saved snapshot")
        for row in _read(segment / "yearly.json"):
            population = row["population"][c.FOUNDER]
            prefixes = row["founder_inherited_prefix_lengths"]
            if sum(prefixes.values()) != population:
                raise ValueError("Founder census does not reconcile with inherited prefixes")
            for purchase in purchases:
                if row["tick"] <= purchase["purchased_tick"]:
                    continue
                carriers = sum(count for prefix, count in prefixes.items() if int(prefix) >= purchase["slot"])
                purchase["annual_exposure"].append({
                    "tick": row["tick"], "carriers": carriers, "founders": population,
                    "share": carriers/population if population else None,
                })
    for purchase in purchases:
        first = purchase["first_acquired_tick"]
        purchase["ticks_to_first_acquisition"] = first-purchase["purchased_tick"] if first is not None else None
        purchase["peak_carrier_share"] = max(
            (row["share"] for row in purchase["annual_exposure"] if row["share"] is not None), default=None
        )
        purchase["final_carrier_share"] = purchase["annual_exposure"][-1]["share"]
        purchase["final_expression"] = _expression(final_snapshot, purchase)
    return purchases
