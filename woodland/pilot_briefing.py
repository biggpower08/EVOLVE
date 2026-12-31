"""Local, read-only visual briefing rendered from a participant observation."""

from html import escape

from . import config as c, food_web, shared_decisions as shared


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


def _inheritance(acquisitions, choices):
    inherited = [
        f'<li>{escape(choice_label(item["trait"], choices))}: {item["living_carriers"]} living carriers</li>'
        for item in acquisitions
    ]
    return "<ul>" + "".join(inherited) + "</ul>" if inherited else "<p>No traits purchased in this session yet.</p>"


def _cards(choices, interactive=False):
    cards = [
        _card(number, key, option, choices, interactive)
        for number, (key, option) in enumerate(choices.items())
    ]
    return '<ul class="traits">' + "".join(cards) + '</ul>'


def _card(number, key, option, choices, interactive):
    title = escape(choice_label(key, choices))
    impact = escape(choice_effect(option))
    cost = option["cost"]
    text = (f'<strong>{number}. {title}</strong><span class="points">{cost} pt</span>'
            f'<span class="impact">{impact}</span>')
    if not interactive:
        return f"<li>{text}</li>"
    control = f'<input type="checkbox" name="traits" value="{escape(key, quote=True)}" data-cost="{cost}">'
    return f'<li><label>{control}<span class="trait-text">{text}</span></label></li>'


def _decision_form(observation):
    choices = observation["choices"]
    budget = observation["remaining_budget"]
    target = observation["prediction_target_tick"] // c.YEAR
    legal_alternatives = "".join(
        f'<option value="{escape(key, quote=True)}">{escape(choice_label(key, choices))}</option>' for key in choices
    )
    return f"""
<section class="panel" id="decide">
  <h2>Choose inherited traits</h2>
  <p>Pick one or more adaptations, or choose Hold to observe. Purchases can reach slugs born later.
  The world stays paused until you confirm.</p>
  <noscript><p>Enable JavaScript to confirm a decision in this browser.</p></noscript>
  <form id="decision" data-budget="{budget}" data-tick="{observation['tick']}" data-target="{target}" data-contract="{shared.CONTRACT}">
    <div id="edit-panel">
      <p id="selection" role="status"><strong>{budget} points available.</strong></p>
      {_cards(choices, interactive=True)}
      <fieldset class="answers"><legend>Your reasoning</legend>
        <label>What did you notice about the slugs or habitat?<textarea name="problem" required maxlength="{shared.MAX_TEXT}"></textarea></label>
        <label>How might your choice help?<textarea name="benefit" required maxlength="{shared.MAX_TEXT}"></textarea></label>
        <label>What could get worse or remain a problem?<textarea name="cost" required maxlength="{shared.MAX_TEXT}"></textarea></label>
        <label>What else did you consider?<select name="alternative" required><option value="">Choose an alternative</option>{legal_alternatives}</select></label>
        <label>Why consider that alternative?<textarea name="reason" required maxlength="{shared.MAX_TEXT}"></textarea></label>
      </fieldset>
      <fieldset class="answers"><legend>Your prediction by year {target}</legend>
        <label>What are you predicting?<select name="metric" required>
          <option value="{shared.METRICS[0]}">Number of Lantern slugs</option>
          <option value="{shared.METRICS[1]}">Number of native species present</option>
          <option value="{shared.METRICS[2]}">Amount of Glowcap fungi</option>
        </select></label>
        <label>How will it change?<select name="direction" required><option value="">Choose a direction</option>
          <option value="up">Go up</option><option value="down">Go down</option><option value="same">Stay the same</option>
        </select></label>
      </fieldset>
      <button type="submit">Review decision</button>
    </div>
    <div id="review-panel" hidden>
      <h3 id="review-title" tabindex="-1">Review your decision</h3>
      <dl id="review"></dl>
      <div class="actions">
        <button id="confirm" type="button">Confirm and advance</button>
        <button id="edit" type="button" class="secondary">Back to edit</button>
      </div>
    </div>
    <p id="feedback" role="alert"></p>
  </form>
</section>"""


DECISION_SCRIPT = """
const form = document.querySelector('#decision');
const edit = document.querySelector('#edit-panel');
const review = document.querySelector('#review-panel');
const feedback = document.querySelector('#feedback');
const confirm = document.querySelector('#confirm');
const traits = Array.from(form.querySelectorAll('[name=traits]'));
const budget = Number(form.dataset.budget);
let draft;
let spent;

function selection() {
  const checked = traits.filter(trait => trait.checked);
  spent = checked.reduce((sum, item) => sum + Number(item.dataset.cost), 0);
  const names = checked.map(item => item.labels[0].querySelector('strong').textContent).join(', ');
  document.querySelector('#selection').textContent =
    (names ? names + ' · ' : '') + spent + ' of ' + budget + ' points selected';
  return checked.map(item => item.value);
}
for (const trait of traits) {
  trait.addEventListener('change', () => {
    for (const other of traits) {
      if (trait.checked && other !== trait && (trait.value === 'hold' || other.value === 'hold')) {
        other.checked = false;
      }
    }
    feedback.textContent = '';
    selection();
  });
}
form.addEventListener('submit', event => {
  event.preventDefault();
  if (edit.hidden) return;
  const selected = selection();
  if (!selected.length || spent > budget) {
    feedback.textContent = selected.length ? 'That selection is over budget.' : 'Select an adaptation or Hold.';
    return;
  }
  const fields = new FormData(form);
  const investments = selected.filter(key => key !== 'hold');
  draft = {
    contract: form.dataset.contract,
    action: investments.length ? 'invest' : 'hold',
    investments,
    problem: fields.get('problem'),
    benefit: fields.get('benefit'),
    cost: fields.get('cost'),
    alternatives: [{action: fields.get('alternative'), reason: fields.get('reason')}],
    prediction: {metric: fields.get('metric'), direction: fields.get('direction')}
  };
  const alternate = form.elements.alternative.selectedOptions[0].text;
  const target = form.elements.metric.selectedOptions[0].text;
  const direction = form.elements.direction.selectedOptions[0].text;
  const summary = document.querySelector('#review');
  const effects = traits.filter(trait => trait.checked)
    .map(trait => trait.labels[0].querySelector('.impact').textContent).join(' · ');
  summary.replaceChildren();
  for (const [label, value] of [
    ['Selected traits', document.querySelector('#selection').textContent],
    ['Effects for the slugs', effects],
    ['What you noticed', draft.problem], ['Expected benefit', draft.benefit],
    ['Possible downside', draft.cost], ['Alternative', alternate + ' — ' + fields.get('reason')],
    ['Prediction by year ' + form.dataset.target, target + ' · ' + direction]
  ]) {
    const term = document.createElement('dt');
    const description = document.createElement('dd');
    term.textContent = label;
    description.textContent = value;
    summary.append(term, description);
  }
  feedback.textContent = '';
  edit.hidden = true;
  review.hidden = false;
  document.querySelector('#review-title').focus();
});
document.querySelector('#edit').addEventListener('click', () => {
  review.hidden = true;
  edit.hidden = false;
  feedback.textContent = '';
  traits[0].focus();
});
confirm.addEventListener('click', async () => {
  if (confirm.disabled) return;
  confirm.disabled = true;
  document.querySelector('#edit').disabled = true;
  try {
    const result = await fetch(location.pathname, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({tick: Number(form.dataset.tick), choice: draft})
    });
    if (result.ok || result.status === 409) {
      location.reload();
      return;
    }
    feedback.textContent = (await result.json()).error;
  } catch {
    feedback.textContent = 'Could not confirm the decision. Check that the local session is still running.';
  }
  confirm.disabled = false;
  document.querySelector('#edit').disabled = false;
});
"""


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
.path li p,.impact{margin:.4rem 0 0}.path li p,.impact{color:var(--muted)}.impact{display:block}
.traits{margin:0 0 1.2rem}.points{float:right;margin-left:8px}
#decision .traits li{padding:0}#decision .traits label{display:flex;gap:8px;align-items:flex-start;padding:12px;cursor:pointer;height:100%}
#decision .traits li:has(:checked){border-color:var(--accent);background:#2b3829}
input[type=checkbox]{accent-color:var(--accent);width:1.1rem;height:1.1rem;flex:none}
#selection{position:sticky;top:0;z-index:1;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:.55rem .75rem}
.trait-text{flex:1;min-width:0}.answers{border:1px solid var(--line);border-radius:8px;margin:1rem 0;padding:12px;min-width:0}
.answers label{display:grid;gap:4px;margin-bottom:.65rem}.answers legend{padding:0 .5rem;color:var(--accent);font-weight:bold}
textarea,select{width:100%;font:inherit;color:var(--ink);background:var(--bg);border:1px solid #65796c;border-radius:6px;padding:.5rem}textarea{resize:vertical}
button{font:inherit;font-weight:700;border:1px solid var(--accent);border-radius:6px;background:var(--accent);color:var(--bg);padding:.55rem .85rem;cursor:pointer}
button.secondary{background:transparent;color:var(--ink);border-color:var(--line)}button:disabled{opacity:.65;cursor:wait}
.actions{display:flex;gap:8px;flex-wrap:wrap}dt{font-weight:bold}dd{margin:0 0 .8rem;overflow-wrap:anywhere}
#feedback{color:#ffb4a2}
"""


def render_briefing(observation, *, interactive=False):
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
    decide_link = '<a href="#decide">Make a decision</a>' if interactive else ""
    form = _decision_form(observation) if interactive else ""
    cards = ("" if interactive else
             f'<p>You have {observation["remaining_budget"]} points this decision.</p>' + _cards(observation["choices"]))
    script = f"<script>{DECISION_SCRIPT}</script>" if interactive else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lantern slug briefing · EVOLVE</title><style>{STYLE}</style></head><body><main>
<header>
  <p class="eyebrow">Decision {decision} · Year {year}</p>
  <h1>Lantern slug briefing</h1>
  <p><strong>{slugs} slugs alive</strong> · {natives} of {len(c.NATIVES)} native species present</p>
  <nav aria-label="Briefing sections">{decide_link}<a href="#web">Food web</a><a href="#stats">How traits work</a></nav>
</header>
{form}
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
  {cards}
  <h3>Inheritance so far</h3>
  {_inheritance(observation["acquisitions"], observation["choices"])}
</section>
</main>{script}</body></html>"""
