"""Pygame desktop view shared by the live sandbox and recorded runs."""

from bisect import bisect_right
from collections import deque
from dataclasses import asdict
import gzip
import json
import math
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame as pg

from . import config as c
from .policy import DIRECTIONS, METRICS, PROGRAMS, Gemini, decision, mock_transport

SIZE = (1344, 864)
MAP = pg.Rect(24, 104, 960, 672)
SIDE = pg.Rect(1000, 104, 320, 672)
TRACK = pg.Rect(24, 795, 960, 15)
PAUSE = pg.Rect(24, 824, 92, 28)
STEP = pg.Rect(124, 824, 86, 28)
SPEED = pg.Rect(218, 824, 100, 28)
MODAL = pg.Rect(158, 177, 692, 510)
APPLY = pg.Rect(664, 599, 162, 33)
METRIC = pg.Rect(181, 599, 276, 33)
DIRECTION = pg.Rect(467, 599, 109, 33)
PROGRAM_TOP, PROGRAM_HEIGHT = 150, 25
CENSUS_TOP, CENSUS_HEIGHT = 366, 19
BG, INK, MUTED = "#111c19", "#fbf1d9", "#b5c9b6"
PANEL, LINE, GOLD, MOSS = "#1a2a23", "#3b5547", "#f4ce84", "#a4c998"
PALETTES = {
    "Spring": ("#2b5038", "#556641", "#9ab66a", "#355843", "#56774c", "#80a459"),
    "Summer": ("#344b2b", "#5e693a", "#9bb76b", "#2d5138", "#567947", "#7b9d4f"),
    "Autumn": ("#454b2d", "#72623d", "#c08a51", "#47462d", "#89613c", "#bd8a50"),
    "Winter": ("#435f53", "#7b8875", "#a9beb3", "#355349", "#658475", "#a8bca9"),
}

# Original pixel glyphs. Their palette comes from the species legend.
SPRITES = {
    "grass": (".....", "..x..", "x.x.x", ".xxx.", "..x.."),
    "thorn": ("..x..", ".xxy.", "xxyxx", ".xxxx", "..x.."),
    "glowcap": (".xxx.", "xxyxx", "xxxxx", "..y..", "..y.."),
    "slime": (".....", ".xxx.", "xyxyx", "xxxxx", ".xxx."),
    "boar": ("xx..x", "xxxx.", "xyxxx", "xxxxx", ".x.x."),
    "beetle": ("x...x", ".xxx.", "xyxyx", "xxxxx", "x.x.x"),
    "basilisk": ("...xx", "...xy", "xxxxx", ".x.x.", "x...."),
    "wolf": ("x..x.", "xxxx.", "xyxxx", "xx.xx", "x...x"),
    "drake": ("x...x", "xx.xx", "xyxxx", ".xxxx", "...x."),
    "forager": (".x.x.", ".x.x.", "xyxyx", ".xxx.", "x...x"),
}
SPEEDS = (1, 2, 4, 8, 16)
CANOPY = (
    "...abc...",
    "..abbcc..",
    ".aabcbca.",
    "aabbccbaa",
    "aabbbbaaa",
    ".aaaabaa.",
    "...aab...",
    "....d....",
)


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as file:
        yield from map(json.loads, file)


def replay(path, screenshot=None):
    frames = list(read_jsonl(path / "frames.jsonl.gz"))
    if not frames:
        raise ValueError("The recording has no frames")
    terrain = json.loads((path / "terrain.json").read_text(encoding="utf-8"))
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    highlights = [event for event in read_jsonl(path / "events.jsonl.gz")
                  if event["kind"] in ("extinction", "decision", "resolution")]
    return Viewer(terrain, summary["seed"]).run(frames=frames, highlights=highlights, screenshot=screenshot,
                                               replay_strategy=summary["strategy"])


def play(session, passive, seed):
    terrain = [asdict(tile) for tile in session.world.tiles]
    return Viewer(terrain, seed).run(session=session, passive=passive)


class Viewer:
    def __init__(self, terrain, seed):
        pg.display.init()
        pg.font.init()
        desktop_width, desktop_height = pg.display.get_desktop_sizes()[0]
        fit = min(1., (desktop_width - 32) / SIZE[0], (desktop_height - 82) / SIZE[1])
        size = SIZE if pg.display.get_driver() == "dummy" else tuple(round(edge * fit) for edge in SIZE)
        pg.display.set_mode(size, pg.RESIZABLE)
        self.screen = pg.Surface(SIZE)
        self.viewport = self.screen.get_rect()
        pg.display.set_caption("Woodland Lab")
        self.font = pg.font.SysFont("consolas", 16)
        self.small = pg.font.SysFont("consolas", 13)
        self.title = pg.font.SysFont("georgia", 42, bold=True)
        self.section = pg.font.SysFont("georgia", 25, bold=True)
        self.seed = seed
        self.terrain = terrain
        self.landscapes = {season: self.make_landscape(season) for season in c.SEASONS}
        self.map_surface = self.landscapes[c.SEASONS[0]].copy()
        self.program = "human"
        self.mock_model = Gemini("synthetic", transport=mock_transport)
        self.selected = None
        self.tracked = "forager"
        self.running = True
        self.paused = False
        self.speed = 0
        self.choice = "hold"
        self.reason = ""
        self.metric = 0
        self.direction = 0
        self.error = ""
        self.introduced = False

    def text(self, value, x, y, color=INK, font=None):
        self.screen.blit((font or self.font).render(str(value), True, color), (x, y))

    def lines(self, value, x, y, limit=46, color=MUTED, maximum=3):
        words = str(value).split()
        lines = [""]
        for word in words:
            if lines[-1] and len(lines[-1]) + len(word) + 1 > limit:
                lines.append("")
            lines[-1] += (" " if lines[-1] else "") + word[:limit]
        for index, line in enumerate(lines[:maximum]):
            self.text(line, x, y + index * 15, color, self.small)

    def button(self, rect, label, active=False):
        pg.draw.rect(self.screen, "#4b5634" if active else PANEL, rect, border_radius=5)
        pg.draw.rect(self.screen, GOLD if active else LINE, rect, 1, border_radius=5)
        self.text(label, rect.x + 12, rect.y + 7, GOLD if active else INK, self.small)

    def present(self):
        window = pg.display.get_surface()
        self.viewport = self.screen.get_rect().fit(window.get_rect())
        window.fill(BG)
        surface = self.screen if self.viewport.size == SIZE else pg.transform.scale(self.screen, self.viewport.size)
        window.blit(surface, self.viewport.topleft)
        pg.display.flip()

    def logical_point(self, point):
        return tuple(round((coordinate - start) * logical / max(1, physical))
                     for coordinate, start, logical, physical in zip(point, self.viewport.topleft,
                                                                     SIZE, self.viewport.size))

    def make_landscape(self, season):
        surface = pg.Surface((c.WIDTH * 6, c.HEIGHT * 6))
        dark, light, texture, shade, leaves, tips = map(pg.Color, PALETTES[season])
        edges = ((0, -1, (0, 0, 6, 1)), (0, 1, (0, 5, 6, 1)),
                 (-1, 0, (0, 0, 1, 6)), (1, 0, (5, 0, 1, 6)))
        trees = []
        for index, tile in enumerate(self.terrain):
            x, y = index % c.WIDTH, index // c.WIDTH
            px, py = x * 6, y * 6
            noise = (x * 37 + y * 53 + x * y * 7) % 11
            neighbors = [
                (edge, self.terrain[(y+dy)*c.WIDTH+x+dx]["water"])
                for dx, dy, edge in edges if 0 <= x+dx < c.WIDTH and 0 <= y+dy < c.HEIGHT
            ]
            if tile["water"]:
                if any(not water for _, water in neighbors):
                    base = (47 + noise, 105 + noise, 107 + noise)
                else:
                    base = (25 + noise, 63 + noise, 77 + noise)
                pg.draw.rect(surface, base, (px, py, 6, 6))
                for (ex, ey, ew, eh), water in neighbors:
                    if not water:
                        pg.draw.rect(surface, "#88b6a1", (px+ex, py+ey, ew, eh))
                if noise % 3 == 0:
                    pg.draw.line(surface, "#497f8a", (px + 2, py + 3), (px + 4, py + 3))
                    surface.set_at((px + 1, py + 4), pg.Color("#315863"))
                continue
            shore = any(water for _, water in neighbors)
            if shore:
                pg.draw.rect(surface, (110 + noise, 106 + noise, 70 + noise), (px, py, 6, 6))
                for (ex, ey, ew, eh), water in neighbors:
                    if water:
                        pg.draw.rect(surface, "#c5af7b", (px+ex, py+ey, ew, eh))
            else:
                pg.draw.rect(surface, dark.lerp(light, .66 * (1 - tile["cover"]) + noise * .025), (px, py, 6, 6))
            surface.set_at((px + noise % 5, py + noise % 4), texture if not shore else pg.Color("#baa575"))
            if not shore and tile["cover"] > .76 and noise % 3 != 0:
                trees.append((px + 3 + noise % 2, py + 4))
            elif not shore and noise % 3 == 0:
                pg.draw.line(surface, leaves, (px+2, py+3), (px+3, py+4))
        colors = {"a": shade, "b": leaves, "c": tips, "d": pg.Color("#796448")}
        for x, y in trees:
            pg.draw.ellipse(surface, "#253e32", (x-4, y-1, 10, 3))
            for dy, row in enumerate(CANOPY):
                for dx, pixel in enumerate(row):
                    if pixel in colors:
                        surface.set_at((x+dx-4, y+dy-6), colors[pixel])
        return surface

    def draw_map(self, frame):
        self.map_surface.blit(self.landscapes[frame["weather"]["season"]], (0, 0))
        entities = sorted(frame["entities"], key=lambda row: (row["species"] not in c.PATCHES, row["y"]))
        for entity in entities:
            species = entity["species"]
            x, y = round(entity["x"] * 6), round(entity["y"] * 6)
            color = pg.Color(c.SPECIES[species].color)
            if species in c.PATCHES:
                color = color.lerp(pg.Color("#253e29"), .45 * (1 - entity["energy"]))
            else:
                pg.draw.rect(self.map_surface, "#1a2c25", (x - 3, y + 2, 7, 2))
            if entity["variant"] or entity["id"] == self.selected:
                pg.draw.rect(self.map_surface, GOLD if entity["id"] == self.selected else "#d39357",
                             (x-4, y-4, 9, 9), 1)
            for dy, row in enumerate(SPRITES[species]):
                for dx, pixel in enumerate(row):
                    if pixel != ".":
                        self.map_surface.set_at((x+dx-2, y+dy-2), color if pixel == "x" else pg.Color("#f8eec3"))
        self.screen.blit(pg.transform.scale(self.map_surface, MAP.size), MAP.topleft)
        pg.draw.rect(self.screen, "#718467", MAP, 1)

    def program_rect(self, row):
        return pg.Rect(SIDE.x + 14, PROGRAM_TOP + row * PROGRAM_HEIGHT, SIDE.w - 28, PROGRAM_HEIGHT - 3)

    def draw_sidebar(self, frame, history, live):
        pg.draw.rect(self.screen, PANEL, SIDE, border_radius=7)
        pg.draw.rect(self.screen, LINE, SIDE, 1, border_radius=7)
        x = SIDE.x + 18
        self.text("Invasion programs", x, 116, font=self.section)
        for row, (key, program) in enumerate(PROGRAMS.items()):
            rect = self.program_rect(row)
            selected = key == self.program
            pg.draw.rect(self.screen, "#455438" if selected else "#22352c", rect, border_radius=4)
            if selected:
                pg.draw.rect(self.screen, GOLD, rect, 1, border_radius=4)
            self.text(program.name, rect.x + 9, rect.y + 4, GOLD if selected else INK, self.small)
            kind = self.small.render(program.kind, True, GOLD if selected else MUTED)
            self.screen.blit(kind, (rect.right - 9 - kind.get_width(), rect.y + 4))
        self.text("Choose a program for the next decision." if live else
                  "Recorded control is highlighted" if self.program else "Native ecosystem recording",
                  x - 2, 327, MUTED, self.small)
        pg.draw.line(self.screen, LINE, (x, 349), (SIDE.right-17, 349))
        self.text("FIELD CENSUS", x, 353, GOLD, self.small)
        self.text("ALIVE", SIDE.right - 59, 353, MUTED, self.small)
        for row, (key, spec) in enumerate(c.SPECIES.items()):
            y = CENSUS_TOP + 8 + row * CENSUS_HEIGHT
            count = frame["population"][key]
            if self.tracked == key:
                pg.draw.rect(self.screen, LINE, (x-4, y-2, SIDE.w-28, 18), border_radius=3)
            pg.draw.rect(self.screen, spec.color, (x, y + 3, 8, 8))
            self.text(spec.name, x + 18, y, INK if count else MUTED, self.small)
            amount = str(count) if count else "extinct" if key != c.FOUNDER or self.introduced else "—"
            number = self.small.render(amount, True, GOLD if key == c.FOUNDER else MUTED)
            self.screen.blit(number, (SIDE.right - 19 - number.get_width(), y))
        pg.draw.line(self.screen, LINE, (x, 567), (SIDE.right-17, 567))
        self.text(f"{c.SPECIES[self.tracked].name} over time", x, 579, INK, self.small)
        values = [row["population"][self.tracked] for row in history]
        graph = pg.Rect(x, 603, SIDE.w-36, 48)
        pg.draw.rect(self.screen, BG, graph, border_radius=3)
        if values:
            maximum = max(1, max(values))
            points = [(graph.x + 2 + i * (graph.width-4) / max(1, len(values)-1),
                       graph.bottom - 3 - value * (graph.height-7) / maximum)
                      for i, value in enumerate(values)]
            if len(points) > 1:
                pg.draw.lines(self.screen, c.SPECIES[self.tracked].color, False, points, 2)
            else:
                pg.draw.circle(self.screen, c.SPECIES[self.tracked].color, points[0], 2)
        selected = next((entity for entity in frame["entities"] if entity["id"] == self.selected), None)
        if selected:
            self.text(f"{c.SPECIES[selected['species']].name} #{self.selected}", x, 665, GOLD, self.small)
            self.text(f"Gen {selected['generation']}  Parent {selected['parent'] or '—'}  {selected['action']}",
                      x, 686, INK, self.small)
            self.text(f"Energy {selected['energy']:.2f}  Water {selected['hydration']:.2f}  HP {selected['health']:.2f}",
                      x, 702, MUTED, self.small)
            genes = " ".join(f"{name[:3]} {value:.2f}" for name, value in zip(c.TRAITS, selected["genes"]))
            self.lines(genes, x, 722, 39, maximum=2)
            if selected["variant"]:
                self.text(c.VARIANTS[selected["variant"]].label, x, 753, GOLD, self.small)
        else:
            carriers = sum(frame["carriers"].values())
            self.text(f"Trait carriers  {carriers}/{frame['population'][c.FOUNDER]}", x, 670, GOLD, self.small)
            self.text("Select a creature or patch to inspect it.", x, 694, MUTED, self.small)

    def draw_chrome(self, frame, history, progress, mode, highlights, last, live):
        self.screen.fill(BG)
        self.text("Woodland Lab", 22, 14, font=self.title)
        self.text(mode, 27, 69, MOSS, self.small)
        weather = frame["weather"]
        wind = tuple(weather["wind"])
        wind_label = {(0, 0): "calm", (1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[wind]
        calendar = pg.Rect(1000, 24, 320, 57)
        pg.draw.rect(self.screen, PANEL, calendar, border_radius=6)
        pg.draw.rect(self.screen, LINE, calendar, 1, border_radius=6)
        self.text(f"YEAR {frame['tick']//c.YEAR:02}  /  {weather['season'].upper()}  /  SEED {self.seed if self.seed is not None else '—'}",
                  calendar.x + 13, 34, GOLD, self.small)
        conditions = "  ·  ".join(filter(None, (
            "Dry" if weather["dry"] else "Moist", "Rain" if weather["rain"] else "",
            "Snow" if weather["snow"] else "", f"Wind {wind_label}",
        )))
        self.text(conditions, calendar.x + 13, 55, MUTED, self.small)
        pg.draw.line(self.screen, LINE, (MAP.x, 92), (SIDE.right, 92))
        self.draw_map(frame)
        self.draw_sidebar(frame, history, live)
        pg.draw.rect(self.screen, PANEL, TRACK, border_radius=6)
        pg.draw.rect(self.screen, MOSS, (TRACK.x, TRACK.centery - 2, max(1, int(TRACK.w*progress)), 4))
        for fraction in highlights:
            marker = TRACK.x + min(TRACK.w-1, round(TRACK.w * fraction))
            pg.draw.line(self.screen, GOLD, (marker, TRACK.y + 1), (marker, TRACK.bottom - 1), 2)
        self.button(PAUSE, "Play" if self.paused else "Pause")
        self.button(STEP, "Step ›")
        self.button(SPEED, f"Speed {SPEEDS[self.speed]}×")
        self.text("Space  /  ← →  /  click map to inspect", 338, 831, MUTED, self.small)
        if last:
            self.lines(last, SIDE.x+2, 792, 43, GOLD, 4)

    def draw_decision(self, observation):
        pg.draw.rect(self.screen, "#101715", MODAL.move(5, 6), border_radius=12)
        pg.draw.rect(self.screen, BG, MODAL, border_radius=9)
        pg.draw.rect(self.screen, GOLD, MODAL, 1, border_radius=9)
        x = MODAL.x + 23
        self.text(f"Intervention {observation['decision']:02}", x, 199, font=self.section)
        program = PROGRAMS[self.program]
        title = self.small.render(program.name.upper(), True, GOLD)
        self.screen.blit(title, (MODAL.right - 24 - title.get_width(), 207))
        recent = observation["recent"]
        loss = recent["dehydration_death_share"]
        dehydration = f"{loss:.0%}" if loss is not None else "unavailable"
        self.text(f"Newcomers {recent['population']}  /  Dry seasons {recent['dry_share']:.0%}  /  Thirst deaths {dehydration}",
                  x, 242, MUTED, self.small)
        eligible = max(variant["potential_parents"] for variant in observation["choices"].values())
        self.text(f"{eligible} potential parents  /  Up to three newborns receive the trait", x, 263, MUTED, self.small)
        self.actions = {}
        for row, (key, variant) in enumerate(observation["choices"].items()):
            rect = pg.Rect(x, 294 + row * 35, MODAL.w - 46, 30)
            self.actions[key] = rect
            self.button(rect, f"{variant['label']:<15}  {variant['tradeoff']}",
                        self.program == "human" and self.choice == key)
        pg.draw.line(self.screen, LINE, (x, 480), (MODAL.right-23, 480))
        if self.program == "human":
            self.text("Why this choice?", x, 501, GOLD, self.small)
            pg.draw.rect(self.screen, PANEL, (x, 525, MODAL.w-46, 38), border_radius=4)
            self.text(self.reason[-79:] or "Type a short reason", x + 9, 535,
                      INK if self.reason else MUTED, self.small)
            self.text("PREDICTION", x, 577, MUTED, self.small)
            self.button(METRIC, METRICS[self.metric].replace("_", " ").capitalize())
            self.button(DIRECTION, DIRECTIONS[self.direction].capitalize())
            self.button(APPLY, "Apply choice", True)
            footer = self.error or "Enter applies the choice and resumes the woodland."
        else:
            self.text(program.name, x, 505, font=self.section)
            self.lines(program.description, x, 548, 77, maximum=2)
            self.button(APPLY, "Run program", True)
            footer = "The program receives the current observations and the legal choices above."
        self.text(footer, x, 651, "#ed958a" if self.error else MUTED, self.small)

    def decision_event(self, event, session, observation):
        submit = False
        manual = self.program == "human"
        if manual and event.type == pg.TEXTINPUT:
            self.reason = (self.reason + event.text)[:240]
        if event.type == pg.KEYDOWN:
            if manual and event.key == pg.K_BACKSPACE:
                self.reason = self.reason[:-1]
            elif event.key == pg.K_RETURN:
                submit = True
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            point = event.pos
            if self.select_program(point):
                return
            if manual:
                for action, rect in self.actions.items():
                    if rect.collidepoint(point):
                        self.choice = action
                if METRIC.collidepoint(point):
                    self.metric = (self.metric + 1) % len(METRICS)
                if DIRECTION.collidepoint(point):
                    self.direction = (self.direction + 1) % len(DIRECTIONS)
            submit = APPLY.collidepoint(point)
        if submit:
            if not manual:
                session.auto(self.program, self.mock_model if self.program == "mock" else None)
                self.reason, self.error = "", ""
                self.paused = False
                return
            raw = decision(self.choice, self.reason, METRICS[self.metric], DIRECTIONS[self.direction])
            telemetry = {"strategy": "human", "source": "local", "attempts": 0, "api_calls": 0,
                         "usage": None, "billed_usd": 0., "estimated_usd": 0., "error": None}
            try:
                session.submit(raw, telemetry, observation)
            except ValueError as error:
                self.error = str(error)
                return
            self.choice, self.reason, self.error = "hold", "", ""
            self.paused = False

    def select_program(self, point):
        for row, program in enumerate(PROGRAMS):
            if self.program_rect(row).collidepoint(point):
                self.program, self.error = program, ""
                return True
        return False

    def inspect(self, point, frame):
        if MAP.collidepoint(point):
            x = (point[0] - MAP.left) * c.WIDTH / MAP.width
            y = (point[1] - MAP.top) * c.HEIGHT / MAP.height
            entity = min(frame["entities"], key=lambda item: math.hypot(item["x"]-x, item["y"]-y), default=None)
            self.selected = entity["id"] if entity and math.hypot(entity["x"]-x, entity["y"]-y) < .85 else None
            if self.selected:
                self.tracked = entity["species"]
        census_y = CENSUS_TOP + 6
        if SIDE.left <= point[0] < SIDE.right and census_y <= point[1] < census_y + CENSUS_HEIGHT * len(c.SPECIES):
            self.tracked = tuple(c.SPECIES)[(point[1]-census_y)//CENSUS_HEIGHT]

    def run(self, frames=None, highlights=(), session=None, passive=None, screenshot=None, replay_strategy=None):
        clock = pg.time.Clock()
        live = session is not None
        mode = "LIVE SANDBOX  /  UNSCORED" if live else "RECORDED REPLAY"
        ticks = [] if live else [frame["tick"] for frame in frames]
        self.introduced = live or frames[0]["population"][c.FOUNDER] > 0
        if not self.introduced:
            self.tracked = "boar"
        decisions = [] if live else [event["tick"] for event in highlights if event["kind"] == "decision"]
        logged = [] if live else [event for event in highlights if event["kind"] == "decision"]
        timeline_start, timeline_end = (session.start, session.end) if live else (ticks[0], ticks[-1])
        duration = max(1, timeline_end - timeline_start)
        history = deque(maxlen=360)
        index, elapsed = 0, 0
        observation = None
        pg.key.start_text_input()
        try:
            while self.running:
                frame = session.world.frame() if live else frames[index]
                if live:
                    if not history or history[-1]["tick"] != frame["tick"]:
                        history.append({"tick": frame["tick"], "population": frame["population"]})
                    if session.waiting and frame["population"][c.FOUNDER] and observation is None:
                        observation = session.observation()
                    last = describe(session.outcome)
                    if passive and session.outcome:
                        last += f" · matched passive {session.outcome.get('passive_after')}"
                    if frame["tick"] >= session.end:
                        last = "Trial complete. " + last
                    elif session.current and session.choice:
                        last = f"Decision {session.index:02} · {c.VARIANTS[session.choice['action']].label}."
                else:
                    seen = [event for event in highlights if event["tick"] <= frame["tick"]]
                    last = describe(seen[-1]) if seen else "Drag or click the timeline to revisit a frame."
                    logged_index = bisect_right(decisions, frame["tick"]) - 1
                    strategy = logged[logged_index]["telemetry"]["strategy"] if logged_index >= 0 else replay_strategy
                    self.program = strategy if strategy in PROGRAMS else None
                self.draw_chrome(frame, history if live else frames[max(0, index-359):index+1],
                                 (frame["tick"] - timeline_start) / duration, mode,
                                 [(tick - timeline_start) / duration for tick in decisions], last, live)
                if observation:
                    self.draw_decision(observation)
                self.present()
                if screenshot:
                    pg.image.save(self.screen, str(screenshot))
                    return
                step = 0
                for event in pg.event.get():
                    if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                        self.running = False
                        break
                    if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION):
                        event = pg.event.Event(event.type, {**event.dict, "pos": self.logical_point(event.pos)})
                    if observation:
                        self.decision_event(event, session, observation)
                        if not session.waiting:
                            decisions.append(frame["tick"])
                            observation = None
                        continue
                    if event.type == pg.KEYDOWN:
                        if event.key == pg.K_SPACE:
                            self.paused = not self.paused
                            if not live and index == len(frames) - 1 and not self.paused:
                                index = 0
                        elif event.key in (pg.K_LEFT, pg.K_RIGHT):
                            self.paused = True
                            step = 1 if event.key == pg.K_RIGHT else -1
                    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                        if live and self.select_program(event.pos):
                            continue
                        self.inspect(event.pos, frame)
                        if PAUSE.collidepoint(event.pos):
                            self.paused = not self.paused
                            if not live and index == len(frames) - 1 and not self.paused:
                                index = 0
                        elif STEP.collidepoint(event.pos):
                            self.paused, step = True, 1
                        elif SPEED.collidepoint(event.pos):
                            self.speed = (self.speed + 1) % len(SPEEDS)
                    scrubbing = (event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                                 or event.type == pg.MOUSEMOTION and event.buttons[0])
                    if not live and scrubbing and TRACK.collidepoint(event.pos):
                        ratio = min(1, max(0, (event.pos[0] - TRACK.x) / (TRACK.w - 1)))
                        index = bisect_right(ticks, ticks[0] + ratio * duration) - 1
                        self.paused = True
                elapsed += clock.tick(30)
                if elapsed >= (70 if live else 290) / SPEEDS[self.speed]:
                    if not self.paused:
                        step = step or 1
                    elapsed = 0
                if step and not observation and self.running:
                    if live and step > 0 and session.world.tick < session.end:
                        if session.waiting and not frame["population"][c.FOUNDER]:
                            session.auto("passive")
                        for _ in range(SPEEDS[self.speed] if not self.paused else 1):
                            session.advance(passive)
                            if session.waiting or session.world.tick >= session.end:
                                self.paused = not session.waiting
                                break
                    elif not live:
                        index = max(0, min(len(frames)-1, index + step))
                        self.paused |= index == len(frames)-1
        finally:
            pg.key.stop_text_input()
            pg.display.quit()
            pg.font.quit()


def describe(event):
    if not event:
        return ""
    if event.get("kind") == "extinction":
        return f"{c.SPECIES[event['species']].name} went extinct at tick {event['tick']} ({event['last_cause']})."
    if event.get("kind") == "decision":
        choice = event["choice"]
        return f"Decision {event['decision']:02} · {c.VARIANTS[choice['action']].label} · {choice['justification']}"
    return (f"Decision {event['decision']:02} · {event['metric'].replace('_', ' ')} · "
            f"{event['before']} → {event['after']} · predicted {event['prediction']}, "
            f"observed {event['actual_direction'] or 'unavailable'}")
