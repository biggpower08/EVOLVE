"""Pygame desktop view shared by the live sandbox and recorded runs."""

from bisect import bisect_left, bisect_right
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import gzip
import json
import marshal
import math
import os
from random import Random
from tempfile import TemporaryFile
from time import perf_counter

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame as pg

from . import config as c
from . import behavior as field_behavior
from .art import Assets, Camera, CELL, DEFAULT_ATLAS, Landscape, REGION_TINTS, inverse_color, status_icon, status_bars
from .ecology import sense_radius
from .engine import PREDATORS
from .inspection import (TrailPoint, activity_notes, family, food_notes, organism_details, regional_census, regional_events,
                         species_details, trail_moments, traits_text)
from .policy import DIRECTIONS, METRICS, PROGRAMS, Gemini, Program, choose, decision, mock_transport
from .sandbox import Sandbox, sandbox_command

SIZE = (1344, 864)
MAP = pg.Rect(24, 104, 960, 672)
SIDE = pg.Rect(1000, 104, 320, 672)
TRACK = pg.Rect(24, 795, 960, 15)
PAUSE = pg.Rect(397, 30, 92, 28)
STEP = pg.Rect(497, 30, 86, 28)
SPEED = pg.Rect(591, 30, 120, 28)
MODAL = pg.Rect(158, 177, 692, 510)
APPLY = pg.Rect(664, 599, 162, 33)
METRIC = pg.Rect(181, 599, 276, 33)
DIRECTION = pg.Rect(467, 599, 109, 33)
PROGRAM_TOP, PROGRAM_HEIGHT = 150, 25
CENSUS_TOP, CENSUS_HEIGHT = 366, 19
BG, INK, MUTED = "#111c19", "#fbf1d9", "#b5c9b6"
PANEL, LINE, GOLD, MOSS = "#1a2a23", "#3b5547", "#f4ce84", "#a4c998"
SPEEDS = (1, 2, 4, 8, 16, 32)
FIND = pg.Rect(722, 30, 120, 28)
OVERLAY = pg.Rect(850, 30, 135, 28)
GRAPH_TOGGLE = pg.Rect(680, 819, 140, 29)
PANEL_TOGGLE = pg.Rect(828, 819, 156, 29)
REWIND = pg.Rect(24, 819, 132, 29)
FAST_FORWARD = pg.Rect(164, 819, 132, 29)
EXIT_REPLAY = pg.Rect(304, 819, 132, 29)
FIT_MAP = pg.Rect(444, 819, 102, 29)
MAP_KEY = pg.Rect(554, 819, 108, 29)
SPECIES_KEY = pg.Rect(1000, 819, 149, 29)
STATUS_BARS = pg.Rect(1157, 819, 126, 29)
REGION_EVENT_KINDS = (("birth", "Births"), ("hunt", "Hunts"), ("death", "Deaths"))
HUNT_EVENTS = ("hunt", "attack", "abandon")
OVERLAYS = ("Off", "Sense", "Targets", "Food web", "Resources", "Moisture", "Density", "Variants", "Species")
BEHAVIOR_OVERLAYS = (*OVERLAYS, "Memory", "Shelter", "Group")
DETAILS = pg.Rect(1206, 117, 98, 27)
FOLLOW_ANIMAL = pg.Rect(1178, 740, 126, 29)
TRAIL_LENGTH = 48
TRAIL_COLORS = {"crossing": "#8aced7", "food": "#f2bd72", "hunt": "#f0938b"}
EXTERNAL_PROGRAMS = {"python": Program("Python Strategy", "Local", "Runs the trusted strategy selected before launch."),
                     "gemini": Program("Gemini", "Live", "Sends the recorded observation to the opted-in model.")}


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as file:
        yield from map(json.loads, file)


class FrameArchive:
    def __init__(self, path=None):
        self.file = TemporaryFile("w+b")
        self.offsets = []
        self.history = []
        self.cache = OrderedDict()
        if path is None:
            return
        try:
            with gzip.open(path, "rb") as source:
                for line in source:
                    self.append(json.loads(line))
        except BaseException:
            self.close()
            raise

    def append(self, frame):
        # This private temporary file only contains frames already decoded by this process.
        packed = marshal.dumps(frame)
        self.offsets.append((self.file.tell(), len(packed)))
        self.history.append({"tick": frame["tick"], "population": frame["population"]})
        self.file.write(packed)

    def __len__(self):
        return len(self.offsets)

    def __getitem__(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
        else:
            offset, length = self.offsets[index]
            self.file.seek(offset)
            self.cache[index] = marshal.loads(self.file.read(length))
            if len(self.cache) > 12:
                self.cache.popitem(last=False)
        return self.cache[index]

    def close(self):
        self.file.close()


def observation_view(terrain, seed, assets, frames, events, ecology):
    viewer = Viewer(terrain, seed, assets, ecology=ecology)
    viewer.spectator = True
    viewer.panel_visible = False
    viewer.mark_newcomers = False
    viewer.camera.fit(viewer.map_rect())
    founder = frames[0].get("founder_species")
    highlights = []
    for event in events:
        kind = event["kind"]
        if kind in ("extinction", "decision", "species_choice"):
            highlights.append(event)
        elif (kind in HUNT_EVENTS or kind in ("birth", "death")) and not c.is_patch(event["species"], founder):
            viewer.life_events.setdefault(event["tick"], []).append(event)
        elif kind == "feed":
            viewer.trail_food[event["id"], event["tick"]] = event["food"]
    if viewer.landscape.regional:
        viewer.region_events = regional_events(viewer.life_events, frames, viewer.landscape.region_at)
    viewer.landscape.start(frames[0], 0, static=True)
    return viewer, highlights


def watch_field(terrain, seed, frames, events, world=None, *, assets=DEFAULT_ATLAS, screenshot=None):
    viewer, highlights = observation_view(terrain, seed, assets, frames, events, frames[0].get("ecology"))
    viewer.observation_events = events
    viewer.field_world = world
    viewer.field_view = True
    return viewer.run(frames=frames, highlights=highlights, screenshot=screenshot,
                      replay_delay=120)


def replay(path, screenshot=None, assets=DEFAULT_ATLAS, *, archive=None, start_tick=None, paused=False, focus=False):
    terrain = json.loads((path / "terrain.json").read_text(encoding="utf-8"))
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    event_path = path / "events.jsonl.gz"
    frames = archive if archive is not None else FrameArchive(path / "frames.jsonl.gz")
    try:
        if not frames:
            raise ValueError("The recording has no frames")
        viewer, highlights = observation_view(terrain, summary["seed"], assets, frames,
                                              read_jsonl(event_path), summary.get("ecology"))
        viewer.show_species_key = True
        viewer.paused = paused
        viewer.event_path = event_path
        viewer.yearly = json.loads((path / "yearly.json").read_text(encoding="utf-8"))
        viewer.extinctions = summary.get("first_extinctions", {})
        if focus:
            first = max(0, bisect_right([row["tick"] for row in frames.history], start_tick)-1) if start_tick is not None else 0
            frame = frames[first]
            if frame["population"][c.FOUNDER]:
                viewer.find_newcomer(frame)
        return viewer.run(frames=frames, highlights=highlights, screenshot=screenshot,
                          start_tick=start_tick,
                          replay_delay=120 if archive is not None or viewer.landscape.regional else 290)
    finally:
        if archive is None:
            frames.close()


def play(session, passive, seed, assets=DEFAULT_ATLAS, controller="human", adapters=None, automatic=False,
         screenshot=None, opening=None):
    terrain = [asdict(tile) for tile in session.world.tiles]
    viewer = Viewer(terrain, seed, assets)
    viewer.program = controller
    viewer.adapters.update(adapters or {})
    viewer.automatic = automatic
    if opening:
        viewer.find_newcomer(session.world.frame())
    return viewer.run(session=session, passive=passive, screenshot=screenshot, opening=opening)


class Viewer:
    def __init__(self, terrain, seed, assets=DEFAULT_ATLAS, *, ecology=None):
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
        self.ecology = ecology
        self.overlays = BEHAVIOR_OVERLAYS if ecology in c.BEHAVIOR_ECOLOGIES else OVERLAYS
        self.light_layer = None
        self.terrain = terrain
        self.assets = Assets(assets)
        self.landscape = Landscape(terrain, self.assets, ecology)
        self.background = None
        self.show_map_key = self.landscape.regional
        self.map_key_rows = {}
        self.selected_region = None
        self.region_census_key = None
        self.region_census = None
        self.region_events = {}
        self.region_event_kind = "birth"
        self.region_event_offset = 0
        self.region_event_buttons = {}
        self.focused_event = None
        self.show_species_key = False
        self.show_status_bars = True
        self.field_view = False
        self.field_world = None
        self.species_key_rows = {}
        self.census_species_rows = {}
        self.legend_species = None
        self.highlight_hits = {}
        self.trail_animal = None
        self.trail_samples = {}
        self.trail_points = []
        self.trail_moments = []
        self.trail_hits = []
        self.trail_food = {}
        self.sorted_frame = None
        self.sorted_entities = ()
        self.entities_by_id = {}
        self.camera = Camera(self.landscape.size)
        self.animation = 0
        self.overlay = 0
        self.hud = True
        self.following = False
        self.mark_newcomers = True
        self.draw_positions = {}
        self.target_positions = {}
        self.motion_frame = None
        self.motion_positions = {}
        self.previous_positions = {}
        self.position_tick = None
        self.position_since = perf_counter()
        self.panel_visible = True
        self.spectator = False
        self.graph_open = False
        self.inspector = None
        self.detail_scroll = 0
        self.detail_limit = 0
        self.drag = None
        self.dragged = False
        self.fast_forward = False
        self.fullscreen = False
        self.last_edit = ""
        self.edit_open = False
        self.edit_text = ""
        self.exit_action = None
        self.event_path = None
        self.observation_events = ()
        self.life_events = {}
        self.yearly = []
        self.extinctions = {}
        self.kin = OrderedDict()
        self.last_seen = None
        self.last_seen_tick = -1
        self.default_window = size
        self.automatic = False
        self.request = None
        self.executor = None
        self.frame_cache = None
        self.current_session = None
        self.observed_at = perf_counter()

        self.program = "human"
        self.adapters = {"mock": Gemini("synthetic", transport=mock_transport)}
        self.selected = None
        self.tracked = "forager"
        self.running = True
        self.paused = False
        self.speed = 0
        self.playback_direction = 1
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
        resize = pg.transform.smoothscale if self.ecology == c.STUDIO_ECOLOGY else pg.transform.scale
        surface = self.screen if self.viewport.size == SIZE else resize(self.screen, self.viewport.size)
        window.blit(surface, self.viewport.topleft)
        pg.display.flip()

    def logical_point(self, point):
        return tuple(round((coordinate - start) * logical / max(1, physical))
                     for coordinate, start, logical, physical in zip(point, self.viewport.topleft,
                                                                     SIZE, self.viewport.size))

    def map_rect(self):
        if not self.hud:
            return pg.Rect(24, 24, SIZE[0]-48, SIZE[1]-48)
        width = MAP.width if self.panel_visible else SIDE.right-MAP.left
        height = MAP.height - (94 if self.graph_open else 0)
        return pg.Rect(MAP.x, MAP.y, width, height)

    def timeline_rect(self):
        return pg.Rect(TRACK.x, TRACK.y, self.map_rect().width, TRACK.height)

    def positions(self, frame):
        tick = frame["tick"]
        if self.position_tick != tick:
            adjacent = self.position_tick is not None and abs(tick-self.position_tick) == 1
            self.previous_positions = self.target_positions if adjacent else {}
            self.target_positions = {row["id"]: (row["x"], row["y"]) for row in frame["entities"]}
            self.position_tick = tick
            self.position_since = perf_counter()
        return min(1., (perf_counter()-self.position_since) / (.12/SPEEDS[self.speed]))

    def draw_map(self, frame, motion=None):
        rect = self.map_rect()
        studio = self.ecology == c.STUDIO_ECOLOGY
        static = self.spectator or self.landscape.regional
        canvas = self.landscape.start(frame, self.animation, static=static)
        rows = frame["entities"]
        fraction = self.positions(frame)
        founder_key = frame.get("founder_species")
        if self.sorted_frame is not frame:
            self.sorted_frame = frame
            self.entities_by_id = {row["id"]: row for row in rows}
            self.sorted_entities = sorted(rows, key=lambda row: (not c.is_patch(row["species"], founder_key), row["y"]))
        if motion:
            next_frame, fraction = motion
            if self.motion_frame is not next_frame:
                self.motion_frame = next_frame
                self.motion_positions = {row["id"]: (row["x"], row["y"]) for row in next_frame["entities"]}
        selected = self.entities_by_id.get(self.selected)
        def position(row):
            x, y = row["x"], row["y"]
            if c.is_patch(row["species"], founder_key):
                return x, y
            if motion:
                nx, ny = self.motion_positions.get(row["id"], (x, y))
                if abs(nx-x)+abs(ny-y) < 2.8:
                    return x+(nx-x)*fraction, y+(ny-y)*fraction
            elif not self.spectator and fraction < 1.:
                px, py = self.previous_positions.get(row["id"], (x, y))
                if abs(px-x)+abs(py-y) < 2.8:
                    return px+(x-px)*fraction, py+(y-py)*fraction
            return x, y

        if selected and self.following:
            self.camera.center.update(*(coordinate*CELL for coordinate in position(selected)))
        self.camera.constrain(rect)
        if self.overlay:
            if static:
                self.landscape.canvas.blit(canvas, (0, 0))
                canvas = self.landscape.canvas
            self.paint_overlay(canvas, frame, selected)
        start = self.camera.world(rect.topleft, rect)
        end = self.camera.world(rect.bottomright, rect)
        visible = pg.Rect(math.floor(start.x)-20, math.floor(start.y)-20,
                          math.ceil(end.x-start.x)+40, math.ceil(end.y-start.y)+40)
        source = visible.clip(canvas.get_rect())
        scale = self.camera.scale
        pg.draw.rect(self.screen, "#0b1918", rect)
        saved_clip = self.screen.get_clip()
        self.screen.set_clip(rect)
        if source.width and source.height:
            cache_key = (tuple(source), scale) if static and not self.overlay else None
            if cache_key is not None and self.background and self.background[0] == cache_key:
                graphic = self.background[1]
            else:
                if not static:
                    self.landscape.paint_weather(frame["weather"], self.animation)
                crop = canvas.subsurface(source)
                size = (max(1, round(source.w*scale)), max(1, round(source.h*scale)))
                graphic = crop if scale == 1 else pg.transform.scale(crop, size)
                if cache_key is not None:
                    self.background = cache_key, graphic
            self.screen.blit(graphic, self.camera.screen(source.topleft, rect))
        if self.ecology in c.BEHAVIOR_ECOLOGIES:
            _, light = field_behavior.daylight(frame["tick"])
            if motion:
                _, next_light = field_behavior.daylight(motion[0]["tick"])
                light += (next_light-light)*motion[1]
            if self.light_layer is None:
                self.light_layer = pg.Surface(SIZE)
                self.light_layer.fill("#1b2854")
            self.light_layer.set_alpha(round((62 if studio else 165)*(1.-light)))
            self.screen.blit(self.light_layer, rect.topleft, (0, 0, rect.w, rect.h))
        entities = (row for row in self.sorted_entities if visible.collidepoint(row["x"]*CELL, row["y"]*CELL))
        marked_species = self.legend_species or (self.tracked if self.overlays[self.overlay] == "Species" else None)
        shadow = pg.Rect(0, 0, round(9*scale), max(1, round(3*scale)))
        marker = pg.Rect(0, 0, round(16*scale), max(1, round(7*scale)))
        stroke = max(1, round(scale))
        founder_art = self.assets.founder_art(founder_key) if founder_key else None
        label = None
        bars = []
        species_markers = []
        plant_sprites, animal_sprites = [], []
        self.draw_positions = {}
        self.highlight_hits.clear()
        colors = {key: c.species_spec(key, founder_key).color for key in c.SPECIES}
        origin = pg.Vector2(rect.center) - self.camera.center*scale
        unit = CELL*scale
        for entity in entities:
            species = entity["species"]
            animal = not c.is_patch(species, founder_key)
            px, py = self.draw_positions[entity["id"]] = position(entity)
            x, y = origin.x+px*unit, origin.y+py*unit
            destination = entity.get("destination")
            past_x, past_y = self.previous_positions.get(entity["id"], (entity["x"], entity["y"]))
            dx, dy = entity["x"]-past_x, entity["y"]-past_y
            if motion:
                nx, ny = self.motion_positions.get(entity["id"], (entity["x"], entity["y"]))
                dx, dy = nx-entity["x"], ny-entity["y"]
            left = dx < 0 if abs(dx) > .03 else bool(destination and destination[0] < entity["x"])
            chosen = entity["id"] == self.selected
            size_factor = c.DISPLAY_SIZE.get(species, 1.)
            if species == c.FOUNDER and founder_key:
                size_factor = c.DISPLAY_SIZE.get(founder_key, 1.)
            minimum = size_factor*1.55 if self.spectator else .54
            growth = 1.65 if self.spectator else 1.28
            sprite_zoom = max(minimum, scale*growth*size_factor) if animal else scale
            if studio:
                body = entity["genes"][c.BODY_SIZE]
                sprite_zoom *= body*(1.62 if animal else .88)
            if chosen and animal:
                sprite_zoom = max(1.20*min(1., size_factor), sprite_zoom*1.10 if self.spectator else sprite_zoom)
            elif species == self.legend_species and scale < .85:
                sprite_zoom *= 1.12
            sprite, bob = self.assets.creature(entity, self.animation, left, sprite_zoom,
                                               founder_art if species == c.FOUNDER else None,
                                               moving=abs(dx)+abs(dy) > .03,
                                               size_from_speed=not studio)
            if studio and animal:
                sprite = self.assets.outline(sprite, "#202b27")
            if entity["action"] == "SWIM":
                wake = max(2, round(3*scale))
                pg.draw.line(self.screen, "#8ac9cd", (x-wake, y+2), (x+wake, y+2))
                pg.draw.line(self.screen, "#558dae", (x-wake-2, y+4), (x+wake+2, y+4))
            elif animal and scale >= .9:
                shadow.center = (round(x), round(y+4*scale))
                pg.draw.ellipse(self.screen, "#344740", shadow)
            if chosen:
                color = GOLD
            elif self.mark_newcomers and species == c.FOUNDER:
                color = "#ce9f62"
            else:
                color = None
            if color:
                marker.w = max(round(16*scale), 10)
                marker.h = max(round(7*scale), 4)
                marker.center = (round(x), round(y+4.5*scale))
                pg.draw.ellipse(self.screen, "#334138", marker, 2*stroke)
                pg.draw.ellipse(self.screen, color, marker, stroke)
            sprite_rect = sprite.get_rect(midbottom=(round(x), round(y+(6+bob)*scale)))
            if chosen and animal and self.ecology in c.BEHAVIOR_ECOLOGIES and not studio:
                snow = self.landscape.region_at(px, py) == "Snowfield"
                sprite = self.assets.outline(sprite, "#9b423d" if snow else "#f3e6bd")
                sprite_rect = sprite.get_rect(center=sprite_rect.center)
            (animal_sprites if animal else plant_sprites).append((sprite, sprite_rect))
            if species == marked_species:
                species_markers.append((sprite_rect.center, max(7, sprite_rect.width//2+2), colors[species]))
            if animal and (studio or self.spectator and species == self.legend_species):
                self.highlight_hits[entity["id"]] = sprite_rect.inflate(8, 8)
            if self.show_status_bars and (animal or chosen or not studio):
                vitality = entity["health"] if animal else entity["energy"]
                hunger = 1.-entity["energy"] if animal else None
                bars.append((sprite_rect.centerx, sprite_rect.top, sprite_rect.width, species, vitality, hunger))
            if chosen and animal:
                name = c.species_spec(species, frame.get("founder_species")).name
                text = f"{name} #{entity['id']} · {entity['action'].replace('_', ' ').title()}"
                region = self.landscape.region_at(px, py) if self.following else None
                if region:
                    text += f" · {region}"
                tag = self.small.render(text, True, INK)
                bubble = tag.get_rect(midbottom=(round(x), sprite_rect.top-11)).inflate(14, 6).clamp(rect.inflate(-8, -8))
                label = tag, bubble
        height = 2 if scale >= 1.5 else 1
        icon_size = 7 if scale >= 1.5 else 3 if scale < .75 else 5
        plant_bars, animal_bars = [], []
        for x, y, width, species, vitality, hunger in bars:
            width = max(5, min(32, width))
            fill = min(width, max(0, round(width*vitality)))
            food = min(width, max(0, round(width*hunger))) if hunger is not None else None
            graphic = status_bars(width, height, icon_size, colors[species], fill, food)
            stamp = graphic, (x-graphic.get_width()//2, y-graphic.get_height()+icon_size-2)
            (plant_bars if hunger is None else animal_bars).append(stamp)
        for layer in (plant_sprites, plant_bars, animal_sprites):
            self.screen.blits(layer, doreturn=False)
        for center, radius, color in species_markers:
            pg.draw.circle(self.screen, BG, center, radius+1, 3)
            pg.draw.circle(self.screen, color, center, radius, 2)
        self.screen.blits(animal_bars, doreturn=False)
        self.trail_hits.clear()
        showing_trail = self.spectator and self.following and self.trail_points
        if showing_trail:
            self.draw_trail(rect)
        if scale >= .75:
            flash = min(1., (perf_counter()-self.position_since)/.16)
            for event in self.life_events.get(frame["tick"], ()):
                kind = event["kind"]
                if kind in ("hunt", "abandon"):
                    continue
                entity = self.entities_by_id.get(event["target"]) if kind == "attack" else event
                if entity is None or "x" not in entity:
                    continue
                x, y = self.camera.screen((entity["x"]*CELL, entity["y"]*CELL), rect)
                if not rect.collidepoint(x, y):
                    continue
                if kind == "death":
                    art = founder_art if event["species"] == c.FOUNDER and founder_art else event["species"]
                    fallen = pg.transform.rotate(self.assets.portrait(art, round(12*scale)), -60-30*flash)
                    fallen.set_alpha(round(220*(1.-flash)))
                    self.screen.blit(fallen, fallen.get_rect(center=(x, y)))
                elif kind == "birth":
                    pg.draw.circle(self.screen, "#d0aa59", (x, y), max(2, round(scale*(3+3*flash))), 1)
                else:
                    for dx, dy in ((-4, -4), (2, -2), (4, -6)):
                        drift = scale*(.6+flash)
                        pg.draw.circle(self.screen, "#b8575c", (x+dx*drift, y+dy*drift), max(1, round(scale/2)))
        if scale < .75 and not studio:
            for name, point in self.landscape.region_labels.items():
                label_pos = self.camera.screen(point, rect)
                if rect.collidepoint(label_pos):
                    text = self.small.render(name, True, INK)
                    bubble = text.get_rect(center=label_pos).inflate(14, 7).clamp(rect)
                    pg.draw.rect(self.screen, BG, bubble, border_radius=4)
                    self.screen.blit(text, text.get_rect(center=bubble.center))
        if label:
            tag, bubble = label
            pg.draw.rect(self.screen, BG, bubble, border_radius=4)
            pg.draw.rect(self.screen, GOLD, bubble, 1, border_radius=4)
            self.screen.blit(tag, tag.get_rect(center=bubble.center))
        if self.focused_event and self.focused_event[0] == frame["tick"]:
            event = self.focused_event[1]
            spot = self.camera.screen((event["x"]*CELL, event["y"]*CELL), rect)
            pg.draw.circle(self.screen, GOLD, spot, 19, 2)
        self.map_key_rows.clear()
        if self.hud and self.landscape.regional and self.show_map_key:
            self.draw_map_key(rect)
        self.species_key_rows.clear()
        if self.hud and self.show_species_key:
            self.draw_species_key(frame, rect)
        if self.hud and showing_trail:
            self.draw_trail_key(rect)
        self.screen.set_clip(saved_clip)
        pg.draw.rect(self.screen, LINE, rect, 1)

    def update_trail(self, frames, index):
        if self.trail_animal != self.selected:
            self.trail_animal = self.selected
            self.trail_samples.clear()
        start = max(0, index-TRAIL_LENGTH+1)
        for old in tuple(self.trail_samples):
            if old < start or old > index:
                del self.trail_samples[old]
        missing = [i for i in range(index, start-1, -1) if i not in self.trail_samples]
        # Backfill a few frames at a time so choosing an animal or seeking does not block playback.
        for i in missing[:4]:
            sample = frames[i]
            row = next((row for row in sample["entities"] if row["id"] == self.selected), None)
            if row and not c.is_patch(row["species"], sample.get("founder_species")):
                x, y = row["x"], row["y"]
                tick, founder = sample["tick"], sample.get("founder_species")
                food = self.trail_food.get((row["id"], tick))
                action = "FEED" if food else row["action"]
                target = row.get("target")
                if not food and action in ("FEED", "GRAZE", "BROWSE") and target is not None:
                    food = next((item["species"] for item in sample["entities"] if item["id"] == target), None)
                if not food and action in ("GLEAN", "SCAVENGE"):
                    rules = c.ECOLOGIES.get(sample.get("ecology"))
                    food = "understory" if action == "GLEAN" or rules and rules.feedback else "detritus"
                if not food and action == "ROOT":
                    food = "litter invertebrates"
                if food in c.SPECIES:
                    food = c.species_spec(food, founder).name.lower()
                elif food == "understory":
                    food = "understory forage"
                hunt = next((event for event in reversed(self.life_events.get(tick, ()))
                             if event["id"] == row["id"] and event["kind"] in HUNT_EVENTS), None)
                hunt_label = None
                if hunt and hunt["kind"] == "abandon":
                    hunt_label = f"Hunt ended · {hunt['reason']}"
                elif hunt:
                    prey = hunt.get("target_species")
                    if prey not in c.SPECIES:
                        prey = next((item["species"] for item in sample["entities"] if item["id"] == hunt["target"]), None)
                        if prey is None:
                            prey = next((event["species"] for event in self.life_events.get(tick, ())
                                         if event["kind"] == "death" and event["id"] == hunt["target"]), None)
                    verb = "Struck" if hunt["kind"] == "attack" else "Hunted"
                    hunt_label = f"{verb} {c.species_spec(prey, founder).name.lower()}" if prey in c.SPECIES else "Hunt"
                self.trail_samples[i] = TrailPoint(i, tick, x, y, self.landscape.region_at(x, y),
                                                   action, target, food, hunt_label)
            else:
                self.trail_samples[i] = None
        self.trail_points = [self.trail_samples[i] for i in range(start, index+1)
                             if self.trail_samples.get(i) is not None]
        self.trail_moments = trail_moments(self.trail_points)

    def draw_trail(self, rect):
        old = None
        last_step = None
        footprint = 0
        for point in self.trail_points:
            screen = self.camera.screen((point.x*CELL, point.y*CELL), rect)
            if old is None or point.index != old.index+1:
                last_step = screen
            elif screen.distance_to(last_step) >= 8:
                heading = (screen-last_step).normalize()
                side = pg.Vector2(-heading.y, heading.x)*(2 if footprint % 2 else -2)
                heel = screen+side
                toe = heel+heading*3
                pg.draw.circle(self.screen, "#223e37", heel, 3)
                pg.draw.circle(self.screen, "#96cbb5", heel, 2)
                pg.draw.circle(self.screen, "#96cbb5", toe, 1)
                footprint += 1
                last_step = screen
            old = point
        if not self.hud:
            return
        for moment in self.trail_moments[-12:]:
            point, kind, _ = moment
            x, y = self.camera.screen((point.x*CELL, point.y*CELL), rect)
            offset, lift = {"crossing": (-7, 12), "food": (7, 12), "hunt": (0, 26)}[kind]
            center = (round(x+offset), round(y-lift))
            if not rect.collidepoint(center):
                continue
            pg.draw.circle(self.screen, BG, center, 7)
            if kind == "crossing":
                cx, cy = center
                pg.draw.polygon(self.screen, TRAIL_COLORS[kind], ((cx,cy-5),(cx+5,cy),(cx,cy+5),(cx-5,cy)))
            elif kind == "hunt":
                cx, cy = center
                pg.draw.polygon(self.screen, TRAIL_COLORS[kind], ((cx,cy-5),(cx+5,cy+4),(cx-5,cy+4)))
            else:
                pg.draw.circle(self.screen, TRAIL_COLORS[kind], center, 4)
            hit = pg.Rect(0, 0, 15, 15)
            hit.center = center
            self.trail_hits.insert(0, (hit, moment))

    def draw_trail_key(self, rect):
        most_recent = {moment[1]: moment for moment in self.trail_moments}
        moments = sorted(most_recent.values(), key=lambda moment: moment[0].index)
        if not moments:
            return
        panel = pg.Rect(rect.x+13, rect.bottom-43-24*len(moments), 274, 30+24*len(moments))
        pg.draw.rect(self.screen, BG, panel, border_radius=6)
        pg.draw.rect(self.screen, LINE, panel, 1, border_radius=6)
        self.text("Recent trail · click to replay", panel.x+8, panel.y+8, MUTED, self.small)
        for i, moment in enumerate(moments):
            point, kind, label = moment
            row = pg.Rect(panel.x+6, panel.y+25+i*24, panel.w-12, 22)
            pg.draw.rect(self.screen, PANEL, row, border_radius=4)
            self.text(f"{label} · {point.tick:,}", row.x+6, row.y+3, TRAIL_COLORS[kind], self.small)
            self.trail_hits.insert(0, (row, moment))

    def draw_map_key(self, rect):
        labels = (*self.landscape.region_labels, "Water")
        legend = pg.Rect(rect.x+13, rect.y+13, 144, 24+22*len(labels)+(16 if self.spectator else 0))
        pg.draw.rect(self.screen, BG, legend, border_radius=5)
        pg.draw.rect(self.screen, LINE, legend, 1, border_radius=5)
        for i, name in enumerate(labels):
            row = pg.Rect(legend.x+5, legend.y+7+i*22, legend.width-10, 21)
            if self.spectator and name != "Water":
                self.map_key_rows[name] = row
                active = self.inspector == "region" and self.selected_region == name
                pg.draw.rect(self.screen, LINE if active else PANEL, row, border_radius=4)
            color = "#32677e" if name == "Water" else REGION_TINTS[name][1]
            pg.draw.rect(self.screen, color, (row.x+5, row.y+5, 10, 10), border_radius=2)
            self.text(name, row.x+23, row.y+3, INK, self.small)
        if self.spectator:
            self.text("Click a region", legend.x+9, legend.bottom-22, MUTED, self.small)

    def open_region(self, name):
        self.selected_region = name
        self.inspector, self.panel_visible = "region", True
        self.selected, self.following, self.drag = None, False, None
        self.region_event_kind, self.region_event_offset = "birth", 0
        self.focused_event = None
        self.camera.center.update(*self.landscape.region_labels[name])
        self.camera.scale = .9

    def draw_region(self, frame):
        name = self.selected_region
        x = SIDE.x+16
        self.text(name, x, 117, font=self.section)
        self.button(DETAILS, "Field notes ‹")
        key = (frame["tick"], name)
        if self.region_census_key != key:
            self.region_census = regional_census(frame, self.landscape.region_at, name)
            self.region_census_key = key
        animals, patches, biomass = self.region_census
        founder = frame.get("founder_species")
        self.text("RESIDENT ANIMALS", x, 164, GOLD, self.small)
        if not animals:
            self.text("No animals at this tick", x, 186, MUTED, self.small)
        for i, (species, count) in enumerate(animals.most_common()):
            spec = c.species_spec(species, founder)
            y = 187+i*22
            self.draw_census_row(species, y)
            self.text(spec.name, x, y, spec.color, self.small)
            self.text(count, SIDE.right-54, y, INK, self.small)
        self.text("FOOD PATCHES", x, 353, GOLD, self.small)
        self.text("COUNT / BIOMASS", SIDE.right-133, 353, MUTED, self.small)
        if not patches:
            self.text("No food patches at this tick", x, 375, MUTED, self.small)
        for i, (species, count) in enumerate(patches.most_common()):
            y = 376+i*21
            spec = c.species_spec(species, founder)
            self.draw_census_row(species, y)
            self.text(spec.name, x, y, spec.color, self.small)
            self.text(f"{count} / {biomass[species]:.1f}", SIDE.right-114, y, INK, self.small)
        self.draw_region_events(frame, x)

    def draw_region_events(self, frame, x):
        self.region_event_buttons.clear()
        self.text("RECORDED EVENTS", x, 475, GOLD, self.small)
        for i, (kind, label) in enumerate(REGION_EVENT_KINDS):
            rect = pg.Rect(x+i*97, 498, 91, 28)
            self.button(rect, label, self.region_event_kind == kind)
            self.region_event_buttons["kind", kind] = rect
        events = self.region_events.get((self.selected_region, self.region_event_kind), ())
        offset = self.region_event_offset
        founder = frame.get("founder_species")
        if not events:
            self.text("No located events of this type", x, 542, MUTED, self.small)
        for i, event in enumerate(events[offset:offset+5], offset):
            name = c.species_spec(event["species"], founder).name
            if event["kind"] == "death":
                name = f"{name} · {event['cause']}"
            elif event.get("target_species") in c.SPECIES:
                prey = c.species_spec(event["target_species"], founder).name
                name = f"{name} → {prey}"
            rect = pg.Rect(x, 532+(i-offset)*34, SIDE.width-32, 31)
            active = bool(self.focused_event and self.focused_event[1] is event)
            pg.draw.rect(self.screen, LINE if active else BG, rect, border_radius=4)
            self.lines(name, rect.x+8, rect.y+2, 34, INK, 1)
            action = {"hunt": " · Pursuit", "attack": " · Strike", "abandon": " · Abandoned"}.get(event["kind"], "")
            self.text(f"Tick {event['tick']:,}{action}", rect.x+8, rect.y+16, MUTED, self.small)
            self.region_event_buttons["event", i] = rect
        if events:
            self.text(f"{offset+1}–{min(offset+5,len(events))} of {len(events)}", x, 713, MUTED, self.small)
        for action, label, left, enabled in (("previous", "‹", x+207, offset > 0),
                                              ("next", "›", x+250, offset+5 < len(events))):
            if enabled:
                rect = pg.Rect(left, 705, 39, 28)
                self.button(rect, label)
                self.region_event_buttons[action, None] = rect
        if self.focused_event and self.focused_event[0] == frame["tick"]:
            tick, picked = self.focused_event
            status = f"Paused at tick {tick:,}" if self.paused else f"Tick {tick:,}"
            if picked["tick"] != tick:
                status += f" · event {picked['tick']:,}"
            self.text(status, x, 747, MOSS, self.small)

    def region_event_click(self, point):
        for (action, value), rect in self.region_event_buttons.items():
            if not rect.collidepoint(point):
                continue
            if action == "kind":
                self.region_event_kind, self.region_event_offset = value, 0
            elif action == "previous":
                self.region_event_offset -= 5
            elif action == "next":
                self.region_event_offset += 5
            else:
                return True, self.region_events[self.selected_region, self.region_event_kind][value]
            return True, None
        return False, None

    def draw_species_key(self, frame, rect):
        panel = pg.Rect(rect.right-172, rect.top+13, 160, 58+24*len(c.SPECIES))
        pg.draw.rect(self.screen, BG, panel, border_radius=6)
        pg.draw.rect(self.screen, LINE, panel, 1, border_radius=6)
        self.text("Species key", panel.x+10, panel.y+9, INK, self.font)
        founder = frame.get("founder_species")
        for order, species in enumerate(c.SPECIES):
            if species == c.FOUNDER and not founder and not self.introduced:
                continue
            row = pg.Rect(panel.x+6, panel.y+31+order*24, panel.w-12, 22)
            self.species_key_rows[species] = row
            spec = c.species_spec(species, founder)
            sprite = self.assets.founder_art(founder) if founder and species == c.FOUNDER else species
            if self.legend_species == species:
                pg.draw.rect(self.screen, LINE, row, border_radius=4)
            self.screen.blit(self.assets.portrait(sprite, 19), (row.x+2, row.y+1))
            pg.draw.rect(self.screen, spec.color, (row.x+23, row.y+7, 5, 8))
            self.text(spec.name, row.x+33, row.y+3, INK, self.small)
        self.text("Click to highlight", panel.x+10, panel.bottom-23, MUTED, self.small)

    def paint_overlay(self, canvas, frame, selected):
        mode = self.overlays[self.overlay]
        rows = frame["entities"]
        if mode in ("Resources", "Moisture", "Density", "Variants"):
            values = {}
            if mode in ("Resources", "Moisture"):
                field = int(mode == "Resources")
                for index, pair in enumerate(frame.get("resources", [])):
                    values[index % self.landscape.width, index // self.landscape.width] = min(
                        1., pair[field] / (1.2 if field else 1.))
            else:
                for row in rows:
                    if mode == "Density" or row["variant"]:
                        key = (int(row["x"]), int(row["y"]))
                        values[key] = min(1., values.get(key, 0.) + .25)
            layer = pg.Surface(canvas.get_size(), pg.SRCALPHA)
            for (x, y), value in values.items():
                color = {"Resources": (224, 178, 70), "Moisture": (60, 162, 229),
                         "Density": (242, 89, 80), "Variants": (183, 130, 255)}[mode]
                layer.fill((*color, int(value*128)), (x*CELL, y*CELL, CELL, CELL))
            canvas.blit(layer, (0, 0))
        if selected is None:
            return
        point = (round(selected["x"]*CELL), round(selected["y"]*CELL))
        founder = frame.get("founder_species")
        if mode == "Sense" and not c.is_patch(selected["species"], founder):
            radius = sense_radius(selected["species"], self.ecology, selected["genes"][2])
            if selected.get("mind"):
                _, light = field_behavior.daylight(frame["tick"])
                weather = frame["weather"]
                radius *= field_behavior.perception(selected["species"], selected["mind"]["fatigue"],
                                                     selected["action"] == "SLEEP", light,
                                                     weather["rain"] or weather["snow"],
                                                     selected.get("night_vision", False))
            pg.draw.circle(canvas, "#ffe294", point, round(radius*CELL), 1)
        elif mode == "Targets":
            target = self.entities_by_id.get(selected.get("target"))
            destination = selected.get("destination") or ((target["x"], target["y"]) if target else None)
            if destination:
                end = tuple(round(value * CELL) for value in destination)
                pg.draw.line(canvas, "#ffe294", point, end, 2)
                pg.draw.circle(canvas, "#ffe294", end, 3, 1)
        elif selected.get("mind") and mode in ("Memory", "Shelter", "Group"):
            mind = selected["mind"]
            if mode == "Memory":
                for name, (x, y, tick) in mind["memories"].items():
                    if frame["tick"]-tick < field_behavior.MEMORY_LIFETIME[name]*selected["genes"][2]:
                        pg.draw.circle(canvas, "#f09484" if name in ("danger", "failed hunt") else "#93d8bd",
                                       (round(x*CELL), round(y*CELL)), 8, 2)
            elif mode == "Shelter" and mind["home"]:
                x, y = mind["home"]
                pg.draw.circle(canvas, "#c1d9f5", (round(x*CELL), round(y*CELL)), 6*CELL, 2)
            elif mode == "Group" and mind["group"] is not None:
                for row in rows:
                    if row is not selected and row.get("mind") and row["mind"]["group"] == mind["group"]:
                        pg.draw.line(canvas, "#c1d9f5", point, (row["x"]*CELL, row["y"]*CELL), 2)
        elif mode == "Food web":
            spec = c.SPECIES[selected["species"]]
            nearby = sorted(rows, key=lambda row: (row["x"]-selected["x"])**2+(row["y"]-selected["y"])**2)
            for row in nearby[:36]:
                enemy = selected["species"] in c.SPECIES[row["species"]].diet
                if enemy or row["species"] in spec.diet:
                    pg.draw.line(canvas, "#fd9074" if enemy else "#b4f5a0", point,
                                 (row["x"]*CELL, row["y"]*CELL))

    def available_programs(self):
        return {**PROGRAMS, **{key: value for key, value in EXTERNAL_PROGRAMS.items() if key in self.adapters}}

    def program_rect(self, row):
        height = 22 if len(self.available_programs()) > len(PROGRAMS) else PROGRAM_HEIGHT
        return pg.Rect(SIDE.x + 14, PROGRAM_TOP + row * height, SIDE.w - 28, height - 3)

    def draw_sidebar(self, frame, live):
        self.census_species_rows.clear()
        pg.draw.rect(self.screen, PANEL, SIDE, border_radius=7)
        pg.draw.rect(self.screen, LINE, SIDE, 1, border_radius=7)
        if self.inspector:
            if self.inspector == "region":
                self.draw_region(frame)
            else:
                self.draw_inspector(frame)
            return
        x = SIDE.x + 18
        if self.spectator:
            self.text("Field notes", x, 116, font=self.section)
            self.screen.blit(status_icon("heart", 7), (x, 171))
            self.text("Health or plant vitality", x+15, 169, INK, self.small)
            self.screen.blit(status_icon("meat", 7), (x, 195))
            self.text("Hunger · inverse species color", x+15, 193, INK, self.small)
            self.lines("Click an animal to inspect it. Press F to follow it through the woodland.",
                       x, 236, 36, MUTED, 3)
            population = frame["population"]
            producers = sum(population[key] for key in c.PRODUCERS)
            consumers = sum(population[key] for key in c.NATIVES if key not in c.PATCHES and key not in PREDATORS)
            predators = sum(population[key] for key in PREDATORS)
            self.text("NATIVE FOOD WEB", x, 294, GOLD, self.small)
            self.text(f"{producers} producers · {consumers} primary consumers", x, 312, INK, self.small)
            self.text(f"{predators} predators  ·  {population['glowcap']} decomposers", x, 328, INK, self.small)
        else:
            self.text("Invasion programs", x, 116, font=self.section)
            for row, (key, program) in enumerate(self.available_programs().items()):
                rect = self.program_rect(row)
                selected = key == self.program
                pg.draw.rect(self.screen, "#455438" if selected else "#22352c", rect, border_radius=4)
                if selected:
                    pg.draw.rect(self.screen, GOLD, rect, 1, border_radius=4)
                self.text(program.name, rect.x + 9, rect.y + 4, GOLD if selected else INK, self.small)
                kind = self.small.render(program.kind, True, GOLD if selected else MUTED)
                self.screen.blit(kind, (rect.right - 9 - kind.get_width(), rect.y + 4))
        pg.draw.line(self.screen, LINE, (x, 349), (SIDE.right-17, 349))
        self.text("FIELD CENSUS", x, 353, GOLD, self.small)
        self.text("ALIVE", SIDE.right - 59, 353, MUTED, self.small)
        founder_key = frame.get("founder_species")
        for row, key in enumerate(c.SPECIES):
            spec = c.species_spec(key, frame.get("founder_species"))
            y = CENSUS_TOP + 8 + row * CENSUS_HEIGHT
            count = frame["population"][key]
            if self.spectator:
                self.draw_census_row(key, y)
            elif self.tracked == key:
                pg.draw.rect(self.screen, LINE, (x-4, y-2, SIDE.w-28, 18), border_radius=3)
            art = self.assets.founder_art(founder_key) if founder_key and key == c.FOUNDER else key
            self.screen.blit(self.assets.portrait(art), (x, y - 1))
            self.text(spec.name, x + 18, y, INK if count else MUTED, self.small)
            amount = str(count) if count else "extinct" if key != c.FOUNDER or self.introduced else "—"
            number = self.small.render(amount, True, GOLD if key == c.FOUNDER else MUTED)
            self.screen.blit(number, (SIDE.right - 19 - number.get_width(), y))
        pg.draw.line(self.screen, LINE, (x, 567), (SIDE.right-17, 567))
        self.text("NEWCOMER VARIANTS", x, 579, GOLD, self.small)
        for i, (key, count) in enumerate(frame["carriers"].items()):
            self.text(f"{c.VARIANTS[key].label} · {count}", x, 602+i*15, MUTED, self.small)
        if not frame["carriers"]:
            self.text("No living variant carriers", x, 602, MUTED, self.small)
        selected = next((entity for entity in frame["entities"] if entity["id"] == self.selected), None)
        if selected:
            name = c.species_spec(selected["species"], frame.get("founder_species")).name
            self.text(f"{name} #{self.selected}", x, 665, GOLD, self.small)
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
        self.button(pg.Rect(SIDE.x+17, SIDE.bottom-41, 132, 28), "Species details")

    def draw_census_row(self, species, y):
        row = pg.Rect(SIDE.x+11, y-2, SIDE.w-22, 19)
        self.census_species_rows[species] = row
        pg.draw.rect(self.screen, LINE if self.legend_species == species else BG, row, border_radius=3)

    def lineage(self, identifier, tick):
        if self.current_session:
            return family(self.current_session.recorder.lineage, identifier, tick)
        if identifier not in self.kin:
            records = read_jsonl(self.event_path) if self.event_path else self.observation_events
            kinds = ("birth", "death", "feed", "abandon", "seed_dispersal")
            self.kin[identifier] = tuple(event for event in records if
                                         event["kind"] in kinds
                                         and (event.get("id") == identifier or event.get("parent") == identifier))
            if len(self.kin) > 32:
                self.kin.popitem(last=False)
        return family(self.kin[identifier], identifier, tick)

    def draw_inspector(self, frame):
        x = SIDE.x + 16
        row = None
        place = None
        animal = False
        self.button(DETAILS, "Field notes ‹" if self.spectator else "Programs ‹")
        if self.inspector == "organism" and self.selected is not None:
            row = next((e for e in frame["entities"] if e["id"] == self.selected), None)
            birth, death, children = self.lineage(self.selected, frame["tick"])
            retained = self.last_seen if self.last_seen_tick <= frame["tick"] else None
            row = row or death or retained or birth
            if row and "genes" in row:
                species = row["species"]
                title = c.species_spec(species, frame.get("founder_species")).name
                activity = "Deceased" if death else row.get("action", "SPAWN").replace("_", " ").title()
                description = f"#{self.selected} · {activity}"
                animal = not c.is_patch(species, frame.get("founder_species"))
                if self.spectator and self.landscape.regional and "x" in row:
                    position = self.draw_positions.get(self.selected, (row["x"], row["y"]))
                    place = self.landscape.region_at(*position)
                snowfield = False
                if self.landscape.biomes and "x" in row:
                    tile = self.terrain[int(row["y"])*self.landscape.width+int(row["x"])]
                    snowfield = c.region(tile["water"], tile["cover"], True) == "Snowfield"
                lines = organism_details(row, frame, (birth, death, children), snowfield=snowfield)
                if animal:
                    lines.extend(activity_notes(self.kin.get(self.selected, ()), self.selected, frame["tick"]))
                if self.ecology in c.DIET_ECOLOGIES:
                    lines.extend(food_notes(row, self.kin.get(self.selected, ()), frame["tick"]))
                if row.get("parent") is not None:
                    parent, _, _ = self.lineage(row["parent"], frame["tick"])
                    if parent:
                        lines.append(("Parent's recorded genes", traits_text(parent["genes"])))
            else:
                species = self.tracked
                title, description, lines = "Organism", f"#{self.selected}", [("Record", "No retained frame or events")]
        else:
            species = self.tracked
            title = c.species_spec(species, frame.get("founder_species")).name
            description = "Species census"
            session = self.current_session
            yearly = session.recorder.history if session else self.yearly
            extinctions = session.recorder.first_losses if session else self.extinctions
            lines = species_details(self.tracked, frame, yearly, extinctions)
        title_font = self.section if self.section.size(title)[0] < DETAILS.left-x-6 else self.font
        self.text(title, x, 117, font=title_font)
        self.text(description, x, 150 if place else 157, MUTED, self.small)
        if place:
            self.text(f"{place} · Following" if self.following else place, x, 167, MOSS, self.small)
        founder_key = frame.get("founder_species") if species == c.FOUNDER else None
        art = self.assets.founder_art(founder_key) if founder_key else species
        self.screen.blit(self.assets.portrait(art, 29), (SIDE.right-47, 146))
        pg.draw.line(self.screen, LINE, (x, 181), (SIDE.right - 16, 181))
        old_clip = self.screen.get_clip()
        self.screen.set_clip(pg.Rect(x, 187, SIDE.width-31, 552))
        y = 193 - self.detail_scroll
        if row and "genes" in row and "health" in row:
            plant = c.is_patch(row["species"], frame.get("founder_species"))
            color = c.species_spec(row["species"], frame.get("founder_species")).color
            conditions = (("Vitality", row["energy"], color),) if plant else (
                ("Health", row["health"], color), ("Hunger", 1.-row["energy"], inverse_color(color)),
                ("Water", row["hydration"], "#8cd3df"))
            if row.get("mind"):
                conditions += (("Fatigue", row["mind"]["fatigue"], "#d2ad85"),)
            for label, value, color in conditions:
                self.attribute_bar(x, y, label, value, color)
                if label in ("Health", "Vitality", "Hunger"):
                    art = "meat" if label == "Hunger" else "heart"
                    self.screen.blit(status_icon(art, 7), (x+66, y+3))
                y += 23
            y += 8
            if row.get("mind"):
                summary = ("Behavior", "Target", "Last hunt ended", "Last food", "Activity rhythm")
                for heading in summary:
                    detail = next((detail for title, detail in lines if title == heading), None)
                    if detail:
                        self.text(heading.upper(), x, y, GOLD, self.small)
                        self.lines(detail, x, y+16, 39, INK, 2)
                        y += 35 + 15*(len(detail) > 39)
                lines = [(title, detail) for title, detail in lines if title not in summary]
            self.text("GENETIC COMPARISON · FOUNDER MARK", x, y, GOLD, self.small)
            y += 21
            for name, value in zip(c.TRAITS, row["genes"]):
                color = "#aad3ab" if value > 1.005 else "#e5a77c" if value < .995 else "#849d8f"
                self.attribute_bar(x, y, name.title(), value/1.45, color, 1./1.45, f"{value:.2f}")
                y += 22
            y += 5
            label = c.VARIANTS[row["variant"]].label if row["variant"] else "Ancestral form"
            origin = row.get("variant_origin") or ("inherited variant" if row["variant"] else "no acquired variant")
            self.text(f"{label} · {origin}", x, y, GOLD if row["variant"] else MUTED, self.small)
            y += 25
            lines = [(title, detail) for title, detail in lines
                     if title not in ("Resources", "Genetic attributes", "Founder baseline")]
        for label, detail in lines:
            self.text(label.upper(), x, y, GOLD, self.small)
            self.lines(detail, x, y+17, 39, INK, 4)
            y += 36 + 15 * min(3, max(0, (len(detail)-1)//37))
        self.detail_limit = max(0, y + self.detail_scroll - 733)
        self.screen.set_clip(old_clip)
        if self.detail_limit:
            self.text("Scroll for details", x, 746, MUTED, self.small)
        if animal and self.spectator and (self.following or self.selected in self.entities_by_id):
            self.button(FOLLOW_ANIMAL, "Stop following" if self.following else "Follow · F", self.following)

    def attribute_bar(self, x, y, label, value, color, baseline=None, caption=None):
        self.text(label, x, y, MUTED, self.small)
        rect = pg.Rect(x+86, y+3, 150, 9)
        pg.draw.rect(self.screen, BG, rect, border_radius=3)
        width = round(rect.w*max(0., min(1., value)))
        if width:
            pg.draw.rect(self.screen, color, (rect.x, rect.y, width, rect.h), border_radius=3)
        if baseline is not None:
            mark = rect.x+round(rect.w*baseline)
            pg.draw.line(self.screen, INK, (mark, rect.y-2), (mark, rect.bottom+1))
        self.text(caption or f"{value:.0%}", x+247, y, INK, self.small)

    def population_graph(self, history, frame):
        area = self.map_rect()
        pane = pg.Rect(area.x, area.bottom+8, area.width, 77)
        pg.draw.rect(self.screen, PANEL, pane, border_radius=6)
        species = self.tracked
        self.text(f"{c.SPECIES[species].name} · {frame['population'][species]:,} alive",
                  pane.x+12, pane.y+8, INK, self.small)
        values = [row["population"][species] for row in history]
        if len(values) < 2:
            return
        rect = pg.Rect(pane.x+13, pane.y+29, pane.w-26, 35)
        peak = max(1, max(values))
        points = [(rect.x+i*(rect.w-1)/(len(values)-1), rect.bottom-1-value*(rect.h-2)/peak)
                  for i, value in enumerate(values)]
        pg.draw.lines(self.screen, c.SPECIES[species].color, False, points, 2)

    def draw_chrome(self, frame, history, progress, mode, highlights, last, live, motion=None):
        self.screen.fill(BG)
        self.text("Woodland Lab", 22, 14, font=self.title)
        self.text(mode, 27, 69, MOSS, self.small)
        native_alive = sum(frame["population"][species] > 0 for species in c.NATIVES)
        resources = frame.get("detritus")
        resource_label = f" · detritus {resources:,.0f}" if resources is not None else ""
        if self.spectator:
            if self.show_status_bars:
                self.screen.blit(status_icon("heart", 7), (412, 72))
                self.text("Health / vitality", 425, 69, INK, self.small)
                self.screen.blit(status_icon("meat", 7), (580, 72))
                self.text("Hunger", 593, 69, INK, self.small)
            self.text(f"{native_alive}/9 natives", 800, 69, MOSS, self.small)
        else:
            self.text(f"Native census {native_alive}/9 · vegetation {sum(frame['biomass'].values()):.0f}{resource_label}",
                      404, 69, MOSS, self.small)
        self.draw_map(frame, motion)
        weather = frame["weather"]
        wind = tuple(weather["wind"])
        wind_label = {(0, 0): "calm", (1, 0): "E", (-1, 0): "W", (0, 1): "S", (0, -1): "N"}[wind]
        calendar = pg.Rect(1000, 24, 320, 57)
        pg.draw.rect(self.screen, PANEL, calendar, border_radius=6)
        pg.draw.rect(self.screen, LINE, calendar, 1, border_radius=6)
        location = "" if self.spectator else (weather["season"] or "WOODLAND").upper()
        if self.landscape.regional:
            position = self.draw_positions.get(self.selected) if self.following else None
            region = self.landscape.region_at(*(position or self.camera.center/CELL))
            location = region.upper() if region else location
        heading = f"YEAR {frame['tick']//c.YEAR:02}"
        if self.ecology in c.BEHAVIOR_ECOLOGIES:
            phase, _ = field_behavior.daylight(frame["tick"])
            heading += f" · {phase.upper()}"
        self.text(f"{heading}  /  {location}" if location else heading,
                  calendar.x + 13, 34, GOLD, self.small)
        conditions = "  ·  ".join(filter(None, (
            "Dry" if weather["dry"] else "Moist", "Rain" if weather["rain"] else "",
            "Snow" if weather["snow"] else "", f"Wind {wind_label}",
        )))
        if self.spectator:
            label = "Tick" if self.field_view else "Recorded tick"
            self.text(f"{label} {frame['tick']:,}", calendar.x + 13, 55, MUTED, self.small)
        else:
            self.text(conditions, calendar.x + 13, 55, MUTED, self.small)
        pg.draw.line(self.screen, LINE, (MAP.x, 92), (SIDE.right, 92))
        if self.panel_visible:
            self.draw_sidebar(frame, live)
        if self.graph_open:
            self.population_graph(history, frame)
        track = self.timeline_rect()
        pg.draw.rect(self.screen, PANEL, track, border_radius=6)
        pg.draw.rect(self.screen, MOSS, (track.x, track.centery - 2, max(1, int(track.w*progress)), 4))
        for fraction in highlights:
            marker = track.x + min(track.w-1, round(track.w * fraction))
            pg.draw.line(self.screen, GOLD, (marker, track.y + 1), (marker, track.bottom - 1), 2)
        self.button(PAUSE, "Play" if self.paused else "Pause")
        self.button(STEP, "Step ›")
        self.button(SPEED, f"Speed {SPEEDS[self.speed]}×")
        if self.introduced:
            self.button(FIND, "Find newcomer")
        self.button(OVERLAY, self.overlays[self.overlay], bool(self.overlay))
        footer = "Wheel zoom · drag pan · F follow · I inspect · V species · H HUD · F11"
        if isinstance(self.current_session, Sandbox):
            footer = "E sandbox tools · S save · T next intervention · wheel zoom · drag to pan"
        if live:
            self.text(footer, MAP.x, 828, MUTED, self.small)
        else:
            self.button(REWIND, "‹‹ Rewind", self.playback_direction < 0 and not self.paused)
            self.button(FAST_FORWARD, "Fast forward ››", self.playback_direction > 0 and self.speed > 0 and not self.paused)
            self.button(EXIT_REPLAY, "Back to start" if self.field_view else "Exit replay")
            self.button(FIT_MAP, "Fit map")
            if self.landscape.regional:
                self.button(MAP_KEY, "Map key  M", self.show_map_key)
            if self.spectator:
                self.button(SPECIES_KEY, "Species key", self.show_species_key)
                self.button(STATUS_BARS, "Status bars", self.show_status_bars)
        self.button(GRAPH_TOGGLE, "Population graph", self.graph_open)
        self.button(PANEL_TOGGLE, "Inspector / Tab", self.panel_visible)
        if last and self.panel_visible:
            self.lines(last, SIDE.x+2, 792, 43, GOLD, 4)

    def draw_decision(self, observation):
        pg.draw.rect(self.screen, "#101715", MODAL.move(5, 6), border_radius=12)
        pg.draw.rect(self.screen, BG, MODAL, border_radius=9)
        pg.draw.rect(self.screen, GOLD, MODAL, 1, border_radius=9)
        x = MODAL.x + 23
        self.text(f"Intervention {observation['decision']:02}", x, 199, font=self.section)
        program = PROGRAMS.get(self.program) or EXTERNAL_PROGRAMS[self.program]
        title = self.small.render(program.name.upper(), True, GOLD)
        self.screen.blit(title, (MODAL.right - 24 - title.get_width(), 207))
        recent = observation["recent"]
        loss = recent["dehydration_death_share"]
        dehydration = f"{loss:.0%}" if loss is not None else "unavailable"
        delta = observation.get("population_delta", 0)
        self.text(f"Newcomers {recent['population']} ({delta:+})  /  Dry seasons {recent['dry_share']:.0%}  /  Thirst deaths {dehydration}",
                  x, 242, MUTED, self.small)
        eligible = max(variant["potential_parents"] for variant in observation["choices"].values())
        budget = max(variant["slots"] for variant in observation["choices"].values())
        mortality = next(iter(observation.get("mortality", {})), "none yet")
        self.text(f"Budget {budget} newborns  /  {eligible} base parents  /  Main mortality {mortality}",
                  x, 263, MUTED, self.small)
        self.text("A newborn can receive one variant from an unmodified lineage.", x, 278, MUTED, self.small)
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
        if self.request:
            footer = "Waiting for the strategy response. The woodland clock is paused."
        elif not self.error and observation.get("previous"):
            previous = observation["previous"]
            footer = f"Previous {previous['choice']} · {previous['metric']} {previous['before']} → {previous['after']}"
        self.text(footer[:86], x, 651, "#ed958a" if self.error else MUTED, self.small)
        gene_values = observation.get("gene_means", {})
        if gene_values:
            self.text("Mean genes  " + "  ".join(f"{key[:3]} {value:.2f}" for key, value in gene_values.items()),
                      x, 668, MUTED, self.small)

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
                self.run_program(session, observation)
                self.reason, self.error = "", ""
                self.paused = False
                return
            raw = decision(self.choice, self.reason, METRICS[self.metric], DIRECTIONS[self.direction])
            telemetry = {"strategy": "human", "source": "local", "attempts": 0, "api_calls": 0,
                         "usage": None, "billed_usd": 0., "estimated_usd": 0., "error": None,
                         "latency_ms": round((perf_counter()-self.observed_at)*1000, 2)}
            try:
                session.submit(raw, telemetry, observation)
            except ValueError as error:
                self.error = str(error)
                return
            self.choice, self.reason, self.error = "hold", "", ""
            self.paused = False

    def run_program(self, session, observation):
        if self.request:
            return
        if self.program in ("gemini", "python"):
            if self.executor is None:
                self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="woodland-policy")
            self.request = self.executor.submit(choose, self.program, observation, Random(0),
                                                self.adapters[self.program])
        else:
            session.auto(self.program, self.adapters.get(self.program))

    def editor(self, session):
        panel = pg.Rect(169, 211, 678, 412)
        pg.draw.rect(self.screen, BG, panel, border_radius=8)
        pg.draw.rect(self.screen, GOLD, panel, 1, border_radius=8)
        x = panel.x + 20
        self.text("Sandbox tools", x, 228, font=self.section)
        self.text("Edits are logged in this unscored recording.", x, 268, MUTED, self.small)
        shortcuts = ("introduce", "rainfall", "drought", "snowfall", "wind_east", "natural")
        self.edit_buttons = {}
        for index, label in enumerate(shortcuts):
            rect = pg.Rect(x+index*106, 300, 99, 28)
            self.button(rect, label.replace("_", " ").title())
            self.edit_buttons[label] = rect
        for index, hint in enumerate((
            "spawn boar 8 [x y]   ·   introduce 24    ·   remove [id]",
            "gene [id] speed 1.20  ·  moisture 1.2    ·   detritus 0.6",
            "vegetation 1.3       ·  new [seed]      ·   load <sandbox.json>",
            "save                 ·  next            ·   inspect <id>",
        )):
            self.text(hint, x, 357+index*20, MUTED, self.small)
        pg.draw.rect(self.screen, PANEL, (x, 459, 634, 34), border_radius=4)
        self.text("> " + self.edit_text[-79:], x+8, 468, INK, self.small)
        self.text("Enter applies the command · Esc closes tools", x, 513, MOSS, self.small)
        if self.last_edit:
            self.lines(self.last_edit, x, 550, 79, GOLD, 3)

    def editor_event(self, event, session):
        command = None
        if event.type == pg.TEXTINPUT:
            self.edit_text = (self.edit_text + event.text)[:250]
        elif event.type == pg.KEYDOWN:
            if event.key in (pg.K_ESCAPE, pg.K_F2):
                self.edit_open = False
            elif event.key == pg.K_BACKSPACE:
                self.edit_text = self.edit_text[:-1]
            elif event.key == pg.K_RETURN:
                command = self.edit_text.strip()
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            command = next((name for name, rect in self.edit_buttons.items() if rect.collidepoint(event.pos)), None)
        if command:
            words = command.split()
            try:
                if words[0] == "save" and len(words) == 1:
                    self.last_edit = f"Saved {session.save()}"
                elif words[0] == "next" and len(words) == 1:
                    self.fast_forward = True
                    self.edit_open = False
                elif words[0] == "new" and len(words) <= 2:
                    self.exit_action = ("new", int(words[1]) if len(words) == 2 else None)
                    self.running = False
                elif words[0] == "load" and len(words) > 1:
                    from pathlib import Path
                    path = Path(command.partition(" ")[2].strip('"'))
                    if not path.is_file():
                        raise ValueError("Select an existing sandbox checkpoint")
                    self.exit_action = ("load", path)
                    self.running = False
                elif words[0] == "inspect" and len(words) == 2:
                    self.selected, self.last_seen = int(words[1]), None
                    self.inspector, self.detail_scroll = "organism", 0
                    self.edit_open = False
                else:
                    sandbox_command(session, words, self.selected)
                    self.frame_cache = None
                    self.last_edit = f"Applied {command}"
                self.edit_text = ""
            except (ValueError, KeyError, OSError) as error:
                self.last_edit = str(error)

    def find_newcomer(self, frame):
        members = [row for row in frame["entities"] if row["species"] == c.FOUNDER]
        entity = next((row for row in members if row["id"] > (self.selected or 0)),
                      members[0] if members else None)
        self.tracked, self.detail_scroll = c.FOUNDER, 0
        if not self.spectator:
            self.mark_newcomers = True
        if entity:
            self.selected, self.last_seen = entity["id"], entity
            self.last_seen_tick = frame["tick"]
            self.inspector = "organism"
            self.panel_visible = True
            self.following = True
            self.camera.scale = max(3., self.camera.scale)
            self.camera.center.update(entity["x"]*CELL, entity["y"]*CELL)
        else:
            self.inspector = "species"
            self.panel_visible = True

    def select_program(self, point):
        for row, program in enumerate(self.available_programs()):
            if self.program_rect(row).collidepoint(point):
                self.program, self.error = program, ""
                return True
        return False

    def inspect(self, point, frame):
        map_rect = self.map_rect()
        if map_rect.collidepoint(point):
            x, y = self.camera.world(point, map_rect) / CELL
            def separation(entity):
                ex, ey = self.draw_positions.get(entity["id"], (entity["x"], entity["y"]))
                return math.hypot(ex-x, ey-y)

            hit_radius = max(.78, 6/(CELL*self.camera.scale)) if self.spectator else .78
            highlighted = [self.entities_by_id[identifier] for identifier, rect in self.highlight_hits.items()
                           if rect.collidepoint(point)]
            hits = sorted(highlighted or (e for e in frame["entities"] if separation(e) < hit_radius),
                          key=lambda e: (separation(e), e["id"]))
            if hits:
                selected_index = next((i for i, entity in enumerate(hits) if entity["id"] == self.selected), -1)
                entity = hits[(selected_index + 1) % len(hits)]
                self.selected, self.tracked = entity["id"], entity["species"]
                self.last_seen, self.inspector, self.detail_scroll = entity, "organism", 0
                self.last_seen_tick = frame["tick"]
                if highlighted and self.ecology != c.STUDIO_ECOLOGY:
                    self.follow_animal(entity)
                if self.hud:
                    self.panel_visible = True
                return
            self.selected, self.last_seen = None, None
            if self.spectator:
                self.following = False
        census_y = CENSUS_TOP + 6
        if (self.panel_visible and self.inspector is None and SIDE.left <= point[0] < SIDE.right
                and census_y <= point[1] < census_y + CENSUS_HEIGHT * len(c.SPECIES)):
            self.tracked = tuple(c.SPECIES)[(point[1]-census_y)//CENSUS_HEIGHT]
            self.inspector, self.detail_scroll = "species", 0

    def follow_animal(self, entity):
        self.following = True
        self.camera.scale = max(2., self.camera.scale)
        self.camera.center.update(entity["x"]*CELL, entity["y"]*CELL)

    def toggle_follow(self, frame):
        if self.following:
            self.following = False
            return
        entity = self.entities_by_id.get(self.selected)
        if entity and not c.is_patch(entity["species"], frame.get("founder_species")):
            self.follow_animal(entity)

    def pointer(self, event, frame):
        point = event.pos
        area = self.map_rect()
        if event.type == pg.MOUSEBUTTONDOWN and event.button in (1, 2, 3) and area.collidepoint(point):
            self.drag, self.dragged = point, False
        elif event.type == pg.MOUSEMOTION and self.drag:
            dx, dy = point[0]-self.drag[0], point[1]-self.drag[1]
            if self.dragged or dx*dx+dy*dy > 9:
                self.following = False
                self.camera.pan((dx, dy))
                self.drag, self.dragged = point, True
        elif event.type == pg.MOUSEBUTTONUP and self.drag:
            if event.button == 1 and not self.dragged:
                self.inspect(point, frame)
            self.drag = None

    def shortcut(self, key, session, frame):
        if key == pg.K_F11:
            self.fullscreen = not self.fullscreen
            pg.display.set_mode((0, 0) if self.fullscreen else self.default_window,
                                pg.FULLSCREEN if self.fullscreen else pg.RESIZABLE)
        elif key == pg.K_h:
            self.hud = not self.hud
        elif key == pg.K_f:
            if self.spectator:
                self.toggle_follow(frame)
            else:
                self.following = not self.following
        elif key == pg.K_HOME:
            self.following = False
            self.camera.fit(self.map_rect())
        elif key == pg.K_i:
            self.panel_visible = True
            self.inspector = None if self.inspector else ("organism" if self.selected else "species")
            self.detail_scroll = 0
        elif key == pg.K_n:
            self.find_newcomer(frame)
        elif key == pg.K_o:
            self.overlay = (self.overlay + 1) % len(self.overlays)
        elif key == pg.K_m and self.landscape.regional:
            self.show_map_key = not self.show_map_key
        elif key == pg.K_v:
            self.overlay = 0 if self.overlays[self.overlay] == "Species" else self.overlays.index("Species")
        elif key == pg.K_TAB:
            self.panel_visible = not self.panel_visible
        elif key == pg.K_g:
            self.graph_open = not self.graph_open
        elif isinstance(session, Sandbox) and key in (pg.K_e, pg.K_F2) and not self.request:
            self.edit_open = True
        elif isinstance(session, Sandbox) and key == pg.K_s:
            self.last_edit = f"Saved {session.save()}"
        elif isinstance(session, Sandbox) and key == pg.K_t:
            self.fast_forward = True
        else:
            return False
        return True

    def live_frame(self, session):
        world = session.world
        want_resources = self.overlays[self.overlay] in ("Resources", "Moisture")
        if self.frame_cache is None or self.frame_cache["tick"] != world.tick or (
                want_resources and "resources" not in self.frame_cache):
            self.frame_cache = world.frame(resources=want_resources)
        return self.frame_cache

    def run(self, frames=None, highlights=(), session=None, passive=None, screenshot=None,
            start_tick=None, replay_delay=290, opening=None):
        clock = pg.time.Clock()
        self.current_session = session
        live = session is not None
        sandbox = isinstance(session, Sandbox)
        mode = ("SANDBOX · UNSCORED" if sandbox else "EXPERIMENT · UNSCORED") if live else "RECORDED REPLAY"
        if self.field_view:
            mode = "FIELD OBSERVATION"
        ticks = [] if live else [row["tick"] for row in frames.history] if isinstance(frames, FrameArchive) else [
            frame["tick"] for frame in frames]
        self.introduced = (not sandbox or session.introduced) if live else frames[0]["population"][c.FOUNDER] > 0
        if not self.introduced:
            self.tracked = "boar"
        decisions = [] if live else [event["tick"] for event in highlights if event["kind"] == "decision"]
        event_marks = [] if live else [event["tick"] for event in highlights
                                      if event["kind"] in ("species_choice", "extinction")]
        if not live:
            opening = next((event for event in highlights if event["kind"] == "species_choice"), None)
        timeline_start, timeline_end = (session.start, session.end) if live else (ticks[0], ticks[-1])
        history = deque(maxlen=360)
        index = max(0, bisect_right(ticks, start_tick)-1) if not live and start_tick is not None else 0
        elapsed = 0
        observation = None

        def extend_field():
            nonlocal index, timeline_start, timeline_end
            world = self.field_world
            world.step()
            frame = world.frame()
            frames.append(frame)
            ticks.append(frame["tick"])
            self.observation_events.extend(world.events)
            events = []
            for event in world.events:
                kind = event["kind"]
                if (kind in HUNT_EVENTS or kind in ("birth", "death")) and not c.is_patch(event["species"]):
                    events.append(event)
                    if kind in ("birth", "death", "abandon"):
                        self.kin.pop(event["id"], None)
                        self.kin.pop(event.get("parent"), None)
                elif kind == "feed":
                    self.trail_food[event["id"], event["tick"]] = event["food"]
                    self.kin.pop(event["id"], None)
            world.events.clear()
            if events:
                self.life_events[frame["tick"]] = events
                located = regional_events({frame["tick"]: events}, [frame], self.landscape.region_at)
                for key, entries in located.items():
                    self.region_events.setdefault(key, []).extend(entries)
            if len(frames) > c.YEAR*c.FIELD_REWIND_YEARS:
                drop = min(c.STEPS_PER_SEASON, len(frames)-1)
                del frames[:drop]
                del ticks[:drop]
                index -= drop
                self.trail_samples.clear()
                oldest = ticks[0]
                self.observation_events[:] = [event for event in self.observation_events if event["tick"] >= oldest]
                self.life_events = {tick: events for tick, events in self.life_events.items() if tick >= oldest}
                self.trail_food = {key: food for key, food in self.trail_food.items() if key[1] >= oldest}
                self.region_events = {key: [item for item in entries if item["tick"] >= oldest]
                                      for key, entries in self.region_events.items()}
                self.kin.clear()
            timeline_start, timeline_end = ticks[0], ticks[-1]

        pg.key.start_text_input()
        try:
            while self.running:
                if self.field_world and not self.paused and self.playback_direction > 0 and index == len(ticks)-1:
                    extend_field()
                self.animation += 1
                frame = self.live_frame(session) if live else frames[index]
                if not live and self.spectator and self.following and self.selected is not None:
                    self.update_trail(frames, index)
                motion = None
                if not live and not self.paused:
                    target = index+self.playback_direction
                    if 0 <= target < len(ticks):
                        fraction = min(1., elapsed*SPEEDS[self.speed]/replay_delay)
                        motion = frames[target], fraction
                if self.selected:
                    selected = next((row for row in frame["entities"] if row["id"] == self.selected), None)
                    if selected:
                        self.last_seen, self.last_seen_tick = selected, frame["tick"]
                if live:
                    self.introduced = not sandbox or session.introduced
                    timeline_start = session.start
                    timeline_end = max(session.end, frame["tick"])
                    if not history or history[-1]["tick"] != frame["tick"]:
                        history.append({"tick": frame["tick"], "population": frame["population"]})
                    if self.request and self.request.done():
                        result, telemetry = self.request.result()
                        self.request = None
                        session.submit(result, telemetry, observation)
                        self.paused = False
                    if not session.waiting and observation is not None:
                        decisions.append(frame["tick"])
                        observation = None
                    if session.waiting and frame["population"][c.FOUNDER] and observation is None:
                        self.fast_forward = False
                        self.observed_at = perf_counter()
                        observation = session.observation()
                        if self.automatic and self.program != "human" and not self.edit_open and not screenshot:
                            self.run_program(session, observation)
                            if not session.waiting:
                                decisions.append(frame["tick"])
                                observation = None
                    last = describe(session.outcome) or describe(opening)
                    if passive and session.outcome:
                        last += f" · matched passive {session.outcome.get('passive_after')}"
                    if not self.introduced:
                        last = "Native woodland. Press E to introduce newcomers or edit the world."
                    elif session.finished:
                        last = "Experiment complete. " + last
                    elif not frame["population"][c.FOUNDER]:
                        last = "Newcomers are extinct. " + last
                    elif session.current and session.choice:
                        remaining = session.start + session.index * session.preset.interval * c.YEAR - frame["tick"]
                        last = f"Decision {session.index:02} · {c.VARIANTS[session.choice['action']].label} · {remaining} ticks to resolution"
                    if self.request:
                        last = "Waiting for the strategy response."
                    elif self.fast_forward:
                        last = "Advancing to the next intervention."
                    elif self.last_edit:
                        last = self.last_edit
                else:
                    last = ""
                    if opening:
                        spec = c.FOUNDER_SPECIES.get(opening["choice"]["action"])
                        if spec:
                            last = f"Introduced · {spec.spec.name} · {spec.kind}"
                duration = max(1, timeline_end - timeline_start)
                recorded = [] if live else frames.history if isinstance(frames, FrameArchive) else frames
                if live:
                    program = PROGRAMS.get(self.program) or EXTERNAL_PROGRAMS.get(self.program)
                else:
                    program = None
                phase = mode + (f"  /  {program.name.upper()}" if program else "")
                if self.hud or observation or self.edit_open:
                    self.draw_chrome(frame, history if live else recorded[max(0, index-359):index+1],
                                     max(0, (frame["tick"]-timeline_start)/duration), phase,
                                     [(tick-timeline_start)/duration for tick in (decisions if live else event_marks)
                                      if tick >= timeline_start], last, live, motion)
                else:
                    self.screen.fill(BG)
                    self.draw_map(frame, motion)
                if observation and not self.edit_open:
                    self.draw_decision(observation)
                if self.edit_open:
                    self.editor(session)
                self.present()
                if screenshot:
                    pg.image.save(self.screen, str(screenshot))
                    return
                step = 0
                for event in pg.event.get():
                    if event.type == pg.QUIT:
                        if self.field_view:
                            self.exit_action = "quit"
                        self.running = False
                        break
                    if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
                        event = pg.event.Event(event.type, {**event.dict, "pos": self.logical_point(event.pos)})
                    if self.hud and not live and event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                        if self.spectator and self.panel_visible and self.inspector == "organism" and (
                                FOLLOW_ANIMAL.collidepoint(event.pos)):
                            self.toggle_follow(frame)
                            continue
                        region = next((name for name, area in self.map_key_rows.items()
                                       if area.collidepoint(event.pos)), None)
                        if region is not None:
                            self.open_region(region)
                            continue
                        if self.panel_visible and self.inspector == "region":
                            handled, picked = self.region_event_click(event.pos)
                            if picked:
                                index = min(len(ticks)-1, bisect_left(ticks, picked["tick"]))
                                self.focused_event = ticks[index], picked
                                self.paused, self.following, self.playback_direction = True, False, 1
                                self.camera.center.update(picked["x"]*CELL, picked["y"]*CELL)
                                self.camera.scale = max(1.6, self.camera.scale)
                                elapsed, step = 0, 0
                            if handled:
                                continue
                        if self.spectator and SPECIES_KEY.collidepoint(event.pos):
                            self.show_species_key = not self.show_species_key
                            continue
                        if self.spectator and STATUS_BARS.collidepoint(event.pos):
                            self.show_status_bars = not self.show_status_bars
                            continue
                        census_rows = self.census_species_rows if self.panel_visible else {}
                        species = next((key for key, area in (*self.species_key_rows.items(), *census_rows.items())
                                        if area.collidepoint(event.pos)), None)
                        if species:
                            self.legend_species = None if self.legend_species == species else species
                            self.tracked = species
                            continue
                        moment = next((moment for hit, moment in self.trail_hits if hit.collidepoint(event.pos)), None)
                        if self.following and moment:
                            point = moment[0]
                            index = max(0, point.index-2)
                            while index < point.index and self.trail_samples.get(index) is None:
                                index += 1
                            self.paused, self.playback_direction, self.speed = False, 1, 0
                            self.focused_event = None
                            elapsed, step = 0, 0
                            continue
                        for rect, key in ((REWIND, pg.K_j), (FAST_FORWARD, pg.K_l),
                                          (EXIT_REPLAY, pg.K_ESCAPE), (FIT_MAP, pg.K_HOME),
                                          (MAP_KEY, pg.K_m)):
                            if rect.collidepoint(event.pos):
                                event = pg.event.Event(pg.KEYDOWN, key=key)
                                break
                    if self.edit_open:
                        self.editor_event(event, session)
                        if self.frame_cache is None:
                            observation = None
                        continue
                    if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                        self.running = False
                        break
                    if (event.type == pg.KEYDOWN and event.key == pg.K_n
                            and getattr(event, "mod", 0) & pg.KMOD_SHIFT and not observation):
                        self.mark_newcomers = not self.mark_newcomers
                        continue
                    if event.type == pg.KEYDOWN and (not observation or event.key in (pg.K_F11, pg.K_F2)):
                        if self.shortcut(event.key, session, frame):
                            continue
                    if observation:
                        if not self.request:
                            self.decision_event(event, session, observation)
                        if not session.waiting:
                            decisions.append(frame["tick"])
                            observation = None
                        continue
                    if event.type == pg.KEYDOWN:
                        if not live and event.key in (pg.K_j, pg.K_k, pg.K_l):
                            if event.key == pg.K_k:
                                self.paused, step = True, 0
                            else:
                                direction = -1 if event.key == pg.K_j else 1
                                self.speed = (min(self.speed+1, len(SPEEDS)-1)
                                              if self.playback_direction == direction and not self.paused and self.speed >= 2 else 2)
                                self.playback_direction, self.paused = direction, False
                                elapsed = 0
                        elif event.key == pg.K_SPACE:
                            self.paused = not self.paused
                            self.playback_direction = 1
                            if not live and index == len(ticks)-1 and not self.paused:
                                index = 0
                        elif event.key in (pg.K_LEFT, pg.K_RIGHT):
                            self.paused = True
                            step = 1 if event.key == pg.K_RIGHT else -1
                        elif not live and event.key in (pg.K_PAGEUP, pg.K_PAGEDOWN):
                            self.paused = True
                            step = 0
                            if event.key == pg.K_PAGEUP:
                                target = bisect_left(decisions, ticks[index])-1
                                tick = decisions[target] if target >= 0 else ticks[0]
                            else:
                                target = bisect_right(decisions, ticks[index])
                                tick = decisions[target] if target < len(decisions) else ticks[-1]
                            index = max(0, bisect_right(ticks, tick)-1)
                    if event.type == pg.MOUSEWHEEL:
                        point = self.logical_point(pg.mouse.get_pos())
                        if self.panel_visible and self.inspector and SIDE.collidepoint(point):
                            self.detail_scroll = max(0, min(self.detail_limit, self.detail_scroll-event.y*48))
                        elif self.map_rect().collidepoint(point):
                            self.following = False
                            self.camera.zoom(event.y, point, self.map_rect())
                    if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
                        self.pointer(event, frame)
                    if self.hud and event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                        if self.panel_visible and self.inspector and DETAILS.collidepoint(event.pos):
                            self.inspector = None
                            continue
                        if self.panel_visible and self.inspector is None and live and self.select_program(event.pos):
                            continue
                        if self.panel_visible and pg.Rect(SIDE.x+17, SIDE.bottom-41, 132, 28).collidepoint(event.pos):
                            self.inspector, self.detail_scroll = "species", 0
                        if self.panel_visible and SIDE.collidepoint(event.pos):
                            self.inspect(event.pos, frame)
                        if PAUSE.collidepoint(event.pos):
                            self.paused = not self.paused
                            self.playback_direction = 1
                            if not live and index == len(ticks)-1 and not self.paused:
                                index = 0
                        elif STEP.collidepoint(event.pos):
                            self.paused, step = True, 1
                        elif SPEED.collidepoint(event.pos):
                            self.speed = (self.speed + 1) % len(SPEEDS)
                        elif self.introduced and FIND.collidepoint(event.pos):
                            self.find_newcomer(frame)
                        elif OVERLAY.collidepoint(event.pos):
                            self.overlay = (self.overlay + 1) % len(self.overlays)
                        elif PANEL_TOGGLE.collidepoint(event.pos):
                            self.panel_visible = not self.panel_visible
                        elif GRAPH_TOGGLE.collidepoint(event.pos):
                            self.graph_open = not self.graph_open
                    scrubbing = (event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                                 or event.type == pg.MOUSEMOTION and event.buttons[0])
                    track = self.timeline_rect()
                    if self.hud and not live and scrubbing and track.collidepoint(event.pos):
                        ratio = min(1, max(0, (event.pos[0]-track.x)/(track.w-1)))
                        index = max(0, bisect_right(ticks, ticks[0]+ratio*duration)-1)
                        self.paused = True
                        self.draw_positions = {}
                frame_ms = clock.tick(30 if live else 60)
                elapsed = elapsed + (frame_ms if live else min(frame_ms, 64)) if not self.paused else 0
                if self.fast_forward and sandbox and (not session.introduced or session.world.tick >= session.end):
                    self.fast_forward = False
                    self.last_edit = "Introduce newcomers to start a decision schedule."
                delay = (68 if live else replay_delay) / SPEEDS[self.speed]
                if self.fast_forward or elapsed >= delay:
                    if not self.paused or self.fast_forward:
                        step = step or (1 if live else self.playback_direction*int(elapsed/delay))
                    elapsed = 0 if live else elapsed % delay
                if step and not observation and not self.edit_open and self.running:
                    if live and step > 0 and not session.finished:
                        if session.waiting and not any(entity.species == c.FOUNDER
                                                       for entity in session.world.entities.values()):
                            session.auto("passive")
                        batches = 18 if self.fast_forward else 1 if self.paused else SPEEDS[self.speed]
                        deadline = perf_counter() + .020
                        for _ in range(batches):
                            session.advance(passive)
                            if session.waiting or session.finished:
                                self.fast_forward = False
                                self.paused = session.finished
                                break
                            if perf_counter() >= deadline:
                                break
                    elif not live:
                        if self.field_world and step > 0 and index == len(ticks)-1:
                            extend_field()
                        index = max(0, min(len(ticks)-1, index+step))
                        self.paused |= index == 0 if step < 0 else not self.field_world and index == len(ticks)-1
            return self.exit_action
        finally:
            if self.executor:
                self.executor.shutdown(wait=False, cancel_futures=True)
            pg.key.stop_text_input()
            pg.display.quit()
            pg.font.quit()


def describe(event):
    if not event:
        return ""
    if event.get("kind") == "extinction":
        return f"{c.SPECIES[event['species']].name} went extinct at tick {event['tick']} ({event['last_cause']})."
    if event.get("kind") == "species_choice":
        choice = event["choice"]
        return f"Opening choice · {c.FOUNDER_SPECIES[choice['action']].spec.name} · {choice['justification']}"
    if event.get("kind") == "decision":
        choice = event["choice"]
        if choice["action"] == "invest":
            label = ", ".join(event["observation"]["choices"][key]["label"] for key in choice["investments"])
        else:
            label = c.VARIANTS[choice["action"]].label
        return f"Decision {event['decision']:02} · {label} · {choice['justification']}"
    return (f"Decision {event['decision']:02} · {event['metric'].replace('_', ' ')} · "
            f"{event['before']} → {event['after']} · predicted {event['prediction']}, "
            f"observed {event['actual_direction'] or 'unavailable'}")
