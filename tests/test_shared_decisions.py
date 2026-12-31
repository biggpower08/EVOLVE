from copy import deepcopy
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from woodland import config as c, evolution as evo
from woodland.engine import Weather, World
from woodland.participant_study import TerminalParticipant, _program, matched_start_hashes
from woodland.runs import Recorder, write_json
from woodland import shared_decisions as d


@pytest.fixture
def observation():
    world = SimpleNamespace(
        ecology=c.WOLF_PATROL_ECOLOGY, founder_species="lantern_slug",
        tick=c.YEAR, weather=Weather(), evolution=evo.Evolution("temperate", 0),
        entities={1: SimpleNamespace(species=c.FOUNDER)},
    )
    row = {
        "tick": c.YEAR, "population": dict.fromkeys(c.SPECIES, 4), "biomass": {"glowcap": 12},
        "births": {}, "deaths": {}, "founder_inherited_prefix_lengths": {0: 4},
        "random_state": [1, 2, 3], "future_weather": "hidden",
        "food_web": {"interactions": [], "counterfactual": "hidden"},
        "lineage_observations": {"reachable_food": {"fruit": .1}, "private_entity_state": "hidden"},
    }
    return d.observe(world, row, [row], [], 1)


def test_projection_and_prompt_exclude_hidden_state(observation):
    assert "hidden" not in d.model_prompt(observation)
    assert observation["prediction_target_tick"] == 2*c.YEAR
    assert "roam" not in observation["choices"] and "hold" in observation["choices"]
    assert observation["recent"]["lineage_observations"]["reachable_food"] == {"fruit": .1}


@pytest.mark.parametrize("names", [["roam"], ["armor", "camouflage", "water_storage"], ["speed", "speed"]])
def test_illegal_and_excessive_spend_are_rejected(observation, names):
    with pytest.raises(ValueError):
        d.validate(d.describe(names), observation)


def test_terminal_retry_preserves_observation_and_labels_prediction(observation):
    fixture = Path(__file__).parent / "fixtures" / "shared_human_pilot.json"
    inputs = iter(json.loads(fixture.read_text(encoding="utf-8")))
    messages = []
    terminal = TerminalParticipant(lambda _: next(inputs), messages.append, mode="scripted_pilot")
    before = deepcopy(observation)
    choice, spend, failures, metadata = d.resolve(terminal.propose, observation, on_error=messages.append)
    assert choice["investments"] == ["metabolism"] and spend == 1
    assert len(failures) == 1 and metadata["full_observation_views"] == 1
    assert observation == before
    later = {"tick": 2*c.YEAR, "population": {c.FOUNDER: 5}}
    assert d.score_prediction({"observation": observation, "choice": choice}, later)["correct"]


def test_timeout_and_malformed_output_fall_back_safely(observation):
    gate = Event()
    model = d.ModelParticipant(lambda *_: gate.wait(.3), "offline-timeout", timeout=.01)
    choice, spend, failures, metadata = d.resolve(model.propose, observation)
    gate.set()
    assert choice["action"] == "hold" and spend == 0 and metadata["fallback"] == "hold"
    assert len(failures) == 1 and failures[0]["kind"] == "TimeoutError"
    model = d.ModelParticipant(d.mock_transport, "offline-mock")
    choice, spend, failures, _ = d.resolve(model.propose, observation)
    assert choice["action"] == "hold" and spend == 0 and len(failures) == 2


def test_frozen_programs_accept_the_public_contract(observation):
    for arm in ("passive", "random", "expansionist", "ecologist", "adaptive_ecologist", "empirical_ecologist"):
        # No annual window has been completed at the opening decision.
        opening = {**observation, "recent": {**observation["recent"], "carrion": 0, "fruit_stock": 0},
                   "history": []}
        opening["recent"].pop("lineage_observations")
        choice, _, failures, _ = d.resolve(_program(arm, 211, ()), opening)
        assert choice["action"] in ("hold", "invest") and not failures


def test_matched_starts_reject_world_or_rng_changes(tmp_path):
    base = {"ecology": c.WOLF_PATROL_ECOLOGY, "evolution": {"genome": []},
            "entities": [{"species": "slime"}], "random": {"life": [1]}}
    introduced = {**base, "founder_species": "lantern_slug",
                  "entities": [*base["entities"], *[{"species": c.FOUNDER}]*c.SPECTATOR_FOUNDER_COUNT]}
    native_path, introduced_path = tmp_path / "native.json", tmp_path / "introduced.json"
    write_json(native_path, base)
    write_json(introduced_path, introduced)
    assert len(matched_start_hashes(native_path, introduced_path)) == 2
    write_json(introduced_path, {**introduced, "random": {"life": [2]}})
    with pytest.raises(ValueError, match="founder placement"):
        matched_start_hashes(native_path, introduced_path)


def test_participant_recording_suppresses_extra_console_disclosure(tmp_path, capsys):
    world = World(2, "legacy")
    with Recorder(tmp_path / "quiet", world, 2, "test", console=False) as recorder:
        for _ in range(c.YEAR):
            recorder.advance()
    assert capsys.readouterr().out == ""
    assert (tmp_path / "quiet" / "yearly.json").is_file()
