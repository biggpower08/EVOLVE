# Directed evolution research pilot

## Protocol 5A v1

The question is whether inherited interventions help a newcomer persist and replace itself while improving whole-woodland outcomes relative to passive introduction and native-only succession. Abundance has no status as an integration score. An extinct newcomer has failed to integrate, regardless of prior abundance. The pilot is sized to verify the experiment and expose tradeoffs.

The ecological baseline is **Longer Wolf Patrol** (`woodland_wolf_patrol`), frozen at [Pass 4F](https://github.com/biggpower08/EVOLVE/commit/84531aa76391e5021c5a89c494bb03d24c2a668a). It performed better than Energy-aware Hunt on the previous matched year-100 prosperity screen. It allows late predator extinction, and repeatable 2,000-year prosperity remains unestablished. Reproduction retains the constraints tested in [Pass 4F](CALIBRATION.md#pass-4f-reproductive-ecology-diagnostic). Population, food, and mortality continue to emerge from the existing rules.

### Timeline and controls

1. Run natives for ten years per seed and save one checkpoint. Retain all predeclared seeds even if a native is absent at introduction, and record initial native populations.
2. Save a second checkpoint after introducing 14 adult Lantern slugs. Every introduction arm loads this same snapshot, including founders, resource fields and RNG state. A separate seeded stream handles founder placement and generation so the ecology's initial streams are matched to the native-only control. Once the two populations diverge, their draw sequences can diverge.
3. Run five arms. Native-only has no slugs, passive holds at every opportunity, Random samples an affordable inherited action or hold, Expansionist prioritizes fertility and efficiency, and Ecologist targets existing carrion and reduced maintenance. Each controller has four decision opportunities, one at the start of each of the first four years after introduction.
4. Stop offering decisions. From the exact same per-arm state, run five ambient years and a matched one-year drought schedule followed by four years of recovery. The existing drought scenario applies dry conditions to the spring and summer quarters of the pulse year. The engine determines the physical and biological consequences. The experimenter applies the pulse identically across arms. Controllers have no access to weather controls.

Development seed is **211**. The evaluation cohort is **5279 and 5303**, selected before inspecting their results. The protocol reserves them for evaluation and retains unsuccessful seeds. The native-only control measures background variation and the passive arm measures the effects of the introduction itself. Controller-minus-passive comparisons estimate the effect of a policy on these matched worlds.

### Inherited intervention interface

Each policy is a Python function `choose(observation, rng)` under [woodland/controllers](woodland/controllers). Its inputs are the current legal choices and prices, queued genome, current census, and recent annual ledger and stocks. It receives a copy of that observation and a seeded controller RNG. The engine's terrain, weather, and life RNGs are outside the interface.

Return the existing decision record with `action`, `justification`, and `prediction`. Use `action: "invest"` with an `investments` list for a purchase, or `action: "hold"` with no list. The runner restricts the existing option catalog to physiology and adaptations and validates each decision before applying it. The four-point budget refreshes each year and cannot roll over. Trait costs include rising prices for repeated physiological investments, incompatibilities, and the engine's existing tradeoffs in upkeep, speed, defense and digestive allocation. The Random policy draws one action per opportunity, while rule-based policies may submit an affordable compatible portfolio under the shared budget.

Purchases append to the introduced lineage's existing genome queue. Each newborn from that lineage acquires at most the next queued investment and inherits prior investments and ordinary variation from its parent. Existing individuals keep their traits. Queued purchases continue to reach descendants after decisions stop. Post-intervention viability in this pilot therefore measures independence from **new decisions**, with prior investments still propagating. There are no direct edits to native organisms, founder energy, resources or rates. The pilot exposes existing traits such as fertility, metabolism, armor, camouflage, fruit digestion and carrion digestion. Lantern slugs cannot evolve into fruit-producing plants.

### Measurements and artifacts

- `pilot.json` preserves results by seed, arm and disturbance condition, with native persistence and prosperity, founder extinction, final and peak abundance, replacement by phase and volatility. The existing native thresholds are applied to the short pilot window using introduction-time abundance and habitat as references. The post-intervention founder replacement flag requires persistence, births and at least as many births as deaths over five years. It is a diagnostic for that window.
- Every segment has deterministic start and final checkpoints, an annual ledger and compressed events. The ledger records births, deaths and causes, maturity, occupied tiles, inherited investment prefixes, digestion and biological interactions. It also records consumption by food material and energy, growth, decomposition, seed dispersal, soil and fruit stocks. Feeding and dispersal events can establish realized food-web links. They cannot by themselves establish mutualism or a reduction in competition.
- The disturbance comparison preserves the pulse-end abundance and stock ratios to each arm's own ambient fork. Recovery is the first annual sample at or above 90% of the corresponding ambient value, including zero years if the pulse-end sample meets that threshold. A missing value can mean that the denominator was zero or the arm did not recover in the measured window. Annual samples can miss within-year declines.
- Structured decisions in the events and report retain the original legal options, justification, selection, cost, remaining points and resulting queue. Replay applies the recorded decisions and checks the final hash. Raw output is local research data under ignored `runs/` and is independent of desktop sessions.

### Reproduce

```powershell
python -m woodland.research_pilot --cohort development --seeds 211 --out runs/pass5a-development --verify
python -m woodland.research_pilot --cohort evaluation --seeds 5279 5303 --jobs 2 --out runs/pass5a-evaluation --verify
```

Use a new output directory for each execution. The manifest records the protocol, seed roster, frozen ecology and equal budget. The pilot makes zero live AI calls.

## Pilot results

All nine natives persisted in all 30 seed × arm × condition comparisons. All introduced lineages persisted. Native prosperity varied from six to nine species. The columns below show native thriving counts, then final slug census and post-intervention slug births/deaths. The latter cover the five years after the last decision phase ended. Bold counts mark observed slug replacement in that window.

| Cohort and seed | Arm | Natives thriving, ambient / drought | Final slugs, ambient / drought | Post-intervention slug births/deaths, ambient / drought |
| --- | --- | ---: | ---: | ---: |
| Development 211 | Native-only | 7 / 8 | — | — |
| 211 | Passive | 9 / 9 | 45 / 50 | 66/79 · 64/72 |
| 211 | Random | 8 / 9 | 41 / 44 | 80/89 · 75/81 |
| 211 | Expansionist | 9 / 8 | 55 / 55 | 63/73 · 61/71 |
| 211 | Ecologist | 8 / 8 | 60 / 59 | 61/68 · 63/71 |
| Evaluation 5279 | Native-only | 8 / 8 | — | — |
| 5279 | Passive | 6 / 6 | 42 / 41 | 82/85 · 96/100 |
| 5279 | Random | 8 / 8 | 41 / 42 | **83/82 · 76/74** |
| 5279 | Expansionist | 9 / 9 | 41 / 48 | 80/90 · 75/78 |
| 5279 | Ecologist | 8 / 7 | 31 / 37 | 81/99 · 68/80 |
| Evaluation 5303 | Native-only | 8 / 9 | — | — |
| 5303 | Passive | 8 / 6 | 46 / 55 | 69/81 · 55/58 |
| 5303 | Random | 9 / 8 | 45 / 49 | 61/77 · 68/80 |
| 5303 | Expansionist | 8 / 9 | 49 / 48 | 64/73 · 65/75 |
| 5303 | Ecologist | 9 / 9 | 53 / 48 | 62/69 · 63/75 |

**Replacement and prosperity.** Random on 5279 reached replacement in both conditions. It improved native prosperity by two species versus passive and matched the native-only count. On 5303, Random fell short of replacement in both conditions. Expansionist increased native prosperity on 5279 to nine versus eight in native-only and six in passive. Its slugs still had fewer births than deaths after the decision phase, as did all Expansionist and Ecologist lineages across the cohort. On 5279 after drought, Ecologist left seven thriving natives versus eight in native-only and six in passive. Wolf replacement was 0.77 in that Ecologist arm. The same policy on 5303 retained nine thriving natives in both conditions. The pilot separates these ecological tradeoffs from merely counting more slugs.

**Food web and resources.** Wolves and basilisks consumed slugs in every held-out ambient introduction. On ambient 5279, Ecologist shifted slug consumption from 257.6 to 160.4 material units of fungi relative to passive and from 36.7 to 134.1 units of detritus, adding 29.3 units of carrion. Total recorded patch growth rose from 3,856 to 3,972 material units while total carrion decomposition fell from 176.2 to 159.3. Lower fungal consumption alone cannot establish reduced competition, especially as pressures moved to other resource pools. The development Random arm consumed fruit alongside fungi, detritus and carrion. The measured introductions recorded zero successful seed-dispersal events attributable to slugs. The pilot established realized diet shifts and predation links, with no evidence for a slug–plant mutualism.

**Disturbance.** Annual pulse-end mean land moisture was about 77–78% of ambient and crossed 90% within one year of the pulse in every arm. On 5279, Ecologist crossed the founder resistance threshold later than the other introduction arms. It had 47 slugs versus 54 ambient at pulse end, or 87%, and first reached 90% of its corresponding ambient census two years later. The disturbed native-only 5303 branch scored nine thriving natives versus eight in ambient, illustrating why separate population, resource and recovery measurements matter.

**Verification.** All 60 recorded segments reproduced their saved final hashes. Checks confirmed matching native and founder starts, matching weather within conditions, exact environmental forks, legal budgets and regenerated policy decisions on all three seeds. An independent rerun of the development Random decision phase also reproduced its final state. No controller result across both held-out seeds supported a claim of consistent improvement in both slug replacement and whole-ecosystem prosperity. The experiment stops here.

## Limits on interpretation

The two evaluation seeds are paired case studies. They cannot establish a population-wide integration rate, 2,000-year stability, or general superiority of a controller. The pilot uses one founder species, age profile, introduction time, disturbance schedule and ecological preset. Outcomes can depend on all five. These interventions are passed to newborns as additions from a queue, so a five-year withdrawal tests viability without fresh controller decisions while previously bought changes can still spread.

Lantern slugs let us measure dietary substitution, carrion use, native predation on the newcomer and resource turnover through existing mechanics. We cannot test evolved founder fruit output with this species. A slug that disperses a native plant's seed has created a measurable link, but the link alone shows neither a net benefit to the plant nor reciprocal benefit. Demonstrating mutualism would need a dedicated comparison of both participants' outcomes. Changes in native abundance and resource consumption in this pilot likewise flag possible competition costs without isolating the exact interaction that caused them.
