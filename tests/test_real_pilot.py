import json
from threading import Event, Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from woodland import budgeted_gemini as g, config as c, shared_decisions as shared
from woodland.adaptation_effects import read
from woodland.pilot_browser import BrowserParticipant
from woodland.real_pilot import HumanConsole, complete, render


def public():
    return {
        "contract": shared.CONTRACT, "tick": 480, "decision_number": 1, "prediction_target_tick": 576,
        "weather_now": {"dry": False}, "remaining_budget": 4, "history": [], "acquisitions": [],
        "recent": {"population": dict.fromkeys(c.SPECIES, 10), "births": {}, "deaths": {},
                   "mean_land_moisture": .5, "biomass": {"glowcap": 15.}, "fruit_stock": 2., "carrion": 3.},
        "choices": {"hold": {"cost": 0}, "metabolism": {"cost": 1, "tradeoff": "Lower upkeep, slower movement"}},
    }


def response(text=None):
    return {
        "modelVersion": g.MODEL,
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 50,
                          "thoughtsTokenCount": 20, "totalTokenCount": 175},
        "candidates": [{"finishReason": "STOP", "content": {"parts": [{
            "text": json.dumps(shared.describe(("metabolism",))) if text is None else text,
        }]}}],
    }


def test_human_typos_stay_on_the_field_and_revision_keeps_answers():
    lines = iter([
        "status", "222", "1", "", "Food stress", "Lower upkeep", "Slower movement",
        "opps", "0", "Watch the founders", "5", "1", "upp", "up", "advnce", "revise",
        "0", "", "Measure the colony", "Later effect",
        "1", "May help when resources tighten", "", "same", "advance",
    ])
    shown, prompts = [], []

    def receive(prompt):
        prompts.append(prompt)
        return next(lines)

    console = HumanConsole(receive, shown.append)
    choice, amount, failures, meta = shared.resolve(console.propose, public(), attempts=None, on_error=shown.append)
    assert choice["action"] == "hold" and amount == 0
    assert choice["problem"] == "Food stress"
    assert choice["prediction"] == {"metric": "slug_population", "direction": "same"}
    assert not failures and meta["revised_drafts"][0]["investments"] == ["metabolism"]
    assert [entry["field"] for entry in meta["input_corrections"]] == [
        "adaptations", "problem", "alternative", "prediction_metric", "prediction_direction", "confirmation",
    ]
    assert sum(prompt.startswith("What did you notice") for prompt in prompts) == 3
    assert "You guide the Lantern slug population" in shown[0]
    assert any("1. Metabolism (1 point)" in message for message in shown)
    assert "Lantern slug" in render(public()) and '"choices"' not in render(public())


def test_visual_briefing_opens_and_refreshes_with_only_current_observation(tmp_path, monkeypatch):
    path = tmp_path / "briefing.html"
    opened = []
    monkeypatch.setattr("woodland.real_pilot.webbrowser.open", opened.append)
    lines = iter(["visual", "0", "Low food", "Observe", "Could lose slugs", "1", "It saves energy",
                  "1", "same", "advance"] * 2)
    console = HumanConsole(lambda _: next(lines), lambda _: None, briefing_path=path)
    observation = public()
    console.propose(observation)
    assert "There is no feeding log" in path.read_text(encoding="utf-8")

    observation["decision_number"] = 2
    observation["recent"]["food_web"] = {"interactions": [
        {"actor": c.FOUNDER, "source": "glowcap", "interaction": "fungi", "events": 7},
        {"actor": "wolf", "source": c.FOUNDER, "interaction": "meat", "events": 4},
    ]}
    observation["recent"]["resource_flows"] = {f"food:{c.FOUNDER}:fungi:energy": 2.5}
    observation["recent"]["hidden_example"] = "would disclose forbidden state"
    console.propose(observation)
    page = path.read_text(encoding="utf-8")
    assert opened == [path.as_uri(), path.as_uri()]
    assert "Decision 2" in page and "There is no feeding log" not in page
    assert "Glowcap" in page and "7 events" in page and "Direwolf" in page and "4 events" in page
    assert "2.50" in page and "would disclose forbidden state" not in page


def test_browser_only_advances_after_valid_confirmation_for_the_current_decision():
    ready = Event()
    results = []
    with BrowserParticipant() as participant:
        def play():
            results.append(participant.propose(public()))
            ready.set()

        player = Thread(target=play, daemon=True)
        player.start()

        def submit(choice, tick=480, origin=participant.origin):
            payload = json.dumps({"tick": tick, "choice": choice}).encode()
            request = Request(participant.url, data=payload, headers={
                "Origin": origin, "Content-Type": "application/json",
            })
            with urlopen(request, timeout=4) as response:
                return json.load(response)

        with urlopen(participant.url, timeout=4) as response:
            assert b"Confirm and advance" in response.read()
            assert response.headers["Cache-Control"] == "no-store"
        assert not ready.is_set()
        with pytest.raises(HTTPError) as wrong_origin:
            submit(shared.describe(), origin="http://127.0.0.1:1")
        assert wrong_origin.value.code == 403
        with pytest.raises(HTTPError) as wrong_tick:
            submit(shared.describe(), tick=479)
        assert wrong_tick.value.code == 409
        with pytest.raises(HTTPError) as invalid:
            submit(shared.describe(("unavailable",)))
        assert invalid.value.code == 400
        assert not ready.is_set()
        assert submit(shared.describe(("metabolism",))) == {"error": None}
        assert ready.wait(4)
        with pytest.raises(HTTPError) as duplicate:
            submit(shared.describe())
        assert duplicate.value.code == 409
        choice, metadata = results[0]
        assert choice["investments"] == ["metabolism"]
        assert metadata["human_workflow"] == "local_browser"
        assert len(metadata["input_corrections"]) == 1


def test_local_configuration_accepts_the_versioned_model_id(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    (tmp_path / ".env").write_text(f"GEMINI_API_KEY=fixture\nGEMINI_MODEL={g.MODEL}\n")

    assert g.authorized_key() == "fixture"
    monkeypatch.setenv("GEMINI_MODEL", "../other-model")
    with pytest.raises(ValueError, match="Gemini model ID"):
        g.authorized_key()


def test_provider_reserves_before_dispatch_and_retries_only_settled_records(tmp_path):
    path = tmp_path / "billing.json"
    calls = []
    limits = g.Limits(g.dollars(".37"), g.dollars(".50"))

    def transport(key, payload, timeout):
        assert key == "fake-local-key" and timeout == 30.
        ledger = read(path)
        assert ledger["requests"][-1]["status"] == "reserved"
        assert ledger["unsettled_nanodollars"] == limits.reservation
        assert payload["generationConfig"]["responseJsonSchema"]["properties"]["contract"]["enum"] == [shared.CONTRACT]
        assert "tools" not in payload
        calls.append(payload)
        return response("malformed" if len(calls) == 1 else None)

    participant = g.BudgetedGemini(path, "fake-local-key", limits, authorized=True, transport=transport)
    choice, points, failures, metadata = shared.resolve(participant.propose, public())
    assert points == 1 and choice["investments"] == ["metabolism"] and metadata["request_id"] == 2
    assert len(failures) == 1 and participant.evidence(480)["provider_requests"] == 2
    ledger = read(path)
    assert ledger["estimated_nanodollars"] == 2*(100*250+75*1500)
    assert ledger["unsettled_nanodollars"] == 0 and "fake-local-key" not in path.read_text()
    with pytest.raises(FileExistsError):
        g.BudgetedGemini(path, "fake-local-key", limits, authorized=True, transport=transport)


def test_caps_refuse_dispatch_before_a_reservation_is_written(tmp_path):
    def no_network(*args):
        pytest.fail("Transport must not be reached.")

    for index, limits in enumerate((
        g.Limits(g.dollars(".10"), g.dollars(".50")), g.Limits(g.dollars(".50"), g.dollars(".10")),
    )):
        path = tmp_path / f"{index}.json"
        participant = g.BudgetedGemini(path, "fake", limits, authorized=True, transport=no_network)
        choice, cost, failures, _ = shared.resolve(participant.propose, public())
        assert choice["action"] == "hold" and cost == 0 and len(failures) == 1
        assert not read(path)["requests"]
    reserve = g.Limits(1, 1).reservation
    participant = g.BudgetedGemini(tmp_path / "depleted.json", "fake", g.Limits(reserve, reserve),
                                 authorized=True, transport=lambda *_: response())
    participant.propose(public())
    with pytest.raises(shared.StopRequests, match="ceiling"):
        participant.propose(public())
    assert len(participant.state["requests"]) == 1


def test_timeout_latches_other_rounds_and_keeps_worst_case_reserve(tmp_path):
    running, finish, returned = Event(), Event(), Event()
    calls = []

    def delayed(*_):
        calls.append(1)
        running.set()
        finish.wait(1.)
        returned.set()
        return response()

    limits = g.Limits(g.dollars(".37"), g.dollars(".75"), timeout=.08)
    path = tmp_path / "timeout.json"
    participant = g.BudgetedGemini(path, "fake", limits, authorized=True, transport=delayed)
    try:
        choice, _, failures, _ = shared.resolve(participant.propose, public())
        assert running.is_set() and choice["action"] == "hold" and len(failures) == 1
        assert failures[0]["kind"] == "TimeoutError"
        with pytest.raises(shared.StopRequests, match="disabled"):
            participant.propose({**public(), "tick": 576})
        assert len(calls) == 1 and read(path)["unsettled_nanodollars"] == limits.reservation
    finally:
        finish.set()
        returned.wait(1.)
    with pytest.raises(shared.StopRequests, match="disabled"):
        participant.propose(public())
    assert read(path)["requests"][0]["status"] == "timeout"


def test_unknown_usage_stops_without_retry(tmp_path):
    limits = g.Limits(g.dollars(".37"), g.dollars(".75"))
    participant = g.BudgetedGemini(tmp_path / "billing.json", "fake", limits, authorized=True, transport=lambda *_: {})
    choice, _, failures, _ = shared.resolve(participant.propose, public())
    assert choice["action"] == "hold" and len(failures) == 1
    assert participant.state["halt_reason"] == "unverified_usage"


def test_paid_opt_in_and_finished_human_precede_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "authorized_key", lambda: pytest.fail("Must not read credentials."))
    caps = g.Limits(g.dollars(".37"), g.dollars(".75"))
    with pytest.raises(ValueError, match="Authorize"):
        complete(tmp_path, g.MODEL, limits=caps)
    with pytest.raises(ValueError, match="ceiling"):
        complete(tmp_path, g.MODEL, authorized=True, limits=g.Limits(1, 1))
    with pytest.raises(FileNotFoundError):
        complete(tmp_path, g.MODEL, authorized=True, limits=caps)
    with pytest.raises(ValueError, match="mock"):
        complete(tmp_path, "mock", authorized=True, limits=caps)


def test_unbilled_mode_uses_one_key_and_keeps_paid_rates_separate(tmp_path):
    path = tmp_path / "free.json"
    limits = g.Limits(0, 0)
    with pytest.raises(ValueError, match="Free authorization"):
        g.BudgetedGemini(path, "fake", limits, authorized=True)
    participant = g.BudgetedGemini(path, "one-key", limits, authorized=True, unbilled_project=True,
                                 transport=lambda key, *_: response() if key == "one-key" else pytest.fail("wrong key"))
    choice, spend, _, metadata = shared.resolve(participant.propose, public())
    assert choice["action"] == "invest" and spend == 1 and metadata["estimated_nanodollars"] == 0
    record = read(path)["requests"][0]
    assert record["reserved_nanodollars"] == 0 and record["paid_rate_equivalent_nanodollars"] > 0
    assert "one-key" not in path.read_text()


def test_https_transport_uses_fixed_endpoint_and_header(monkeypatch):
    payload = {"contents": [{"parts": [{"text": "public packet"}]}]}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size):
            assert size == g.MAX_WIRE_BYTES+1
            return json.dumps(response()).encode()

    class Opener:
        def open(self, request, timeout):
            assert request.full_url == g.ENDPOINT and request.get_method() == "POST"
            assert dict(request.header_items())["X-goog-api-key"] == "fixture"
            assert json.loads(request.data) == payload and timeout == .5
            return Response()

    def opener(handler):
        assert handler is g.NoRedirect
        return Opener()

    monkeypatch.setattr(g, "build_opener", opener)
    assert g.https_transport("fixture", payload, .5) == response()
