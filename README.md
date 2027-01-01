# Woodland Lab

A pixel-art evolution sandbox where players, algorithms, and AI compete to help an introduced species find its niche in a changing fantasy woodland.

Can a directed trait help a newcomer establish sooner than natural selection alone while the rest of the woodland continues to evolve? Introduce the same founders into copies of a seeded world. Compare a player or policy intervention with a passive population that inherits and mutates naturally. A separate native-only arm measures how much the introduction changed the original ecosystem.

## Install and play

Use Python 3.11 or newer. In Windows PowerShell, from the repository root:

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e ".[test]"
& $py -m pytest -q
& $py -m woodland menu
```

Open the **Woodland Lab** desktop shortcut and choose **Start sandbox** or press **Enter**. The 80×56 woodland starts paused and fits the map at normal zoom. Use **Play**, **Step**, and **Speed** to watch the ecosystem at your pace. Scroll over the map to zoom, drag with the right mouse button to pan, and use **Fit map** to return to the overview.

Click any organism or a species in the sidebar. The panel shows its behavior, health and energy, and the applicable inherited traits. **+** and **−** make a small adjustment to the selected individual or all living members of the species. Use **Digestion** to tune which foods give an animal more energy. Hover a control to see its biological effect. The **Population** and **Food web** tabs display the recent census and feeds recorded during play. Sandbox edits take effect immediately, and descendants can inherit them and still mutate.

**Watch classic woodland** on the main menu opens the original 160×112 spectator with rewind. It continues simulating as you watch and keeps up to four simulated years in memory. The sections below describe that spectator. Existing research protocols remain available in their own workflows.

Counts below are the classic spectator's starting populations. Births, deaths, and food determine what happens afterward. Power is the integer setting for each species' ability, in hundredths of the engine's unit. The roster lives in [woodland/config.py](woodland/config.py).

| Species | Start | Ability | Power |
| --- | ---: | --- | ---: |
| Wild grass | 100 | Rapid regrowth | 130 |
| Thornbush | 40–50 | Defensive thorns | 5 |
| Glowcap | 100 | Litter decomposition | 110 |
| Slime | 50 | Regeneration | 5 |
| Horned boar | 20–25 | Defensive horns | 14 |
| Armored beetle | 25–35 | Armored shell | 35 |
| Basilisk | 8–12 | Ambush venom | 12 |
| Direwolf | 15–20 | Pack support | 32 |
| Drake | 5–10 | Heat attack | 29 |

### Watch the woodland

- **Rewind / J** and **Fast forward / L** play the recorded frames in either direction. Press again for higher speed. **K** pauses, **Space** plays forward or pauses, and **←/→** step one frame. Click or drag on the timeline to seek.
- Scroll to zoom, drag to pan, and use **Fit map / Home** for the overview. **Map key / M** toggles the terrain legend. Click an animal to inspect it, press **F** to follow it, or use **N** to find a newcomer. **Tab** toggles the inspector.
- Click a biome in the **Map key** for its current animal census and food patches by count and biomass. Browse **Births**, **Hunts**, and **Deaths**, then click an event to pause playback and center its location. Hunts include recorded pursuits and strikes. Older recordings show strikes with a recoverable location and use the first saved frame at or after an event when the exact tick is unavailable.
- The **Species key** shows each species with its sprite and identifying color. Click a species there or in a census to highlight it on the map and enlarge it at map-fit zoom. Click a highlighted animal to follow that individual. Its map label and inspector show its current activity and biome as it moves. Click **Follow** in the inspector or press **F** to toggle following. **Status bars** toggles the markers above organisms.
- Slime and Lantern slug can enter the river in new spectator runs. They swim more slowly than they travel on land and return to shore before breeding. Other species still use the shallow crossings.
- While following an animal, footprints show its route over the last 48 saved frames. Blue diamonds mark biome changes, amber dots name meals, and coral triangles mark hunts and strikes. Click a marker or its entry under **Recent trail** to replay the moment with the same animal in focus.
- The heart marks animal health or plant vitality in the species color. The meat icon marks animal hunger in the exact inverse RGB color. Wolves intercept fleeing prey, basilisks ambush from cover, and drakes stalk and lunge. Adult drakes seek space from rivals before breeding. Boar bolt from approaching predators, and beetles can burrow and feed on fungi in dense litter. The inspector names the animal's current action and target. Use the **Targets** overlay to see where it is headed or what it is tracking.
- Press **Tab** to see the native food-web census. Grass and thornbush are producers. Glowcap feeds on litter, and slime, boar, and beetles feed on plants, fungi, or litter according to their diets. Basilisks, direwolves, and drakes gain energy from prey and need a recent kill to reproduce.
- The map passes through dawn, daylight, dusk, and night. Select an animal to see its current objective, fatigue, activity rhythm, and recent memories. The **Sense**, **Targets**, **Memory**, **Shelter**, and **Group** overlays show what the selected animal can detect, where it is headed, and what it remembers.

### Separate research tools

The [directed evolution pilot](RESEARCH.md) runs five matched arms with the desktop closed. It records inherited decisions, founder replacement, native prosperity and drought recovery separately.

The [Pass 5B follow-up](RESEARCH_5B.md) tracks which purchases reach descendants and compares Adaptive Ecologist with the original policies and an exact-spend random control.

The [Pass 5C effectiveness study](RESEARCH_5C.md) isolates individual inherited traits and measures their effects against matched passive introductions.

The [Pass 5D study](RESEARCH_5D.md) compares an evidence-informed adaptive controller with the frozen original policies and an exact-spend random control.

The [Pass 6A participant interface](RESEARCH_6A.md) opens a separate terminal experiment for human decisions, offline model testing, and matched controls.

The [Pass 6B workflow](RESEARCH_6B.md) lets you review the food web and confirm adaptations in a local browser with `--browser` or use the terminal. Model completion is a separate step that defaults to the offline mock.

Strategy development uses a local Python file such as [woodland/policy_example.py](woodland/policy_example.py) and explicitly invoked CLI experiments. The desktop start screen runs the native model directly.

```powershell
& $py -m woodland experiment --regional --headless --seed 5 --interval 1 --decisions 2 --out runs/observation-demo
& $py -m woodland replay runs/observation-demo/observation
```

The `food_web_burrows` regional preset uses the active hunting and refuge rules. See the [100-year native trials](BUILD_STATUS.md#burrow-refuges-and-year-100-results) for prosperity, extinction, and predator abundance.

The desktop uses the Pass 4B `woodland_behavior` preset. To record a native run or test its behavioral investments offline:

```powershell
& $py -m woodland run --seed 5 --ecology woodland_behavior --years 3 --out runs/behavior-demo
& $py -m woodland replay runs/behavior-demo
& $py -m woodland compare --regional --behavioral --seeds 5 --strategies passive,python --policy woodland/policy_example.py --interval 1 --decisions 1 --out runs/behavior-policy-smoke
```

See [BEHAVIOR.md](BEHAVIOR.md) for mechanics, settings, and the difference between a behavioral cycle and the simulation calendar.

Regional recordings store every simulation tick. Playback interpolates animal positions between the current and next samples in either direction. The regional backdrop and zoomed view are cached to reduce rendering hitches. Older recordings play at their saved sampling interval. Ranked comparisons and prior tournament recordings retain their original terrain and protocol. Development modes remain available through the CLI:

```powershell
& $py -m woodland sandbox --seed 42 --interval 1 --out runs/studio
& $py -m woodland play --seed 42 --interval 1 --out runs/human
& $py -m woodland comparison runs/compare
```

### Sandbox tools

Press **E** or **F2** and enter commands in the sandbox panel. Press **S** to save and **T** to advance to the next intervention. The sandbox journals edits and saves a checkpoint when closed. It can reload a checkpoint from the CLI or the `load path/to/sandbox.json` command.

| Example | Effect |
| --- | --- |
| `new 42` or `new` | Create a selected or fresh seeded world |
| `spawn boar 12` or `spawn boar 12 4 6` | Spawn a group globally or near a cell |
| `introduce 24` | Begin an invasion schedule |
| `drought`, `rainfall`, `snowfall`, `wind_east`, `natural` | Override weather for one season's worth of ticks or return to natural weather |
| `vegetation 1.4`, `detritus 0.6`, `moisture 1.2` | Scale existing resources |
| `gene speed 1.2`, `remove` | Edit or remove the selected organism |
| `inspect 301` | Look up an organism by its recorded ID |

The **Invasion programs** sidebar lets you switch controllers during a live run. Choose **Field Ecologist** to pick a trait or Hold, type a reason, and predict the outcome. Choose any other program and click **Run program** at the intervention prompt to let it decide. A selected trait can reach up to three eligible newborns during that interval.

| Program | What drives the choice | CLI strategy |
| --- | --- | --- |
| Field Ecologist | Your choice and prediction | `human` |
| Natural Selection | Hold and let evolution proceed | `passive` |
| Wild Card | A seeded draw from legal choices | `random` |
| Habitat Scout | Dry weather, dehydration, and low glowcap biomass | `heuristic` |
| Forage Planner | Scarce fungi or frequent starvation | `foraging` |
| Winter Warden | Frequent snowfall | `seasonal` |
| Model Proxy | A synthetic model response, entirely offline | `mock` |

For decisions closer together, add `--interval 1` to play. Use Field Ecologist throughout a human benchmark arm and match its seed, interval, and decision count:

```powershell
& $py -m woodland play --seed 42 --interval 1 --out runs/quick-play
& $py -m woodland compare --seeds 42 --interval 1 --strategies human,passive,heuristic,mock --human-run runs/quick-play/human --out runs/quick-compare
```

Change speed from the toolbar. A replay supports stepping backward and scrubbing the timeline. A live experiment shows each interval beside the matched passive population. Press **Esc** to save the current recording and close the viewer.

## Record, replay, and compare

```powershell
& $py -m woodland run --seed 42 --years 10 --out runs/demo
& $py -m woodland replay runs/demo
& $py -m woodland verify runs/demo
& $py -m woodland compare --seeds 42,43,44 --strategies passive,random,heuristic,mock --preset smoke --counterfactual 1 --out runs/compare
& $py -m woodland compare --seeds 42 --strategies passive,heuristic --preset standard --out runs/standard
& $py -m woodland comparison runs/compare
```

Use a fresh path for each `--out`. Omit it for an automatically named run under `runs/`. Pass `--screenshot path.png` to `replay` to render the opening frame and exit. A native run can resume from a saved `final.json` using `run --resume runs/demo/final.json --years 5`.

Each run saves `start.json`, `final.json`, `terrain.json`, `yearly.json`, `summary.json`, and compressed JSONL frames and events. The yearly ledger reconciles opening abundance, recruits, deaths, and closing abundance for every species. It reports patch biomass and separates variant frequencies at birth from those among survivors. Unrestricted sandbox sessions keep up to 240 year summaries in memory. Their full frame and event streams remain on disk. The `verify` command reconstructs the run, including sandbox edits, and checks the final state hash. It works offline for model-directed recordings and version 1 snapshots.

Comparisons write per-seed `results.csv` and `ranking.json`. The smoke preset runs three ten-year intervals and is unscored. The standard preset screens a 50-year native warm-up, then allows 20 century decisions on eligible seeds. Its score requires sustained newcomer abundance, population replacement, nine surviving natives, and native abundance within 30% of the matched native-only control. Warm-up failures and compromised controls remain in the results. `--counterfactual 1` evaluates a hold branch from the exact pre-decision state and saves its comparison alongside the intervention arm. See [build evidence](BUILD_STATUS.md) for measured runs and current limitations.

## Simulation and controllers

`woodland/engine.py` advances 48 fixed steps per year without importing the viewer. Terrain, weather, life events, and strategy draws use independent random streams. The Habitat profile uses finite understory forage and moisture, density-dependent recruitment, cover refuges, predator satiation and prey switching. Animals compete for local water and food. Death returns some resources, and offspring inherit bounded numerical traits and directed variants. Learned danger fades within a lifetime.

`woodland/runs.py` owns recording and experiment orchestration. `woodland/policy.py` validates one structured choice per decision. A custom local policy exports `decide(observation)` and can use the same structure as the built-in heuristic. Load trusted code with `--strategies python --policy woodland/policy_example.py`. Policies receive a copy of the decision observation. The engine validates the returned action before applying it.

The `mock` strategy uses synthetic responses with zero API calls. Gemini is optional and explicitly enabled through `--strategies gemini --allow-live`. Create a local `.env` file with one `NAME=value` line each for `GEMINI_API_KEY` and `GEMINI_MODEL`. Git ignores `.env` and local variants. **Never commit API keys.** Replay and verification use saved data. A live run records reported token usage and leaves billed cost unknown. To calculate a separate estimate, supply `--rates path.json` with `{"date":"YYYY-MM-DD","models":{"your-model-id":{"input":0.0,"output":0.0}}}` using USD per million tokens from the applicable public rate. The zero values shown are schema examples. The adapter uses Google's [generateContent endpoint](https://aistudio.google.com/api-reference/generate-content).

Gemini can also run in the desktop experiment via `experiment --controller gemini --allow-live`. The renderer continues while waiting for the selected local Python or model strategy. The comparison viewer shows newcomer history, matched snapshot previews, validation outcomes, biodiversity, prediction accuracy and recorded costs where available.

## Native-only calibration

The `woodland_pursuit` research profile tests energetically paced hunting against the Field, Behavior, and Nutrition controls. It uses the same desktop artwork in recordings and adds pursuit and predator-energy measurements to headless calibration. See the [Pass 4C diagnostics](CALIBRATION.md#pass-4c-predator-energy-and-pursuit).

Use `woodland_search` as the behavioral control for the opt-in `woodland_diets` experiment. Calibration reports separate edible material from energy gained and show species-level digestion across years. See the [matched diet pilot](CALIBRATION.md#flexible-diet-pilot).

For coevolution, use an offline regional experiment. The opening policy choice can introduce an animal, Amberleaf, or Sporecap. The recording includes the chosen policy arm, the same newcomer left to natural selection, and a native-only reference. Open the observation replay to inspect food choices and seed transport. Strategies remain in their local Python files.

```powershell
& $py -m woodland experiment --regional --headless --food-web --seed 947 --scenario drought --controller python --policy woodland/policy_example.py --interval 1 --decisions 4 --out runs/coevolution-demo
& $py -m woodland replay runs/coevolution-demo/observation
& $py -m woodland verify runs/coevolution-demo/observation
```

```powershell
& $py -m woodland calibrate --seeds 1,2,3,42 --years 50 --ecologies habitat --jobs 4 --stop-on-loss --out runs/native-calibration
& $py -m woodland calibrate --seeds 1,2,3,42 --years 100 --ecologies habitat --jobs 4 --stop-on-loss --resume --out runs/native-calibration
```

The target is a native woodland that both persists and thrives across 2,000 simulated years. Use `--stop-on-loss` to disqualify all-nine persistence at the first irreversible loss, or `--stop-after-losses 2` to screen for at least eight surviving natives. Full trials evaluate up to the final 50 years for sustained abundance, recruitment, habitat spread, volatility and recovery after drought. Use `--budget-seconds` to pause trials between complete simulated years and `--resume` with the same profile and seeds to continue. See [measured results and continuation commands](CALIBRATION.md).

## Pass 4 programmable strategies

```powershell
& $py -m woodland compare --scenario winter --seeds 42 --interval 2 --decisions 4 --strategies passive,random,expansionist,preservationist,specialist,adaptive,python --policy woodland/policy_example.py --counterfactual 2 --out runs/pass4-winter
& $py -m woodland verify runs/pass4-winter/42/python
```

Choose `temperate`, `drought`, `winter`, or `scarcity` with `--scenario`. Use the same seeds, intervals and decisions when comparing conditions. The drought and winter scenarios repeat two years of seasonal stress followed by two years of ordinary weather. Scarcity reduces the understory carrying capacity during the two stress years. Each strategy and the native-only reference get the same scenario and weather, and the newcomer arms start from the same population. A saved, eligible native calibration checkpoint can replace the normal warm-up with `--native-checkpoint`.

For a short comparison on the current fixed-weather spectator map, use:

```powershell
& $py -m woodland compare --regional --seeds 5,18,103 --interval 1 --decisions 2 --strategies passive,expansionist,adaptive,ecologist --out runs/regional-strategy-pilot
```

Each arm starts with the same 14 Lantern slugs on a given seed. This isolates adaptation choices from species selection. The native-only arm measures ecosystem impact. The results CSV and decision logs are available outside the game, and a recording opened with `woodland replay` keeps its controller anonymous in the viewer.

The available built-ins are `passive`, `random`, `expansionist`, `preservationist`, `specialist`, `generalist`, `opportunist`, `minimalist`, `ecologist`, and `adaptive`. Use a trusted Python file with `--strategies python --policy FILE` to write your own strategy. Every program receives the same versioned observation, four points per decision, and the same legal choices with costs and trade-offs. For example, a policy can return this when all three named investments are available at their starting costs.

```python
def decide(observation):
    names = ["cautious", "sense", "camouflage"]
    choices = observation["choices"]
    if all(name in choices for name in names) and sum(choices[name]["cost"] for name in names) <= observation["evolutionary_budget"]:
        return {
            "action": "invest",
            "investments": names,
            "justification": "Improve threat detection and reduce exposure to predators.",
            "prediction": {"metric": "population", "direction": "up"},
        }
    return {"action": "hold", "justification": "Retain the current portfolio.",
            "prediction": {"metric": "population", "direction": "same"}}
```

Behavior switches apply immediately. Paid physiology and adaptations enter an ordered inheritance queue. Newborns inherit their parent's acquired upgrades and express the next queued purchase, if any. Repeated physiology purchases cost more. Compatible adaptations stack, and armor conflicts with light frame. Points refresh at each decision and unused points expire. The runner records spending and how many living newcomers express the newly purchased upgrades at interval end.

Pass 4 comparisons are offline and unscored. The results report mean and final newcomer abundance, recruitment and deaths, inherited upgrade adoption, stacked adaptations, and native disturbance against the matched native-only reference. `--counterfactual N` forks decision N from the same pre-decision state and runs a Hold interval for comparison. Ordinary comparisons without `--scenario` keep the earlier protocol.

### Open a tournament report

Put completed comparisons for all four scenarios under the same results folder. Use matching seeds, strategies and decision schedules, with 20 rounds by default. Then run:

```powershell
& $py -m woodland tournament-report runs/pass4-tournament-20 --held-out 103,104
Start-Process runs/pass4-tournament-20/report.html
```

The standalone report has separate growth, survival and native-impact standings and brackets. Filter the standings by all seeds, an individual seed, or the held-out seeds designated at export. Open a named strategy to view its exact decision justifications, investments, outcomes, and desktop replay command for a selected seed. Bracket matches compare aggregate scores on the same settings and advance tied strategies together. Use `--rounds` to open a shorter batch.

Use the report’s replay command to watch a selected recording. The viewer keeps the strategy identity and decisions in the offline report.

## License

The code and original Woodland Lab sprites are [MIT licensed](LICENSE). The bundled Kenney artwork is CC0. See [art sources and atlas configuration](ASSETS.md).

Suggested GitHub topics · `simulation`, `evolution`, `artificial-life`, `llm-agents`, `benchmarking`, `python`, `pygame`.
