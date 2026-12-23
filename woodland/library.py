"""Read-only in-game tournament browsing and verified replay preparation."""

from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from queue import Empty, SimpleQueue
from statistics import mean
from threading import Event

import pygame as pg

from . import config as c
from .art import DEFAULT_ATLAS
from .desktop import desktop_surface, header
from .runs import verify_recording
from .tournament import read_report
from .viewer import FrameArchive, GOLD, LINE, MOSS, MUTED, PANEL, replay

CONDITIONS = {"temperate": "Temperate", "drought": "Drought", "winter": "Winter", "scarcity": "Food scarcity"}
METRICS = {"growth": "Growth", "survival": "Survival", "native": "Native impact"}


class Library:
    def __init__(self, data):
        self.data = data
        arms = data["arms"]
        self.arms = {(a["scenario"], a["seed"], a["strategy"]): a for a in arms}
        leaders = {key: mean(a["growth"] for a in arms if a["strategy"] == key) for key in data["strategies"]}
        self.strategy = max(leaders, key=leaders.get)
        best = max((a for a in arms if a["strategy"] == self.strategy), key=lambda a: a["growth"])
        self.condition, self.seed = best["scenario"], best["seed"]
        self.metric, self.index = "growth", 0
        self.held = False
        self.bracket = False

    @property
    def arm(self):
        return self.arms[self.condition, self.seed, self.strategy]

    @property
    def decision(self):
        return self.arm["decisions"][self.index]

    @property
    def seeds(self):
        return self.data.get("held_out", []) if self.held else self.data["seeds"]

    def ranking(self):
        rows = []
        for key in self.data["strategies"]:
            arms = [self.arms[self.condition, seed, key] for seed in self.seeds]
            growth = mean(a["growth"] for a in arms)
            survival = (sum(a["survived"] for a in arms), mean(a["years_alive"] for a in arms))
            impact = mean(a["native"] for a in arms)
            if self.metric == "growth":
                score = (round(growth, 8),)
            elif self.metric == "survival":
                score = survival
            else:
                score = (-round(impact, 8),)
            rows.append((score, key, growth, survival[0], impact))
        return sorted(rows, key=lambda row: row[0], reverse=True)


def prepare_frames(path, start=None, end=None, cancel=None, progress=None):
    """Index verified tick frames in a session-local archive."""
    archive = FrameArchive()
    stride = max(1, ((end-start)+1198)//1199) if start is not None and end is not None else 1
    try:
        def capture(world):
            if cancel is not None and cancel.is_set():
                raise CancelledError()
            if progress is not None and world.tick % c.STEPS_PER_SEASON == 0:
                progress.put(world.tick)
            if start is None or world.tick >= start and ((world.tick-start) % stride == 0 or world.tick == end):
                archive.append(world.frame())

        verify_recording(path, visit=capture, stop=end)
        return archive
    except BaseException:
        archive.close()
        raise


def tournament_bracket(view, state, ranking):
    def name(group):
        return ("Bye" if not group else state.data["names"][group[0][1]] if len(group) == 1 else f"{len(group)} tied")

    order = [1]
    while len(order) < len(ranking):
        order = [slot for i in order for slot in (i, 2*len(order)+1-i)]
    groups = [[ranking[n-1]] if n <= len(ranking) else [] for n in order]
    index = 0
    while len(groups) > 1:
        x = 589+index*178
        label = {2: "Final", 4: "Semifinals", 8: "Quarterfinals"}.get(len(groups), "First round")
        view.text(label, x, 301, GOLD, view.small)
        next_round = []
        for match in range(0, len(groups), 2):
            left, right = groups[match:match+2]
            pool = left + right
            best = max(arm[0] for arm in pool)
            next_round.append([arm for arm in pool if arm[0] == best])
            y = 339 + round((match+1)*400/len(groups)) - 24
            box = pg.Rect(x, y, 166, 45)
            pg.draw.rect(view.screen, PANEL, box, border_radius=5)
            for row, group in enumerate((left, right)):
                view.text(name(group), x+8, y+5+row*18,
                          MOSS if group and group[0][0] == best else MUTED, view.small)
        groups = next_round
        index += 1
    view.lines("Winner · " + name(groups[0]) if len(groups[0]) == 1 else
               f"Joint winners · {len(groups[0])} strategies share the top score.", 589, 758, 68, GOLD, 2)


def draw_library(view, state, message=""):
    data = state.data
    arm, decision = state.arm, state.decision
    buttons = {}

    def button(key, label, rect, active=False):
        buttons[key] = pg.Rect(rect)
        view.button(buttons[key], label, active)

    header(view, "Strategy Library",
           f"{len(data['strategies'])} strategies · {data['rounds']} decisions per run · {data['years']} simulated years · {len(data['seeds'])} seeds")
    for i, (key, label) in enumerate(CONDITIONS.items()):
        button(("condition", key), label, (45+i*130, 151, 121, 33), state.condition == key)
    for i, (key, label) in enumerate(METRICS.items()):
        button(("metric", key), label, (45+i*152, 202, 142, 33), state.metric == key)
    if data.get("held_out"):
        button(("cohort", None), "Held-out seeds" if state.held else "All seeds", (45, 249, 149, 33), state.held)
    ranking = state.ranking()
    view.text("STRATEGY", 58, 302, MUTED, view.small)
    view.text("MEAN     SURVIVED    IMPACT", 275, 302, MUTED, view.small)
    for i, (_, key, growth, survival, impact) in enumerate(ranking):
        rect = pg.Rect(45, 327+i*36, 495, 33)
        buttons["strategy", key] = rect
        pg.draw.rect(view.screen, "#344332" if key == state.strategy else PANEL, rect, border_radius=5)
        view.text(data["names"][key], 59, rect.y+8, GOLD if key == state.strategy else MUTED, view.small)
        view.text(f"{growth:>6.2f}     {survival:>2}/{len(state.seeds)}       {impact:>6.2%}", 269, rect.y+8, MOSS, view.small)
    button(("back", None), "Back", (45, 792, 100, 34))
    button(("bracket", None), "Decisions" if state.bracket else "Bracket", (1153, 151, 138, 33), state.bracket)
    if state.bracket:
        view.text(f"{CONDITIONS[state.condition]} · {METRICS[state.metric]}", 588, 205, font=view.section)
        view.text("Matched scores · joint winners advance together", 590, 248, MUTED, view.small)
        tournament_bracket(view, state, ranking)
        return buttons

    view.text(data["names"][state.strategy], 588, 200, font=view.section)
    for i, seed in enumerate(state.seeds):
        button(("seed", seed), f"Seed {seed}", (588+i*118, 247, 112, 33), state.seed == seed)
    view.text(f"{arm['end']} newcomers at end · {arm['native_alive']}/9 natives · {arm['points']} points spent",
              589, 299, MOSS, view.small)
    view.text("Click a decision number for details or a year to play", 589, 319, MUTED, view.small)
    visible = 20
    start = state.index//visible*visible
    for i in range(start, min(start+visible, len(arm["decisions"]))):
        offset = i-start
        x, y = 588+offset%10*70, 337+offset//10*45
        button(("decision", i), f"{i+1:02}", (x, y, 62, 21), state.index == i)
        button(("year", i), f"▶ {arm['decisions'][i]['year']:g}", (x, y+22, 62, 21), state.index == i)
    button(("previous", None), "Previous", (588, 432, 113, 33), state.index > 0)
    button(("next", None), "Next", (711, 432, 95, 33), state.index+1 < len(arm["decisions"]))
    view.text(f"Decision {state.index+1} · World year {decision['year']:g}", 589, 476, font=view.section)
    action = ", ".join(decision["purchases"]) if decision["purchases"] else "Hold"
    view.lines(f"{action} · {decision['points']}/{decision['budget']} points", 589, 519, 88, GOLD, 2)
    view.lines(decision["reason"], 589, 562, 91, MUTED, 4)
    view.text(f"{decision['before']} → {decision['after']} newcomers", 589, 643, MOSS, view.font)
    if decision["adoption"]:
        adoption = " · ".join(f"{name.replace('_', ' ')} {count}" for name, count in decision["adoption"].items())
        view.lines(f"Living carriers · {adoption}", 589, 678, 91, MUTED, 2)
    button(("run", None), "Watch full run", (588, 741, 172, 41), True)
    button(("round", None), "Inspect this decision", (773, 741, 207, 41))
    view.lines(message or "Watch full run starts from the first year. Inspect starts paused.",
               589, 794, 91, GOLD if message else MUTED, 2)
    return buttons


def strategy_library(root, assets=None, screenshot=None):
    report = root / "report.html"
    if not report.is_file():
        raise ValueError(f"No tournament report in {root}. Export it with tournament-report first.")
    state = Library(read_report(report))
    atlas = assets or DEFAULT_ATLAS
    view, _ = desktop_surface(atlas)
    clock = pg.time.Clock()
    cache, pending, message = {}, None, ""
    cancel = Event()
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            while True:
                if pending:
                    job, key, tick, paused, progress, opening, finish = pending
                    try:
                        while True:
                            reached = progress.get_nowait()
                            percent = min(100, round(100*(reached-opening)/max(1, finish-opening)))
                            message = f"Preparing detailed replay · {percent}% · Esc cancels"
                    except Empty:
                        pass
                buttons = draw_library(view, state, message)
                view.present()
                if screenshot:
                    pg.image.save(view.screen, str(screenshot))
                    return
                if pending and pending[0].done():
                    pending = None
                    path, _, _ = key
                    try:
                        archive = job.result()
                        if cancel.is_set():
                            archive.close()
                            raise CancelledError()
                        for old in cache.values():
                            old.close()
                        cache = {key: archive}
                        replay(path, assets=atlas, archive=archive, start_tick=tick, paused=paused, focus=True)
                        view, _ = desktop_surface(atlas)
                        message = ""
                    except CancelledError:
                        message = "Replay preparation canceled."
                    except (ValueError, OSError, KeyError) as exc:
                        message = str(exc)
                for event in pg.event.get():
                    if event.type == pg.QUIT:
                        cancel.set()
                        return
                    if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                        if pending:
                            cancel.set()
                            continue
                        return
                    action = None
                    if event.type == pg.KEYDOWN and event.key in (pg.K_LEFT, pg.K_RIGHT):
                        action = ("previous" if event.key == pg.K_LEFT else "next", None)
                    elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                        point = view.logical_point(event.pos)
                        action = next((key for key, rect in buttons.items() if rect.collidepoint(point)), None)
                    if action is None or pending:
                        continue
                    kind, value = action
                    if kind == "back":
                        return
                    if kind in ("condition", "strategy", "metric", "seed"):
                        setattr(state, kind, value)
                    elif kind == "cohort":
                        state.held = not state.held
                        if state.seed not in state.seeds:
                            state.seed = state.seeds[0]
                    elif kind == "bracket":
                        state.bracket = not state.bracket
                    elif kind == "decision":
                        state.index = value
                    elif kind in ("previous", "next"):
                        state.index = min(len(state.arm["decisions"])-1, max(0, state.index+(1 if kind == "next" else -1)))
                    elif kind in ("run", "round", "year"):
                        if kind == "year":
                            state.index = value
                        arm = state.arm
                        path = Path(arm["path"])
                        tick = state.decision["tick"] if kind != "run" else None
                        paused = kind == "round"
                        start = tick if tick is not None and arm["years"] > 20 else None
                        end = start + arm["years"]*c.YEAR//len(arm["decisions"]) if start is not None else None
                        key = path, start, end
                        if key in cache or (kind == "run" and arm["years"] > 20):
                            replay(path, assets=atlas, archive=cache.get(key), start_tick=tick, paused=paused, focus=True)
                            view, _ = desktop_surface(atlas)
                        else:
                            opening = arm["decisions"][0]["tick"]
                            finish = end if end is not None else opening + arm["years"]*c.YEAR
                            progress = SimpleQueue()
                            cancel.clear()
                            job = executor.submit(prepare_frames, path, start, end, cancel, progress)
                            pending = job, key, tick, paused, progress, opening, finish
                            message = "Preparing detailed replay · 0% · Esc cancels"
                clock.tick(30)
    finally:
        if pending:
            job = pending[0]
            if job.done() and job.exception() is None:
                job.result().close()
        for archive in cache.values():
            archive.close()
        pg.display.quit()
        pg.font.quit()
