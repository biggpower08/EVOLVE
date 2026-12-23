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

The menu opens Sandbox, Human Experiment, Automated Experiment, Strategy Comparison, Saved Replays and Settings. New runs generate a fresh 80×56 woodland by default. Use the displayed seed with `--seed` to revisit the same world. Experiments warm up the native ecosystem before introducing newcomers. In Sandbox, you choose when to introduce them and can edit the woodland at any time.

## Desktop modes

```powershell
& $py -m woodland sandbox --seed 42 --interval 1 --out runs/studio
& $py -m woodland sandbox --resume runs/studio/sandbox.json --out runs/studio-resumed
& $py -m woodland play --seed 42 --interval 1 --out runs/human
& $py -m woodland experiment --seed 42 --controller seasonal --interval 1 --out runs/warden
& $py -m woodland experiment --seed 42 --controller python --policy woodland/policy_example.py --interval 1
& $py -m woodland comparison runs/compare
& $py -m woodland replay runs/demo
```

Before launching, the menu lets you set the seed, starting population, intervention interval, decision count and newborn budget. The duration is the interval multiplied by the decision count. Sandbox and interactive experiments are unscored. Ranked comparisons use the standard locked protocol.

In new experiments, the opening choice selects the introduced species before it enters the woodland. **Human Experiment** offers a choice among meadow hare (grass clearings), bramble boar (thorn thickets) and lantern slug (fungi and litter under canopy). **Automated Experiment** gives the same choices and observed food availability to the selected controller. Trusted Python policies receive `phase="choose_species"` for this opening decision. The matched passive arm gets the same founders, and the recording saves the choice and its justification. Founders enter near their food and cover, seek shelter when their needs are met, and rest to conserve energy.

In PowerShell, run the same experiment without a window using `& $py -m woodland experiment --headless --controller mock --interval 1`. This uses a synthetic model response. Ranked comparisons and prior tournament replays use their original fixed-founder protocol.

Scroll to zoom toward the cursor, drag to pan and press **Home** to fit the world. Click organisms to inspect them. Click again to cycle overlapping individuals. Click a census row for species statistics and press **V** to highlight that species on the map. **Tab** collapses the inspector and sidebar, and **G** toggles the population graph under the map. **F** follows the selected organism, **N** locates a newcomer, **Shift+N** toggles newcomer markers, **I** opens or closes inspection, and **O** cycles optional ecology overlays, including Sense and Targets. **Space** pauses, **Right** steps, **H** hides the interface, and **F11** toggles fullscreen.

Organism details include health, energy and water bars, genetic attributes compared with founder values, inherited variant markings, reproductive state and current behavior when recorded. Select an organism or a census row to plot that species. Species details use the latest complete year at the displayed tick. In older recordings, fields such as destination, mutation provenance and age at death may be unavailable. Older 40×28 worlds retain their original dimensions and rules.

### Sandbox tools

Press **E** or **F2** and enter commands in the sandbox panel. Press **S** to save and **T** to advance to the next intervention. The sandbox journals edits and saves a checkpoint when closed. It can reload a checkpoint from the menu, CLI or the `load path/to/sandbox.json` command.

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

In the game, choose **Strategy Library** from the main menu or open a specific tournament with:

```powershell
& $py -m woodland strategy-library runs/pass4-tournament-20
```

Pick a condition, strategy and seed. Click a decision number to inspect its justification. Click the **year beneath it** to start playback there. **Watch full run** plays from the beginning, and **Inspect this decision** opens paused at the selected round. A progress indicator shows the first time detailed frames are prepared. The completed 20-year tournament has a detailed replay reconstructed at every simulation tick from its saved decisions. Use **Space** to play or pause, **←/→** to step, and **PgUp/PgDn** to jump between decisions. Click an animal to see its behavior and target, then press **F** to follow it. **Esc** returns to the library. For recordings longer than 20 years, the full run uses its saved viewpoint frames and the selected-round replay reconstructs up to 1,200 frames across that interval.

Replay controls below the map jump between decisions, fit the whole map, or return to the library. **Next newcomer** cycles through living newcomers and zooms in to follow each one. The selected animal has a name and an activity label directly on the map.

## License

The code and original Woodland Lab sprites are [MIT licensed](LICENSE). The bundled Kenney artwork is CC0. See [art sources and atlas configuration](ASSETS.md).

Suggested GitHub topics · `simulation`, `evolution`, `artificial-life`, `llm-agents`, `benchmarking`, `python`, `pygame`.
