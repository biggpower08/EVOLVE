"""Local sprite sheets and presentation-only drawing."""

from bisect import bisect_left, bisect_right
from functools import lru_cache
import json
from math import sin
from pathlib import Path

import pygame as pg

from . import config as c

DEFAULT_ATLAS = Path(__file__).with_name("artwork") / "atlas.json"
CELL = 16
WORLD_SIZE = (c.WIDTH * CELL, c.HEIGHT * CELL)
ZOOM_LEVELS = (.375, .5, .75, 1., 1.5, 2., 3., 4., 5.)
TINTS = {"Spring": ("#729b7a", "#b2dcb1"), "Summer": ("#6e9e79", "#b8c699"),
         "Autumn": ("#9a8c5b", "#f0c583"), "Winter": ("#688599", "#b4c8e4")}
REGION_TINTS = {
    "Meadow": ("#78985c", "#b7cc86"),
    "Wetland": ("#477b72", "#91b295"),
    "Bramble Thicket": ("#766853", "#ab9d72"),
    "Deep Canopy": ("#426a55", "#759573"),
    "Desert": ("#9b7148", "#d7b274"),
    "Snowfield": ("#a0b9c8", "#dde8eb"),
    "Forest": ("#315d43", "#709269"),
}
MODE = {"FLEE": "move", "BOLT": "move", "WATER": "move", "AVOID_SHORE": "move", "FORAGE": "move",
        "HUNT": "move", "STALK": "move", "LUNGE": "attack", "INTERCEPT": "move", "TERRITORY": "move",
        "EXPLORE": "move", "PATROL": "move", "FEED": "feed",
        "GLEAN": "feed", "SCAVENGE": "feed", "ROOT": "feed", "DRINK": "feed", "ATTACK": "attack",
        "GRAZE": "feed", "BROWSE": "feed", "SEEK_COVER": "move", "REGROUP": "move", "SWIM": "move"}
MODE.update(SLEEP="sleep", WAKE="wake", RETURN_SHELTER="move", FOLLOW_SCENT="move",
            APPROACH="move", TRACK="move", SEEK_DAMP="move", SEARCH_WATER="move",
            FOLLOW_PARENT="move", DEFEND="attack")
EDGES = ((0, -1, (0, 0, 16, 2)), (0, 1, (0, 14, 16, 2)),
         (-1, 0, (0, 0, 2, 16)), (1, 0, (14, 0, 2, 16)))

STATUS_PIXELS = {
    "heart": (".rr.rr.", "rrrrrrr", "rrrrrrr", ".rrrrr.", "..rrr..", "...r...", "......."),
    "meat": ("...mmm.", "..mmmmm", "..mmmmm", "..mmmm.", ".bbb...", "bbb....", ".b....."),
}


def inverse_color(color):
    return tuple(255-channel for channel in pg.Color(color)[:3])


@lru_cache(maxsize=6)
def status_icon(name, size):
    image = pg.Surface((7, 7), pg.SRCALPHA)
    palette = {"r": "#fac0c6", "m": "#e88f80", "b": "#fff0d4"}
    for y, row in enumerate(STATUS_PIXELS[name]):
        for x, pixel in enumerate(row):
            if pixel in palette:
                image.set_at((x, y), palette[pixel])
    return pg.transform.scale(image, (size, size))


@lru_cache(maxsize=4096)
def status_bars(width, height, icon_size, color, vitality, hunger):
    bar_height = height if hunger is None else 2*height+1
    inset = icon_size+2
    image = pg.Surface((width+2*inset, bar_height+2*icon_size), pg.SRCALPHA)
    y = icon_size
    image.fill("#142321", (inset-1, y-1, width+2, bar_height+2))
    image.fill(color, (inset, y, vitality, height))
    image.blit(status_icon("heart", icon_size), (0, y+(height-icon_size)//2))
    if hunger is not None:
        image.fill(inverse_color(color), (inset, y+height+1, hunger, height))
        image.blit(status_icon("meat", icon_size), (inset+width+2, y+height+1+(height-icon_size)//2))
    return image


class Assets:
    def __init__(self, manifest=DEFAULT_ATLAS):
        manifest = Path(manifest)
        data = json.loads(manifest.read_text(encoding="utf-8"))
        self.tile_size = data["size"]
        if self.tile_size not in (16, 32):
            raise ValueError("Sprite manifests use 16 or 32 pixel cells")
        self.sheets = {key: pg.image.load(manifest.parent / path).convert_alpha()
                       for key, path in data["sheets"].items()}
        self.terrain = {key: tuple(tuple(ref) for ref in frames) for key, frames in data["terrain"].items()}
        self.creatures = {species: {action: tuple(tuple(ref) for ref in frames)
                                   for action, frames in actions.items()}
                          for species, actions in data["creatures"].items()}
        for key in ("grass", "tree", "autumn_tree", "flower", "fern", "rock"):
            for ref in self.terrain[key]:
                self.sprite(*ref)
        for species in dict.fromkeys((*c.SPECIES, *self.creatures)):
            for action, frames in self.creatures[species].items():
                if not frames:
                    raise ValueError(f"No frames for {species} {action}")
                for ref in frames:
                    self.sprite(*ref)
            if "idle" not in self.creatures[species]:
                raise ValueError(f"Missing idle sprite for {species}")

    @lru_cache(maxsize=256)
    def sprite(self, sheet, number):
        atlas = self.sheets[sheet]
        across = atlas.get_width() // self.tile_size
        if type(number) is not int or number < 0 or number >= across * (atlas.get_height() // self.tile_size):
            raise ValueError(f"Sprite {sheet}:{number} is outside its sheet")
        x, y = number % across * self.tile_size, number // across * self.tile_size
        return atlas.subsurface((x, y, self.tile_size, self.tile_size)).copy()

    @lru_cache(maxsize=512)
    def styled(self, sheet, index, tint, width, flip=False):
        image = self.sprite(sheet, index).copy()
        if tint:
            image.fill(pg.Color(tint), special_flags=pg.BLEND_RGB_MULT)
        if width != image.get_width():
            image = pg.transform.scale(image, (width, width))
        return pg.transform.flip(image, True, False) if flip else image

    def ground(self, name, variation=0, tint=None, width=CELL):
        frames = self.terrain[name]
        return self.styled(*frames[variation % len(frames)], tint, width)

    def portrait(self, species, width=15):
        return self.styled(*self.creatures[species]["idle"][0], None, width)

    def founder_art(self, key):
        return key if key in self.creatures else c.FOUNDER_SPECIES[key].sprite

    def creature(self, row, animation, left, zoom=1., sprite_species=None, moving=None, *, size_from_speed=True):
        action = MODE.get(row["action"], "idle")
        if action == "move" and (moving is False or zoom < .8):
            action = "idle"
        animations = self.creatures[sprite_species or row["species"]]
        frames = animations.get(action, animations["idle"])
        speed_gene = row["genes"][0] if size_from_speed else 1.
        width = 10 if speed_gene < .91 else 14 if speed_gene > 1.08 else 12
        patch = c.is_patch(row["species"], sprite_species) or sprite_species in c.PATCHES
        if patch:
            width = 10 if row["energy"] < .45 else 13
        width = max(1, round(width*zoom))
        source = frames[0 if action in ("idle", "sleep", "wake") else (animation // 5) % len(frames)]
        if not patch:
            gait = 2 if row["action"] in ("BOLT", "FLEE", "INTERCEPT") else 5 if row["action"] in ("STALK", "APPROACH") else 3
            step = (animation // gait + row["id"]) % 4 if action == "move" and len(frames) == 1 else 0
            if action == "sleep":
                step = 6 if zoom >= 1.4 and (animation//24+row["id"]) % 2 else 4
            elif action == "wake":
                step = 5
            elif action == "idle" and row["action"] == "REST" and zoom >= 1.6 and (animation//30+row["id"]) % 2:
                step = 7
            image = self.animal_pose(*source, width, left, step)
        else:
            image = self.styled(*source, None, width, left)
        bob = 0 if patch or len(frames) > 1 else (
            (-1, 0, -1, 0)[(animation // 3 + row["id"]) % 4] if action == "move"
            else 1 if action == "feed" and animation % 14 < 3
            else -2 if action == "attack" and animation % 10 < 4
            else 0
        )
        return image, bob

    @lru_cache(maxsize=768)
    def animal_pose(self, sheet, index, width, left, step):
        if step in (4, 5, 6, 7):
            upright = self.styled(sheet, index, None, width, left)
            height = max(1, {4: round(width*.67), 5: round(width*.84),
                             6: round(width*.67)+1, 7: width-1}[step])
            image = pg.Surface((width, width), pg.SRCALPHA)
            image.blit(pg.transform.scale(upright, (width, height)), (0, width-height))
            return image
        if step not in (1, 3):
            return self.styled(sheet, index, None, width, left)
        original = self.sprite(sheet, index)
        image = original.copy()
        unit = self.tile_size//CELL
        foot = pg.Rect(0 if step == 1 else 8*unit, 12*unit, 8*unit, 3*unit)
        image.fill((0, 0, 0, 0), foot)
        image.blit(original, foot.move(0, unit), foot)
        scaled = pg.transform.scale(image, (width, width))
        return pg.transform.flip(scaled, True, False) if left else scaled

    @lru_cache(maxsize=192)
    def outline(self, sprite, color):
        width, height = sprite.get_size()
        mask = pg.mask.from_surface(sprite).to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        image = pg.Surface((width+2, height+2), pg.SRCALPHA)
        for offset in ((0, 1), (1, 0), (2, 1), (1, 2)):
            image.blit(mask, offset)
        image.blit(sprite, (1, 1))
        return image


class Camera:
    """Integer sprite zoom with a continuous world-space center."""

    def __init__(self, size=WORLD_SIZE):
        self.size = size
        self.center = pg.Vector2(size) / 2
        self.scale = .75 if size[0] > WORLD_SIZE[0] else 2

    def screen(self, point, rect):
        return (pg.Vector2(point) - self.center) * self.scale + rect.center

    def world(self, point, rect):
        return (pg.Vector2(point) - rect.center) / self.scale + self.center

    def pan(self, offset):
        self.center -= pg.Vector2(offset) / self.scale
        self.center.x = min(self.size[0], max(0, self.center.x))
        self.center.y = min(self.size[1], max(0, self.center.y))

    def zoom(self, change, point, rect):
        if not change:
            return
        anchor = self.world(point, rect)
        index = (bisect_right(ZOOM_LEVELS, self.scale)-1 if change > 0
                 else bisect_left(ZOOM_LEVELS, self.scale))
        self.scale = ZOOM_LEVELS[min(len(ZOOM_LEVELS)-1, max(0, index+change))]
        self.center += anchor - self.world(point, rect)

    def fit(self, rect=None):
        self.center = pg.Vector2(self.size) / 2
        self.scale = min(rect.w/self.size[0], rect.h/self.size[1]) if rect else 1.

    def constrain(self, rect):
        half_width, half_height = rect.w / (2*self.scale), rect.h / (2*self.scale)
        for axis, length, half in ((0, self.size[0], half_width), (1, self.size[1], half_height)):
            self.center[axis] = length/2 if half*2 >= length else min(length-half, max(half, self.center[axis]))


class Landscape:
    def __init__(self, terrain, assets, ecology=None):
        self.terrain = terrain
        self.assets = assets
        self.width, self.height = c.terrain_size(terrain)
        self.studio = ecology == c.STUDIO_ECOLOGY
        self.regional = (self.width, self.height) == c.REGIONAL_WORLD or self.studio
        self.biomes = ecology in c.BIOME_ECOLOGIES
        self.size = (self.width*CELL, self.height*CELL)
        self.water = [(i % self.width, i // self.width) for i, tile in enumerate(terrain) if tile["water"]]
        self.canvas = pg.Surface(self.size)
        self.sheets = {}
        self.region_labels = {}
        self.regions = ()
        if self.regional:
            self.regions = tuple(c.region(tile["water"], tile["cover"], self.biomes) for tile in terrain)
            regions = {}
            for index, (tile, name) in enumerate(zip(terrain, self.regions)):
                if not tile["water"]:
                    regions.setdefault(name, []).append((index % self.width, index // self.width))
            for key, cells in regions.items():
                if cells:
                    center = pg.Vector2(sum(x for x, _ in cells), sum(y for _, y in cells))/len(cells)
                    x, y = min(cells, key=center.distance_squared_to)
                    self.region_labels[key] = ((x+.5)*CELL, (y+.5)*CELL)

    def region_at(self, x, y):
        if self.regions and 0 <= x < self.width and 0 <= y < self.height:
            return self.regions[int(y)*self.width+int(x)]
        return None

    def seasonal(self, season, dry, snow=False):
        key = (season, dry, snow)
        if key not in self.sheets:
            self.sheets[key] = self.build(season, dry, snow)
            if len(self.sheets) > 3:
                del self.sheets[next(iter(self.sheets))]
        return self.sheets[key]

    def build(self, season="Spring", dry=False, snow=False):
        canvas = pg.Surface(self.size)
        foliage = []
        dark, bright = map(pg.Color, ("#8f8651", "#d3bc7d") if dry and season != "Winter" else TINTS[season])
        palettes = {key: tuple(map(pg.Color, colors)) for key, colors in REGION_TINTS.items()}
        for index, tile in enumerate(self.terrain):
            x, y = index % self.width, index // self.width
            left, top = x * CELL, y * CELL
            variation = (x * 37 + y * 53 + x * y * 7) % 29
            edges = [((dx, dy), edge, self.terrain[(y+dy)*self.width+x+dx])
                     for dx, dy, edge in EDGES if 0 <= x+dx < self.width and 0 <= y+dy < self.height]
            shoreline = {(dx, dy) for (dx, dy), _, neighbor in edges if tile["water"] != neighbor["water"]}
            if tile["water"]:
                shore = bool(shoreline)
                deep = ((72, 115+variation//3, 130) if snow else (40, 87+variation//3, 95)) if shore else (
                    48 if snow else 27, 80 if snow else 65, 102+variation//3 if snow else 83+variation//3)
                canvas.fill(deep, (left, top, CELL, CELL))
                for _, (rx, ry, rw, rh), neighbor in edges:
                    if not neighbor["water"]:
                        canvas.fill("#adcbca" if snow else "#779b86", (left+rx, top+ry, rw, rh))
                for dx, dy in ((-1,-1), (-1,1), (1,-1), (1,1)):
                    if (dx, 0) in shoreline and (0, dy) in shoreline:
                        cx, cy = left+(15 if dx > 0 else 0), top+(15 if dy > 0 else 0)
                        pg.draw.polygon(canvas, "#a9ae8a", ((cx, cy), (cx-6*dx, cy), (cx, cy-6*dy)))
                if shore and variation % 4 == 0:
                    canvas.fill("#a4c2ae", (left+3, top+5+variation%5, 3, 1))
                continue
            variation_id = 1 if variation % 4 == 0 else 0
            average = (tile["cover"] * 2 + sum(neighbor["cover"] for _, _, neighbor in edges)) / (2+len(edges))
            dither = (math_wave(x, y) + (1-average)) / 2
            region = self.regions[index] if self.regions else None
            ground_dark, ground_bright = palettes.get(region, (dark, bright))
            tint = "#" + "".join(f"{int(channel):02x}" for channel in ground_dark.lerp(ground_bright, round(dither*7)/7)[:3])
            if self.biomes and .44 <= tile["cover"] < .46:
                canvas.fill("#8ca99f", (left, top, CELL, CELL))
                canvas.fill("#bdc7ad", (left+3+variation%4, top+6, 4, 2))
            elif region == "Snowfield":
                canvas.fill(tint, (left, top, CELL, CELL))
                if variation % 3 == 0:
                    canvas.fill("#c0d2db", (left+2+variation%4, top+6, 5, 1))
            elif region == "Desert":
                canvas.fill(tint, (left, top, CELL, CELL))
                if variation % 3 == 0:
                    canvas.fill("#9b754d", (left+2+variation%4, top+8, 7, 1))
            else:
                canvas.blit(self.assets.ground("grass", variation_id, tint), (left, top))
            if snow:
                shade = (155+int(variation*.7), 181+int(variation*.7), 183+int(variation*.7))
                if region:
                    shade = pg.Color(shade).lerp(ground_bright, .36)
                frost = pg.Rect(left, top, CELL, CELL)
                canvas.fill(shade, frost)
                pg.draw.line(canvas, "#b4c9c6", (left+variation%6, top+3), (left+9, top+3))
                if average > .61:
                    canvas.fill("#92afac", (left+3, top+9, 7, 2))
            shore = bool(shoreline)
            for _, (rx, ry, rw, rh), neighbor in edges:
                if neighbor["water"]:
                    canvas.fill("#a5b8a2" if snow else "#ac9b72", (left+rx, top+ry, rw, rh))
                    canvas.fill("#9c906c", (left+max(0, rx-1), top+max(0, ry-1), min(rw, 3), min(rh, 3)))
            if season == "Winter" and variation % 8 == 1:
                canvas.fill("#aeccd0", (left+4, top+4, 6, 1))
            dense_tree = variation % 8 == 0 if self.studio else (
                variation % 3 == 0 or tile["cover"] > .83 and variation % 2 == 0)
            if not shore and region not in ("Desert", "Snowfield") and tile["cover"] > .62 and dense_tree:
                width = 14 + variation % 5
                foliage.append(("autumn_tree" if season == "Autumn" else "tree", variation,
                                left+(CELL-width)//2+variation%3-1, top+CELL-width-2+variation%4, width))
            elif variation in ((23,) if self.studio else (3, 5, 17, 23)):
                feature = ("rock" if region in ("Desert", "Snowfield") or variation == 23 or shore and region != "Wetland" else
                           "fern" if region in ("Wetland", "Bramble Thicket") or tile["cover"] > .55 else "flower")
                foliage.append((feature, variation, left+4, top+4, 8))
        for key, variation, x, y, width in sorted(foliage, key=lambda feature: feature[3]+feature[4]):
            tree = key in ("tree", "autumn_tree")
            if tree:
                pg.draw.ellipse(canvas, "#859e9a" if snow else "#39584b", (x+2, y+width-4, width-3, 4))
            tint = "#b4ac78" if key == "flower" else "#b3d0dd" if snow else "#b4c397"
            canvas.blit(self.assets.ground(key, variation, tint, width), (x, y))
            if snow and tree:
                canvas.fill("#c5d8d7", (x+6, y+2+variation%3, 5, 2))
        return canvas

    def start(self, frame, animation, *, static=False):
        if self.regional or static:
            if "regions" not in self.sheets:
                self.sheets["regions"] = self.build()
            return self.sheets["regions"]
        weather = frame["weather"]
        self.canvas.blit(self.seasonal(weather["season"], weather["dry"], weather["snow"]), (0, 0))
        for x, y in self.water:
            phase = (animation // 8 + x * 17 + y * 5) % 22
            if phase < 9:
                px, py = x*CELL + 3 + phase//3, y*CELL + 4 + (x+y)%7
                pg.draw.line(self.canvas, "#538a99", (px, py), (px+3+phase//4, py))
        return self.canvas

    def paint_weather(self, weather, animation):
        wind = weather["wind"]
        w, h = self.size
        for index in range(54 if weather["rain"] else 42 if weather["snow"] else 12 if any(wind) else 0):
            x = (index*241 + animation*(2*wind[0] + 1)) % w
            y = (index*137 + animation*(4 if weather["rain"] else 1)) % h
            if weather["rain"]:
                pg.draw.line(self.canvas, "#a3cad0", (x, y), (x+wind[0]*2-1, y+4))
            elif weather["snow"]:
                self.canvas.set_at((x, y), pg.Color("#d4e4d9"))
            else:
                pg.draw.line(self.canvas, "#9aaf7f", (x, y), (x+3*wind[0], y+2*wind[1]))


def math_wave(x, y):
    return .5 + .5*sin(x*.32 + sin(y*.38)*2 + y*.24)
