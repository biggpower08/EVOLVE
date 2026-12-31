# Pass 5D · Empirically informed adaptive evolution

The Empirical Ecologist uses the four matched singleton effects from [Pass 5C](RESEARCH_5C.md) as weak priors. The tracked evidence consists of seed-level recruitment and native-prosperity contrasts plus the measured light-frame drought interaction. All measurements came from the frozen [Pass 5C commit](https://github.com/biggpower08/EVOLVE/tree/c0015844c7087c28ffc79190352a8f0d861aa940). The engine, reproductive rules, inheritance and desktop stay outside this experiment.

## Decision and learning protocol

1. Observe at least one full year. Use slug replacement, causes of death, realized food energy and reserve changes, native population changes, competing native feeding, and recent moisture conditions to identify the main pressure.
2. Check the legal inherited menu. Combine the shrunk empirical effects and their variation with bounded mechanism-based adjustments. Defense forecasts use prior predation pressure as a rough context match. Dietary forecasts use quarterly local samples of fruit within four tiles or carrion within two tiles, with an unobstructed land route. These samples represent potential access independently of digestion. They omit indirect and swimming routes. Native consumption moderates the estimate of usable headroom. Realized intake is tracked separately. The drought penalty for light frame uses the 5C interaction and current hydration and weather risk.
3. Score expected slug recruitment and native prosperity separately before choosing. A purchase may accept a modest slug cost when the annual census and net replacement provide a margin and the native forecast is positive. A native cost faces a separate ceiling. Rank eligible actions with an uncertainty penalty and compare them with holding. Untested actions or repeat doses remain visible as alternatives without isolated evidence.
4. Buy at most one trait per decision. Before another purchase, allow at least two years and observe an expressed trait in at least 35% of surviving slugs. Use the subsequent changes in recruitment, annual native replacement and energy to make a small capped correction for that intervention family. The evaluation still measures native prosperity separately. The online correction is a within-world before/after observation. It cannot separate the adaptation from succession, age structure or other concurrent changes, and it uses no future or control-arm data. A slow or failed acquisition can leave the controller holding through the rest of the decision phase.

The JSON decision history records signals, the suspected bottleneck, every affordable trait considered, forecast components and uncertainty, the hold reference, and the purchase or hold. Probe history records expression and exposure by year, realized outcomes and revisions. Existing replay format applies the recorded purchase decisions without depending on the learning implementation.

## Matched study design

Freeze the controller on the previous development seed **211**. Evaluate new seeds **5711, 5743 and 5779** without tuning after observing them. Each gets native-only, passive, 5A Random, Expansionist, 5B Adaptive Ecologist, Empirical Ecologist and Exact-spend Random. Introduction arms share one founder checkpoint. The native-only arm uses the matching native state before introduction. All active policies have five annual opportunities with up to four points each. Exact-spend Random samples a legal portfolio at each realized Empirical Ecologist spend. Match schedules exactly for the primary spend-controlled contrast and report any excluded seed.

Run ten native warm-up years, then five years with decisions and seven with no new decisions. The twelve-year comparison extends 5B's nine-year horizon and lengthens the withdrawal window by two years. The small cohort runs in ambient conditions. Actual drought response of the new policy remains open, and the 5C disturbance evidence is used only as preliminary input. Report each paired difference, separate ecological endpoints and descriptive 95% seed-bootstrap intervals. Treat the three seeds as case studies.

```powershell
python -m woodland.research_empirical --cohort development --archive runs/pass5a-development --out runs/pass5d-dev
python -m woodland.research_empirical --cohort evaluation --jobs 3 --out runs/pass5d-evaluation
```

The archived development checkout runs the new policy and its exact-spend control. The evaluation runs all seven arms and saves checkpoints, purchase and outcome logs, and paired comparisons. Zero live AI calls.
