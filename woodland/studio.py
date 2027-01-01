"""The compact, unrestricted Pygame sandbox."""

from collections import Counter, deque
from dataclasses import asdict
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

import pygame as pg

from . import config as c, food_web
from .art import CELL
from .inspection import BEHAVIOR
from .runs import Recorder
from .sandbox import Sandbox, compact_world, editable_foods, editable_traits
from .viewer import BG, GOLD, INK, LINE, MOSS, MUTED, PANEL, Viewer

MAP = pg.Rect(22, 85, 944, 626)
PANEL_BOX = pg.Rect(980, 85, 342, 755)
TRENDS = pg.Rect(22, 724, 944, 116)
SPEEDS = (1, 2, 4, 8)
TRAITS = {
    "size": ("Body size", "Larger animals need more food and leave more meat. Larger patches can hold more biomass."),
    "speed": ("Movement speed", "Changes how far each stride can carry an animal."),
    "maintenance": ("Energy efficiency", "Higher efficiency uses less energy to stay alive."),
    "threshold": ("Breeding investment", "Higher values delay breeding and pass more energy to offspring."),
    "sense": ("Perception", "Changes how far an animal can detect food and danger."),
    "defense": ("Defense", "Animals resist strikes. Plants yield less energy to grazers. Stronger defenses require upkeep."),
    "aggression": ("Aggression", "Higher aggression starts hunting at a fuller energy reserve."),
}
ACTIVITY = {
    "APPROACH": "Closing in on prey", "ATTACK": "Striking prey", "BROWSE": "Eating foliage",
    "EXPLORE": "Searching nearby", "FEED": "Eating", "FLEE": "Fleeing danger",
    "FOLLOW_SCENT": "Returning to known food", "FORAGE": "Heading for food",
    "GLEAN": "Feeding in the understory", "HUNT": "Pursuing prey", "LUNGE": "Lunging at prey",
    "PATROL": "Searching for prey", "RECOVER": "Catching its breath", "REGROUP": "Moving with its group",
    "ROOT": "Rooting for food", "SCAVENGE": "Looking for scraps", "SEEK_COVER": "Moving into cover",
    "STALK": "Stalking prey",
}
FOOD_NAMES = {"detritus": "Leaf litter", "carrion": "Dead animals", "fungi": "Fungi"}


def activity(action):
    return ACTIVITY.get(action, action.replace("_", " ").capitalize())


def food_name(key):
    return FOOD_NAMES.get(key, key.replace("_", " ").capitalize())


class Studio(Viewer):
    def __init__(self, session, assets):
        self.session = session
        self.world = session.world
        super().__init__([asdict(tile) for tile in self.world.tiles], session.recorder.seed, assets,
                         ecology=c.STUDIO_ECOLOGY)
        self.font = pg.font.SysFont("segoeui", 18)
        self.small = pg.font.SysFont("segoeui", 15, bold=True)
        self.show_map_key = False
        self.mark_newcomers = False
        self.camera.fit(MAP)
        self.paused = True
        self.tracked = None
        self.pane = "traits"
        self.shelf = "population"
        self.frame = self.world.frame()
        self.history = deque([self.frame["population"]], maxlen=49)
        self.latest_food = {}
        self.recent_events = ()
        self.buttons = {}
        self.note = ""
        self.leave = "menu"
        self.tick_seconds = .16

    def map_rect(self):
        return MAP

    def positions(self, frame):
        super().positions(frame)
        return min(1., (perf_counter()-self.position_since)/self.tick_seconds)

    def species_name(self, key):
        return c.species_spec(key, self.world.founder_species).name if key in c.SPECIES else food_name(key)

    def control(self, key, x, y, width, label, active=False, height=30):
        rect = pg.Rect(x, y, width, height)
        self.button(rect, "" if label in ("+", "-") else label, active)
        if label in ("+", "-"):
            pg.draw.line(self.screen, INK, (rect.centerx-4, rect.centery), (rect.centerx+4, rect.centery), 2)
            if label == "+":
                pg.draw.line(self.screen, INK, (rect.centerx, rect.centery-4), (rect.centerx, rect.centery+4), 2)
        self.buttons[key] = rect

    def refresh(self):
        self.frame = self.world.frame()
        if self.selected is not None and self.selected not in self.world.entities:
            self.selected = None
            self.legend_species = self.tracked
            self.note = "That organism died. Showing the remaining species."
        if self.following and self.selected is None:
            self.following = False

    def advance_once(self):
        events = self.session.advance()
        self.life_events = {self.world.tick: [event for event in events if event["kind"] in ("birth", "death", "attack")]}
        self.recent_events = tuple(event for event in events if event["kind"] == "feed" and event.get("resource"))
        for event in self.recent_events:
            self.latest_food[event["id"]] = event
        for event in events:
            if event["kind"] == "death":
                self.latest_food.pop(event["id"], None)
        self.refresh()
        if self.world.tick % 4 == 0:
            self.history.append(self.frame["population"])

    def choose_species(self, species):
        self.tracked, self.legend_species, self.selected = species, species, None
        self.following = False
        self.pane, self.note = "traits", ""

    def change(self, key, direction):
        delta = .10*direction*(-1 if key == "maintenance" else 1)
        try:
            self.session.edit("trait", species=self.tracked, id=self.selected, trait=key, delta=delta)
        except ValueError as error:
            self.note = str(error)
        else:
            self.refresh()
            self.note = "Trait changed. New descendants can inherit it."

    def click(self, point):
        action = next((key for key, rect in self.buttons.items() if rect.collidepoint(point)), None)
        if isinstance(action, tuple):
            kind, value, *rest = action
            if kind == "species":
                self.choose_species(value)
            elif kind == "pane":
                self.pane, self.note = value, ""
            elif kind == "shelf":
                self.shelf = value
            else:
                self.change(value, rest[0])
        elif action == "play":
            self.paused = not self.paused
        elif action == "step":
            self.paused = True
            self.advance_once()
        elif action == "speed":
            self.speed = (self.speed+1) % len(SPEEDS)
            self.tick_seconds = .16/SPEEDS[self.speed]
        elif action == "fit":
            self.following = False
            self.camera.fit(MAP)
        elif action == "bars":
            self.show_status_bars = not self.show_status_bars
        elif action == "menu":
            self.running = False
        elif action == "overview":
            self.choose_species(None)
        elif action == "follow":
            self.toggle_follow(self.frame)
        elif MAP.collidepoint(point):
            self.inspect(point, self.frame)
            self.legend_species = self.tracked if self.selected is None else None
            self.pane, self.note = "traits", ""

    def selection_panel(self):
        x = PANEL_BOX.x+13
        pg.draw.rect(self.screen, PANEL, PANEL_BOX, border_radius=8)
        self.text("Species", x, 98, font=self.section)
        self.control("overview", x+218, 102, 94, "Overview", self.tracked is None, 27)
        counts = self.frame["population"]
        for index, key in enumerate(c.SPECIES):
            px, py = x+(index % 2)*158, 136+(index//2)*31
            self.control(("species", key), px, py, 153, "", key == self.tracked, 28)
            art = self.assets.founder_art(self.world.founder_species) if key == c.FOUNDER else key
            self.screen.blit(self.assets.portrait(art, 17), (px+4, py+5))
            self.text(self.species_name(key), px+25, py+6, INK, self.small)
            count = self.small.render(str(counts[key]), True, GOLD if key == self.tracked else MUTED)
            self.screen.blit(count, (px+148-count.get_width(), py+6))
        pg.draw.line(self.screen, LINE, (x, 298), (PANEL_BOX.right-13, 298))
        if self.tracked is None:
            self.text("Explore the woodland", x, 316, font=self.section)
            self.lines("Click an organism on the map or choose a species above. Any living species can be edited.",
                       x, 356, 38, MUTED, 4)
            return

        rows = [row for row in self.frame["entities"] if row["species"] == self.tracked
                and (self.selected is None or self.selected == row["id"])]
        is_patch = c.is_patch(self.tracked, self.world.founder_species)
        title = self.species_name(self.tracked)
        self.text(f"{title} #{self.selected}" if self.selected else title, x, 311, font=self.section)
        if not rows:
            self.text("No living organisms", x, 352, MUTED)
            return
        scope = "This individual" if self.selected else f"All {len(rows)} living members"
        self.text(scope, x, 347, GOLD, self.small)
        if self.selected and not is_patch:
            self.control("follow", PANEL_BOX.right-95, 337, 81, "Follow", self.following, 28)
        action = Counter(row["action"] for row in rows).most_common(1)[0][0]
        self.text(activity(action) if self.selected else f"Most common: {activity(action)}", x, 371, INK, self.small)
        meal = self.latest_food.get(self.selected)
        message = (f"Vitality {mean(row['energy'] for row in rows):.0%}" if is_patch else
                   f"Health {mean(row['health'] for row in rows):.0%}  Energy {mean(row['energy'] for row in rows):.0%}")
        self.text(message, x, 391, MUTED, self.small)
        if meal:
            self.text(f"Last ate {self.species_name(meal['food']).lower()}", x, 411, GOLD, self.small)

        self.control(("pane", "traits"), x, 437, 148, "Inherited traits", self.pane == "traits")
        if not is_patch:
            self.control(("pane", "diet"), x+158, 437, 155, "Digestion", self.pane == "diet")
        if self.pane == "diet" and not is_patch:
            controls = [(key, food_name(key), mean(row["digestion"][food_web.FOODS.index(key)] for row in rows))
                        for key in editable_foods(self.tracked)]
        else:
            controls = []
            for key in editable_traits(self.world, self.tracked):
                level = mean(row["genes"][c.STUDIO_TRAITS.index(key)] for row in rows)
                controls.append((key, TRAITS[key][0], 2.-level if key == "maintenance" else level))
        for index, (key, label, value) in enumerate(controls):
            y = 477+index*33
            self.text(label, x, y+5, INK, self.small)
            self.text(f"{value:.0%}", x+160, y+5, GOLD, self.small)
            self.control(("change", key, -1), x+218, y, 39, "-", height=26)
            self.control(("change", key, 1), x+267, y, 39, "+", height=26)
        hovered = next((key[1] for key, rect in self.buttons.items()
                        if isinstance(key, tuple) and key[0] == "change"
                        and rect.collidepoint(self.logical_point(pg.mouse.get_pos()))), None)
        content = self.note
        if hovered:
            content = (TRAITS[hovered][1] if self.pane == "traits" else
                       "More digestive capacity turns this food into more energy when an animal finds it.")
            if is_patch and hovered == "threshold":
                content = "Higher values grow fewer offspring and put more stored energy into each recruit."
        elif not content:
            content = ("Values show inherited digestive capacity. Food choices respond to what pays off nearby."
                       if self.pane == "diet" else "Use + or - for a small inherited change. Hover a control to see what it does.")
            if pg.Rect(x, 367, 306, 24).collidepoint(self.logical_point(pg.mouse.get_pos())):
                content = BEHAVIOR.get(action, content)
        self.lines(content, x, 774, 38, MUTED, 4)

    def trend_panel(self):
        pg.draw.rect(self.screen, PANEL, TRENDS, border_radius=8)
        for index, (key, label) in enumerate((("population", "Population"), ("food", "Food web"))):
            self.control(("shelf", key), TRENDS.x+12, TRENDS.y+11+index*40, 135, label, self.shelf == key)
        x, y = TRENDS.x+169, TRENDS.y+10
        if self.shelf == "food":
            ledger = self.session.recorder
            window = "this year"
            data = list(ledger.food_edges.values())
            if not data and ledger.history:
                data = ledger.history[-1]["food_web"]["interactions"]
                window = "last completed year"
            links = [edge for edge in data if edge["interaction"] in food_web.FOODS
                     and (self.tracked is None or self.tracked in (edge["source"], edge["actor"]))]
            self.text(f"Recorded feeds   ·   {window}", x, y, INK)
            if not links:
                self.text("No feeds recorded for this selection yet.", x, y+35, MUTED, self.small)
            for i, edge in enumerate(sorted(links, key=lambda e: -e["events"])[:6]):
                left, top = x+(i//3)*372, y+25+(i%3)*20
                self.text(self.species_name(edge["source"]), left, top, MOSS, self.small)
                self.text("→", left+121, top, MUTED, self.small)
                self.text(self.species_name(edge["actor"]), left+147, top, GOLD, self.small)
                self.text(edge["events"], left+290, top, MUTED, self.small)
            return

        selected = (self.tracked,) if self.tracked else c.SPECIES
        label = self.species_name(self.tracked) if self.tracked else "Woodland populations"
        self.text(f"{label}  |  recent census", x, y, INK)
        if len(self.history) < 2:
            self.text("Press Play to build a population trend.", x, y+39, MUTED, self.small)
            return
        maximum = max(1, max(row[key] for key in selected for row in self.history))
        plot = pg.Rect(x+34, y+30, 709, 63)
        self.text(maximum, x, plot.y, MUTED, self.small)
        pg.draw.line(self.screen, LINE, plot.bottomleft, plot.bottomright)
        for key in selected:
            points = [(plot.x+i*plot.w/(len(self.history)-1), plot.bottom-row[key]*plot.h/maximum)
                      for i, row in enumerate(self.history)]
            pg.draw.lines(self.screen, c.species_spec(key, self.world.founder_species).color, False, points, 2)

    def draw(self):
        self.screen.fill(BG)
        self.buttons.clear()
        self.text("Woodland Lab", 22, 13, font=self.title)
        self.text(f"Sandbox  |  Year {self.world.tick//c.YEAR+1}  |  Seed {self.seed}", 24, 60, MUTED, self.small)
        for key, x, width, label, active in (
            ("play", 431, 94, "Play" if self.paused else "Pause", not self.paused),
            ("step", 535, 79, "Step", False),
            ("speed", 624, 104, f"Speed {SPEEDS[self.speed]}x", False),
            ("fit", 738, 89, "Fit map", False),
            ("bars", 837, 105, "Status bars", self.show_status_bars),
            ("menu", 1221, 100, "Main menu", False),
        ):
            self.control(key, x, 32, width, label, active)
        self.draw_map(self.frame)
        clip = self.screen.get_clip()
        self.screen.set_clip(MAP)
        for event in self.recent_events:
            pos = self.draw_positions.get(event["id"])
            if pos:
                point = self.camera.screen((pos[0]*CELL, pos[1]*CELL), MAP)
                pg.draw.circle(self.screen, "#efab78", point, 4, 1)
        self.screen.set_clip(clip)
        self.selection_panel()
        self.trend_panel()
        self.present()

    def run_sandbox(self):
        clock = pg.time.Clock()
        elapsed = 0.
        while self.running:
            dt = clock.tick(60)/1000
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    self.leave, self.running = "quit", False
                elif event.type == pg.KEYDOWN:
                    if event.key == pg.K_ESCAPE:
                        self.running = False
                    elif event.key == pg.K_SPACE:
                        self.paused = not self.paused
                    elif event.key == pg.K_RIGHT:
                        self.paused = True
                        self.advance_once()
                    elif event.key == pg.K_HOME:
                        self.camera.fit(MAP)
                elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(self.logical_point(event.pos))
                elif event.type == pg.MOUSEBUTTONDOWN and event.button in (2, 3):
                    point = self.logical_point(event.pos)
                    if MAP.collidepoint(point):
                        self.drag = point
                elif event.type == pg.MOUSEMOTION and self.drag:
                    point = self.logical_point(event.pos)
                    self.following = False
                    self.camera.pan(pg.Vector2(point)-self.drag)
                    self.drag = point
                elif event.type == pg.MOUSEBUTTONUP and event.button in (2, 3):
                    self.drag = None
                elif event.type == pg.MOUSEWHEEL:
                    point = self.logical_point(pg.mouse.get_pos())
                    if MAP.collidepoint(point):
                        self.following = False
                        self.camera.zoom(event.y, point, MAP)
            if not self.running:
                break
            elapsed = 0. if self.paused else min(.24, elapsed+dt)
            if elapsed >= self.tick_seconds:
                elapsed -= self.tick_seconds
                self.advance_once()
            if not self.paused:
                self.animation += 1
            self.draw()
        return self.leave


def open_sandbox(seed, assets):
    world = compact_world(seed)
    with TemporaryDirectory(prefix="woodland-sandbox-") as folder:
        with Recorder(Path(folder) / "woodland", world, seed, "sandbox", stride=4, frame_resources=False,
                      console=False) as recorder:
            view = Studio(Sandbox(recorder, c.PRESETS["smoke"]), assets)
            return view.run_sandbox()
