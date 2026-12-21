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
& $py -m woodland play --preset smoke --out runs/play
```

The sandbox generates a fresh woodland each launch, simulates a short native warm-up, and introduces 24 newcomers. Use the seed displayed at the top right with `--seed` to revisit the same world. The resizable map changes color and foliage with the seasons. Click creatures and patches to inspect them, or select a census row to chart its population. Gold outlines mark selected organisms and amber outlines mark trait carriers.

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

Press **Space** to pause or resume and **Right** to step. Change speed with the bottom button. A replay also supports stepping backward and scrubbing the timeline. The live trial shows each interval's change beside the result from the matched passive population. Press **Esc** to save the current recording and close the viewer.

## Record, replay, and compare

```powershell
& $py -m woodland run --seed 42 --years 10 --out runs/demo
& $py -m woodland replay runs/demo
& $py -m woodland verify runs/demo
& $py -m woodland compare --seeds 42,43,44 --strategies passive,random,heuristic,mock --preset smoke --counterfactual 1 --out runs/compare
& $py -m woodland compare --seeds 42 --strategies passive,heuristic --preset standard --out runs/standard
```

Use a fresh path for each `--out`. Omit it for an automatically named run under `runs/`. Pass `--screenshot path.png` to `replay` to render the opening frame and exit. A native run can resume from a saved `final.json` using `run --resume runs/demo/final.json --years 5`.

Each run saves `start.json`, `final.json`, `terrain.json`, `yearly.json`, `summary.json`, and compressed JSONL frames and events. The yearly ledger reconciles opening abundance, recruits, deaths, and closing abundance for every species. It reports patch biomass and separates variant frequencies at birth from those among survivors. The `verify` command reconstructs a run from its snapshot and recorded decisions and checks the final state hash. It works offline for model-directed recordings.

Comparisons write per-seed `results.csv` and `ranking.json`. The smoke preset runs three ten-year intervals and is unscored. The standard preset screens a 50-year native warm-up, then allows 20 century decisions on eligible seeds. Its score requires sustained newcomer abundance, population replacement, nine surviving natives, and native abundance within 30% of the matched native-only control. Warm-up failures and compromised controls remain in the results. `--counterfactual 1` evaluates a hold branch from the exact pre-decision state and saves its comparison alongside the intervention arm. See [build evidence](BUILD_STATUS.md) for measured runs and current limitations.

## Simulation and controllers

`woodland/engine.py` advances 48 fixed steps per year without importing the viewer. Terrain, weather, life events, and strategy draws use independent random streams. Rain and drought change moisture and hydration, snow slows movement, and wind shifts fungal recruitment. Plant and fungal patches compete for suitable habitat. Animals prioritize nearby danger, water, food, and reproduction. Death adds detritus. Offspring inherit bounded numerical traits and any directed variant. Learned danger fades within a lifetime.

`woodland/runs.py` owns recording and experiment orchestration. `woodland/policy.py` validates one structured choice per decision. A custom local policy exports `decide(observation)` and can use the same structure as the built-in heuristic. Load trusted code with `--strategies python --policy woodland/policy_example.py`. Policies receive a copy of the decision observation. The engine validates the returned action before applying it.

The `mock` strategy uses synthetic responses with zero API calls. Gemini is optional and explicitly enabled through `--strategies gemini --allow-live`. Create a local `.env` file with one `NAME=value` line each for `GEMINI_API_KEY` and `GEMINI_MODEL`. Git ignores `.env` and local variants. **Never commit API keys.** Replay and verification use saved data. A live run records reported token usage and leaves billed cost unknown. To calculate a separate estimate, supply `--rates path.json` with `{"date":"YYYY-MM-DD","models":{"your-model-id":{"input":0.0,"output":0.0}}}` using USD per million tokens from the applicable public rate. The zero values shown are schema examples. The adapter uses Google's [generateContent endpoint](https://aistudio.google.com/api-reference/generate-content).

## License

The code is [MIT licensed](LICENSE). The current pixel art is drawn from original terrain and sprite patterns in the viewer. Any third-party artwork added later retains its own license and attribution.

Suggested GitHub topics · `simulation`, `evolution`, `artificial-life`, `llm-agents`, `benchmarking`, `python`, `pygame`.
