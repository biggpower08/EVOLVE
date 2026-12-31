"""Human-first pilot. Offline unless a completed study explicitly authorizes Gemini."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import gzip
import json
from pathlib import Path
import sys
import webbrowser

from . import budgeted_gemini, config as c, evolution as evo, shared_decisions as shared
from .adaptation_effects import read
from .engine import digest
from .participant_study import _arm, matched_start_hashes
from .pilot_briefing import choice_effect as _effect, choice_label as _label, render_briefing, species_name as name
from .pilot_browser import BrowserParticipant
from .research_followup import compare
from .research_pilot import ECOLOGY, FOUNDER, prepare_starts
from .runs import verify_recording, write_json

PROTOCOL = "human-first-pilot-6b-v1"
BASELINE = "9e215248c86d83eac53284e6ce064cc25332195b"
SETTINGS = (2, 2, 5)
CONTROLS = ("native_only", "passive", "random", "matched_spend_random", "empirical_ecologist")


def _brief(observation):
    now = observation["recent"]
    history = observation["history"]
    slugs = now["population"][c.FOUNDER]
    native = sum(now["population"][species] > 0 for species in c.NATIVES)
    lines = [
        f"Year {observation['tick']//c.YEAR} | You guide the Lantern slug population",
        f"{slugs} slugs alive | {native} of {len(c.NATIVES)} native species still present",
        f"Food available across the map: Glowcap fungi {now['biomass']['glowcap']:.1f}, "
        f"fruit {now['fruit_stock']:.1f}, carrion {now['carrion']:.1f}.",
    ]
    if history:
        census = history[-1]
        previous = census["population"][c.FOUNDER]
        lines.append(f"Slugs in year {census['tick']//c.YEAR}: {previous}. In the most recent year: "
                     f"{now['births'].get(c.FOUNDER, 0)} born, {now['deaths'].get(c.FOUNDER, 0)} died.")
    ledger = now.get("lineage_observations", {})
    if ledger:
        reach = ledger["reachable_food"]
        lines.append(f"Slugs sampled near reachable fruit: {reach['fruit']:.0%}. "
                     f"Near reachable carrion: {reach['carrion']:.0%}.")
        flows = now.get("resource_flows", {})
        foods = ("fungi", "fruit", "carrion", "detritus")
        intake = {food: flows.get(f"food:{c.FOUNDER}:{food}:energy", 0) for food in foods}
        leading = max(intake, key=intake.get)
        if intake[leading] > 0:
            lines.append(f"Largest recorded source of slug feeding energy: {leading}.")
    lines += [
        "You choose traits that future slugs can inherit. Animals move, eat and breed on their own.",
        "Aim for a slug population that can replace its losses while native species also do well.",
        "Purchases enter an inheritance queue. Current slugs keep their traits.",
    ]
    if observation["acquisitions"]:
        queued = [f"{_label(trait['trait'], observation['choices'])}: {trait['living_carriers']} "
                  "living carriers" for trait in observation["acquisitions"]]
        lines.append("Your purchases so far: " + " | ".join(queued))
    return "\n".join(lines)


def render(observation):
    """Format only the same public packet sent to programs and the model."""
    now = observation["recent"]
    history = observation["history"]
    before = history[-1]["population"] if history else {}
    year = observation["tick"]//c.YEAR
    target = observation["prediction_target_tick"]//c.YEAR
    lines = [f"Decision {observation['decision_number']}   Year {year}   {observation['remaining_budget']} points",
             "", f"{'Species':20} {'Now':>5} {'Change':>8} {'Born':>5} {'Died':>5}"]
    for species in c.SPECIES:
        count = now["population"][species]
        change = f"{count-before[species]:+d}" if species in before else "—"
        births = now["births"].get(species, 0) if history else "—"
        deaths = now["deaths"].get(species, 0) if history else "—"
        lines.append(f"{name(species):20} {count:>5} {change:>8} {births:>5} {deaths:>5}")
    conditions = [label for label in ("dry", "rain", "snow") if observation["weather_now"].get(label)]
    lines += ["", f"Conditions  {', '.join(conditions) or 'mild'}   "
              f"Land moisture {now['mean_land_moisture']:.2f}",
              f"Food stocks  Glowcap {now['biomass']['glowcap']:.1f}   Fruit {now['fruit_stock']:.1f}   "
              f"Carrion {now['carrion']:.1f}"]
    ledger = now.get("lineage_observations", {})
    if ledger:
        reach = ledger["reachable_food"]
        lines.append(f"Nearby reachable food  Fruit {reach['fruit']:.0%} of slug samples   Carrion {reach['carrion']:.0%}")
        flow = now.get("resource_flows", {})
        intake = [(food, flow.get(f"food:{c.FOUNDER}:{food}:energy", 0.))
                  for food in ("fungi", "fruit", "carrion", "detritus")]
        lines.append("Slug energy gained  " + "   ".join(f"{food} {amount:.2f}" for food, amount in intake))
        links = now.get("food_web", {}).get("interactions", [])
        hunt = [f"{name(edge['actor'])} {edge['events']} meals" for edge in links
                if edge["source"] == c.FOUNDER and edge["interaction"] == "meat"]
        lines.append("Recorded meals from slugs  " + (", ".join(hunt) or "none"))
        competition = [
            (food, sum(edge["material"] for edge in links if edge["actor"] in c.NATIVES and edge["interaction"] == food))
            for food in ("fungi", "fruit", "carrion")
        ]
        lines.append("Native use of shared foods  " + "   ".join(f"{food} {amount:.1f}" for food, amount in competition))
        causes = now.get("causes", {}).get(c.FOUNDER, {})
        lines.append("Slug deaths  " + (", ".join(f"{label} {count}" for label, count in sorted(causes.items())) or "none"))
    else:
        lines.append("Feeding and behavior summaries will be available after the first observation window.")
    for trait in observation["acquisitions"]:
        delay = f"first inherited after {trait['delay_ticks']} ticks" if trait["delay_ticks"] is not None else "awaiting inheritance"
        lines.append(f"Inherited {trait['trait']}  {trait['living_carriers']} slugs, {delay}")
    lines.append(f"The next prediction is checked at year {target}.")
    return chr(10).join(lines)


def _details(value, level=0):
    """Readable drill-down into the full shared packet, including the history windows."""
    indent = "  "*level
    if isinstance(value, dict):
        for key, item in value.items():
            label = str(key).replace("_", " ")
            if isinstance(item, (dict, list)):
                yield f"{indent}{label}"
                yield from _details(item, level+1)
            else:
                yield f"{indent}{label}  {item if item is not None else 'unavailable'}"
    else:
        for item in value:
            if isinstance(item, (dict, list)):
                yield f"{indent}—"
                yield from _details(item, level+1)
            else:
                yield f"{indent}{item}"


class HumanConsole:
    def __init__(self, receive=input, show=print, *, briefing_path=None):
        self.receive, self.show = receive, show
        self.briefing_path = briefing_path

    def propose(self, observation):
        choices = observation["choices"]
        numbered = dict(zip(map(str, range(len(choices))), choices))
        metrics = dict(zip(("1", "2", "3"), shared.METRICS))
        metric_labels = dict(zip(shared.METRICS, (
            "number of Lantern slugs", "number of native species still present", "amount of Glowcap fungi",
        )))
        year = observation["prediction_target_tick"]//c.YEAR
        budget = observation["remaining_budget"]
        revisions, corrections = [], []
        draft = None

        def ask(field, prompt, parse, previous=""):
            while True:
                answer = self.receive(f"{prompt}{f' [{previous}]' if previous else ''} > ").strip()
                try:
                    return parse(answer or previous)
                except ValueError as error:
                    corrections.append({"field": field, "reason": str(error)})
                    self.show(f"{error} This answer stays open. The simulation is paused.")

        def option(value):
            value = value.casefold()
            key = numbered.get(value, value.replace(" ", "_"))
            if key not in choices:
                raise ValueError("Choose a number or name from the adaptation menu.")
            return key

        def investments(answer):
            names = [option(piece.strip()) for piece in answer.split(",")]
            if names == ["hold"]:
                return []
            if "hold" in names:
                raise ValueError("Choose Hold on its own.")
            if len(set(names)) != len(names):
                raise ValueError("Choose each adaptation at most once per decision.")
            if sum(choices[key]["cost"] for key in names) > budget:
                raise ValueError(f"You have {budget} points this decision.")
            evo.cost(names, choices)
            return names

        def prediction_metric(value):
            if value not in metrics:
                raise ValueError("Enter 1, 2, or 3 for the prediction target.")
            return metrics[value]

        def direction(value):
            normalized = value.casefold()
            if normalized in ("stay the same", "stay same"):
                normalized = "same"
            if normalized not in shared.DIRECTIONS:
                raise ValueError("Enter up, down, or same.")
            return normalized

        def menu():
            self.show(f"\nAdaptations | {budget} points this decision")
            for number, key in numbered.items():
                item = choices[key]
                cost = item["cost"]
                self.show(f"  {number}. {_label(key, choices)} ({cost} {'point' if cost == 1 else 'points'}) - {_effect(item)}")
            self.show("Upkeep means the energy slugs need to stay alive. Carrion is food from dead animals.")
            self.show("Enter one number or several separated by commas. Enter 0 to Hold.")

        self.show(_brief(observation))
        visual_uri = None
        if self.briefing_path is not None:
            try:
                self.briefing_path.write_text(render_briefing(observation), encoding="utf-8")
                visual_uri = self.briefing_path.resolve().as_uri()
                self.show("Type visual to open this decision's food web and trait guide. Refresh the page after advancing.")
                self.show(f"Visual briefing file: {self.briefing_path.resolve()}")
            except OSError:
                self.show("The visual briefing could not be saved. Use status to see this observation in the terminal.")
        menu()
        while True:
            action = self.receive("Adaptation numbers, or visual / menu / status / trends / behavior / details > ").strip().casefold()
            if action == "visual":
                if visual_uri:
                    self.show(visual_uri)
                    try:
                        webbrowser.open(visual_uri)
                    except (OSError, webbrowser.Error):
                        self.show("Open the briefing file above in your browser.")
                else:
                    self.show("No visual briefing is available. Use status for the same observation.")
                continue
            if action == "menu":
                menu()
                continue
            if action == "status":
                self.show(render(observation))
                continue
            if action == "details":
                self.show(chr(10).join(_details(observation)))
                continue
            if action == "trends":
                for row in [*observation["history"], observation["recent"]]:
                    self.show(f"Year {row['tick']//c.YEAR} | " + " · ".join(
                        f"{name(s)} {count}" for s, count in row["population"].items()
                    ))
                continue
            if action == "behavior":
                samples = observation["recent"].get("lineage_observations", {}).get("sampled_behavior", {})
                actions = samples.get(c.FOUNDER, {})
                if actions:
                    ordered = sorted(actions.items(), key=lambda item: -item[1])
                    self.show("Lantern slug activity samples | " + ", ".join(
                        f"{key.lower().replace('_', ' ')} {count}" for key, count in ordered))
                else:
                    self.show("No Lantern slug activity samples for this observation.")
                continue
            if draft and not action:
                action = ", ".join(draft["investments"]) or "hold"
            try:
                names = investments(action)
            except ValueError as error:
                corrections.append({"field": "adaptations", "reason": str(error)})
                self.show(f"{error} The simulation is paused.")
                continue
            previous = draft or {}
            if not names:
                self.show("Hold spends 0 points. Earlier purchases can still reach descendants.")
            else:
                self.show("Selected: " + ", ".join(_label(key, choices) for key in names))
                for key in names:
                    self.show(f"  {_label(key, choices)} - {_effect(choices[key])}")
            alternative = previous.get("alternatives", [{}])[0]
            problem = ask("problem", "What did you notice about the slugs or their habitat?", shared._text,
                          previous.get("problem", ""))
            benefit = ask("benefit", "How do you think your choice will help?", shared._text,
                          previous.get("benefit", ""))
            cost = ask("cost", "What might get worse, or stay a problem if you Hold?", shared._text,
                       previous.get("cost", ""))
            other = ask("alternative", "What else did you consider? Enter its menu number or name",
                        option, alternative.get("action", ""))
            reason = ask("alternative_reason", f"Why consider {_label(other, choices)}?", shared._text,
                         alternative.get("reason", ""))
            self.show(f"Prediction by year {year} - " + " | ".join(
                f"{number}. {metric_labels[metric]}" for number, metric in metrics.items()))
            old_prediction = previous.get("prediction", {})
            old_metric = next((number for number, metric in metrics.items()
                               if metric == old_prediction.get("metric")), "")
            metric = ask("prediction_metric", "Which one do you want to predict?", prediction_metric, old_metric)
            change = ask("prediction_direction", f"Will the {metric_labels[metric]} go up, down, or stay the same?",
                         direction, old_prediction.get("direction", ""))
            result = shared.describe(
                names, problem=problem, benefit=benefit, cost=cost, alternative=other, reason=reason,
                metric=metric, direction=change,
            )
            draft, price = shared.validate(result, observation)
            self.show(f"\nReview | {', '.join(_label(key, choices) for key in names) or 'Hold'} | "
                      f"{price} {'point' if price == 1 else 'points'}")
            forecast = "stay the same" if change == "same" else f"go {change}"
            self.show(f"  What you noticed: {problem}\n  Expected benefit: {benefit}\n  Possible downside: {cost}\n"
                      f"  Alternative: {_label(other, choices)} - {reason}\n"
                      f"  Prediction for year {year}: {metric_labels[metric]} will {forecast}.")
            while True:
                final = self.receive("Advance or revise > ").strip().lower()
                if final in ("advance", "revise"):
                    break
                corrections.append({"field": "confirmation", "reason": "Enter advance or revise."})
                self.show("Enter advance or revise.")
            if final == "advance":
                self.show("Choice confirmed. The simulation is running the next interval.")
                return draft, {"human_workflow": "readable_terminal", "revised_drafts": revisions,
                               "input_corrections": corrections}
            revisions.append(draft)
            self.show("Revise your choice. Press Enter on any answer you want to keep.")


def _starts(folder, seed, archive):
    if archive is None:
        return prepare_starts(folder, seed)
    header = read(archive / "manifest.json")
    if seed not in header["seeds"] or header["ecology"] != ECOLOGY:
        raise ValueError("Archive must contain this seed under the pilot ecology.")
    native, intro = (folder / f"{key}_start.json" for key in ("native", "introduced"))
    for destination in (native, intro):
        write_json(destination, read(archive / str(seed) / destination.name))
    return native, intro


def human_session(folder, seed, purpose, archive=None, terminal=None):
    try:
        folder.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ValueError(f"{folder} already contains session files. Give --out a new folder name for a fresh attempt.") from None
    native, intro = _starts(folder, seed, archive)
    native_hash, intro_hash = matched_start_hashes(native, intro)
    manifest = {
        "protocol": PROTOCOL, "contract": shared.CONTRACT, "baseline_commit": BASELINE,
        "seed": seed, "purpose": purpose, "ecology": ECOLOGY, "ecology_rules": asdict(c.ECOLOGIES[ECOLOGY]),
        "founder": FOUNDER, "native_start_hash": native_hash, "introduced_start_hash": intro_hash,
        "rounds": SETTINGS[0], "interval_years": SETTINGS[1], "withdrawal_years": SETTINGS[2],
        "budget_per_decision": evo.BUDGET, "schedule": "ambient decisions, one drought year, ambient recovery",
    }
    write_json(folder / "manifest.json", manifest)
    human = _arm(folder, intro, seed, "human", *SETTINGS,
                 human=terminal or HumanConsole(briefing_path=folder / "briefing.html"))
    write_json(folder / "human-complete.json", {
        "manifest_digest": digest(manifest), "human_digest": digest(human), "human": human,
    })
    return human


def _completed_human(folder):
    manifest = read(folder / "manifest.json")
    seal = read(folder / "human-complete.json")
    human = seal["human"]
    if (manifest["protocol"] != PROTOCOL or manifest["contract"] != shared.CONTRACT or
            manifest["baseline_commit"] != BASELINE or digest(manifest["ecology_rules"]) != digest(asdict(c.ECOLOGIES[ECOLOGY])) or
            tuple(manifest[key] for key in ("rounds", "interval_years", "withdrawal_years")) != SETTINGS or
            seal["manifest_digest"] != digest(manifest) or seal["human_digest"] != digest(human)):
        raise ValueError("Human completion does not match the locked study.")
    native, intro = (folder / f"{key}_start.json" for key in ("native", "introduced"))
    if matched_start_hashes(native, intro) != (manifest["native_start_hash"], manifest["introduced_start_hash"]):
        raise ValueError("The study's initial checkpoints changed.")
    start_summary = read(folder / "human" / "decisions" / "summary.json")
    if start_summary["start_hash"] != manifest["introduced_start_hash"] or len(human["decisions"]) != SETTINGS[0]:
        raise ValueError("The human arm did not use the locked checkpoint and schedule.")
    with gzip.open(folder / "human" / "decisions" / "events.jsonl.gz", "rt", encoding="utf-8") as stream:
        recorded = [{key: value for key, value in event.items() if key != "kind"}
                    for event in map(json.loads, stream) if event["kind"] == "participant_decision"]
    if recorded != [{key: value for key, value in decision.items() if key != "prediction_evaluation"}
                    for decision in human["decisions"]]:
        raise ValueError("Human decision ledger differs from the recorded session.")
    for phase in ("decisions", "pulse", "recovery"):
        if verify_recording(folder / "human" / phase) != human["verified_replay_hashes"][phase]:
            raise ValueError("Human replay does not match the completion record.")
    return manifest, human, native, intro


def complete(folder, model, *, authorized=False, unbilled_project=False, limits=None, jobs=3):
    if model not in ("mock", budgeted_gemini.MODEL) or jobs < 1:
        raise ValueError("Choose mock or the supported Gemini model and at least one worker.")
    live = model != "mock"
    if live and (authorized == unbilled_project or limits is None):
        raise ValueError("Authorize either a free unbilled session or a paid session with spending ceilings.")
    if not live and (authorized or unbilled_project or limits is not None):
        raise ValueError("Live authorization does not apply to a mock checkout.")
    if live and not unbilled_project and limits.reservation > min(limits.per_request, limits.per_study):
        raise ValueError("Each ceiling must cover at least one request reservation.")
    if unbilled_project and (limits.per_request or limits.per_study):
        raise ValueError("Free sessions use zero USD ceilings.")
    manifest, human, native, intro = _completed_human(folder)
    if live and manifest["purpose"] != "research":
        raise ValueError("Start a separate human session marked research before a live comparison.")
    output = folder / ("live" if live else "offline")
    if output.exists():
        raise FileExistsError("This completion already has a run directory. The pilot will not restart it.")
    # Read the key only after opt-in and human audit. A missing key must not claim the run.
    key = budgeted_gemini.authorized_key() if live else None
    output.mkdir(exist_ok=False)
    participant = (budgeted_gemini.BudgetedGemini(
        output / "billing.json", key, limits, authorized=authorized or unbilled_project,
        unbilled_project=unbilled_project,
    ) if live else None)
    arm = "llm" if live else "mock_model"
    seed = manifest["seed"]
    arms = {"human": human, arm: _arm(output, intro, seed, arm, *SETTINGS, model_participant=participant)}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        tasks = {
            key: pool.submit(_arm, output, native if key == "native_only" else intro, seed, key, *SETTINGS,
                             schedule=human["spend"] if key == "matched_spend_random" else ())
            for key in CONTROLS
        }
        arms.update({key: task.result() for key, task in tasks.items()})
    result = {"seed": seed, "arms": arms, "spend_matched": human["spend"] == arms["matched_spend_random"]["spend"]}
    write_json(output / "study.json", {
        **manifest, **result, "execution": "free_model" if unbilled_project else "live_model" if live else "offline_mock",
        "live_api_calls": len(participant.state["requests"]) if live else 0,
        "billing": {key: participant.state[key] for key in ("estimated_nanodollars", "unsettled_nanodollars", "halt_reason")}
        if live else None,
        "comparisons": {
            subject: {control: compare((result,), subject, control, exact_spend=control == "matched_spend_random")
                      for control in CONTROLS if control != "matched_spend_random" or subject == "human"}
            for subject in ("human", arm)
        },
    })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    human = commands.add_parser("human", help="Start and finish a local human session before any peer arm.")
    human.add_argument("--seed", required=True, type=int)
    human.add_argument("--out", required=True, type=Path)
    human.add_argument("--purpose", choices=("engineering", "research"), default="engineering")
    human.add_argument("--archive", type=Path, help="Use an existing start for an engineering session.")
    human.add_argument("--browser", action="store_true", help="Make decisions in the local browser briefing.")
    finish = commands.add_parser("complete", help="Complete controls and a mock or explicitly authorized real model.")
    finish.add_argument("--session", required=True, type=Path)
    finish.add_argument("--model", choices=("mock", budgeted_gemini.MODEL), default="mock")
    finish.add_argument("--authorize-paid", action="store_true")
    finish.add_argument("--authorize-free", action="store_true")
    finish.add_argument("--confirm-unbilled-project", action="store_true")
    finish.add_argument("--per-request-usd", type=budgeted_gemini.dollars)
    finish.add_argument("--study-usd", type=budgeted_gemini.dollars)
    finish.add_argument("--timeout", type=float, default=30.)
    finish.add_argument("--max-output-tokens", type=int, default=1024)
    finish.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    try:
        if args.command == "human":
            if args.archive and args.purpose != "engineering":
                raise ValueError("Archived development starts are only available for engineering checkout.")
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(errors="replace")
            print("Preparing the woodland. You'll guide the introduced Lantern slug population.", flush=True)
            if args.browser:
                with BrowserParticipant() as participant:
                    print(f"Decision page: {participant.url}", flush=True)
                    try:
                        webbrowser.open(participant.url)
                    except (OSError, webbrowser.Error):
                        pass  # The printed link also opens the decision page.
                    human_session(args.out, args.seed, args.purpose, args.archive, terminal=participant)
                    participant.finish()
            else:
                human_session(args.out, args.seed, args.purpose, args.archive)
            print(f"Human session complete. Recordings and sealed decisions are in {args.out}.")
        else:
            caps = args.per_request_usd, args.study_usd
            if any(caps) and not all(caps):
                raise ValueError("Supply both spending ceilings together.")
            if args.authorize_free != args.confirm_unbilled_project:
                raise ValueError("Free generation requires --authorize-free and --confirm-unbilled-project.")
            if args.authorize_free and (any(caps) or args.authorize_paid):
                raise ValueError("Free and paid authorization are mutually exclusive.")
            if args.authorize_free:
                limits = budgeted_gemini.Limits(0, 0, args.max_output_tokens, args.timeout)
            else:
                limits = budgeted_gemini.Limits(*caps, args.max_output_tokens, args.timeout) if all(caps) else None
            destination = complete(args.session, args.model, authorized=args.authorize_paid,
                                   unbilled_project=args.authorize_free, limits=limits, jobs=args.jobs)
            print(f"Study complete. Read {destination / 'study.json'}.")
    except (ValueError, KeyError, OSError) as error:
        parser.exit(2, f"Pilot stopped: {error}" + chr(10))
    except (EOFError, KeyboardInterrupt):
        parser.exit(2, "Session interrupted. No partial human arm is scored." + chr(10))


if __name__ == "__main__":
    main()
