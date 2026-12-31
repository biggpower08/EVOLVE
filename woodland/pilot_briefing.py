"""Local, read-only visual briefing rendered from a participant observation."""

from html import escape

from . import config as c, food_web


def species_name(key):
    if key == c.FOUNDER:
        return "Lantern slug"
    return c.SPECIES[key].name if key in c.SPECIES else key.replace("_", " ").capitalize()


def choice_label(key, choices):
    return choices.get(key, {}).get("label", key.replace("_", " ").capitalize())


def choice_effect(option):
    return (option.get("tradeoff", "Let natural selection continue without buying a trait.")
            .replace("Lower maintenance", "Uses less energy to stay alive")
            .replace("Longer sensory range", "Detects food and threats farther away")
            .replace("Lower breeding threshold with", "Can breed with less stored energy, but has")
            .replace("Shift digestive capacity from the strongest alternative toward ",
                     "Digests its best alternative food less efficiently in exchange for more energy from "))


def _food_name(key):
    return {"detritus": "Decaying material", "carrion": "Carrion", "fungi": "Fungi"}.get(key, species_name(key))


def _edges(edges):
    if not edges:
        return '<p class="muted">No feeding recorded in this group.</p>'
    rows = [
        f'<li><span class="node">{escape(_food_name(edge["source"]))}</span>'
        '<span class="arrow" aria-label="feeds">→</span>'
        f'<span class="node eater">{escape(species_name(edge["actor"]))}</span>'
        f'<span class="events">{edge["events"]} {"event" if edge["events"] == 1 else "events"}'
        f' · {escape(_food_name(edge["interaction"]).lower())}</span></li>'
        for edge in sorted(edges, key=lambda edge: -edge["events"])
    ]
    return '<ul class="web">' + "".join(rows) + "</ul>"


def _food_sections(recent):
    edges = [edge for edge in recent.get("food_web", {}).get("interactions", ())
             if edge["interaction"] in food_web.FOODS and edge["events"] > 0]
    if not edges:
        return "<p>There is no feeding log in this observation yet. This web fills in after the simulation advances.</p>"
    slug_food = [edge for edge in edges if edge["actor"] == c.FOUNDER]
    slug_eaters = [edge for edge in edges if edge["source"] == c.FOUNDER and edge["actor"] != c.FOUNDER]
    native_food = [edge for edge in edges if c.FOUNDER not in (edge["actor"], edge["source"])]
    return (f'<div class="columns"><section><h3>What slugs ate</h3>{_edges(slug_food)}</section>'
            f'<section><h3>What ate slugs</h3>{_edges(slug_eaters)}</section></div>'
            f'<details><summary>Other woodland feeding links ({len(native_food)})</summary>{_edges(native_food)}</details>')


def _energy(recent):
    flows = recent.get("resource_flows", {})
    items = [(food, flows.get(f"food:{c.FOUNDER}:{food}:energy", 0.)) for food in food_web.FOODS]
    positive = sorted(((food, amount) for food, amount in items if amount > 0), key=lambda row: -row[1])
    if not positive:
        return "<p>No slug feeding energy is recorded in this observation.</p>"
    peak = positive[0][1]
    rows = [
        f'<li><span>{escape(_food_name(food))}</span>'
        f'<meter aria-label="{escape(_food_name(food), quote=True)} energy" min="0" max="{peak}" value="{amount}"></meter>'
        f'<strong>{amount:.2f}</strong></li>'
        for food, amount in positive
    ]
    return '<ul class="energy">' + "".join(rows) + "</ul>"


def _stats(choices, acquisitions):
    cards = [
        f'<li><strong>{number}. {escape(choice_label(key, choices))}</strong>'
        f'<span class="points">{option["cost"]} pt</span><p>{escape(choice_effect(option))}</p></li>'
        for number, (key, option) in enumerate(choices.items())
    ]
    inherited = [
        f'<li>{escape(choice_label(item["trait"], choices))}: {item["living_carriers"]} living carriers</li>'
        for item in acquisitions
    ]
    pending = "<ul>" + "".join(inherited) + "</ul>" if inherited else "<p>No traits purchased in this session yet.</p>"
    return '<ul class="traits">' + "".join(cards) + '</ul><h3>Inheritance so far</h3>' + pending


STYLE = """
:root{color-scheme:dark;--bg:#101c17;--panel:#192a21;--line:#344b3e;--ink:#f3eddd;--muted:#bdcabb;--accent:#dda86d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:1rem/1.5 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:clamp(16px,4vw,48px)}header{padding:0 0 24px;border-bottom:1px solid var(--line)}
h1,h2{font:600 clamp(1.6rem,4.5vw,3rem)/1.08 Georgia,serif;margin:.25em 0 .42em}
h2{font-size:1.8rem}h3{font-size:1rem;margin:0 0 .55rem}p{margin:.4rem 0 .9rem}
.muted,.events{color:var(--muted)}.eyebrow,.points,.arrow{color:var(--accent)}
nav{display:flex;flex-wrap:wrap;gap:12px 22px;margin-top:1.1rem}a{color:var(--ink);text-underline-offset:4px}
:focus-visible{outline:2px solid var(--accent);outline-offset:4px}
.panel{margin-top:20px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:clamp(14px,3vw,26px)}
.columns,.traits,.path{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr))}
.columns>section{min-width:0;background:var(--bg);padding:14px;border-radius:10px}
.web,.energy,.traits,.path{list-style:none;margin:0;padding:0}.web li{display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;padding:7px 0}
.node{border-radius:5px;background:#294235;padding:3px 7px}.eater{background:#51412d}.events{font-size:.85rem}
.arrow{font-weight:bold}details{margin:.85rem 0}summary{cursor:pointer}
.energy li{display:grid;grid-template-columns:minmax(90px,1fr) minmax(30px,2fr) auto;align-items:center;gap:10px;margin:.3rem 0}
meter{width:100%;height:1rem;accent-color:var(--accent)}
.path{margin-bottom:1.2rem}.path li,.traits li{padding:12px;border:1px solid var(--line);border-radius:8px;overflow-wrap:anywhere}
.path li p,.traits li p{margin:.4rem 0 0}.path li p{color:var(--muted)}
.traits{margin:0 0 1.2rem}.points{float:right;margin-left:8px}
"""


def render_briefing(observation):
    recent = observation["recent"]
    slugs = recent["population"][c.FOUNDER]
    natives = sum(recent["population"][key] > 0 for key in c.NATIVES)
    year = observation["tick"] // c.YEAR
    decision = observation["decision_number"]
    ledger = recent.get("lineage_observations", {})
    reach = ledger.get("reachable_food")
    access = (f'<p>Reachable during slug samples: fruit <strong>{reach["fruit"]:.0%}</strong> · '
              f'carrion <strong>{reach["carrion"]:.0%}</strong>.</p>' if reach else
              "<p>Reachable-food samples will appear after the first interval.</p>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lantern slug briefing · EVOLVE</title><style>{STYLE}</style></head><body><main>
<header>
  <p class="eyebrow">Decision {decision} · Year {year}</p>
  <h1>Lantern slug briefing</h1>
  <p><strong>{slugs} slugs alive</strong> · {natives} of {len(c.NATIVES)} native species present</p>
  <nav aria-label="Briefing sections"><a href="#web">Food web</a><a href="#stats">How traits work</a></nav>
</header>
<section id="web" class="panel">
  <h2>Who ate what?</h2>
  <p class="muted">Arrows point from the food to the eater. Links show feeding events in the most recent observed year, including repeated meals.</p>
  {_food_sections(recent)}
  <h3>Slug energy from food</h3>
  {_energy(recent)}
  <h3>Food in the woodland</h3>
  <p>Glowcap fungi <strong>{recent["biomass"]["glowcap"]:.1f}</strong> · fruit <strong>{recent["fruit_stock"]:.1f}</strong>
  · carrion <strong>{recent["carrion"]:.1f}</strong></p>
  <p class="muted">Carrion is food from dead animals. Map stocks include food far from the slugs.</p>
  {access}
</section>
<section id="stats" class="panel">
  <h2>How traits work</h2>
  <ol class="path">
    <li><strong>1. Find food</strong><p>Sense and movement affect what a slug can find and reach. A full map can still leave a slug hungry.</p></li>
    <li><strong>2. Digest it</strong><p>Digestion determines how much energy a meal provides. Improving one food can make another less useful.</p></li>
    <li><strong>3. Use the energy</strong><p>Upkeep is the energy spent staying alive. Breeding requires reserves as well as the other breeding conditions.</p></li>
  </ol>
  <p>You have {observation["remaining_budget"]} points this decision. Purchased traits can reach descendants as they are born.
  The numbers below match the terminal menu.</p>
  {_stats(observation["choices"], observation["acquisitions"])}
</section>
</main></body></html>"""
