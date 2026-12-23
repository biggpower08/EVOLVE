"""Desktop entry points and read-only comparison reports."""

from bisect import bisect_right
from concurrent.futures import CancelledError, ThreadPoolExecutor
import csv
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event

import pygame as pg

from . import config as c
from .art import DEFAULT_ATLAS, CELL
from .engine import World
from .runs import native_start
from .viewer import BG, GOLD, INK, LINE, MOSS, MUTED, PANEL, FrameArchive, Viewer

def desktop_surface(assets):
    world = World(42)
    return Viewer([asdict(tile) for tile in world.tiles], 42, assets), world


def header(viewer, title, subtitle):
    viewer.screen.fill(BG)
    viewer.text(title, 44, 35, font=viewer.title)
    viewer.text(subtitle, 47, 94, MUTED, viewer.font)
    pg.draw.line(viewer.screen, LINE, (45, 132), (1299, 132))


def saved_observations(root=Path("runs")):
    return sorted((path.parent for path in root.rglob("observation/summary.json")
                   if (path.parent / "frames.jsonl.gz").is_file()),
                  key=lambda path: path.stat().st_mtime, reverse=True)


def warmup_window(seed, preset, out, assets):
    class CancelWarmup(Exception):
        pass

    view, _ = desktop_surface(assets)

    def progress(ticks, total):
        if any(event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE)
               for event in pg.event.get()):
            raise CancelWarmup
        header(view, "Native warm-up", f"Seed {seed} · introduced species arrives after the native phase")
        bar = pg.Rect(51, 203, 1238, 23)
        pg.draw.rect(view.screen, PANEL, bar, border_radius=6)
        pg.draw.rect(view.screen, MOSS, (bar.x, bar.y, max(1, round(bar.w*ticks/max(1,total))), bar.h),
                     border_radius=6)
        view.text(f"Year {ticks/c.YEAR:g} / {preset.warmup}", 53, 249, GOLD)
        view.text("Esc cancels this warm-up", 53, 283, MUTED, view.small)
        view.present()

    try:
        progress(0, preset.warmup*c.YEAR)
        return native_start(seed, preset, out, progress)
    except CancelWarmup:
        print("  Native warm-up canceled.")
        return None
    finally:
        pg.display.quit()
        pg.font.quit()

def species_window(observation, assets):
    view, _ = desktop_surface(assets)
    clock = pg.time.Clock()
    buttons = {}
    header(view, "Choose the introduced species", "Its diet, movement and habitat shape the experiment from the first year.")
    for index, (key, choice) in enumerate(observation["choices"].items()):
        x = 45+index*421
        pg.draw.rect(view.screen, PANEL, (x, 181, 400, 300), border_radius=8)
        view.screen.blit(view.assets.portrait(view.assets.founder_art(key), 76), (x+23, 200))
        view.text(choice["label"], x+111, 217, font=view.section)
        view.lines(choice["niche"], x+24, 307, 43, MUTED, 3)
        buttons[key] = pg.Rect(x+24, 409, 351, 40)
        view.button(buttons[key], f"Introduce {choice['label']}", True)
    view.text("Esc returns without introducing a species", 45, 517, MUTED, view.small)
    try:
        while True:
            view.present()
            for event in pg.event.get():
                if event.type == pg.QUIT or event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                    return None
                if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    point = view.logical_point(event.pos)
                    for key, rect in buttons.items():
                        if rect.collidepoint(point):
                            return key
            clock.tick(30)
    finally:
        pg.display.quit()
        pg.font.quit()


def menu(assets=None, screenshot=None):
    from .__main__ import choose_seed, parser, run_live
    from .viewer import replay

    atlas = assets or DEFAULT_ATLAS
    page, error, offset = "menu", "", 0
    job = None
    cancel = Event()
    updates = SimpleQueue()

    def progress(tick, total):
        if cancel.is_set():
            raise CancelledError()
        updates.put((tick, total))

    with ThreadPoolExecutor(max_workers=1) as worker:
        try:
            view, scenery = desktop_surface(atlas)
            frame = scenery.frame()
            clock = pg.time.Clock()
            reached, total = 0, 1
            files = []
            while True:
                buttons = {}
                if job:
                    try:
                        while True:
                            reached, total = updates.get_nowait()
                    except Empty:
                        pass
                    if job.done():
                        try:
                            recording = job.result()
                        except CancelledError:
                            error = "Preparation canceled."
                        except (ValueError, OSError) as exc:
                            error = str(exc)
                        else:
                            replay(recording, assets=atlas)
                            view, _ = desktop_surface(atlas)
                        job = None
                if page == "menu":
                    header(view, "Woodland Lab", "Observe an evolving woodland")
                    art = view.landscape.start(frame, view.animation)
                    art = pg.transform.scale(art, (632, 442))
                    view.screen.blit(art, (660, 177))
                    pg.draw.rect(view.screen, LINE, (659, 176, 634, 444), 1)
                    if job:
                        view.text("Preparing a 160 × 112 woodland", 49, 183, font=view.section)
                        bar = pg.Rect(49, 242, 550, 14)
                        pg.draw.rect(view.screen, PANEL, bar, border_radius=6)
                        pg.draw.rect(view.screen, MOSS, (bar.x, bar.y, round(bar.w*reached/total), bar.h),
                                     border_radius=6)
                        view.text(f"{reached/total:.0%}   ·   Esc cancels", 49, 273, MUTED, view.small)
                    else:
                        buttons["watch"] = pg.Rect(45, 177, 566, 61)
                        buttons["saved"] = pg.Rect(45, 255, 566, 61)
                        view.button(buttons["watch"], "Watch a new woodland", True)
                        view.button(buttons["saved"], "Saved observations")
                else:
                    header(view, "Saved observations", "Choose a recording to watch")
                    for i, path in enumerate(files[offset:offset+11]):
                        stamp = path.parent.name.removeprefix("observation-")
                        key = str(i)
                        buttons[key] = pg.Rect(45, 170+i*49, 1253, 39)
                        view.button(buttons[key], f"Woodland · {stamp}")
                    if not files:
                        view.text("No completed observations yet.", 48, 179, MUTED)
                    buttons["back"] = pg.Rect(45, 787, 136, 34)
                    view.button(buttons["back"], "Back to menu")
                if error:
                    view.lines(error, 48, 748, 85, GOLD)
                view.animation += 1
                view.present()
                if screenshot:
                    pg.image.save(view.screen, str(screenshot))
                    return
                for event in pg.event.get():
                    if event.type == pg.QUIT:
                        return
                    if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                        if job:
                            cancel.set()
                        elif page != "menu":
                            page = "menu"
                        else:
                            return
                    if event.type == pg.MOUSEWHEEL and page == "saved":
                        offset = max(0, min(max(0, len(files)-11), offset-event.y))
                    if event.type != pg.MOUSEBUTTONDOWN or event.button != 1:
                        continue
                    point = view.logical_point(event.pos)
                    key = next((name for name, rect in buttons.items() if rect.collidepoint(point)), None)
                    if key == "watch":
                        error = ""
                        cancel.clear()
                        reached, total = 0, 1
                        seed = choose_seed()
                        controller = ("random", "heuristic", "mock")[seed % 3]
                        args = parser().parse_args(["experiment", "--regional", "--headless", "--seed", str(seed),
                                                   "--interval", "1", "--decisions", "2", "--controller", controller])
                        path = Path("runs") / datetime.now().strftime("observation-%Y%m%d-%H%M%S-%f")
                        job = worker.submit(run_live, args, path, progress)
                    elif key == "saved":
                        files = saved_observations()
                        page, offset, error = "saved", 0, ""
                    elif key == "back":
                        page, error = "menu", ""
                    elif key is not None:
                        try:
                            replay(files[offset+int(key)], assets=atlas)
                        except (ValueError, OSError) as exc:
                            error = str(exc)
                        view, _ = desktop_surface(atlas)
                        break
                clock.tick(30)
        finally:
            cancel.set()
            pg.display.quit()
            pg.font.quit()


def read_years(path):
    file = path / "yearly.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []


def snapshot(view, path, slot, year, loaded):
    cached = loaded.get(path)
    if cached is None:
        file = path / "frames.jsonl.gz"
        if not file.is_file():
            return
        archive = FrameArchive(file)
        ticks = [row["tick"] for row in archive.history]
        terrain = json.loads((path / "terrain.json").read_text(encoding="utf-8"))
        width, height = c.terrain_size(terrain)
        base = pg.Surface((width, height))
        for i, tile in enumerate(terrain):
            base.set_at((i % width, i // width), pg.Color("#2c6c84" if tile["water"] else "#42623e"))
        cached = loaded[path] = (archive, ticks, base)
    archive, ticks, base = cached
    tick = ticks[0] + year * c.YEAR
    frame = archive[max(0, bisect_right(ticks, tick)-1)]
    surface = base.copy()
    for row in frame["entities"]:
        if row["species"] not in c.PATCHES:
            surface.set_at((int(row["x"]), int(row["y"])), pg.Color(c.SPECIES[row["species"]].color))
    view.screen.blit(pg.transform.scale(surface, slot.size), slot.topleft)
    view.text(f"Recorded year {(frame['tick']-ticks[0])/c.YEAR:g}", slot.x, slot.bottom+5, MUTED, view.small)


def comparison(path, assets=None, screenshot=None):
    with (path / "results.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError("The comparison report has no runs")
    ranking = json.loads((path / "ranking.json").read_text(encoding="utf-8"))
    view, _ = desktop_surface(assets or DEFAULT_ATLAS)
    groups = sorted({row["seed"] for row in rows}, key=int)
    selected, cursor, arm_offset = 0, 0, 0
    loaded = {}
    timelines = {}
    clock = pg.time.Clock()
    try:
        while True:
            seed = groups[selected]
            arms = [row for row in rows if row["seed"] == seed][arm_offset:arm_offset+6]
            header(view, "Strategy Comparison", f"Seed {seed}  ·  matched controls  ·  {path.name}")
            view.text("← → seed   ·   ↑ ↓ shared timeline   ·   Tab more arms", 47, 148, MUTED, view.small)
            view.text("Eligible rankings" if ranking else "Diagnostic results · no eligible ranking", 800, 147, GOLD)
            if ranking:
                view.text("   ".join(f"{entry['strategy']} {entry['successes']}/{entry['eligible']}"
                                     for entry in ranking[:4]), 800, 174, MUTED, view.small)
            colors = ("#a4c998", "#f2cb82", "#80d1d8", "#ec9f9a", "#d4adef", "#9ebcf2")
            maximum = 1
            for row in arms:
                folder = path / seed / row["strategy"]
                if folder not in timelines:
                    timelines[folder] = read_years(folder)
                maximum = max(maximum, *(year["population"][c.FOUNDER] for year in timelines[folder]), 1)
            detail_keys = (("native_species_at_end", "native species"), ("integration_year", "integration year"),
                           ("disturbance", "disturbance"), ("total_extinctions", "extinctions"),
                           ("carrier_frequency", "carrier share"), ("prediction_accuracy", "prediction accuracy"),
                           ("seconds", "seconds"), ("api_calls", "API calls"),
                           ("decision_errors", "decision errors"), ("estimated_usd", "estimated USD"),
                           ("billed_usd", "billed USD"))
            for index, row in enumerate(arms):
                left, top = 46+(index%2)*623, 205+(index//2)*168
                slot = pg.Rect(left, top, 600, 153)
                pg.draw.rect(view.screen, PANEL, slot, border_radius=6)
                pg.draw.rect(view.screen, LINE, slot, 1, border_radius=6)
                count = row.get("newcomers_at_end")
                end_population = f"  /  {count} newcomers" if count else ""
                view.text(f"{row['strategy'].title()}  /  {row['status']}{end_population}", left+12, top+10, colors[index])
                folder = path / seed / row["strategy"]
                years = timelines[folder]
                graph = pg.Rect(left+15, top+49, 202, 86)
                pg.draw.rect(view.screen, BG, graph, border_radius=3)
                if years:
                    values = [years[0]["opening"][c.FOUNDER], *(year["population"][c.FOUNDER] for year in years)]
                    scale = max(maximum, values[0])
                    points = [(graph.x+i*(graph.w-2)/len(years),
                               graph.bottom-3-value*(graph.h-7)/scale) for i, value in enumerate(values)]
                    pg.draw.lines(view.screen, colors[index], False, points, 2)
                    marker = graph.x+min(cursor/max(1, len(years)), 1)*(graph.w-1)
                    pg.draw.line(view.screen, "#687e74", (marker, graph.y), (marker, graph.bottom))
                detail = "  ·  ".join(f"{label} {str(row.get(key) or '—')[:8]}" for key, label in detail_keys)
                view.lines(detail, left+230, top+47, 48, MUTED, maximum=6)
            existing = [path/seed/arm["strategy"] for arm in arms if timelines[path/seed/arm["strategy"]]]
            for folder in list(loaded):
                if folder not in existing[:2]:
                    loaded.pop(folder)[0].close()
            for index, folder in enumerate(existing[:2]):
                slot = pg.Rect(49+index*231, 723, 160, 112)
                snapshot(view, folder, slot, cursor, loaded)
                view.text(folder.name, slot.right+8, slot.y+8, INK, view.small)
            view.text(f"Shared year {cursor} · newcomer population plots", 584, 755, GOLD, view.small)
            view.present()
            if screenshot is not None:
                pg.image.save(view.screen, str(screenshot))
                return
            for event in pg.event.get():
                if event.type == pg.QUIT or event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                    return
                if event.type == pg.KEYDOWN:
                    if event.key in (pg.K_LEFT, pg.K_RIGHT):
                        selected = (selected + (1 if event.key == pg.K_RIGHT else -1)) % len(groups)
                        arm_offset = 0
                        timelines.clear()
                    if event.key in (pg.K_UP, pg.K_DOWN):
                        maximum_years = max((len(timelines[path/seed/row["strategy"]]) for row in arms), default=1)
                        cursor = min(maximum_years, max(0, cursor + (1 if event.key == pg.K_UP else -1)))
                    if event.key == pg.K_TAB:
                        size = sum(row["seed"] == seed for row in rows)
                        arm_offset = (arm_offset + 6) % max(6, (size+5)//6*6)
            clock.tick(25)
    finally:
        for archive, _, _ in loaded.values():
            archive.close()
        pg.display.quit()
        pg.font.quit()
