# Native-only ecological calibration

The default **Habitat** ecology sustained all nine natives through year 2,000 on seed 42. Eight met the prosperity criteria in years 1,951–2,000. The armored beetle passed the abundance, habitat spread, replacement and volatility checks and recovered from one of three drought setbacks, below the required 50%. All nine natives thrived on each of the four unseen seeds at year 500. The 2,000-year result covers one seed.

## Pass 4B behavioral diagnostics

`woodland_behavior` is a distinct 160×112 preset. The tiers, prosperity thresholds and Habitat protocol remain available under their existing configurations. The new preset uses the field roster and the same annual time step count. The cohort below was used for development and does not establish behavior on unseen seeds.

| Seed | Year-10 survivors | Thriving | Wolf final count | Wolf births per death | CPU seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 9 | 9 | 17 | 0.96 | 24.23 |
| 211 | 9 | 8 | 3 | 0.414 | 23.64 |
| 593 | 9 | 8 | 11 | 0.852 | 23.36 |
| 947 | 9 | 8 | 3 | 0.500 | 22.11 |

The matched `woodland_field` controls on seeds 5 and 211 each had nine thriving natives and used 20.94 and 19.38 CPU seconds. In the initial behavior trials both seeds lost wolves. A seed-5 trace recorded 425 exhausted wolf abandonments in four years when hunger suppressed ordinary rest. Allowing short recovery breaks, pursuing a limited last-seen cue, and sharing unused portions of kills improved persistence. In the final cohort the median number of tiles occupied by wolves ranged from 9.5 to 14, down from 20 and 21.5 in the matched controls. Wolf replacement still failed the prosperity threshold on three seeds. Longer-horizon validation remains open.

During the final 10-year cohort, animals slept for 3.32–4.16% of observed animal-ticks. Mean fatigue was 0.349–0.368, and mean charged upkeep was 0.01265–0.01300 energy per animal-tick. Ten-year animal litter use on seeds 5 and 211 was 283.1 and 199.0 resource units, compared with 382.4 and 224.2 in the controls.

A sequential seed-5 profile over four simulated years measured 7.53 CPU seconds in `woodland_field` and 7.20 in `woodland_behavior`. The control logged 286 hunts and 138 kills. The behavior run logged 466 starts, 99 kills, 11 shared feeds, and 223 explicit abandonments, including 12 after loss of contact. These are event totals, since a pursuit can end at the measurement boundary or be interrupted by another need. In the instrumented pilot, local perception and land checks dominated the behavior cost. Route checks now reuse the tile array and avoid repeated world lookups, and prey availability is computed once per species during an animal's scan. The 10-year samples cover different population trajectories and took longer than the matched controls.

In a separate seed-5 diagnostic, the native arm retained all nine species through two drought years and two years after the drought ended. Horned boar rose from 25 to 33 after the dry interval, Glowcap from 191 to 214, and wolves remained at 10. That arm supplies one observed recovery trajectory.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m woodland calibrate --seeds 5,211 --ecologies woodland_field --years 10 --jobs 2 --out runs/4b-control
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_behavior --years 10 --jobs 4 --out runs/4b-behavior
& $py -m woodland compare --regional --behavioral --scenario drought --strategies passive --seeds 5 --interval 1 --decisions 4 --out runs/4b-drought
```

Subsequent headless extensions can use `--resume` with the original seed order and ecology, plus `--budget-seconds` for CPU-bounded checkpoints. The new preset has evidence through year 10. The completed 500- and 2,000-year trials below apply to Habitat.

## Reproduction and sleep follow-up

Headless calibration counts each living animal's eligibility just after upkeep and cooldowns, before water, danger, pursuit, or rest can take priority. `animal_diagnostics` in `calibration.json` gives exact failure sets by species. `repro:before` counts the initial sets, `repro:rest` counts the subset preempted by each rest action, and `repro:reached` counts animals that reached the reproductive decision. `clear` names an empty failure set. `repro:lottery_miss` counts eligible draws that failed density-dependent reproduction. Use the exact sets to tally combinations or marginal failures. For example, `energy+satiety` contributes once to each marginal count and once to their overlap. Stages overlap and have different denominators.

Across seeds 5, 211, 593, and 947, the instrumented behavior preset reproduced all four original year-10 state hashes. It logged 25,670 living wolf decision ticks, including 18,060 mature ticks. For those mature ticks:

| Eligibility check | Failed | Sole failure |
| --- | ---: | ---: |
| Active satiety | 15,073 | 5,336 |
| Energy | 9,822 | 235 |
| Fatigue | 3,588 | 113 |
| Reproductive cooldown | 663 | 393 |
| Health | 8 | 0 |
| Hydration | 7 | 0 |
| Territory | 0 | 0 |

The satiety failure overlapped with low energy on 9,448 mature ticks and with high fatigue on 3,445. Of 2,107 otherwise eligible wolf ticks, 524 went to rest, shelter, waking, or recovery, and 76 went to other priority actions. The remaining 1,507 produced 76 births. Timing suppressed real reproductive opportunities, and many of the ticks blocked by the meal timer also lacked the reserves to support a birth.

### Reserve trial

The first probe used a fixed post-birth energy floor of 0.50. It increased wolf births from 76 to 119 and starvation deaths from 78 to 111. It still produced all-nine prosperity on just one seed and added a boar prosperity miss on seed 947.

The experimental `woodland_nutrition` preset requires a predator to retain its existing gene-adjusted reproduction energy threshold after paying the existing 0.25 birth cost. Satiety continues to govern hunting, and fatigue, reproductive cooldowns, density pressure, and birth costs still apply. This reuses the energy state charged by activity and replenished by feeding.

| Seed | Field thriving | Behavior thriving | Nutrition thriving | Wolf final count, field / behavior / nutrition | Wolf births per death, field / behavior / nutrition |
| --- | ---: | ---: | ---: | --- | --- |
| 5 | 9 | 9 | 8 | 19 / 17 / 12 | 1.036 / 0.963 / 0.769 |
| 211 | 9 | 8 | 7 | 23 / 3 / 12 | 1.125 / 0.414 / 0.750 |
| 593 | 9 | 8 | 9 | 14 / 11 / 13 | 0.963 / 0.852 / 0.923 |
| 947 | 9 | 8 | 8 | 15 / 3 / 14 | 0.900 / 0.500 / 0.852 |

All nine natives persisted through year 10 in all 12 trials. Pooled wolf births and deaths were 109/109 in field, 76/113 in behavior, and 91/111 in nutrition. Wolf starvation deaths were 34, 78, and 80, respectively. Adults accounted for 30, 62, and 66 of those deaths. The reserve narrowed the range of final wolf counts and improved replacement on three seeds. It reduced replacement on seed 5 and added a drake prosperity miss on 211.

Field wolves recorded 1,151 hunt starts and 458 kills, behavior wolves 1,722 starts and 243 kills, and nutrition wolves 1,875 starts and 281 kills. The behavior and nutrition runs recorded 920 and 1,060 explicit abandonments. Starts and kills are event totals, since hunts can continue over the horizon or be interrupted without an abandonment event. Adult starvation and the smaller meal count indicate a hunting payoff problem alongside the reproductive timing bottleneck.

### Why sleep occupancy is low

The behavior baseline logged 11,580 sleep ticks out of 320,093 animal ticks (3.62%). Boar and slime slept for 6.26% and 5.65% of their ticks, wolves 3.41%, drakes 1.87%, basilisks 1.33%, and beetles 0.97%. Sleep is one of several recovery actions. Animals selected awake recovery 15,143 times and travel to shelter 14,198 times. On rest evaluations of an already sleeping animal, 3,438 ended because fatigue had recovered and 60 were interrupted by needs or recent danger. Immediate threats can bypass rest and wake animals earlier. In wolves, 10,777 of 17,397 rest evaluations were below the circadian fatigue threshold, and 7,106 were too hungry. Those counts overlap. A sleeping tick removes 0.24 fatigue, so a wolf entering sleep close to the off-hours threshold of 0.41 needs about two uninterrupted sleep ticks to reach 0.10. The nutrition probe measured 3.68% sleep occupancy with the same sleep rules.

### Year-50 first-loss screen

All 12 trials qualified for a first-loss screen by retaining all nine natives through year 10. Their year-10 checkpoints were resumed toward year 50. A stopped trial establishes a loss of all-nine persistence and supplies no year-50 prosperity score.

| Seed | Field at year 50 | Behavior first loss | Nutrition first loss |
| --- | --- | --- | --- |
| 5 | 9 thriving | Wolf, year 14.46 | Wolf, year 23.63 |
| 211 | 9 thriving | Wolf, year 14.21 | Drake, year 10.17 |
| 593 | 9 thriving | Wolf, year 12.83 | Wolf, year 30.29 |
| 947 | 9 thriving | Wolf, year 14.17 | Wolf, year 15.44 |

The last drake on nutrition seed 211 starved at tick 488. It was patrolling at maximum fatigue with 0.003 energy the previous tick. Both behavior variants fell short of the year-50 gate on all four seeds. The desktop retains the original behavior preset. The reserve preset remains available for headless experiments. Further validation should measure adult meal acquisition and establish predator persistence before extending to year 100.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_nutrition,woodland_behavior,woodland_field --years 10 --jobs 4 --out runs/repro-followup
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_nutrition,woodland_behavior,woodland_field --years 50 --jobs 4 --stop-on-loss --resume --out runs/repro-followup
```

## Pass 4C predator energy and pursuit

`woodland_pursuit` is an opt-in research preset. The desktop starts the existing behavior preset. All four year-10 world hashes matched the preceding pass for each of the Field, Behavior, and Nutrition controls. The cohort of seeds 5, 211, 593, and 947 is a development cohort.

| Pooled wolf metric through year 10 | Field | Behavior | Nutrition | Pursuit |
| --- | ---: | ---: | ---: | ---: |
| Hunt starts | 1,151 | 1,722 | 1,875 | 1,913 |
| Kills | 458 | 243 | 281 | 417 |
| Energy credited to the killer | 229.27 | 113.47 | 133.25 | 194.70 |
| Energy credited to sharing packmates | 0 | 16.61 | 17.31 | 29.19 |
| Upkeep charged | 213.17 | 144.80 | 152.92 | 202.36 |
| Combat energy charged | 25.96 | 13.90 | 16.24 | 23.12 |
| Wolf deaths from starvation | 34 | 78 | 80 | 45 |
| Of those, adults | 30 | 62 | 66 | 40 |
| All nine natives persisted | 4/4 | 4/4 | 4/4 | 4/4 |
| All nine natives thrived | 4/4 | 1/4 | 1/4 | 2/4 |

Behavior wolves started at mean fatigue 0.50 and logged 890 exhaustion abandonments, 20 deadline abandonments, and 10 explicit contact losses. Pursuit wolves started at mean fatigue 0.26 and logged 125 exhaustion abandonments, 274 deadline abandonments, and nine contact losses. The original wolves traveled 2,628 tile lengths while intercepting and lost 35.02 energy net on those ticks. The revised wolves traveled 1,737 tile lengths in interception and lost 22.53 energy. Pooled patrol cost rose from 22.83 to 26.28 energy as wolf exposure increased. The budget includes each charge separately from the per-action net; adding the net and individual charges would double count. Hunt starts and kills are event counts, and some hunts end through other priority actions.

The first paced-approach probe cut sprint distance and raised kills to 270, but still lost 59 wolves to starvation. A stationary mid-hunt recovery probe recorded a drake extinction and was rejected. The final model ties movement effort to actual travel and lets effort below normal walking pace clear fatigue debt. Wolves keep a short-range intercept, and dense cover can conceal their approach. Hunting uses the existing perception radius, route checks, deadlines, pursuit memory, strike energetics, prey defenses and reproduction. Acquired meals are still the source of the observed energy gains.

Raw contact checks rejected 1,886 route candidates in Behavior and 5,109 in Pursuit. These count rejected candidate evaluations, which may recur for the same prey. The larger number reflects a different target ranking and heavier candidate exposure, and is compatible with persistent accessibility costs along water. Each model had five unaffordable wolf strikes. Population data and the energy report show a remaining meal shortfall relative to Field even as starvation declined. Mean animal fatigue fell from 0.358 to 0.318. Overall sleep occupancy was 3.45% in Pursuit versus 3.62% in Behavior. Wolf sleep occupancy was 1.43% versus 3.41%.

| Seed | Pursuit species thriving at year 10 | Wolf final count | Wolf births per death | CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| 5 | 7 | 15 | 0.897 | 26.02 |
| 211 | 8 | 8 | 0.600 | 26.41 |
| 593 | 9 | 21 | 1.261 | 25.88 |
| 947 | 9 | 21 | 1.115 | 24.25 |

The new `budget` and `hunt` measures appear under `animal_diagnostics` in `calibration.json`. They cover upkeep, combat charges, credited meals, movement, fatigue, route rejections, and abandonments by reason. Pursuit CPU time was 24–26 seconds per 10 simulated years on this machine, within the matched Behavior control's 24–27 seconds.

Seeds 593 and 947 qualified for a year-50 continuation. All nine natives thrived at year 50 on 593. Seed 947 stopped at tick 1717 (year 35.77) after drakes disappeared. Drakes lost 51 to starvation and had 1,207 end-of-tick lunge actions with no recorded strike on that tick, costing a net 23.06 energy. That exposed a separate inefficiency from wolf exhaustion.

Seed 593 qualified for year 100. Wolves were lost at tick 2969 (year 61.85), so the run stopped at the first loss. The pursuit changes delayed first loss on these two seeds compared with the original Behavior screen. Neither trajectory reached year 100 with all nine natives.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_pursuit,woodland_behavior,woodland_field,woodland_nutrition --years 10 --jobs 4 --out runs/pursuit-matched
& $py -m woodland calibrate --seeds 593,947 --ecologies woodland_pursuit --years 50 --jobs 2 --stop-on-loss --out runs/pursuit-screen50
& $py -m woodland calibrate --seeds 593 --ecologies woodland_pursuit --years 100 --jobs 1 --stop-on-loss --out runs/pursuit-screen100
```

### Reach-checked drake lunges

`woodland_strike` uses the pursuit rules and checks the drake's current acceleration and strike reach before spending energy on a lunge. It approaches at ordinary movement speed outside that reach. Once in range, the same attack cooldown, armor, defense, and heat rules apply.

Across the matched four-seed, 10-year cohort, drakes ended 1,337 ticks in a lunge with no strike in Pursuit, versus zero in Strike. Drake kills rose from 303 to 351, and starvation deaths fell from 31 to 23. Wolf kills were 417 and 411, and wolf starvation deaths were 45 and 43. Basilisk starvation deaths fell from 53 to 41. The same nine natives survived on all four seeds, and seeds 211, 593, and 947 met the unchanged all-nine prosperity criteria. Wolves on seed 5 fell short with 0.679 births per death.

At the year-50 screen, seed 211 first lost basilisks at tick 786 (year 16.38) and seed 593 first lost wolves at tick 1299 (year 27.06). Seed 947 had all nine thriving at year 50. The same seed first lost basilisks at tick 2511 (year 52.31) on the year-100 continuation. Global prey abundance remained healthy into the two earlier losses. For example, seed 211 had 48 slime and 45 beetles at its last annual sample. Seed 593 had 51 slime and 36 boar. These totals cannot establish that an individual predator had reachable prey.

A local routing probe tested a bounded two-leg land detour around shore obstacles and resumed interrupted patrol headings. Hunters used detours on 24 decision ticks across four 10-year runs. Two seeds had all nine thriving, compared with three in Strike. The probe was removed. Large-scale habitat connectivity and local competition remain open questions.

```powershell
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_strike --years 10 --jobs 4 --out runs/strike-matched
& $py -m woodland calibrate --seeds 211,593,947 --ecologies woodland_strike --years 50 --jobs 3 --stop-on-loss --out runs/strike-screen50
& $py -m woodland calibrate --seeds 947 --ecologies woodland_strike --years 100 --jobs 1 --stop-on-loss --out runs/strike-screen100
```

### Basilisk ambush follow-up

Tracing the seed 947 collapse from the year-50 Strike checkpoint found reachable prey on 153 of 188 hungry basilisk scans. Existing visibility and prey-selection rules returned a target on 68 of those scans. The last three basilisks spent 27 turns waiting in ambush and landed one strike. They died by aging or starvation. The old rule could restart the stationary wait after each out-of-range lunge.

`woodland_ambush` lets a concealed basilisk wait briefly for approaching prey, then approach a moving target instead of restarting the wait. Both it and the drake use current lunge reach. In a controlled four-year fork from the exact year-50 checkpoint, the original Strike arm had no basilisks by year 54. The changed arm finished with seven, logged 23 attacks and 10 meals, and recorded one starvation death. This is a matched collapse replay, separate from the fresh-seed trials.

Fresh Ambush runs kept all nine natives through year 10 on all four development seeds. All nine thrived on seeds 5 and 593. Direwolf replacement remained below target on 211 and 947. A one-year `cProfile` sample on seed 947 measured 2.95 seconds in Ambush and 3.53 in Behavior. Local contact selection dominated animal processing in both. This is a profiled one-seed sample with different population trajectories.

Neither of the qualifying Ambush seeds reached year 50. Seed 5 lost drakes at tick 1691 (year 35.23), and seed 593 lost wolves at tick 762 (year 15.88). The measured rescue of the three basilisks in the checkpoint fork did not generalize to whole-ecosystem stability.

```powershell
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_ambush --years 10 --jobs 4 --out runs/ambush-matched
& $py -m woodland calibrate --seeds 5,593 --ecologies woodland_ambush --years 50 --jobs 2 --stop-on-loss --out runs/ambush-screen50
```

### Habitat-aware predator searches

During the first year of the seed 593 wolf collapse after year 24, 606 hungry scans yielded no reachable prey. The map's dry land was connected, including the river crossings. Scarcity therefore depended on where the wolves searched and the routes open from their positions. `woodland_search` lets predators compare ordinary walkable patrol directions using locally visible moisture and cover, with a preference for continuing forward. A recovery break can preserve a patrol destination. The rule receives no prey census or hidden path to food.

A regression test invalidated the first Search probe. An animal resuming patrol could move while keeping the recovery action and its physiological discount. Those probe results are excluded. The tested rule changes the action back to patrol before moving and uses the same sustainable effort as an ordinary hunting approach. The corrected preset kept all nine natives present through year 10 on all four seeds. All nine thrived on 593 and 947. Wolves fell short of the replacement threshold on 5 and 211. Food discovery still depends on animal movement and available prey.

Both qualifying seeds, 593 and 947, reached year 50 with all nine natives thriving. This is the behavioral control for the food-web experiments. It establishes prosperity on the two qualifying trajectories and leaves seeds 5 and 211 unqualified for extension.

Seed 947 reached year 100 with all nine natives thriving. Seed 593 stopped at tick 2762 (year 57.54) when the basilisk lineage disappeared.

```powershell
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_search --years 10 --jobs 4 --out runs/search-matched
& $py -m woodland calibrate --seeds 593,947 --ecologies woodland_search --years 50 --jobs 2 --stop-on-loss --out runs/search-screen50
& $py -m woodland calibrate --seeds 593,947 --ecologies woodland_search --years 100 --jobs 2 --stop-on-loss --resume --out runs/search-screen50
```

## Flexible diet pilot

`woodland_diets` starts from the separately verified Search control. Inherited capacity is redistributed between food types through small mutations. Food availability, route cost, prey risk, and current energy affect which food an animal seeks. Carcasses carry finite material from an actual death. Feeding debits that material, and decay transfers the remaining stock to litter.

All nine natives persisted through year 2 on seeds 5, 593, and 947 in Diets and the matched Search controls. This short window produced no nine-species prosperity passes in either preset. Diets recorded 12.69, 18.38, and 19.18 units of carcass deposit over the three runs. Wolves gained 1.70, 1.92, and 1.20 energy by scavenging and completed 2, 6, and 3 prey switches, respectively. On seed 947 the wolves' mean carrion efficiency moved from 0.43077 in the founding profile to 0.42713 at year 2. This is observed inherited variation in one short run.

`animal_diagnostics` reports material and energy by food type. `annual_resources` records carcass stock and mean digestive efficiency by species. These measurements complement the unchanged demographic criteria.

At year 10, all nine natives persisted on seeds 5, 211, 593, and 947. All nine thrived on 5 and 593, and wolf replacement fell short on 211 and 947. The pilot added digestive and carcass processing cost. The measured 10-year CPU samples were 58–60 seconds per seed on this machine, including diagnostic reporting.

```powershell
& $py -m woodland calibrate --seeds 5,593,947 --ecologies woodland_diets,woodland_search --years 2 --jobs 3 --out runs/diet-pilot
& $py -m woodland calibrate --seeds 5,211,593,947 --ecologies woodland_diets --years 10 --jobs 4 --out runs/diet-10
```

## Plant and nutrient cycle pilot

`woodland_web` adds a finite soil pool and fruit paid for by plant biomass. Seed material is debited from fruit consumed by a carrier. Carried seeds preserve the source parent's genotype and can establish after the parent dies. Direct recruitment and dispersed seeds both carry funded starting biomass. Plants draw root moisture and soil nutrients. Fungi convert litter into body growth and soil nutrients, and compost and runoff change the soil stock. Dry, depleted plants can enter dormancy. See [the behavior rules](BEHAVIOR.md#observing-and-testing).

Sunlight and canopy renewal are external inputs. Animal reserves and edible structural mass follow the existing biological abstraction. The conservation checks apply to individual transfers, including tissue consumption, carcass decay, fungal mineral release, and funded plant offspring.

The two-year Web pilot kept all nine natives present on seeds 5, 593, and 947. Each run invested 53.64–54.96 plant biomass units in fruit and recorded one viable seed pickup. No carried seeds germinated in this short pilot. Fungi released 132.17–139.06 soil units, while plants drew 156.86–173.56. Controlled regression tests verified fruit and seed debits, delayed establishment after a parent's death, and conservation through carcass decay and soil transfers.

```powershell
& $py -m woodland calibrate --seeds 5,593,947 --ecologies woodland_web --years 2 --jobs 3 --out runs/web-pilot
```

## Coevolution validation

In a four-year fork from the same seed 947 checkpoint, a whole-map density rule rejected the single carried seed that reached suitable habitat. The local-density rule established two seedlings and transferred 0.1091 units of carried seed biomass into living offspring. This comparison used the same plant and animal stock at its start. It motivated the destination-based rule used by `woodland_coevolution`.

The development cohort is 5, 211, 593, and 947. Seeds 2203, 2243, 2293, and 2333 were reserved from 4C development to compare Coevolution with the matched Search control. Each qualifying continuation uses the saved native-only state and unchanged prosperity checks. The unscored introduction experiments separately compare an inherited investment, a matched passive newcomer, and a native-only arm under the same climate schedule.

| Seed | Cohort | Search thriving at 10 | Coevolution thriving at 10 | Coevolution prosperity miss |
| --- | --- | ---: | ---: | --- |
| 5 | Development | 8 | 8 | Wolf |
| 211 | Development | 8 | 8 | Wolf |
| 593 | Development | 9 | 8 | Wolf |
| 947 | Development | 9 | 8 | Wolf |
| 2203 | Validation | 8 | 8 | Boar |
| 2243 | Validation | 9 | 9 | |
| 2293 | Validation | 9 | 8 | Wolf |
| 2333 | Validation | 8 | 8 | Wolf |

All nine natives persisted on all eight Coevolution seeds and their Search controls. Plant counts exceeded primary-consumer counts, which exceeded predator counts, at all 80 Coevolution annual samples. Glowcap was tracked separately as a decomposer in that comparison. Wolves fell short of replacement on six Coevolution seeds. Seed 2243 had median wolf abundance 19, wolf births per death of 1.125, and wolf volatility of 0.0765.

The eight integrated trials recorded 66 viable deposition attempts, 61 carried-seed expirations, and 3.020 material units germinated into seedlings. All eight recorded establishment from fruit carriers. Wolf scavenging yielded 68.88 energy units across the cohort. On 2243, measured mean wolf carrion efficiency was 0.42731 at year 10, compared with 0.43077 for the founding wolves. The observation establishes variation in a live food web. Strong selection for a new digestive specialty remains unproven over this window.

The ten-year integrated profiles used 66–77 CPU seconds per seed. Matched held-out Search samples used 42–48 CPU seconds. A one-year integrated profiler sample located the largest cost in local contact selection and plant food ranking. The final code computes digestive efficiencies once per scan so candidate foods can reuse them.

Seed 2243 was the only integrated seed eligible to continue. At year 50, all nine natives thrived in both Coevolution and Search. Coevolution had median wolf abundance of 19, replacement of 0.993, and volatility of 0.153. Search had 20, 1.038, and 0.268 respectively. End-of-window boar counts were 37 and 13. The integrated run recorded 40 seed deposition attempts and converted 1.699 material units into dispersed seedlings. This is one validation trajectory that passed the longer gate.

Both arms also met all-nine prosperity at year 100. In the final 50-year window both had median wolf abundance of 19. Wolf replacement was 1.007 in Coevolution and 0.973 in Search. Coevolution recorded 68 cumulative seed deposition attempts and established 2.898 units of seedling biomass. The matched 100-year CPU costs were 613 seconds for Coevolution and 343 for Search. The successful state hashes supplied the original checkpoints for the next continuation.

Both arms resumed from their exact year-100 checkpoints on seed 2243. Coevolution reached year 500 with all nine natives thriving and 1.007 wolf births per death over years 451–500. Search stopped at its first native loss, armored beetles at tick 9727 (year 202.65). It has no year-500 prosperity score. The cumulative CPU costs were 2,053 and 619 seconds, respectively. This is one qualifying held-out trajectory out of eight integrated seeds screened at year 10. The archived result and resumable checkpoints are in `runs/pass4c-final-2243-500`. No 2,000-year Coevolution trial was run.

### Introduced lineage probes

The seed 593 Sporecap probe started with 14 founders. Both the saprotrophy arm and its passive introduction finished the two-year introduction window with 102. The directed lineage recorded 56 newborn acquisitions of saprotrophy. Native slimes obtained 3.038 energy from introduced fungus in the directed arm and 2.247 in the passive arm. All nine natives remained present in both arms and the native-only reference. The result measures a functional food link. Long-term integration and the cumulative native effect require a qualified longer trial.

The seed 947 drought probe started both Amberleaf arms with 14 founders. The fruiting arm reached 114 in four years and the passive arm reached 110. Fruiting was acquired at 58 births. Boar recovered from 7 to 13 after the second dry year in the fruiting arm, from 7 to 9 in the passive arm, and from 2 to 10 in the native-only arm. All nine natives remained present. Boars dispersed native thornbush seeds in all three arms. The recorded recipients of introduced Amberleaf tissue were beetles, and no carried Amberleaf seed established in this four-year probe. The controlled fixture verifies the introduced fruit-to-seed path when an eligible carrier reaches a ripe crop.

Both directed replays reproduced their final hashes. All three arms in each experiment recorded zero API calls. These were unscored experiments. The drought run supplies one matched resilience observation. Warning-signal mimicry was outside the implemented mechanisms.

```powershell
& $py -m woodland calibrate --seeds 5,211,593,947,2203,2243,2293,2333 --ecologies woodland_coevolution --years 10 --jobs 4 --out runs/coevolution-10
& $py -m woodland calibrate --seeds 2203,2243,2293,2333 --ecologies woodland_search --years 10 --jobs 4 --out runs/coevolution-controls
```

### Resuming a qualified long run

Keep the original ordered seed list, ecology profile, `plan.json`, and checkpoints together. Each continuation includes the existing demographic and resource history. Give a qualified subset its own run directory with the corresponding checkpoints and a plan containing exactly that subset. Extend only the completed and qualifying trajectories. For a qualified 500-year cohort, the existing CLI supports a CPU-bounded 2,000-year run:

```powershell
& $py -m woodland calibrate --seeds $qualifiedSeeds --ecologies woodland_coevolution --years 2000 --jobs 2 --resume --stop-on-loss --checkpoint-years 10 --budget-seconds 180 --out $qualifiedRun
```

Repeat the same command to continue from the latest full year saved for each seed. This experiment is gated on the native results. Competitive strategy scores are outside these trials.

## Pass 4D direwolf meal acquisition

One-year headless continuations began from the exact Pass 4C year-10 states. Each scan refers to a contact check by a mature wolf that was hungry and had no active satiety. Visibility uses the original habitat and light checks. Reachability requires a land route. A hunt can start before the observation window or end after it, and it can contain multiple strikes.

| Seed | Hungry adult scans | With visible prey | With reachable prey | Pursuit starts | Strikes | Fresh-meat feeds | Carrion feeds | Adult starvation deaths |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 214 | 214 | 190 | 23 | 7 | 2 | 3 | 1 |
| 211 | 207 | 207 | 207 | 27 | 6 | 2 | 7 | 1 |
| 593 | 155 | 99 | 86 | 13 | 14 | 7 | 9 | 0 |
| 947 | 222 | 30 | 30 | 4 | 4 | 2 | 8 | 2 |
| 2243 | 337 | 213 | 213 | 22 | 12 | 5 | 11 | 2 |

On 5 and 211, wolves usually found reachable prey. Seven hunts explicitly ended at the deadline, including five with no strike during that pursuit. On 947, every visible contact was reachable, but only 14% of hungry adult scans saw prey. That seed's wolves revisited tiles on 45 of 181 adult patrol ticks versus 14 of 126 on 2243, including steps that remained within a tile. The all-age energy ledger on 947 recorded 4.183 units of upkeep plus 0.220 for strikes, against 1.986 from kills and 0.019 from sharing. Carrion and other intake are separate from those kill credits.

`woodland_stabilization` gives a wolf starting a distant pursuit a one-time allowance for the walk into sprint range, capped at its ordinary chase duration. Close pursuits retain the original timer, and the existing fatigue and lost-contact exits still apply. A hungry wolf patrolling without a usable route can reuse its recent movement heading and prefers longer walkable legs. The preset inherits the same food web, founders, upkeep, reproduction and food stocks. The new `hunt:adult_*_scans` entries under `animal_diagnostics` expose the discovery and reachability stages on instrumented calibration runs.

### Matched ten-year screen

All eight seeds ended with all nine natives alive under both presets. Full ten-year prosperity is reported separately. Wolf replacement is births per death over the observation window.

| Seed | 4C thriving | 4D thriving | 4C wolf replacement | 4D wolf replacement | 4C adult wolf starvation | 4D adult wolf starvation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 8 | 9 | 0.667 | 1.172 | 14 | 12 |
| 211 | 8 | 8 | 0.700 | 0.690 | 13 | 13 |
| 593 | 8 | 9 | 0.840 | 1.143 | 9 | 5 |
| 947 | 8 | 9 | 0.875 | 1.083 | 8 | 10 |
| 2203 | 8 | 9 | 1.083 | 1.045 | 13 | 15 |
| 2243 | 9 | 9 | 1.125 | 1.160 | 11 | 7 |
| 2293 | 8 | 9 | 0.714 | 0.929 | 15 | 9 |
| 2333 | 8 | 8 | 0.893 | 0.862 | 13 | 16 |

The chase-only pilot qualified on 5 and 593. It reduced development deadline abandonments from 193 to 53 and adult starvation deaths from 44 to 33. Adding the patrol change qualified 947 as well, with 54 deadline abandonments and 40 starvation deaths. Development kill meals rose from 303 in 4C to 360 in the combined preset, while exhaustion abandonments rose from 49 to 109. On the four held-out seeds, kill meals rose from 306 to 344, deadline abandonments fell from 262 to 39, and adult starvation fell from 52 to 47. Seed 211 performed worse than in the chase-only pilot, and 2333 still missed prosperity. The aggregate gains warrant a longer screen while the preset remains opt-in.

The control archive is `runs/pass4c-integrated-final-10`. The chase-only development pilot, combined development cohort, and held-out cohort are in `runs/pass4d-deadline-10`, `runs/pass4d-search-10`, and `runs/pass4d-validation-10`. Reproduce the final cohorts with `python -m woodland calibrate --ecologies woodland_stabilization --seeds 5,211,593,947,2203,2243,2293,2333 --years 10 --jobs 4 --out runs/pass4d-repeat`.

### Matched year-50 screen

The three held-out seeds that cleared the 4D year-10 prosperity gate resumed from each profile's own exact year-10 checkpoint. The screen stopped at the first native extinction in each arm. Early stops have no year-50 prosperity score.

| Seed | 4C year-50 outcome | 4D year-50 outcome | 4C / 4D wolf replacement |
| --- | --- | --- | --- |
| 2203 | All nine thriving | Wolves lost at year 14.48 | 0.900 / unavailable |
| 2243 | All nine thriving | All nine thriving | 0.993 / 1.035 |
| 2293 | All nine thriving | All nine thriving | 0.977 / 0.959 |

Across the two seeds that completed both arms, adult wolf starvation deaths fell from 96 to 66 and kill meals rose from 808 to 918. The extinction on 2203 leaves 4D behind the matched control on both persistence and prosperity at year 50. Results and checkpoints are in `runs/pass4d-matched-50`. The 100-, 500- and 2,000-year 4D stages were gated off.

### Why wolves ran out of meals on seed 2203

From their respective year-10 checkpoints, 4D wolves went from 20 to zero at tick 695 (year 14.48), with one birth, 13 adult starvation deaths and eight aging deaths. They saw prey in zero of 1,789 hungry adult scans and received 2.262 carrion energy against 13.153 in upkeep. Over the same ticks, the 4C wolves saw prey in 820 of 1,170 scans, found reachable prey in 794, credited 11.952 fresh-meat energy to kills and sharing, and still had nine wolves. At the 4D extinction, the map contained 30 boars and 54 slimes. This is a failure to find local prey despite a viable prey census. The chase allowance cannot help until a wolf detects a target.

In a separate spatial trace of the first year after the checkpoint, median distance from a hungry adult to its nearest boar or slime was 52.43 tiles in 4D and 8.57 in 4C. Even before fatigue, light and prey cover reduced sensory reach, no prey entered the unmodified radius on any of 541 4D scans. The 4C trace had prey within that radius on 339 of 425 scans. A follow-up should track which routes and group movements separate wolves from prey across regions and test a local cue for returning to productive habitat.

### Recovery after a forage disturbance

Each profile forked the same archived year-10 Coevolution state for seeds 211 and 947. The existing Scarcity scenario reduced detritus carrying capacity to 43% for two years, then restored it for three years. Each profile also ran a matched undisturbed fork. A setback is a decline of more than 10% at the end of the disturbance compared with the starting census. Recovery means regaining at least 80% of starting abundance in a subsequent annual census. Plant and fungal abundance use biomass. This short intervention is separate from the full prosperity screen.

| Seed | 4C scarcity recoveries | 4D scarcity recoveries | 4C undisturbed recoveries | 4D undisturbed recoveries | 4C / 4D final wolves under scarcity |
| --- | ---: | ---: | ---: | ---: | ---: |
| 211 | 4/5 | 3/4 | 4/4 | 3/5 | 8 / 4 |
| 947 | 2/3 | 2/3 | 3/3 | 2/3 | 22 / 18 |

All nine natives persisted in every fork. Boar on 211 failed to recover after scarcity in both profiles. Wolves on 211 fell to four in 4D by the end of recovery, compared with 15 in its undisturbed fork. On 947, they ended with 18 versus 15. These two short forks show no general resilience advantage for 4D. The paired observations are in `runs/pass4d-resilience.json`.

### Reproducibility and replay

A fresh seed-947 year-10 repeat reproduced both archived world hashes. The 4C control matched `b92c6719be1c58f0a47a563df23f0021581777774ee08b4cc9f9d573e46b3c56` and 4D matched `61a377c79e00ebd2a21e95d15cd99d18d5d124477c1da6cfb107fc28594a8c5a`. The earlier Web and Nutrition recordings also verified offline. A new `woodland_stabilization` seed-947 recording replayed to `bd42fc04514b62d4c92348d515469e66fbe08d7c776b44ae23bee6fbfe74f935`. The calibration and replay runs did not call any model providers.

The full run passed 71 pytest tests. The patrol-heading regression test added after collection passed in a separate focused run, covering all 72 tests in the final tree.

### Riparian search follow-up

Seed 2203's archived 4D year-10 state had 20 wolves but few local feeding opportunities. Two short pilots reweighted humid open ground and then gave dry-land patrols longer search legs. They produced zero and eight visible prey contacts, respectively, with no meat feeds by tick 695. Neither pilot was retained.

The opt-in `woodland_habitat_search` preset inherits 4D pursuit rules. When a hungry wolf chooses a new patrol leg, it scores the moisture, cover, and shoreline proximity of reachable endpoints within 14 tiles. The shoreline cue uses terrain as a proxy for riparian habitat. It levels off within six tiles of shore and uses no prey positions or population counts. The existing patrol heading and water route checks still apply.

| Seed 2203, ticks 481–695 | Hungry adult scans | Visible prey | Reachable prey | Fresh-meat feed events | Wolves at tick 695 | Starvation deaths |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pass 4D control | 1,789 | 0 | 0 | 0 | 0 | 13 |
| Riparian search | 1,485 | 314 | 280 | 24 | 13 | 10 |

This fork changed the search rule only after year 10. A separate run from founding conditions reached year 10 with all nine natives present, but only eight thriving. Wolves ended at 14 with 0.773 births per death. The rescue demonstrates that the new cue can reconnect hungry wolves with prey. The fresh run shows that improvement does not guarantee replacement across the full trajectory. Local evidence is in `runs/pass4d-habitat-shore-pilot.log` and `runs/pass4d-habitat-shore-2203`.

In the run from founding conditions, seed 2203 wolves went extinct at tick 836 (year 17.42), 141 ticks later than in the original 4D run. From year 10 to extinction, wolves saw reachable prey in 492 of 1,672 hungry adult scans. They recorded 16 kill meals and 11 shared feeds, with 7.403 energy from meat and 3.125 from carrion against 17.025 in upkeep alone. Eight births fell short of 22 deaths, including 12 from starvation. Finding prey again improved meal acquisition, but meals were still too infrequent to cover the decline.

#### Matched year-50 follow-up

The riparian profile ran all three matched seeds from founding conditions through year 50. The seed 2203 diagnostic resumed its own exact year-10 checkpoint. Comparisons use the archived Pass 4C and 4D arms of the same seeds. Both archived profiles and the existing desktop preset remain available. The reproduction command is `python -m woodland calibrate --seeds 2203,2243,2293 --ecologies woodland_habitat_search --years 50 --jobs 3 --out runs/pass4d-habitat-repeat`.

| Seed | Pass 4C | Pass 4D | Riparian search | Riparian year-50 wolves |
| --- | --- | --- | --- | ---: |
| 2203 | 9 persisted, 9 thriving | Wolves lost at year 14.48 | 8 persisted, 8 thriving. Wolves lost at year 17.42 | 0 |
| 2243 | 9 persisted, 9 thriving | 9 persisted, 9 thriving | 9 persisted, 9 thriving | 14 |
| 2293 | 9 persisted, 9 thriving | 9 persisted, 9 thriving | 8 persisted, 8 thriving. Drakes lost at year 24.35 | 16 |

The riparian cue passed all-nine prosperity on one of three seeds, compared with two of three for 4D and three of three for 4C. On 2293, wolves met the prosperity criteria while drakes disappeared. The paired outcomes establish the ecosystem regression on that seed. They leave the mechanism of the drake loss open. Keep the cue opt-in and continue to use the original 4D profile for comparisons. Results and checkpoints are in `runs/pass4d-habitat-matched-50`.

The new seed-2203 recording replayed to `92b75da36a9fda5b5d442dbc0073115aa63a9135ae559ee4bd2bb47fb3148364`. The previous 4D seed-947 recording verified against its original hash. Both ran offline.

### Predator access diagnostics

Headless traces compared the original Pass 4D and riparian search on seed 2293 between years 20 and 25. The two arms resumed their own exact year-20 states. For seed 2203, a trace from the riparian year-10 checkpoint followed the direwolves through year 17. The counters below include all ages. A selected target passed perception, cover, and route checks. A hunt can span the observation boundary, switch targets, or require several attacks.

| Seed and profile | Predator | Seeking scans | Scans with selected prey | Pursuit starts | Strikes | Kill meals | Births / deaths |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2293, original 4D | Drake | 2,189 | 977 | 119 | 52 | 25 | 8 / 12 |
| 2293, riparian search | Drake | 1,122 | 129 | 13 | 4 | 2 | 0 / 13 |
| 2203, riparian search | Direwolf | 2,213 | 615 | 76 | 38 | 16 | 8 / 21 |

On 2293, riparian drakes were primarily in the southwest at year 20, while 30 of 31 boars were farther east and slimes were clustered north. The original 4D drakes overlapped the main boar group. During the failing interval, riparian drakes earned 1.11 energy from kills and 0.54 from carrion against 7.51 in upkeep. Four of 13 pursuits ended at their deadline. Only six animal-ticks reached breeding with all eligibility conditions clear, compared with 73 in the original 4D arm. Hunting access was poor before the timing or reproduction checks could matter. This comparison establishes the spatial and feeding shortfall. It leaves open what caused the prey groups to separate.

On 2203, riparian wolves still spent 1,459 ticks patrolling from years 10 to 17, with 8.69 net energy spent in those ticks. Of 76 recorded hunt starts, 52 targeted boar and 24 targeted slime. The wolves killed 11 boars and five slimes, and the same interval recorded 11 starvation deaths. The longer year-10-to-extinction ledger above shows that the meals failed to cover upkeep even before reproduction and strike costs.

#### Short correction pilots

Two drake experiments started from the riparian year-20 state on 2293. Giving hungry drakes a shoreline cue yielded 56 reachable-target scans and one kill meal. Adding short river crossings yielded 55 scans and one kill meal. Both produced zero births and lost all 13 starting drakes by year 25. The original riparian fork had 129 scans and two kill meals. Both experimental drake changes were discarded.

`woodland_prey_access` inherits riparian search and leaves drake behavior unchanged. A wolf can act on a prey target already selected within 4.2 tiles, the existing threshold for a close approach, without passing the population-based hunt-start draw. Prey must still be visible and reachable. Target ranking still incorporates prey availability, and distant hunt starts still use the population draw. Defense, movement, chase deadlines, energy, and reproduction retain the existing rules.

In the isolated seed-2203 fork from year 10 to 17, the close-opportunity rule increased kill meals from 16 to 31, mostly through boar, and shared feeds from 11 to 19. Fresh-meat energy rose from 7.403 to 17.875. Births rose from eight to 17 and both arms had 11 starvation deaths. Nine wolves reached year 17 with the experimental rule, compared with one in the matched riparian fork. This is a checkpoint intervention on one seed. The matched year-50 cohort tests whether the benefit holds when the rule runs from founding conditions.

#### Matched year-50 prey access screen

All three experimental runs started from founding conditions and continued to year 50, including after any native loss. The archived comparison arms use the same seeds. Run `python -m woodland calibrate --seeds 2203,2243,2293 --ecologies woodland_prey_access --years 50 --jobs 3 --out runs/pass4d-prey-access-repeat` to reproduce the experimental cohort.

| Seed | Original 4D | Riparian search | Close-prey rule | Final wolves / drakes |
| --- | --- | --- | --- | --- |
| 2203 | Wolves lost at year 14.48 | 8 persisted, 8 thriving | 9 persisted, 8 thriving. Drake volatility 0.739 | 24 / 3 |
| 2243 | 9 persisted, 9 thriving | 9 persisted, 9 thriving | 8 persisted, 8 thriving. Wolves lost at year 34.25 | 0 / 17 |
| 2293 | 9 persisted, 9 thriving | 8 persisted, 8 thriving | 9 persisted, 9 thriving | 20 / 11 |

The close-prey rule improved all-nine persistence from one to two matched seeds relative to riparian search. All-nine prosperity stayed at one of three seeds and shifted from 2243 to 2293. On 2203, wolves thrived with 1.04 births per death. Drakes persisted and passed the abundance, habitat range, and replacement thresholds, but their volatility exceeded the 0.55 limit. On 2293, drakes thrived with their own behavior unchanged. That outcome does not isolate which indirect interaction restored prey access. The new wolf loss on 2243 leaves the experiment behind original 4D on all-nine prosperity, so the rule stays opt-in. The cohort is archived in `runs/pass4d-prey-access-matched-50`.

The new seed-2203 replay verified to `af1a34115780bef3901fc21559ef8427a0332a4f1f0fab4a86b038503b22e245`. The riparian replay verified against its archived hash. All simulation and replay runs were offline.

### Local prey-track experiment

The [Pass 4C seed-2243 trace](https://github.com/biggpower08/EVOLVE/blob/894db96eca042b4bdd8d8e01b713d131d1972142/CALIBRATION.md#seed-2243-extinction-diagnostics) reproduced the wolf extinction from year 502. Reachable prey fell from 65.6% to 23.3% of hungry adult scans as nearest-prey distance rose from 6.6 to 19.9 tiles. The drake loss almost a millennium later has no nearby full checkpoint. The annual record establishes a replacement deficit and persistent prey populations elsewhere on the map.

The opt-in `woodland_trail_search` profile inherits the original Pass 4C Coevolution rules. When a hungry wolf or drake would patrol and has no visible reachable prey target, it can walk toward a nearby recent prey track. It reads the existing movement records of local prey and checks for a land route. A track does not start a pursuit or bypass concealment, and ordinary patrol still applies when no track is usable. The profile does not change combat, reproduction, food stock, terrain generation or the desktop default.

In a headless intervention from the reconstructed year-522 state, the original Coevolution trajectory lost its last wolf at tick 25,511. The trail-search fork still had 12 wolves at that tick and 18 at year 534. By the original loss tick it recorded 93 kill meals and 13 starvation deaths, compared with 68 and 23 in the control, over unequal numbers of wolf animal-ticks. This demonstrates a short checkpoint rescue and does not establish long-term stability. In fresh year-10 development runs, all nine natives persisted on seeds 5, 211, 593 and 947. All nine thrived on 5, 593 and 947, compared with zero of four in the original integrated Coevolution trials. Wolves missed the replacement threshold on 211.

On untouched seeds 3023, 3041, 3061 and 3083, both profiles retained every native through year 10. Trail search cleared all-nine prosperity on three of four, compared with two of four controls. Wolves missed replacement on 3083. The matched year-50 results below cover the seeds that cleared the trail-search year-10 gate.

| Seeds | Coevolution year-50 persistent / thriving | Trail search year-50 persistent / thriving |
| --- | --- | --- |
| Development, 5 / 593 / 947 | 3/3 / 3/3 | 3/3 / 3/3 |
| Untouched, 3023 / 3041 / 3061 | 3/3 / 3/3 | 2/3 / 1/3 |

Across the three development seeds, wolf starvation deaths fell from 147 to 78 and drake starvation deaths fell from 111 to 44. On the untouched seeds, drakes on 3023 missed replacement and wolves on 3061 disappeared at year 31.23. Only 3041 passed all-nine prosperity with trail search. The short-run gains did not generalize to the full untouched cohort. The 50-year evidence is in `runs/trail-search-dev-50` and `runs/trail-search-heldout-50`.

The year-100 development screen exposed a second wolf failure on seed 5. Its exact year-50 trail-search state had 14 wolves. All died by tick 2,569 (year 53.52), with 11 starvation deaths, three aging deaths, zero births and zero kill meals. Only 28 of 984 low-energy, unsatiated scans selected prey. In 97 scans prey were inside nominal sensory distance, while only 28 had any such prey connected by a straight land route. At year 50 the nearest prey were 19–50 tiles away in a straight line, with shortest cardinal land routes of 56–92 tiles. The land was one connected component. Local trail cues with a straight-route constraint could not solve that separation. The matched Coevolution control lost its last drake at year 50.15, seven ticks into its continuation.

Seeds 593 and 947 kept all nine natives through year 100 in both profiles. Both reached all-nine prosperity with trail search. Original Coevolution reached all-nine prosperity on 947, while 593 drakes recorded 0.853 births per death. The untouched year-50 regression closed the gate for longer trail-search runs. The full suite passed 75 tests for trail search, and its new recording and the archived Coevolution recording verified offline.

#### Bounded land detours

`woodland_detour_search` can route toward a recent prey track when the straight path is blocked. The search stays on land and is limited by the predator's available energy. The predator follows a reachable waypoint with the existing patrol movement. A track still cannot start a hunt, remove a prey refuge, or supply food.

In the seed-3061 fork from the reconstructed year-29 state, trail search reproduced the wolf extinction. Six wolves survived to year 35 with the detour rule after making 11 kill meals. In the seed-5 fork from year 50, neither profile made any wolf kills and both lost every wolf. Detours can recover a nearby blocked opportunity, but cannot create a useful cue when predators are already far from prey. Fresh year-10 runs on seeds 5, 211, 593, 947 and 3061 all retained nine natives. Four met all-nine prosperity. Wolves on seed 211 again fell short of replacement.

The detour profile also lets an animal finish its current patrol leg before looking for another track. A seed-3061 ablation kept that route retention while disabling detours. It produced nine wolf kill meals and four survivors at year 35, compared with 11 and six when detours were enabled. The enabled fork found usable waypoints on 14 of 18 blocked-track requests across wolves and drakes. Both behavior changes contributed in this fork, with most of the recovery already present under route retention.

Four development seeds qualified for the year-50 detour run. All nine natives persisted on all four, and three met all-nine prosperity. Wolves on 5 missed replacement with 0.896 births per death against the 0.90 criterion. Seeds 593, 947 and 3061 all reached year 100 with nine natives thriving. The corresponding 50- and 100-year datasets are in `runs/detour-search-dev-50` and `runs/detour-search-dev-100`.

The fresh held-out cohort used seeds 3221, 3259, 3271 and 3301. All nine persisted at year 10 on all eight matched runs. All nine thrived on three of four detour trials and on all four Coevolution controls. Wolves missed replacement on detour seed 3301, which was excluded from the longer qualification screen.

| Held-out seed | Original Coevolution by year 50 | Detour search by year 50 |
| --- | --- | --- |
| 3221 | Wolves lost at year 25.13 | 9 persisted, 9 thriving |
| 3259 | 9 persisted, 9 thriving | 9 persisted, 9 thriving |
| 3271 | Wolves lost at year 33.73 | 9 persisted, 8 thriving. Boar abundance CV was 0.601 against a 0.55 limit. |

The evidence supports advancing 3221 and 3259 to year 100. Seed 3271 preserved all nine without passing the prosperity gate. All 76 regression tests passed. The detour and archived trail-search recordings verified offline. Raw comparisons are in `runs/detour-search-heldout-10` and `runs/detour-search-heldout-50`.

Both qualified detour seeds retained nine natives through year 100. On 3221 all nine thrived. On 3259, drakes declined to three individuals and missed replacement at 0.842 births per death. The matched 3259 Coevolution control retained all nine thriving. In an eight-year headless fork of the exact year-100 states, detour drakes selected reachable prey in 327 of 1,613 hungry scans, compared with 2,308 of 2,569 in the control. Median distance to the nearest main-diet prey was 8.4 tiles versus 3.2. Detour drakes nevertheless rebounded from three to seven in that fork. Giving them earlier access to the existing exposed-slime fallback when ordinary prey were unavailable produced 21 kills in a ten-year pilot, equal to the unchanged fork, and ten starvation deaths versus six. That change was discarded.

Seed 3061 cleared the year-100 prosperity gate and continued toward year 500 with archived checkpoints every 25 years. All nine thrived at the year-175 checkpoint, but wolves disappeared at tick 9,494 (year 197.79). From year 175 they recorded 43 births against 55 deaths, including 17 from starvation and 38 from aging. At year 175, 12 wolves occupied two compact groups. The year-190 reconstruction had all 13 wolves concentrated within a single group near the southeastern edge. The other eight natives remained present, so the run ended at the first loss without a year-500 score.

Held-out seed 3221 had all nine thriving at year 450. At year 475, all nine persisted, but basilisk replacement fell to 0.873 with two individuals remaining. Basilisks disappeared at tick 23,121 (year 481.69). The 500-year gate therefore failed on both advanced detour seeds, for different predators. Intermediate checkpoints remain in `runs/detour-search-3221-500/archive` and `runs/detour-search-3061-500/archive`.

The replay from the reconstructed year-190 state reproduced the loss. Wolves found reachable prey in 1,591 of 1,602 eligible contact scans across all ages, in contrast to the discovery failure on seed 5. They started 229 pursuits and landed 47 strikes, with 41 meat feeding events including shared feeds. Kills and sharing returned 9.76 energy against 20.30 in upkeep in that window. This was a pursuit and feeding deficit despite frequent contact. More search reach alone would be unlikely to address it.

#### Young-wolf dispersal

A separate year-190 pilot gave wolves the existing Pass 4D bounded approach allowance. Four wolves remained at year 202, after 46 kills and 12 starvation deaths. The route change helped that fork survive beyond the original extinction date, but pursuit exhaustion increased late in the window. The approach allowance was not added to the dispersal profile.

`woodland_wolf_dispersal` instead changes idle movement shortly after wolves mature. A fed and hydrated young wolf near multiple adults can take a walkable leg away from the group, using the existing patrol action and destination. The rule is local and adds no breeding benefit, food, population cap, or saved field. From the earlier year-175 checkpoint on 3061, the dispersal pilot retained 18 wolves at year 202, with 65 births and four starvation deaths. This tests a different intervention window from the approach pilot, so the end counts are not a direct comparison of the two mechanisms. Fresh starts are required to judge repeatability.

The initial development screen kept all nine natives alive through year 10 on 5, 211, 593, 947 and 3061. All nine thrived on 5, 593 and 3061. Wolves missed replacement on 211 and 947. Three of five trials qualified, compared with four of five for detour search alone, so the checkpoint improvement has an early replacement trade-off in the fresh cohort. Longer gates retain their original criteria. [Pass 4C seed 2243 diagnosis](https://github.com/biggpower08/EVOLVE/blob/894db96eca042b4bdd8d8e01b713d131d1972142/CALIBRATION.md#seed-2243-extinction-diagnostics)

All three qualifying development seeds met all-nine prosperity at year 50. On four untouched seeds (3541, 3571, 3613 and 3623), both detour and dispersal retained all nine natives at year 10 and passed all-nine prosperity on three of four. The dispersal profile qualified on 3541, 3613 and 3623. The prior detour profile qualified on 3571, 3613 and 3623. All 77 tests passed. The new dispersal recording and archived detour recording verified against their original hashes.

All nine natives persisted in both profiles on the three matched held-out continuations to year 50. All three dispersal runs passed prosperity, compared with two of three detour controls. On development seeds, all nine persisted through year 100. Seeds 593 and 3061 passed all-nine prosperity and advanced to year 500. Seed 5 wolves missed prosperity on volatility despite replacing losses, with an abundance coefficient of variation of 0.596 against the 0.55 limit.

The matched held-out year-100 screen favored the original detour profile. All three controls thrived. With dispersal, 3541 met all-nine prosperity, wolves on 3623 missed replacement at 0.861, and wolves on 3613 disappeared at year 70.60. In the direct 3613 replay from year 65, 1,102 of 1,325 hungry scans selected prey, but wolves started only 22 hunts and landed 12 strikes. Starvation caused 12 of the 13 deaths. Boar counts stayed between four and 11 over the last decade, while slime remained above 42.

Five trajectories from these cohorts qualified for the 500-year continuation. Two kept all nine natives and met all-nine prosperity at year 500. The dispersal profile passed on development seed 3061 and the detour profile passed on held-out seed 3541. Dispersal lost basilisks on seeds 593 and 3541 at years 156.96 and 138.27. The other detour trial, on held-out seed 3623, lost boars at year 415.08. The two successful checkpoints were selected for 2,000-year follow-up, continuing after a first loss to measure near-all persistence and prosperity. They represent different profiles, and more independent runs are needed to establish repeatability within one profile.

At year 800, the 3061 dispersal run still had all nine thriving. It then lost drakes at tick 39,227 (year 817.23) and slimes at tick 41,061 (year 855.44). At year 850, it had eight surviving and seven thriving. The 3541 detour run lost basilisks at tick 27,180 (year 566.25). At year 600 it had eight surviving and seven thriving, with boar population volatility slightly above the threshold. At year 1,000, all eight remaining species met prosperity. Drakes disappeared at tick 53,526 (year 1,115.125). Each run was screened out after its second loss made eight-species persistence impossible. The final saved checkpoints were archived before the workers stopped.

The exact replay from year 1,100 matched the archived annual censuses and drake extinction. All three surviving prey lineages were still present. Of 4,350 hungry drake scans, 392 selected prey, including 350 slimes and 42 boars. The 21 kills and 71 carrion feeds returned 18.89 energy against 21.56 in upkeep and 2.63 in strikes. Seven births, 15 aging deaths and six starvation deaths took the lineage from 14 to zero. This trace documents prey acquisition and replacement failure on 3541. The 4C seed-2243 loss has no matching late snapshot.

The corresponding seed-3061 replay matched the annual censuses and drake extinction from year 800. It selected prey on 1,003 of 1,822 hungry scans, including 849 boar selections and no slimes. Thirty kills and 37 carrion feeds returned 15.74 energy against 20.22 in upkeep and 3.17 in strikes. Seven births, two aging deaths and 12 starvation deaths took the lineage from seven to zero. Here, frequent contacts still produced an energy deficit. In the subsequent run, predation caused 66 slime deaths after year 850 while 18 more died from injury.

Matched forks from the two year-500 checkpoints applied the existing two-year forage disturbance and allowed three years of recovery. All nine natives persisted in the four short forks. The 3061 scarcity arm had one setback (glowcap), which recovered. Its undisturbed control had none. The 3541 scarcity arm had three setbacks (glowcap, wolf and drake), and all recovered. Wolves also declined and recovered in its undisturbed control. Recovery here means reaching at least 80% of the starting abundance in a subsequent annual census. This disturbance test measures a separate property from long-run prosperity.

#### Fungal toxin dose

Seed 3221's archived detour checkpoint at year 450 held nine basilisks. The unchanged replay reproduced 1,611 fungal meals and 27 lethal fungal meals through year 465. Feeding returned 26.27 energy but cost 63.10 health across the lineage. By year 475 only two basilisks remained. Their final decline ended in three starvation deaths and one aging death. Prey was reachable in all 368 hungry scans in that final interval, but 58 hunt starts yielded five kill meals. The injury burden during the preceding decline and the terminal feeding deficit were distinct.

A pilot rejected fungus whose predicted energy return did not cover its toxic damage. It eliminated lethal meals but the basilisks were gone by year 460, after nine starvation deaths. A second pilot retained every feeding option and charged fungal toxin in proportion to the tissue consumed. All nine species were present through year 485, including 14 basilisks, with nine lethal fungal meals across 35 years. That pilot changed only the dose rule on the archived detour profile. A separate test combining dose and young-wolf dispersal lost basilisks again, despite fewer injury deaths. The isolated dose profile kept all nine species alive at year 10 across five development seeds, but only two had all-nine prosperity. Wolves missed replacement on 211, 3061 and 3221. The candidate was dropped after the fresh-run gate.

#### Satiety after small basilisk meals

The dispersal rollout on seed 593 lost basilisks at tick 7,534 (year 156.96). From the saved year-150 state, the remaining basilisks fed on insects and carrion and died of aging. They made no kills. In 513 of 591 pre-priority reproductive checks, active satiety was the only failed condition. Only four checks reached the reproductive decision with all conditions met. For small meals whose energy rounded to one satiety tick, the next update consumed that tick before the animal could make a decision.

The opt-in `woodland_basilisk_meals` profile gives absorbed non-meat meals a boundary tick before its ordinary satiety duration. This leaves meal energy, biological requirements, and reproduction probability in the existing rules. In a matched year-150 fork on seed 593, the baseline had one birth and four clear checks before extinction. The timing pilot reached year 165 with nine basilisks, 18 births and 249 clear checks. This is a checkpoint intervention on a particular late diet and needs fresh matched validation before long-run use.

The implementation reproduced the pilot's census and eligibility counts. All nine natives persisted on five fresh development seeds through year 10. Four met all-nine prosperity (211, 593, 947 and 3061), compared with three under dispersal alone. Wolves on seed 5 missed replacement.

At year 50, seeds 593, 947 and 3061 met all-nine prosperity. All three repeated that result at year 100. Wolves on seed 211 disappeared at tick 1,177 (year 24.52), with 39 starvation deaths since founding. In the exact replay from year 18, every adult hungry scan had reachable prey. Wolves started 258 boar hunts, landed 39 strikes, and abandoned 77 pursuits from exhaustion and 48 at the time limit. Starvation caused 18 of the 25 wolf deaths in this final interval.

On held-out seeds 3821, 3851, 3881 and 3907, both profiles retained all nine natives through year 10. Dispersal met all-nine prosperity on three of four, and Basilisk Meals on two of four. At year 50, Dispersal passed on 3821, 3851 and 3881. Basilisk Meals passed on 3821 and 3851 and lost boars on 3881 and wolves on 3907. The dispersal control had already lost its basilisk lineage on 3907. The earlier promise on development seeds did not repeat on this held-out screen.

Of the two seeds where both profiles qualified at year 50, both dispersal controls still met all-nine prosperity at year 100. Basilisk Meals passed on 3821 and lost wolves on 3851 at year 62.40. The two 3821 runs and the 3851 dispersal control advance from their year-100 snapshots.

#### Longer wolf patrol legs

On dispersal seed 3613, slimes were 44–71 tiles from the wolves at year 65. None of 1,086 scans that selected a boar had a reachable slime alternative. Reweighting prey preference reproduced the original outcome. Allowing wolves to take any close encounter kept wolves alive but eliminated the boars by year 68.

The opt-in `woodland_wolf_patrol` experiment builds on Young-Wolf Dispersal. When wolves look for another patrol leg without taking a fresh prey track, the existing waypoint selector favors heading continuity and distance over the local moisture and cover score. Hunting, diet, and the land-route check use their existing rules. In the year-65 checkpoint pilot, the wolf-only variant made 44 boar kills and had 26 births and 27 starvation deaths through year 80, ending with two wolves and 19 boars. The unchanged fork lost wolves at year 70.60 after six boar kills, two births and 12 starvation deaths. This is evidence of a longer-lived predator–prey interaction in one fork. Wolves still ended at low abundance.

The implementation reproduced the pilot counts. All nine natives persisted and met prosperity on all five development starts at year 10 (5, 211, 593, 947 and 3061), compared with three of five under Young-Wolf Dispersal. Both profiles met all-nine prosperity on three of four untouched starts (4001, 4013, 4049 and 4073). Wolf replacement missed on 4013 under both profiles. In a separate cross-profile fork from the Basilisk Meals seed-211 checkpoint, patrol still lost the wolves before year 27. That comparison also changes the basilisk feeding rule.

At year 50, all five development patrol runs still had all nine natives thriving. On unseen seeds, Longer Wolf Patrol met all-nine persistence and prosperity on all four runs, compared with two of four for the dispersal control. The controls lost basilisks on 4013 at year 42.40 and wolves on 4049 at year 42.77. The qualifying runs advance to year 100. The 35-test behavior and food-web suite passed for the Longer Wolf Patrol checkpoint.

**Validation priority.** Longer Wolf Patrol is the primary candidate for the next comparison. Use the four fixed unseen seeds and their existing controls through year 100. Advance the profile to a new 500-year validation cohort if at least three of those four trials meet all-nine prosperity. Record the full original cohort alongside the results of any selected continuations. Use the 500-year gate before starting any new 2,000-year runs. Require independent replicates of the same preset before claiming long-run balance. Report all-nine and eight-or-more outcomes separately. A second permanent native loss rules out the eight-species result and ends that trajectory's screen. The existing exploratory runs remain useful as controls and sources of exact collapse checkpoints.

Longer Wolf Patrol cleared the year-100 gate. All nine natives persisted and thrived on unseen seeds 4001, 4013 and 4073. The matched dispersal control passed on 4001 and 4073. Wolves on 4049 disappeared at tick 4,026 (year 83.88) with patrol and at tick 2,053 (year 42.77) in the control. The three qualifying patrol checkpoints advanced to year 500. The original unseen cohort remains four seeds.

On development seeds, all five patrol trials kept all nine natives through year 100. Four met all-nine prosperity. The fifth, seed 211, retained seven drakes and had a late drake replacement ratio of 0.827. Drakes produced 62 births against 75 deaths from year 50 to year 100. Aging caused 68 of those deaths. Satiety alone blocked 4,322 checks that reached reproduction, and a territorial rival alone blocked 3,529.

On unseen seed 4049 the patrol run selected reachable prey on 64.0% of adult hungry scans from year 50 to wolf extinction. The dispersal control selected prey on 46.8% from year 10 to its earlier wolf extinction. Starvation caused 16 wolf deaths in the patrol interval and 44 in the control interval. These windows end at different world ages. Continued losses after improved feeding still warrant a recruitment diagnosis if they recur in long runs.

The exact seed-211 control started 75 pursuits with fatigue above 0.62. Those pursuits produced three strikes and 62 recorded abandonments. Of the 77 fatigue abandonments across all starts, 75 occurred before the deadline expired. The median prey gap at those abandonments was 3.45 tiles. Giving tired wolves the existing recovery action before pursuing a close prey animal delayed extinction to between years 26 and 27. It produced fewer strikes (31 versus 39) and fewer meat feeding events (25 versus 31) than the unchanged fork. This change was discarded.

**PONYTAIL RESULT.** The experimental rule reuses the existing patrol scoring, routes, and prey tracks. It adds one preset and no saved fields or dependencies. The waypoint regression tests cover reachable legs and fallback. Both the new recording and the archived Basilisk Meals recording verified offline.

#### Young-boar dispersal

Detour Search seed 3623 had 31 boars at year 400 in a corner of the map. A replay matched the archived annual censuses and reproduced their loss at tick 19,924. Boars chose no plant food in 22,530 scans even though leaf digestion was active. They made 12,367 insect feeds. In the replay window, 104 boars died to predation, 51 to aging and eight to starvation. Their median energy fell from 0.56 at year 410 to 0.20 at year 414, when only two remained. More than half of the escape moves started within two tiles of the map boundary. Fewer than one in ten failed to gain distance from the predator. The collapse followed sustained predation in an isolated habitat.

A young-boar dispersal pilot started from the exact year-400 checkpoint. It reused the fed young wolf's existing movement rule with boar maturity and same-species peers. At year 415, it retained ten boars compared with one in the control. At year 425 all nine natives remained, including seven boars across three 10×10 tile blocks. The checkpoint shows local persistence. Independent runs are in progress to measure prosperity and habitat distribution.

**PONYTAIL RESULT.** The opt-in `woodland_boar_dispersal` profile reuses the same maturity window, movement, and local peer checks as the wolf profile. It adds no saved fields, dependencies, or resource supply. The implemented fork matched the pilot through year 425. The new regression verifies that wolves cannot count toward a boar's peer group and that the Detour Search control retains its original behavior. The new native replay verified offline.

All five fresh development starts retained all nine natives at year 10. Three met all-nine prosperity. Wolves missed replacement on 211 and 947. The Detour Search control passed four of five in the earlier development cohort.

#### Boar dispersal with basilisk meal timing

At year 550 on detour seed 3541, basilisks still hunted and replaced losses. They made their last kill by year 563. Aging caused 46 of 56 deaths between year 550 and extinction, and the lineage produced no births after year 561. A fork from year 550 using small-meal timing alone held 12 basilisks at year 575. It produced 69 births in that fork and continued feeding on insects, seeds, roots and prey.

On the same 3541 checkpoint, combining the existing young-boar dispersal and basilisk meal timing rules retained all nine natives at year 575, including 11 basilisks and five boars. The combined rule also retained all nine in the 3623 fork at year 425. It held 31 boars across five 10×10 tile blocks. Boars resumed eating leaves and fruit by year 421. These are paired tests of two specific failure windows. The `woodland_foraging` preset runs the same two rules from founding for independent calibration.

**PONYTAIL RESULT.** Foraging reuses two existing mechanisms through a single opt-in profile. It adds no state, dependencies, or resource transfers. The implementation matched both checkpoint pilots. Three targeted tests passed, and Foraging and Young-Boar Dispersal recordings verified offline.

All five Foraging development starts retained every native at year 10. All nine thrived on 5, 593 and 3061. Wolves missed replacement on 211 and 947. Boars also missed replacement on 947. The three qualifying exact checkpoints advance to year 50.

## Pass 4D convergence closeout

The Pass 4C control on seed 2243 had all nine thriving at year 500. Its exact year-502 continuation showed the share of hungry adult wolf scans with reachable prey fall from 65.6% to 23.3% before extinction. In the final window, kills and sharing returned 34.83 energy against 49.50 in upkeep and 3.30 in strikes. Millennia-scale persistence was not established by the year-500 result. [Published Pass 4C collapse trace](https://github.com/biggpower08/EVOLVE/blob/894db96eca042b4bdd8d8e01b713d131d1972142/CALIBRATION.md#seed-2243-extinction-diagnostics)

Pass 4D found two recurring routes to the same energy deficit. Seed 2203 had plenty of prey on the map and zero visible contacts in 1,789 hungry adult scans. In the seed-211 failure window, all 1,436 hungry adult scans had reachable prey, but 258 hunts yielded 39 strikes. Seventy-five of 77 fatigue abandonments preceded the pursuit deadline. The deadline-only and combined patrol ablations lowered timer failures but moved some losses into exhaustion or spatial isolation. Bypassing the close encounter gate on 3613 wiped out boars. A separate earlier recovery test on 211 still lost the wolves and reduced its number of meals. These tests support preserving prey refuges and improving decisions about when to commit to a hunt.

### Longer Wolf Patrol validation

| Horizon and cohort | Started or advanced | All nine persisted | All nine thrived |
| --- | ---: | ---: | ---: |
| Year 10 development | 5 | 5 | 5 |
| Year 10 unseen | 4 | 4 | 3 |
| Year 50 development | 5 | 5 | 5 |
| Year 50 unseen | 4 | 4 | 4 |
| Year 100 development | 5 | 5 | 4 |
| Year 100 unseen | 4 | 3 | 3 |
| Year 500 selected unseen | 3 | 2 | 1 |

The matched Young-Wolf Dispersal controls passed all-nine prosperity on three of four unseen seeds at year 10 and two of four at both years 50 and 100. At year 500, Longer Wolf Patrol's seed 4001 had all nine thriving. Seed 4013 kept all nine, but only eight met prosperity. Its seven basilisks had a late replacement ratio of 0.861. Seed 4073 lost wolves at tick 21,545 (year 448.85). The original unseen cohort included seed 4049, which lost wolves at year 83.88. Counting that earlier failure yields two of four all-nine persistence and one of four all-nine prosperity at the year-500 gate. The early-stop trials do not have a final-window prosperity score.

### Comparing the final wolf failure with a successful trajectory

Exact year-425 replays of seeds 4073 and 4001 matched the archived annual censuses. Both used Longer Wolf Patrol from founding and ended at the same tick, 21,545. Seed 4001 went on to meet all-nine prosperity at year 500. The cause counts distinguish death before and after species maturity.

| Year 425 to tick 21,545 | 4073, failed | 4001, persisted |
| --- | ---: | ---: |
| Opening and ending wolves | 18 → 0 | 14 → 15 |
| Hungry adult scans with reachable prey | 2,346 / 6,596 | 4,063 / 5,794 |
| Hunts / strikes / kills | 567 / 457 / 189 | 649 / 508 / 209 |
| Energy from kills, shares, carrion and plants | 108.42 | 128.73 |
| Energy spent on upkeep and strikes | 131.70 | 115.77 |
| Recovery action ticks | 47 | 213 |
| Births / deaths | 50 / 68 | 54 / 53 |
| Adult / juvenile starvation deaths | 30 / 6 | 3 / 0 |

The successful wolves had substantially more reachable boar contacts and gained 27.86 energy from roots through the existing finite resource and heritable digestion rules. This measures a different feeding mix. Its causal contribution remains untested. Slimes and boars remained abundant at wolf extinction. During the same window, drakes killed 43 slimes and 140 boars on 4073, compared with three slimes and 200 boars on 4001. Both predators drew from the same prey, but these counts do not establish how much competition caused the wolf decline. The failing seed's major measured deficit was adult nutrition, with additional juvenile losses.

The other profiles did not supply independent repeatability. On 3821, Young-Wolf Dispersal and Basilisk Meals both met all-nine prosperity at year 500. The Basilisk Meals development continuations lost a native on all three seeds before year 350. Young-Wolf Dispersal lost drakes on 3851 at year 414.10. Foraging met all-nine prosperity on three qualifying development continuations at year 50, from five original starts. The close-range slime pilot left the terminal drake extinct on both late checkpoint forks, despite widening the set of targets on 3061.

The remaining architecture couples local prey sensing, population-based pursuit odds, fatigue, meal timing, and reproductive readiness across several independent gates. Each is biologically interpretable, but a lineage can pass one and quietly fail the next. The best next experiment is a simpler commitment check based on reachable prey, predicted strike cost and expected edible yield, using the same finite transfer ledger. Measure exhaustion and recruitment separately. The separate satiety and territorial checks on drakes should be simplified only if an exact replay isolates a faulty interaction. Preserve the current ranges and criteria for historical presets. No further tuning or 2,000-year screening was started for closeout.

## Pass 4E energy-aware hunting

`woodland_energy_hunt` inherits Longer Wolf Patrol. The local selector still applies cover, daylight and the land-route check. New pursuits estimate approach ticks from distance and current speed, then use prey health and the existing strike interval to budget strikes. Fatigue and recent local hunt memories discount expected edible energy. The decision compares the return per tick against reachable carrion and nearby plants. A hungry predator with no profitable alternative can accept a marginal hunt. The existing scarcity roll, strikes, pursuit exits, satiety and reproduction still apply. An active pursuit stays on its target. The new route checks substitutable food before allowing voluntary recovery.

### Exact-checkpoint diagnostics

Every row for a seed starts from the same saved world and ends at the same tick. Seeds 4073 and 4001 start from Longer Wolf Patrol at year 425. Seed 2203 starts from Stabilization at year 10. Seed 211 starts from Basilisk Meals at year 18. Each fork changes the selected profile while retaining the starting world and random streams. The comparison on 2203 therefore does not replay the original Coevolution seed from founding. Reach uses hungry adult scans. Events, energy and replacement include all wolf ages. Direct kills exclude sharing. Upkeep and strikes are measured engine costs. The table does not separately add movement surcharges or breeding costs.

| Seed, endpoint | Profile | Reachable / hungry | Hunts / abandoned | Strikes / kills | Food energy | Upkeep / strikes | Adult / juvenile starvation | Births / deaths | Wolves |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4073, tick 21,545 | Patrol | 2,346/6,596 | 567/36 | 457/189 | 108.42 | 121.65/10.05 | 30/6 | 50/68 | 0 |
| 4073 | 4C | 3,008/6,494 | 712/25 | 756/305 | 160.93 | 163.10/16.63 | 22/4 | 70/68 | 20 |
| 4073 | Energy-aware | 3,218/7,574 | 747/41 | 848/335 | 168.32 | 169.64/18.66 | 36/4 | 79/77 | 20 |
| 4001, year 435 | Patrol | 1,562/2,858 | 192/21 | 162/65 | 53.89 | 43.16/3.56 | 0/0 | 22/26 | 10 |
| 4001 | 4C | 1,447/2,023 | 158/17 | 147/51 | 44.67 | 33.94/3.23 | 0/0 | 16/19 | 11 |
| 4001 | Energy-aware | 951/2,318 | 165/25 | 133/51 | 46.43 | 38.48/2.93 | 2/0 | 19/20 | 13 |
| 2203, year 16 | Patrol | 366/1,690 | 112/5 | 70/31 | 20.02 | 21.74/1.54 | 11/0 | 13/20 | 13 |
| 2203 | 4C | 83/1,557 | 10/0 | 3/1 | 1.44 | 11.73/0.07 | 12/0 | 0/20 | 0 |
| 2203 | Energy-aware | 216/1,580 | 76/5 | 65/27 | 14.87 | 18.36/1.43 | 11/0 | 11/20 | 11 |
| 211, year 26 | Patrol | 1,537/1,804 | 211/78 | 42/19 | 14.83 | 18.78/0.92 | 12/1 | 7/21 | 1 |
| 211 | 4C | 1,897/1,995 | 339/122 | 73/38 | 27.00 | 26.20/1.61 | 12/4 | 19/23 | 11 |
| 211 | Energy-aware | 2,165/2,266 | 314/120 | 76/38 | 28.35 | 28.33/1.67 | 13/4 | 21/25 | 11 |

Energy-aware wolf abundance began and ended at 18→20 on 4073, 14→13 on 4001, 20→11 on 2203 and 15→11 on 211. All nine natives persisted in all four new forks. On 4073, the new rule continued hunting and converted 335 kills, but the food ledger still fell short by 19.98 before reproduction and other costs. Coevolution also retained 20 wolves with fewer adult starvation deaths. All three forks began with seven boars. The Energy-aware fork ended with 10, compared with 33 in Patrol and 28 under 4C. These are population responses with competition still present. On 211 the candidate improved strike conversion and food intake relative to Patrol and matched the 4C kill and final wolf counts. On 2203, fewer accessible encounters coincided with fewer kills and a larger energy deficit than Patrol.

A checkpoint-only comparison retained the old target switching while applying the energy check to initial pursuits. On 4073 that variant made 295 kills and ended with 17 wolves, compared with 335 kills and 20 wolves when remaining committed to one target. On 4001 it made 87 kills and ended with 18 wolves, compared with 51 kills and 13 wolves with a fixed target. Both variants ended with 11 wolves on 2203 and 211. The fixed-target rule was frozen before the unseen cohort so a change of target could never bypass the initial commitment check.

### Fresh-seed gate

On development seeds 5, 211, 593, 947 and 3061, Energy-aware Hunt retained all nine at year 10 in all five trials. Two trials met all-nine prosperity (211 and 3061), compared with all five under Longer Wolf Patrol. Wolves missed replacement on 5 and 593. Boars on 947 missed the 0.90 replacement threshold with 0.898. All nine surviving and all nine thriving are counted separately.

All three profiles retained all nine natives on the four untouched year-10 starts. Energy-aware Hunt and Longer Wolf Patrol both had all nine thriving on 4201, 4211 and 4253. Wolves missed replacement on 4231 under both profiles. Coevolution passed on all four seeds. The three common qualifiers advance as matched comparisons. Seed 4231 counts as a failed early prosperity gate for Energy-aware Hunt and Patrol, and its Coevolution run has no matched continuation in this pass.

Across the four unseen starts, Energy-aware wolves made 360 kills from 1,602 hunts. Patrol made 347 from 1,724. Adult starvation fell from 38 to 32 and juvenile starvation rose from zero to one. Food energy and measured upkeep plus strike expenditure rose together, from 206.46 and 207.81 under Patrol to 211.65 and 213.32 under Energy-aware Hunt. The hunt count discount therefore coincided with slightly better conversion, with little change in the aggregate energy ratio. The candidate still missed wolf replacement on 4231 despite making 79 kills, up from 70 in Patrol.

### Fifty- and 100-year gates

At year 50, every matched Energy-aware and Patrol run retained all nine natives and passed all-nine prosperity. In Coevolution, 4201 lost basilisks at year 46.38, 4211 lost drakes at year 35.33, and 4253 passed. The two qualifying Energy-aware development seeds, 211 and 3061, both retained all nine thriving through year 50. The original development denominator was five seeds.

At year 100, each of the three continued Energy-aware runs still had all nine natives. Seed 4201 had all nine thriving. Seeds 4211 and 4253 each retained five drakes, with late replacement ratios of 0.883 and 0.839. Energy-aware Hunt therefore passed persistence in three of the four original unseen trials and all-nine prosperity in one of four. Seed 4231 had no year-100 observation because it missed the first gate. Longer horizons were gated off and the candidate was frozen throughout validation.

The assumption that a better hunting commitment rule would transfer to whole-food-web replacement failed the unseen year-100 gate. Between years 50 and 100, the drakes on 4211 and 4253 made 362 and 262 kills. Their food intake exceeded measured upkeep and strike costs by only 1.07 and 1.75 energy before reproduction and other costs. Satiety alone blocked 3,604 and 1,707 reached reproduction checks. A territorial rival alone blocked 4,175 and 3,554. The gates indicate interacting nutritional and recruitment constraints. The diagnostic cannot establish the independent effect of relaxing either constraint.

Longer Wolf Patrol retained all nine on all three continued seeds and passed all-nine prosperity on two, 4201 and 4211. On 4253 its basilisk missed replacement, while the drakes qualified. Coevolution retained all nine thriving on 4253, its only year-50 qualifier among the matched seeds. The same-period drake data show that a whole-lineage energy total is an incomplete predictor. On 4211, Energy-aware drakes made 362 kills versus 310 under Patrol and still replaced losses more slowly (0.883 versus 1.071). On 4253, both controls met drake replacement (0.968 in Patrol and 0.980 in Coevolution), compared with 0.839 under Energy-aware Hunt. The matched evidence supports a change in drake demography during this trial. It does not isolate a single cause such as energy, age structure, or territorial overlap.

```powershell
python -m woodland calibrate --seeds 5,211,593,947,3061 --ecologies woodland_energy_hunt --years 10 --jobs 2 --out runs/pass4e-dev-10
python -m woodland calibrate --seeds 4201,4211,4231,4253 --ecologies woodland_energy_hunt,woodland_wolf_patrol,woodland_coevolution --years 10 --jobs 3 --out runs/pass4e-heldout-10
```

## Pass 4F reproductive ecology diagnostic

Reproduction in these presets uses one parent. The engine has no sex, partner search, or mating requirement. Drakes mature at 100 ticks and age out at 414. Birth deducts 0.25 parent energy and starts the existing ten-tick cooldown. The engine checks energy, hydration, health, territory, fatigue and active satiety before the density-dependent birth draw. Priority actions can prevent even an otherwise eligible animal from reaching that draw.

### Archived years 51–100

Counts are drake decision ticks, not individual drakes. “Clear before” counts checks with no failed eligibility conditions before priority actions. “Clear reached” counts checks that reached reproduction with no failed conditions. The conditional draw misses are reached-clear checks minus births. The last two columns count checks where exactly one named condition blocked a would-be draw. They do not count births that would have happened if the gate were removed.

| Profile and seed | Drake births / deaths | Aging deaths | Clear before / reached | Draw misses | Territory only | Satiety only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Energy-aware 4201 | 89/95 | 85 | 1,824/1,736 | 1,647 | 4,396 | 6,744 |
| Energy-aware 4211 | 91/103 | 70 | 1,539/1,486 | 1,395 | 4,175 | 3,604 |
| Energy-aware 4253 | 52/62 | 50 | 594/546 | 494 | 3,554 | 1,707 |
| Patrol 4201 | 80/78 | 61 | 1,148/1,103 | 1,023 | 5,546 | 3,288 |
| Patrol 4211 | 90/84 | 50 | 1,045/978 | 888 | 3,710 | 1,852 |
| Patrol 4253 | 91/94 | 79 | 1,488/1,418 | 1,327 | 5,855 | 2,720 |

Energy-aware drakes on 4211 produced one more birth than Patrol and had 20 more aging deaths. On 4253, the candidate had 872 fewer reached-clear checks and 39 fewer births than Patrol. Both single-veto counts were also lower on the failing 4253 trajectory. The year-100 checkpoint started with three mature drakes on Energy-aware 4253 versus nine in Patrol. Energy-aware 4211 started with five mature drakes versus nine in Patrol. Older animals' losses and the number of adults available to breed help explain the raw gate counts.

Among mature Energy-aware drake checks that reached reproduction, territory and satiety overlapped 9,029 times on 4211 and 7,723 on 4253. Low energy and satiety overlapped 11,725 and 7,013 times. Cooldown was present in 779 and 451 checks. These counts can include further simultaneous failures. The successful Energy-aware 4201 comparison had 9,339 checks with both territory and satiety, so their overlap alone does not distinguish a failing trajectory.

### Year-100 checkpoint ablations

The experiment opened each arm from the same serialized state within its seed and profile and ran ten years. A used the prior Nutrition reserve definition for drakes: current energy minus birth cost must still meet the gene-adjusted energy threshold. This tests the retained energy store as the sustained nutritional reserve. B removed only the drake fertility veto for nearby adults. Territorial behavior, the density term, cooldown, and birth cost stayed active in every arm. These are diagnostic overlays in a headless tool. They are unavailable as ecology presets.

| Profile and seed | Control births / deaths | Reserve births / deaths | Territory births / deaths | Ending drakes, control / reserve / territory | Natives thriving at 110, control / reserve / territory |
| --- | ---: | ---: | ---: | ---: | ---: |
| Energy-aware 4201 | 22/12 | 19/12 | 31/15 | 18 / 15 / 24 | 9 / 9 / 9 |
| Energy-aware 4211 | 8/5 | 5/6 | 17/14 | 8 / 4 / 8 | 9 / 8 / 9 |
| Energy-aware 4253 | 14/6 | 1/5 | 24/19 | 13 / 1 / 10 | 9 / 7 / 9 |
| Patrol 4201 | 21/21 | 16/18 | 28/25 | 16 / 14 / 19 | 9 / 9 / 9 |
| Patrol 4211 | 20/22 | 10/17 | 26/22 | 11 / 6 / 17 | 9 / 8 / 8 |
| Patrol 4253 | 14/14 | 9/13 | 27/25 | 13 / 9 / 15 | 9 / 8 / 8 |

Prosperity uses the existing trailing 50-year window. Each year-110 score includes 40 pre-intervention years, so fork-window recruitment, mortality and abundance are the primary causal comparisons. Every unchanged population retained all nine species and met all-nine prosperity by year 110. The reserve arm lost basilisks on Patrol 4211. All other arms persisted.

The reserve lowered births in all six pairs and did not produce a repeatable recruitment benefit. On Energy-aware 4253 it reduced measured drake food intake from 37.86 to 9.39 as drake numbers declined. The territory ablation increased drake births in all six pairs. On Energy-aware 4253 it also increased deaths from six to 19, with 15 starvation deaths. Drake food intake rose from 37.86 to 40.63, but upkeep plus strikes rose from 36.76 to 47.50. The minimum boar census fell from 10 to five. Basilisk replacement missed prosperity in both Patrol 4211 and Patrol 4253 territory forks. On Energy-aware 4211 the territory arm lowered ten-year drake abundance volatility from 0.47 to 0.23. It ended with the same eight drakes as the control and nine starvation deaths versus one.

The headless report records age-stratified energy, satiety, health, hydration, fatigue and cooldown, plus exact overlapping masks for every native animal species. It also records actual births, food energy by resource, cause of death, parent follow-up and newborn outcomes. A newborn still immature at year 110 is right-censored. Death on the maturity tick has its own count. On Energy-aware 4211, the unchanged fork had three newborns mature, zero die before maturity, and five still immature. The territory fork had 13 mature, zero die before maturity, and four still immature. On Energy-aware 4253 the corresponding counts were 14/0/0 for control and 22/0/2 for territory. More juveniles matured with the territorial veto removed, while the drake and prey outcomes did not support promotion.

During the unchanged Energy-aware forks, adult drake energy averaged 0.682 on 4211 and 0.751 on 4253. Their mean satiety was 1.08 and 4.58 ticks, respectively. Juvenile energy averaged 0.679 and 0.833. Thus the two failures entered recovery with different feeding conditions. The controls incurred 2.00 and 3.50 energy in birth costs. Of birth events with one-year parent follow-up, six of seven on 4211 and 12 of 14 on 4253 had a surviving parent. The territory forks had 12 of 16 and 22 of 24. These are per-birth observations, and a parent can appear in several observations. They show cases of parent loss after birth without establishing birth as the cause.

**Recommendation:** retain the current reproductive architecture and baseline limitations. The hard territorial veto suppresses real births, but removing it at once produced higher predator pressure and adult starvation. The tested reserve rule reduced viable birth opportunities. No combined test, fresh seed calibration, or long continuation was justified. A future diagnosis should track age structure and food access before treating an eligibility count as lost replacement.

### Retrospective drake recovery in long archives

The two Energy-aware populations with five drakes at year 100 retained eight and 13 in their unchanged year-110 forks. Energy-aware 4253 had already recovered from three low episodes between years 10 and 100. Patrol 4211 recovered from a low count beginning at year 23 only at year 34. A year-end count of five was therefore treated as a descriptive flag for this audit. The prosperity criteria remain unchanged.

Across nine previously recorded long trajectories, 35 of 39 episodes beginning with one to five drakes returned to at least six within ten annual samples. The remaining four ended in extinction. This selected archive includes two profiles on seed 3821 and contains both earlier successes and known failures. It measures recovery within those runs and does not estimate a population-wide extinction risk. The 3851 run ended between annual censuses, so its final episode uses the recorded extinction event.

| Trajectory | Annual census first at five or fewer in terminal episode | Exact extinction year | Births / deaths in the 50 years before the last full census |
| --- | ---: | ---: | ---: |
| 2243 Coevolution | 1,450 | 1,469.02 | 55/70 |
| 3061 Young-Wolf Dispersal | 805 | 817.23 | 62/75 |
| 3541 Detour Search | 1,109 | 1,115.125 | 71/87 |
| 3851 Young-Wolf Dispersal | 413 | 414.10 | 58/59 |

The same descriptive flag preceded both recovery and extinction. On 3851, drake replacement still exceeded 0.90 in the last complete 50-year window. Even the recent replacement ratio can therefore miss a rapid decline. On the four extinct trajectories, the terminal low-population interval varied from just over one year to about 19. Earlier late-drake traces showed both poor access to prey and deficits despite frequent encounters. Reserve and territorial ablations address neither failure consistently. Use sequences of census counts and the actual energy and age-specific event ledgers together when selecting future diagnostic checkpoints. No simulations were started for this audit.

#### Exact terminal replay on seed 3851

A follow-up replay from year 400 reproduced all archived annual native censuses and the drake loss at tick 19,877. From years 400 to 410, drakes selected reachable prey on 1,326 of 3,949 hungry scans. They made 80 fresh-meat feeds. Food returned 37.06 energy against 41.12 in measured upkeep and strikes. With 19 births and 20 deaths, the population went from eight to seven.

From year 410 to extinction, just 165 of 733 hungry scans selected reachable prey and none selected boar. Food returned 3.28 energy against 4.92 in measured upkeep and strikes. Six fresh-meat feeds followed 26 hunt starts. All seven remaining drakes died as adults: four from starvation, two from aging, and one from injury. There were no births. Only seven reached reproductive checks failed solely on satiety and 40 failed solely on territory. Twenty-one checks reached the birth draw with no failed condition. The collapse combined poorer meal access and conversion with a shortfall in replacement. Global prey abundance held up at the end, including 37 boars and 39 slimes. This replay supports investigating the local prey and energy deficit before revisiting either reproductive veto.

#### Which filters removed prey during the late declines?

Three exact replays reproduced their archived censuses and terminal tick. The diagnostic independently classified local contacts using the existing effective sensory radius, diet, refuge and visibility checks, then the land-route check. Each row counts scans with at least one candidate left at each step. Every reachable classification agreed with the engine's target selection.

| Seed and interval | Hungry scans | Prey in effective range before diet and cover | Allowed by diet and refuge | Visible | Reachable |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3851, years 400–410 | 3,949 | 3,456 | 1,741 | 1,473 | 1,326 |
| 3851, year 410 to loss | 733 | 690 | 191 | 191 | 165 |
| 3061, year 800 to loss | 1,822 | 1,313 | 1,003 | 1,003 | 1,003 |
| 3541, year 1,100 to loss | 4,350 | 3,183 | 545 | 545 | 392 |

In 3851's terminal interval, 690 hungry scans had prey nearby before the eligibility filters. There were zero in-range boar contacts. Slime contacts repeatedly failed the fallback diet or cover rule, and basilisk contacts were commonly rejected for robust prey health or dense refuge. The land-route check removed the last visible option on 26 scans. On 3541, diet and refuge removed the last option on 2,638 scans, and routes removed it on 153. On 3061, every scan with visible prey had a reachable option. Its earlier energy deficit therefore persisted after the access filters. These results narrow the diagnosis at each checkpoint. The previous close-range slime ablation still lost drakes, so the measurements do not support generally relaxing refuge rules.

#### When replacement failed on seed 2243

The final seed-2243 checkpoint preserves annual birth and death totals even though it cannot restore the individual drakes from the terminal window. Those totals reconcile with every annual drake census. Approximate rates use the mean of adjacent annual counts as exposure in drake-years and include both age classes.

| Census interval | Drakes at endpoints | Births / deaths | Births per drake-year | Deaths per drake-year |
| --- | ---: | ---: | ---: | ---: |
| 1,400–1,445 | 13 → 14 | 81 / 80 | 0.131 | 0.130 |
| 1,445–1,450 | 14 → 5 | 3 / 12 | 0.065 | 0.258 |
| 1,450–1,469 | 5 → 1 | 7 / 11 | 0.132 | 0.208 |

The sharp decline combined fewer births per drake-year with roughly twice the prior death rate. During the following 19 years, births per drake-year returned to their earlier level while deaths remained elevated. One final death at year 1,469.02 completed the loss. During years 1,445–1,469 the annual map-wide boar count stayed between 29 and 43 and the slime count between 41 and 53. The archive records four earlier drops to five or fewer after wolves disappeared. Drake counts recovered to six within ten years each time. The terminal decline began more than 900 years after the wolf loss. These annual totals put the strongest diagnostic window at years 1,445–1,450 and leave the mortality causes, age mix, and local meal access in that window unresolved. No simulation was started for this analysis.

```powershell
$checkpoints = @(Get-ChildItem runs/pass4e-energy-heldout-100/checkpoints, runs/pass4e-patrol-heldout-100/checkpoints -Filter '*.json' | Select-Object -ExpandProperty FullName)
python -m tools.reproductive_diagnostic @checkpoints --years 10 --jobs 6 --out runs/pass4f-forks
```

## Pass 3A measurements

| Ecology | Window | Seeds | All nine persisted | All nine thriving |
| --- | ---: | --- | ---: | ---: |
| Dispersal, 40×28 control | 10 years | 1, 2, 3, 42 | 0/4 | No complete trials |
| Wide Control, 80×56 with old rules | 10 years | 1, 2, 3, 42 | 0/4 | 0/2 completed trials |
| Feedback, 80×56 | 50 years | 1, 42 | 2/2 | 2/2 |
| Habitat, 80×56 | 50 years | 1, 2, 3, 42 | 4/4 | 3/4 |
| Habitat, 80×56 | 50 years | 101–104, unseen | 4/4 | 4/4 |
| Habitat, 80×56 | 100 years | 1, 2, 3, 42 | 4/4 | 4/4 |
| Habitat, 80×56 | 100 years | 1–20, development cohort | 20/20 | 20/20 |
| Habitat, 80×56 | 100 years | 101–104, unseen | 4/4 | 4/4 |
| Habitat, 80×56 | 500 years | 42, long pilot | 1/1 | 1/1 |
| Habitat, 80×56 | 500 years | 101–104, unseen | 4/4 | 4/4 |
| Habitat, 80×56 | 2,000 years | 42, long pilot | 1/1 | 0/1, eight of nine thriving |

The old-rule controls stopped after two native losses or ten years. Doubling both dimensions delayed the mean first loss from tick 231 to 339. The existing 40×28 rules repeatedly lost basilisks to predation and aging faster than recruitment could replace them. Enlarging the world alone still lost natives on every trial. The ten-year Feedback comparisons all retained nine natives with wide, compact, original founder counts, and faster-generation variants. No compact replicate reached eight thriving species, versus three of four with standard Feedback on the wider world. Habitat starts with 194 native animals, up from 97 in Dispersal, spread across four times the tile area. These comparisons establish that size and life history influence short-run performance and leave their long-run effects unresolved.

Habitat uses finite weather-driven forage, logistic patch growth, moisture-adjusted carrying capacity and density-dependent recruitment. Predators rest after a meal, favor locally available prey from more abundant populations, and hunt less often when that prey becomes scarce. Dense cover lowers detection. Animals can spend time drinking from wet soil, and consuming understory depletes the same resource pool from which it regenerates. Recruitment requires live, mature parents with sufficient energy and hydration. Species can still disappear permanently through resource competition, injury, predation, low reproduction or adverse weather. Generations are longer than in Dispersal. Creature artwork scales independently of movement, sense and contact distances.

Habitat sharpens crowding feedback relative to Feedback. Across the 20 development trials, mean animal abundance was 333–353 and the predator-to-other-animal ratio was 0.74–0.75. At seed 42, animal medians were 47–77 individuals across 46.5–70 occupied cells over years 51–100. Replacement ratios across all nine natives were 0.99–1.02. Across the nine species, 54 of 56 observed drought setbacks recovered inside three years. The annual mean soil-moisture index ranged from 0.02 to 1.00 and the understory resource index from 0.68 to 1.01. Each development trial used about 150–194 CPU seconds on the test machine.

In years 451–500 of seed 42, native replacement ratios rounded to 0.99–1.04 and the largest coefficient of variation was 0.205. Thirty-nine of 42 observed drought setbacks recovered within three years. The 500-year pilot used about 886 CPU seconds and establishes one long-run replicate.

Across the four unseen seeds at year 500, all 36 seed–species pairs met the abundance, recruitment, habitat, volatility and recovery criteria. The lowest final-window replacement ratio was 0.971 and the highest coefficient of variation was 0.230. In those windows, 202 of 206 drought setbacks recovered within three years. The complete measured batches are available under `runs/pass3a-heldout`.

### Species prosperity at the final checkpoints

The seed 42 columns cover years 1,951–2,000. Abundance uses median biomass for plants and fungi and median individuals for animals. Habitat uses median occupied tiles. Drought recovery counts qualifying setbacks that recovered within three years. The last column counts the unseen seeds that met every criterion in years 451–500.

| Native species | Median abundance | Habitat tiles | Births per death | Abundance CV | Drought recovery | Thriving on seed 42 | Unseen seeds thriving |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Wild grass | 282.245 | 342 | 0.996 | 0.199 | 7/8 | Yes | 4/4 |
| Thornbush | 215.268 | 249 | 0.999 | 0.188 | 9/9 | Yes | 4/4 |
| Glowcap | 177.340 | 199 | 1.000 | 0.167 | 7/7 | Yes | 4/4 |
| Slime | 64 | 62 | 0.989 | 0.120 | 3/3 | Yes | 4/4 |
| Horned boar | 66.5 | 62.5 | 0.971 | 0.101 | 2/2 | Yes | 4/4 |
| Armored beetle | 76 | 69.5 | 0.980 | 0.125 | 1/3 | Below recovery target | 4/4 |
| Basilisk | 51.5 | 50.5 | 0.978 | 0.093 | 3/3 | Yes | 4/4 |
| Direwolf | 52 | 51.5 | 0.983 | 0.112 | 5/5 | Yes | 4/4 |
| Drake | 45.5 | 45 | 0.964 | 0.112 | 5/5 | Yes | 4/4 |

The longer run resumed from year 545 and again from year 1,590 after interruption. Both batches ran headless with zero live API calls and completed the full horizons. The JSON reports, species CSVs and final checkpoints agree on the population totals. Seed 42 recovered from 42 of 45 measured setbacks overall in the final window. Each species qualifies on its own recovery record.

A separate five-year sandbox diagnostic forked the same year-100 seed 42 checkpoint and applied a single pulse cutting soil moisture by 90% and understory by 65%. All nine natives persisted through the pulse. By year three, the least recovered species was at roughly 93% of its matched control abundance and the mean understory index was 0.84 versus 0.86 in the control. The natural drought recovery measures above come from unedited trials.

### Experimental readiness

The eight initial and unseen trials passed the standard 50-year native warm-up check when its abundance window was evaluated on the recorded calibration data. At year 70 of seed 42, a saved native state supplied the same initial woodland, 24 newcomer founders, and weather to three offline arms. All three met the diagnostic integration criterion by year 20 after introduction and had nine surviving natives at year 90. Passive, random and heuristic arms finished with **73, 70 and 78 newcomers**, respectively. Directed carriers made up 0%, 30% and 46% of those populations. Those are matched outcomes from one seed. They establish viable introduction and observable strategy differences for this scenario. The standard century protocol still uses its original eligibility and scoring rules. See [comparison evidence](BUILD_STATUS.md).

### Design references

- Regrowing forage gives consumption a local limit and a way to recover. [NetLogo Wolf Sheep Predation](https://ccl.northwestern.edu/netlogo/models/WolfSheepPredation)
- Inheritable behavior and energy-funded reproduction carry individual choices into population outcomes. [The Bibites](https://thebibites.itch.io/the-bibites)
- Biomass from deaths can return to a shared resource pool. [The Life Engine](https://github.com/MaxRobinsonTheGreat/LifeEngine/blob/master/README.md)
- Predator–prey feedback and competing searches for food and water are visible in an individual-based simulation. [Sebastian Lague’s ecosystem simulation](https://www.youtube.com/watch?v=r_It_X7v-1E)
- Logistic feedback limits growth near capacity. Lotka–Volterra models describe coupled predator and prey cycles, and prey switching can relieve pressure on rare prey. Habitat adapts those ideas to individual decisions. [Logistic growth](https://openstax.org/books/biology-2e/pages/45-3-environmental-limits-to-population-growth) · [Lotka–Volterra case study](https://mc-stan.org/learn-stan/case-studies/lotka-volterra-predator-prey.html) · [Prey switching study](https://besjournals.onlinelibrary.wiley.com/doi/10.1111/j.0021-8901.2004.00944.x)

### Run or resume the staged trials

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m woodland calibrate --years 2000 --seeds 42 --ecologies habitat --jobs 1 --checkpoint-years 10 --resume --out runs/pass3a-long-pilot
& $py -m woodland calibrate --years 500 --seeds 101-104 --ecologies habitat --jobs 4 --checkpoint-years 10 --resume --out runs/pass3a-heldout
```

The headless commands advance existing checkpoints and record full-horizon results. Starting from a fresh output directory, omit `--resume`. Use `--budget-seconds` to run in CPU-bounded slices. Each slice stops at a completed simulated year. Checkpoints save the full world, random streams and cumulative diagnostics. For a new cohort, start at 50 years using the [README commands](README.md#native-only-calibration), then extend with `--resume` after each successful gate.

```powershell
& $py -m woodland compare --seeds 42 --interval 5 --decisions 4 --strategies passive,random,heuristic --native-checkpoint runs/pass3a-readiness-source.json --out runs/pass3a-readiness-repeat
& $py -m woodland run --resume runs/pass3a-long-pilot/checkpoints/habitat-42.json --years 2 --out runs/pass3a-observe
& $py -m woodland replay runs/pass3a-observe
```

The local results live under `runs/pass3a-dev-20`, `runs/pass3a-habitat-short`, `runs/pass3a-heldout`, `runs/pass3a-long-pilot` and `runs/pass3a-readiness`. `calibration.json` summarizes a batch, `species.csv` records replacement and causes of death, and `checkpoints/` retains complete state. The long pilot also preserves its complete 500-year report as `year-500-calibration.json`. An eligible checkpoint of year 50 or later can seed an unscored comparison. Extend the held-out cohort before judging long-run reliability and repeat the matched introduction on more seeds before ranking strategies.

## How a woodland qualifies

Persistence means all nine natives remained present throughout the run. The development aim is all-nine persistence on at least 80% of 20 seeds. The report also counts complete seeds with at least eight thriving species and with all nine thriving.

The following prosperity criteria apply per species to the last 50 years of each completed long run.

- Median late abundance must reach at least 30% of founding abundance, with a minimum of two individuals or biomass units. Patch abundance uses biomass.
- Median occupied habitat cells must reach at least 20% of the founding footprint, with a minimum of two cells.
- Recorded recruitment must cover at least 90% of deaths. Coefficient of variation in late annual abundance must stay at or below 0.55.
- When a recorded dry year causes an abundance setback of more than 10%, the report checks recovery to at least 80% of the previous abundance within three years. At least half of the observed setbacks must recover. A window without a qualifying setback reports drought recovery as unavailable.

These thresholds define a measurable game target. They do not alter reproduction, resources, founder counts, mortality, or the invasion score. Early termination at first loss proves an all-nine persistence failure. Its final-window prosperity stays unavailable, including any claim that the remaining eight would have thrived.

## Historical Pass 3 results

| Profile | Seed group | All nine persisted to 2,000 years | Median first loss | First-loss range |
| --- | --- | ---: | ---: | ---: |
| Legacy Pass 2 | Development 1–20 | 0/20 | 2.36 years | 1.67–2.85 years |
| Mosaic | Development 1–20 | 0/20 | 4.55 years | 2.40–9.44 years |
| Dispersal, selected | Development 1–20 | 0/20 | 4.83 years | 3.88–7.27 years |
| Legacy Pass 2 | Held-out 101–110 | 0/10 | 2.48 years | 2.08–3.38 years |
| Mosaic | Held-out 101–110 | 0/10 | 3.54 years | 2.10–5.46 years |
| Dispersal, selected | Held-out 101–110 | 0/10 | 4.82 years | 3.94–8.46 years |

All 90 trials in the table stopped after a native loss. The conclusion is failure of the all-nine persistence target, with no final-window prosperity observations. Dispersal was selected using development mean time to first loss, 241.2 ticks versus 235.85 for Mosaic. The held-out median and lower bound also improved.

The eight-species screen continued each Dispersal seed until a second irreversible native loss. It ruled out eight surviving natives at year 2,000 on **20/20 development seeds and 10/10 held-out seeds**. Median time to the second loss was 8.54 years on development seeds and 6.97 years on held-out seeds. The respective ranges were 3.94–23.96 and 4.33–32.23 years. These runs establish that the near-all persistence target also failed.

The first five development seeds screened attack intervals, hunting and reproductive thresholds, juvenile energy, water demand, nursery crowding, partial grazing, canopy litter, fungal dormancy, scavenging and habitat cover. All tested profiles lost a species before the screening horizon. The median first loss was tick 121 for Legacy, 161 for Balanced, 111 for Shelter, 172 for Productive, 141 for Woodland, 218 for Mosaic, 126 for Canopy, 158 for Refuge, and 159 for Guilds. The Dispersal pilot, which added shoreline detours and local juvenile settlement, reached a median of tick 211 and delayed the earliest loss across those five seeds from tick 115 to tick 186.

The baseline combined combat and reproductive recovery. Current profiles track separate clocks. Slower attacks, finite litter and carrion, and partial grazing reduced immediate collapse in Mosaic. The full seed 42 diagnosis still exposed imbalances. All 141 lost glowcap patches died by aging or grazing, including 135 grazing losses. Boar lost 251 to starvation. Basilisk and drake losses were mostly aging and wolf losses were aging and injury, consistent with poor replacement in those lineages. On the year-100 census, Mosaic retained grass, thornbush, slime and beetle. The slime and beetle counts of 358 and 105 were compatible with a degraded food web.

Dispersal shifted the main bottleneck. Basilisks were first to disappear in 26 of its 30 screened trials. Those trials recorded 301 basilisk births and 509 deaths, including 290 from predation and 218 from aging. This identifies survival and replacement of the basilisk lineage as a stronger calibration lead than increasing total animal abundance.

An Understory pilot made basilisks harder to detect in dense cover. It raised the five-seed median first loss to tick 237. All five seeds still lost a native by tick 443. The pilot did not receive an independent validation set, so Pass 3 selected Dispersal.

The full 100-year Mosaic repeat had four native species alive at the end. Only three met the diagnostic prosperity criteria during years 51–100. Thornbush, slime and beetle qualified. Wild grass was alive and had a late replacement ratio above one, but it recovered after only 40% of the recorded dry-year setbacks. The five extinct species failed the persistence requirement. This is a shorter diagnostic, and a large population on its own does not count as prosperity.

## Historical performance and commands

The original, populated first year of seed 42 took 2.15 seconds under `cProfile`. The fixed-step loop and sorting and filtering nearby contacts dominated that profile. Current rules look up candidates in a species-indexed spatial grid and select the nearest food and threats without sorting the entire neighborhood. The older deterministic rules remain available for existing snapshots.

A post-change two-year headless seed 42 sample kept all nine species active. Legacy averaged 132 animals and took 4.06 seconds wall time, 3.47 CPU seconds. Mosaic averaged 282 animals and took 7.84 seconds wall time, 5.80 CPU seconds. Parallel screens ran concurrently, so the CPU measurements are more representative than the elapsed times. The 100-year pre-optimization runs took 49.02 seconds for Legacy and 599.55 seconds for Mosaic. Most of the Legacy time was spent after animal collapse. Mosaic averaged 421 animals and peaked at 812 organisms across both 100-year runs. Its current timed repeat took 393.16 seconds wall time and 342.48 CPU seconds. These runs do not establish a runtime for a fully populated 2,000-year trial.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m woodland calibrate --seeds 1-20 --years 2000 --ecologies legacy,mosaic --jobs 5 --stop-on-loss --out runs/native-2000-dev
& $py -m woodland calibrate --seeds 101-110 --years 2000 --ecologies legacy,mosaic --jobs 5 --stop-on-loss --out runs/native-2000-heldout
& $py -m woodland calibrate --seeds 1-20 --years 2000 --ecologies dispersal --jobs 5 --stop-on-loss --out runs/dispersal-2000-dev
& $py -m woodland calibrate --seeds 101-110 --years 2000 --ecologies dispersal --jobs 3 --stop-on-loss --out runs/dispersal-2000-heldout
& $py -m woodland calibrate --seeds 1-20 --years 2000 --ecologies dispersal --jobs 5 --stop-after-losses 2 --out runs/native-eight-dev
& $py -m woodland calibrate --seeds 101-110 --years 2000 --ecologies dispersal --jobs 3 --stop-after-losses 2 --out runs/native-eight-heldout
& $py -m woodland calibrate --seeds 42 --years 100 --ecologies mosaic --jobs 1 --out runs/native-late-prosperity
& $py -m woodland calibrate --seeds 42 --years 2 --ecologies legacy,mosaic --jobs 1 --out runs/populated-speed
```

Each run writes per-profile parameters, seed results, failure and recovery measures, resource flows and wall/CPU times to `calibration.json`, plus per-species rates and census measures to `species.csv`. Omit the screening flags to run every seed to year 2,000.
