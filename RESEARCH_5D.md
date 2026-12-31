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

## Development check

On seed 211, the empirical policy spent `[0, 2, 0, 0, 0]`. It bought fruit digestion at year 11, then held until year 14, when 37.7% of surviving slugs carried the purchase. The observed turnover and realized intake fell relative to the pre-purchase year. The food-switch recruitment correction reached its lower bound. The native annual-replacement correction moved up. The controller held again because no alternative cleared the joint margin. Exact-spend Random independently drew the same single purchase. Both arms reproduced identical final states, giving a useful equality check and no policy contrast on this seed. They ended with nine thriving natives and 100 slug births against 111 deaths during withdrawal.

## Held-out results

All nine natives and every introduced lineage persisted in all applicable arms. No introduction arm achieved replacement over the seven years without new decisions. Each table cell shows **native species thriving** and, where applicable, **slug births/deaths after decisions stopped**.

| Arm | 5711 | 5743 | 5779 |
| --- | ---: | ---: | ---: |
| Native-only | 8 | 9 | 9 |
| Passive | 9 · 92/109 | 8 · 83/97 | 8 · 68/76 |
| Random | 9 · 101/113 | 9 · 86/89 | 9 · 72/87 |
| Expansionist | 8 · 85/113 | 8 · 83/99 | 8 · 86/93 |
| Pass 5B Adaptive Ecologist | 9 · 98/120 | 8 · 77/92 | 8 · 68/74 |
| Empirical Ecologist | 8 · 99/117 | 9 · 81/92 | 8 · 68/76 |
| Exact-spend Random | 8 · 99/117 | 8 · 79/94 | 8 · 68/76 |

| Empirical minus control | Mean difference in natives thriving [95% interval] | Mean difference in net slug recruits [95% interval] |
| --- | ---: | ---: |
| Native-only | −0.33 [−1, 0] | — |
| Passive | 0.00 [−1, +1] | +0.67 [−1, +3] |
| Random | −0.67 [−1, 0] | −2.33 [−8, +7] |
| Expansionist | +0.33 [0, +1] | +4.67 [−1, +10] |
| Pass 5B Adaptive Ecologist | 0.00 [−1, +1] | +2.00 [−2, +4] |
| Exact-spend Random | +0.33 [0, +1] | +1.33 [0, +4] |

All three equal-spend schedules matched. On 5711, both policies drew fruit digestion in the same year. Both held throughout 5779, reproducing passive exactly. Only 5743 gives a distinct-action comparison at equal spend. There, fruit digestion left one more thriving native species, three more slugs at the final census, and four more net recruits than the random night-vision purchase. Its mean glowcap biomass was 4.95 units lower and total patch growth was 76.81 units lower. The outcomes establish a tradeoff on that seed. They leave a consistent policy advantage unverified. The reported intervals resample the three seeds, with zero differences retained for identical runs.

### Did the controller observe and revise?

On 5711 and 5743, it spent two points at year 11 on fruit digestion. It saw reachable fruit in 32.7% and 27.9% of local slug samples and had large first-year positive turnover of 32 and 31 net recruits. The predicted native benefits were +0.85 and +0.82 thriving species, with near-neutral slug forecasts. Compared with passive, 5711 had one fewer thriving native species across the full study and one fewer net slug recruit in withdrawal. Seed 5743 had one more thriving native species and three more net slug recruits. Both cohorts reached full carrier exposure by year 22.

The seed-specific food-switch recruitment correction reached its lower bound on both runs. At the year-14 review, 40.3% and 38.7% of slugs expressed the purchase, respectively. Realized intake per continuing slug-tick had fallen by about 0.010 energy units relative to before purchase. The native correction moved up on 5711 and down on 5743 using the annual replacement proxy. Neither controller bought a second trait. The observation gate and live corrections fired as designed. The rapid founding boom followed by ordinary density and age changes makes the one-year starting reference optimistic. The within-world corrections cannot attribute that decline to the purchase.

The measured niche shift was real on both seeds. Across the full horizon, the empirical arm added 7.44 and 7.24 material units of fruit and reduced fungal consumption relative to passive. Recorded native meals from slugs rose from 47 to 85 on 5711 and moved from 49 to 48 on 5743. A larger prey contribution on 5711 coexisted with fewer thriving natives and poor slug replacement. The alternative food was realized, but it did not establish a sustainable niche in this cohort.

**Disposition.** Keep the policy experimental. A future evaluation should test a multi-year or age-matched reference before treating early introduction growth as ecological headroom. It should separate genuine loss of intake from the normal transition out of the founding boom. Only one alternative purchase differed at equal spend, and this ambient study does not validate disturbance decisions. The seven-year withdrawal tests independence from new decisions while previous purchases continue to propagate. No subsequent optimization started.

**Verification.** All 95 tests passed. The 16 held-out and four development replay segments reproduced saved state hashes. The matched-start, budget, inheritance-gate and decision-regeneration audit passed on all three held-out seeds. Two older representative replays also verified.
