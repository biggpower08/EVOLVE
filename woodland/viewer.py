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
from .policy import DIRECTIONS, METRICS, decision

SIZE = (1120, 760)
MAP = pg.Rect(28, 122, 720, 504)
SIDE = pg.Rect(770, 122, 320, 504)
TRACK = pg.Rect(28, 656, 720, 18)
BG, INK, MUTED = "#151d1b", "#f3ebd5", "#a5b8a8"
PANEL, LINE, GOLD, MOSS = "#202e28", "#37493c", "#f3cb83", "#91b889"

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
    return Viewer(terrain, summary["seed"]).run(frames=frames, highlights=highlights, screenshot=screenshot)


def play(session, passive, seed):
    terrain = [asdict(tile) for tile in session.world.tiles]
    return Viewer(terrain, seed).run(session=session, passive=passive)


class Viewer:
    def __init__(self, terrain, seed):
        pg.display.init()
        pg.font.init()
        self.screen = pg.display.set_mode(SIZE)
        pg.display.set_caption("Woodland Lab")
        self.font = pg.font.SysFont("consolas", 16)
        self.small = pg.font.SysFont("consolas", 13)
        self.title = pg.font.SysFont("georgia", 42, bold=True)
        self.section = pg.font.SysFont("georgia", 25, bold=True)
        self.seed = seed
        self.terrain = terrain
        self.landscape = self.make_landscape()
        self.map_surface = self.landscape.copy()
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

    def make_landscape(self):
        surface = pg.Surface((c.WIDTH * 6, c.HEIGHT * 6))
        for index, tile in enumerate(self.terrain):
            x, y = index % c.WIDTH, index // c.WIDTH
            px, py = x * 6, y * 6
            noise = (x * 37 + y * 53 + x * y * 7) % 11
            if tile["water"]:
                pg.draw.rect(surface, (34 + noise, 75 + noise, 83 + noise), (px, py, 6, 6))
                if noise % 3 == 0:
                    pg.draw.line(surface, "#4f9092", (px + 1, py + 3), (px + 3, py + 3))
                continue
            shore = any(
                0 <= x+dx < c.WIDTH and 0 <= y+dy < c.HEIGHT
                and self.terrain[(y+dy)*c.WIDTH+x+dx]["water"]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            )
            if shore:
                pg.draw.rect(surface, (124 + noise, 119 + noise, 74 + noise), (px, py, 6, 6))
            else:
                cover = round(tile["cover"] * 15)
                pg.draw.rect(surface, (52 + noise - cover, 77 + noise - cover, 49 + noise - cover),
                             (px, py, 6, 6))
            surface.set_at((px + noise % 5, py + noise % 4), pg.Color("#64774c" if not shore else "#b8af76"))
            if not shore and tile["cover"] > .85 and noise % 2 == 0:
                pg.draw.rect(surface, "#243d2c", (px, py+1, 5, 4))
                pg.draw.rect(surface, "#52714a", (px+1, py, 3, 3))
                surface.set_at((px + 2, py + 1), pg.Color("#668253"))
        return surface

    def draw_map(self, frame):
        self.map_surface.blit(self.landscape, (0, 0))
        entities = sorted(frame["entities"], key=lambda row: (row["species"] not in c.PATCHES, row["y"]))
        season = frame["weather"]["season"]
        if season == "Winter":
            for i, tile in enumerate(self.terrain):
                if not tile["water"] and i % 5 == 0:
                    self.map_surface.set_at(((i % c.WIDTH)*6+4, (i // c.WIDTH)*6+1), pg.Color("#9bb8a3"))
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

    def draw_sidebar(self, frame, history):
        pg.draw.rect(self.screen, PANEL, SIDE, border_radius=7)
        self.text("Field census", 788, 136, font=self.section)
        self.text("SPECIES                         ALIVE", 790, 175, MUTED, self.small)
        for row, (key, spec) in enumerate(c.SPECIES.items()):
            y = 198 + row * 23
            count = frame["population"][key]
            if self.tracked == key:
                pg.draw.rect(self.screen, LINE, (786, y-3, 287, 22), border_radius=3)
            pg.draw.rect(self.screen, spec.color, (792, y + 3, 8, 8))
            self.text(spec.name, 810, y, INK if count else MUTED, self.small)
            amount = str(count) if count else "extinct" if key != c.FOUNDER or self.introduced else "—"
            self.text(amount.rjust(7), 1013, y, GOLD if key == c.FOUNDER else MUTED, self.small)
        pg.draw.line(self.screen, LINE, (790, 431), (1072, 431))
        self.text(f"{c.SPECIES[self.tracked].name} over time", 791, 443, INK, self.small)
        values = [row["population"][self.tracked] for row in history]
        graph = pg.Rect(792, 469, 273, 52)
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
            self.text(f"{c.SPECIES[selected['species']].name} #{self.selected}", 792, 533, GOLD, self.small)
            self.text(f"Gen {selected['generation']}  Parent {selected['parent'] or '—'}  {selected['action']}",
                      792, 551, INK, self.small)
            self.text(f"Energy {selected['energy']:.2f}  Water {selected['hydration']:.2f}  HP {selected['health']:.2f}",
                      792, 569, MUTED, self.small)
            genes = " ".join(f"{name[:3]} {value:.2f}" for name, value in zip(c.TRAITS, selected["genes"]))
            self.lines(genes, 792, 587, 39, maximum=2)
            if selected["variant"]:
                self.text(c.VARIANTS[selected["variant"]].label, 985, 533, GOLD, self.small)
        else:
            carriers = sum(frame["carriers"].values())
            self.text(f"Trait carriers  {carriers}/{frame['population'][c.FOUNDER]}", 792, 537, GOLD, self.small)
            self.text("Select a creature or patch to inspect it.", 792, 565, MUTED, self.small)

    def draw_chrome(self, frame, history, progress, mode, highlights, last):
        self.screen.fill(BG)
        self.text("Woodland Lab", 26, 19, font=self.title)
        self.text(mode, 31, 78, MOSS, self.small)
        weather = frame["weather"]
        wind = tuple(weather["wind"])
        wind_label = {(0, 0): "calm", (1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[wind]
        self.text(f"SEED {self.seed}  /  YEAR {frame['tick']//c.YEAR:02}  /  {weather['season'].upper()}",
                  769, 38, GOLD, self.small)
        conditions = "  ·  ".join(filter(None, (
            "Dry" if weather["dry"] else "Moist", "Rain" if weather["rain"] else "",
            "Snow" if weather["snow"] else "", f"Wind {wind_label}",
        )))
        self.text(conditions, 769, 64, MUTED, self.small)
        pg.draw.line(self.screen, LINE, (28, 104), (1090, 104))
        self.draw_map(frame)
        self.draw_sidebar(frame, history)
        pg.draw.rect(self.screen, PANEL, TRACK, border_radius=6)
        pg.draw.rect(self.screen, MOSS, (TRACK.x, TRACK.centery - 2, max(1, int(TRACK.w*progress)), 4))
        for fraction in highlights:
            marker = TRACK.x + min(TRACK.w-1, round(TRACK.w * fraction))
            pg.draw.line(self.screen, GOLD, (marker, TRACK.y + 1), (marker, TRACK.bottom - 1), 2)
        self.button(pg.Rect(28, 693, 92, 31), "Play" if self.paused else "Pause")
        self.button(pg.Rect(128, 693, 90, 31), "Step ›")
        self.button(pg.Rect(226, 693, 101, 31), f"Speed {SPEEDS[self.speed]}×")
        self.text("Space  /  ← →  /  click map to inspect", 346, 702, MUTED, self.small)
        if last:
            self.lines(last, 772, 652, 43, GOLD, 4)

    def draw_decision(self, observation):
        modal = pg.Rect(65, 147, 646, 454)
        pg.draw.rect(self.screen, BG, modal, border_radius=9)
        pg.draw.rect(self.screen, GOLD, modal, 1, border_radius=9)
        self.text(f"Intervention {observation['decision']:02}", 85, 162, font=self.section)
        recent = observation["recent"]
        loss = recent["dehydration_death_share"]
        dehydration = f"{loss:.0%}" if loss is not None else "unavailable"
        self.text(f"Newcomers {recent['population']}  /  Dry seasons {recent['dry_share']:.0%}  /  Thirst deaths {dehydration}",
                  88, 202, MUTED, self.small)
        eligible = max(variant["potential_parents"] for variant in observation["choices"].values())
        self.text(f"{eligible} potential parents  /  Up to three newborns receive the trait", 88, 224, MUTED, self.small)
        self.actions = {}
        for row, (key, variant) in enumerate(observation["choices"].items()):
            rect = pg.Rect(87, 249 + row * 35, 601, 30)
            self.actions[key] = rect
            self.button(rect, f"{variant['label']:<15}  {variant['tradeoff']}", self.choice == key)
        self.text("Why this choice?", 89, 431, GOLD, self.small)
        pg.draw.rect(self.screen, PANEL, (88, 453, 601, 34), border_radius=4)
        self.text(self.reason[-74:] or "Type a short reason", 97, 462, INK if self.reason else MUTED, self.small)
        self.button(pg.Rect(88, 500, 290, 31), METRICS[self.metric].replace("_", " ").capitalize())
        self.button(pg.Rect(390, 500, 110, 31), DIRECTIONS[self.direction].capitalize())
        self.button(pg.Rect(532, 500, 156, 31), "Apply choice", True)
        self.text(self.error or "Choose a metric and direction, then apply to resume.", 88, 550,
                  "#ed958a" if self.error else MUTED, self.small)

    def decision_event(self, event, session, observation):
        submit = False
        if event.type == pg.TEXTINPUT:
            self.reason = (self.reason + event.text)[:240]
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_BACKSPACE:
                self.reason = self.reason[:-1]
            elif event.key == pg.K_RETURN:
                submit = True
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            point = event.pos
            for action, rect in self.actions.items():
                if rect.collidepoint(point):
                    self.choice = action
            if pg.Rect(88, 500, 290, 31).collidepoint(point):
                self.metric = (self.metric + 1) % len(METRICS)
            if pg.Rect(390, 500, 110, 31).collidepoint(point):
                self.direction = (self.direction + 1) % len(DIRECTIONS)
            submit = pg.Rect(532, 500, 156, 31).collidepoint(point)
        if submit:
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

    def inspect(self, point, frame):
        if MAP.collidepoint(point):
            x, y = (point[0] - MAP.left) / 18, (point[1] - MAP.top) / 18
            entity = min(frame["entities"], key=lambda item: math.hypot(item["x"]-x, item["y"]-y), default=None)
            self.selected = entity["id"] if entity and math.hypot(entity["x"]-x, entity["y"]-y) < .85 else None
            if self.selected:
                self.tracked = entity["species"]
        if 786 <= point[0] < 1074 and 195 <= point[1] < 425:
            self.tracked = tuple(c.SPECIES)[(point[1]-195)//23]

    def run(self, frames=None, highlights=(), session=None, passive=None, screenshot=None):
        clock = pg.time.Clock()
        live = session is not None
        mode = "LIVE SANDBOX  /  UNSCORED" if live else "RECORDED REPLAY"
        ticks = [] if live else [frame["tick"] for frame in frames]
        self.introduced = live or frames[0]["population"][c.FOUNDER] > 0
        if not self.introduced:
            self.tracked = "boar"
        decisions = [] if live else [event["tick"] for event in highlights if event["kind"] == "decision"]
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
                else:
                    seen = [event for event in highlights if event["tick"] <= frame["tick"]]
                    last = describe(seen[-1]) if seen else "Drag or click the timeline to revisit a frame."
                self.draw_chrome(frame, history if live else frames[max(0, index-359):index+1],
                                 (frame["tick"] - timeline_start) / duration, mode,
                                 [(tick - timeline_start) / duration for tick in decisions], last)
                if observation:
                    self.draw_decision(observation)
                pg.display.flip()
                if screenshot:
                    pg.image.save(self.screen, str(screenshot))
                    return
                step = 0
                for event in pg.event.get():
                    if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                        self.running = False
                        break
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
                        self.inspect(event.pos, frame)
                        if pg.Rect(28, 693, 92, 31).collidepoint(event.pos):
                            self.paused = not self.paused
                            if not live and index == len(frames) - 1 and not self.paused:
                                index = 0
                        elif pg.Rect(128, 693, 90, 31).collidepoint(event.pos):
                            self.paused, step = True, 1
                        elif pg.Rect(226, 693, 101, 31).collidepoint(event.pos):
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
