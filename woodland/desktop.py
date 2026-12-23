"""Desktop entry points and read-only comparison reports."""

from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path

import pygame as pg

from . import config as c
from .art import DEFAULT_ATLAS, CELL
from .engine import World
from .policy import PROGRAMS, Gemini, mock_transport
from .runs import compare, native_start
from .viewer import BG, GOLD, INK, LINE, MOSS, MUTED, PANEL, SIZE, FrameArchive, Viewer

MENU = (
    ("Sandbox", "Generate, introduce, edit and save the woodland", "sandbox"),
    ("Human Experiment", "Make directed choices against a matched passive arm", "play"),
    ("Automated Experiment", "Watch one program make and explain its choices", "experiment"),
    ("Strategy Library", "Browse tournament strategies, decisions and animal replays", "strategy-library"),
    ("Strategy Comparison", "Inspect matched runs, predictions and costs", "comparison"),
    ("Saved Replays", "Return to an earlier census or explore a lineage", "replay"),
    ("Settings", "Configure the local sprite atlas and review shortcuts", "settings"),
)
FIELDS = (
    ("seed", "World seed", ""),
    ("founders", "Starting newcomers", str(c.FOUNDER_COUNT)),
    ("interval", "Years between decisions", "1"),
    ("decisions", "Number of decisions", "3"),
    ("budget", "Newborn slots per decision", str(c.VARIANT_SLOTS)),
)


def desktop_surface(assets):
    world = World(42)
    return Viewer([asdict(tile) for tile in world.tiles], 42, assets), world


def header(viewer, title, subtitle):
    viewer.screen.fill(BG)
    viewer.text(title, 44, 35, font=viewer.title)
    viewer.text(subtitle, 47, 94, MUTED, viewer.font)
    pg.draw.line(viewer.screen, LINE, (45, 132), (1299, 132))


def listing(kind, root=Path("runs")):
    if kind == "comparison":
        return sorted({path.parent for path in root.rglob("results.csv") if (path.parent / "ranking.json").is_file()},
                      key=lambda path: path.stat().st_mtime, reverse=True)
    return sorted((path.parent for path in root.rglob("summary.json")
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
    from .__main__ import main
    atlas = assets or DEFAULT_ATLAS
    page, output, error = "menu", None, ""
    fields = {key: default for key, _, default in FIELDS}
    fields.update(policy="", atlas=str(atlas))
    focus, controller, live = "seed", 0, False
    choices = (*PROGRAMS, "python", "gemini")
    browser_index = 0
    job, executor = None, None
    files = []
    try:
        while True:
            view, scenery = desktop_surface(atlas)
            pg.key.start_text_input()
            frame = scenery.frame()
            view.hud = True
            clock = pg.time.Clock()
            recreate = False
            while not recreate:
                view.animation += 1
                buttons = {}
                if page == "menu":
                    header(view, "Woodland Lab", "Evolution experiments in a living fantasy woodland")
                    art = view.landscape.start(frame, view.animation)
                    art_width = 632
                    art_size = (art_width, round(art_width*art.get_height()/art.get_width()))
                    view.screen.blit(pg.transform.scale(art, art_size), (660, 177))
                    pg.draw.rect(view.screen, LINE, (659, 176, art_size[0]+2, art_size[1]+2), 1)
                    view.text("FIELD MAP · SEED 42", 661, 641, MOSS, view.small)
                    for index, (name, description, key) in enumerate(MENU):
                        rect = pg.Rect(45, 176+index*96, 568, 76)
                        buttons[key] = rect
                        pg.draw.rect(view.screen, PANEL, rect, border_radius=7)
                        pg.draw.rect(view.screen, LINE, rect, 1, border_radius=7)
                        view.text(name, rect.x+19, rect.y+10, font=view.section)
                        view.text(description, rect.x+20, rect.y+47, MUTED, view.small)
                    view.text("CC0 field sprites by Kenney", 662, 667, MUTED, view.small)
                else:
                    title, description, _ = next(item for item in MENU if item[2] == page)
                    header(view, title, description)
                    buttons["back"] = pg.Rect(45, 788, 136, 34)
                    view.button(buttons["back"], "Back to menu")
                    if page in ("sandbox", "play", "experiment"):
                        for index, (key, label, _) in enumerate(FIELDS):
                            y = 181+index*67
                            view.text(label, 51, y, INK, view.font)
                            buttons[key] = pg.Rect(342, y-5, 324, 36)
                            view.button(buttons[key], fields[key] or "Generate a new seed", focus == key)
                        allowed = choices if page != "play" else ("human",)
                        name = allowed[controller % len(allowed)]
                        view.text("Controller", 51, 518)
                        buttons["controller"] = pg.Rect(342, 512, 324, 36)
                        view.button(buttons["controller"], PROGRAMS[name].name if name in PROGRAMS else name.title(), True)
                        if name == "python":
                            view.text("Trusted Python policy", 51, 583)
                            buttons["policy"] = pg.Rect(342, 574, 574, 36)
                            view.button(buttons["policy"], fields["policy"] or "Path to a .py file", focus == "policy")
                        if name == "gemini":
                            view.text("Uses credentials from your local environment", 51, 583)
                            buttons["live"] = pg.Rect(451, 574, 270, 36)
                            view.button(buttons["live"], "Live requests allowed" if live else "Allow billed Gemini calls", live)
                        if page == "sandbox":
                            buttons["load"] = pg.Rect(343, 575, 322, 34) if name not in ("python", "gemini") else pg.Rect(743, 631, 300, 34)
                            view.button(buttons["load"], "Load a saved sandbox checkpoint")
                        buttons["launch"] = pg.Rect(51, 667, 172, 40)
                        view.button(buttons["launch"], "Open woodland", True)
                        view.lines("These controls create an unscored run. Standard comparisons use the locked protocol.",
                                   741, 182, 64, MUTED, 3)
                    elif page in ("replay", "comparison"):
                        if page == "comparison":
                            buttons["quick"] = pg.Rect(45, 163, 244, 33)
                            view.button(buttons["quick"], "Run offline smoke comparison", not job)
                            view.text("Standard scoring uses the locked 50-year warm-up and century decisions.",
                                      310, 172, MUTED, view.small)
                        top = 222 if page == "comparison" else 173
                        for i, path in enumerate(files[browser_index:browser_index+11]):
                            key = f"file-{i}"
                            buttons[key] = pg.Rect(46, top+i*49, 1251, 39)
                            view.button(buttons[key], str(path), i == 0)
                        if not files:
                            view.text("No saved runs in the runs directory.", 51, top+11, MUTED)
                    elif page == "settings":
                        view.text("Sprite manifest", 51, 182, font=view.section)
                        buttons["atlas"] = pg.Rect(51, 233, 1040, 36)
                        visible = fields["atlas"][-122:]
                        view.button(buttons["atlas"], visible or "Use bundled Kenney sprites", focus == "atlas")
                        buttons["apply"] = pg.Rect(51, 295, 184, 35)
                        view.button(buttons["apply"], "Apply local atlas", True)
                        view.text("Space pause   ·   Right single step   ·   Home fit world   ·   F11 fullscreen",
                                  51, 377, MUTED)
                        view.text("F follow   ·   N find newcomer   ·   I inspector   ·   O overlay   ·   H hide chrome",
                                  51, 408, MUTED)
                        view.text("Sandbox: E or F2 tools   ·   S save   ·   T next decision", 51, 440, MUTED)
                        view.text("Worlds, samples and model logs stay in the local runs directory.", 51, 491, MUTED)
                if job and job.done():
                    try:
                        job.result()
                        files = listing("comparison")
                        error = "Offline comparison saved."
                    except (ValueError, OSError) as exc:
                        error = str(exc)
                    job = None
                if error or job:
                    view.lines(error if error else "Running the offline smoke comparison…", 312, 788,
                               117, GOLD, maximum=2)
                view.present()
                if screenshot is not None:
                    pg.image.save(view.screen, str(screenshot))
                    return
                for event in pg.event.get():
                    if event.type == pg.QUIT or event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and page == "menu":
                        return
                    key = None
                    editable = ({"atlas"} if page == "settings" else
                                set(fields) - {"atlas"} if page in ("play", "experiment", "sandbox") else set())
                    if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                        point = view.logical_point(event.pos)
                        key = next((name for name, rect in buttons.items() if rect.collidepoint(point)), None)
                    elif event.type == pg.MOUSEWHEEL and page in ("comparison", "replay"):
                        browser_index = max(0, min(max(0, len(files)-11), browser_index-event.y))
                    elif event.type == pg.TEXTINPUT and focus in editable:
                        fields[focus] = (fields[focus]+event.text)[:240]
                    elif event.type == pg.KEYDOWN:
                        if event.key == pg.K_ESCAPE:
                            key = "back"
                        elif event.key == pg.K_BACKSPACE and focus in editable:
                            fields[focus] = fields[focus][:-1]
                        elif event.key == pg.K_RETURN and "launch" in buttons:
                            key = "launch"
                    if key is None:
                        continue
                    if page == "menu":
                        if key == "strategy-library":
                            output = [key, "--assets", str(atlas)]
                            recreate = True
                        else:
                            page, browser_index, controller = key, 0, 1 if key == "experiment" else 0
                            focus = "atlas" if page == "settings" else "seed"
                            files = listing(page) if page in ("comparison", "replay") else []
                            output = None
                            error = ""
                    elif key == "back":
                        page, error = "menu", ""
                    elif key in editable:
                        focus = key
                    elif key == "controller":
                        controller += 1
                    elif key == "live":
                        live = not live
                    elif key == "apply":
                        candidate = Path(fields["atlas"]) if fields["atlas"] else DEFAULT_ATLAS
                        try:
                            from .art import Assets
                            Assets(candidate)
                            atlas, recreate, error = candidate, True, "Sprite manifest loaded."
                        except (ValueError, OSError, KeyError, pg.error) as exc:
                            error = str(exc)
                    elif key == "quick" and job is None:
                        output = Path("runs") / datetime.now().strftime("menu-compare-%Y%m%d-%H%M%S-%f")
                        if executor is None:
                            executor = ThreadPoolExecutor(max_workers=1)
                        short = c.Preset(2, 1, 2, False)
                        job = executor.submit(compare, [42], ["passive", "heuristic", "mock"], short, output,
                                              {"mock": Gemini("synthetic", transport=mock_transport)})
                        error = ""
                    elif key == "load":
                        checkpoints = sorted(Path("runs").rglob("sandbox.json"), key=lambda p: p.stat().st_mtime)
                        if checkpoints:
                            output = ["sandbox", "--resume", str(checkpoints[-1]), "--assets", str(atlas)]
                            recreate = True
                        else:
                            error = "No saved sandbox checkpoints."
                    elif key == "launch":
                        allowed = choices if page != "play" else ("human",)
                        name = allowed[controller % len(allowed)]
                        output = [page, "--controller", name, "--assets", str(atlas)]
                        for field, _, _ in FIELDS:
                            if fields[field]:
                                output.extend(("--"+field, fields[field]))
                        if name == "python" and fields["policy"]:
                            output.extend(("--policy", fields["policy"]))
                        if name == "gemini" and live:
                            output.append("--allow-live")
                        recreate = True
                    elif key.startswith("file-"):
                        path = files[browser_index+int(key.partition("-")[2])]
                        output = [page, str(path), "--assets", str(atlas)]
                        recreate = True
                    if recreate:
                        break
                clock.tick(30)
            if isinstance(output, list):
                pg.display.quit()
                pg.font.quit()
                try:
                    main(output)
                    error = ""
                except SystemExit as exc:
                    error = f"Could not open that run (exit {exc.code}). Details are in the terminal."
                output = None
    finally:
        if executor:
            executor.shutdown(wait=False, cancel_futures=True)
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
