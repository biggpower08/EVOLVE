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

Both arms resumed from their exact year-100 checkpoints on seed 2243. Coevolution reached year 500 with all nine natives thriving and 1.007 wolf births per death over years 451–500. Search stopped at its first native loss, armored beetles at tick 9727 (year 202.65). It has no year-500 prosperity score. The cumulative CPU costs were 2,053 and 619 seconds, respectively. This is one qualifying held-out trajectory out of eight integrated seeds screened at year 10. The archived result and resumable checkpoints are in `runs/pass4c-final-2243-500`. The Coevolution arm later continued to year 2,000. See [the final census and prosperity scores](#seed-2243-native-continuation).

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

#### Verified 2,000-year resume preparation

Copy only `woodland_coevolution-2243.json` from the completed year-500 run into a new directory's `checkpoints/` folder. Build `plan.json` from that run with the ordered seed list `[2243]` and only its `woodland_coevolution` profile. Keep the original run directory intact. The Search control had already lost a native and did not qualify for continuation.

Two calls on the Pass 4C branch used that copy, the 2,000-year target, `--resume --stop-on-loss --checkpoint-years 1 --budget-seconds 1`, and one worker. Each stopped at its first saved year boundary, at year 501 and then 502. The final checkpoint retained all nine natives. Population, biomass, habitat range, recruitment, mortality, weather, and resource samples matched the original history through year 500. The archived checkpoint was unchanged. Rehydrating the new checkpoint reproduced its world hash `891b65de79658e1d69a8f0d11216b63b79815bbf62b4af36e45e242d4500bdbb`. The bounded probe has no 2,000-year persistence or prosperity result. Its restart files are in `runs/pass4c-2243-2000-readiness`.

#### Seed 2243 native continuation

The full native-only continuation used a copy of the verified year-502 Coevolution checkpoint on Pass 4C. It kept the original seed, state, rules, and accumulated samples. The run saves a resumable checkpoint every ten years and continues after native losses, so the final census and prosperity can be measured for the remaining species.

Direwolves were the first native loss at tick 25,511 (year 531.48). They entered the continuation with 16 individuals and then produced 65 births against 81 deaths, including 49 from starvation and 32 from aging. The year-500 all-nine prosperity result remains valid for its original window. The extinction rules out all-nine persistence at year 2,000 for this trajectory.

The run reached tick 96,000 at year 2,000. Drakes were the second and final native loss at tick 70,513 (year 1,469.02). From year 502 through their extinction, they produced 1,566 births against 1,582 deaths, including 1,251 from aging and 320 from starvation. Seven natives persisted through year 2,000, and all seven met the unchanged prosperity criteria over years 1,951–2,000.

| Native | Year-2,000 count | Median abundance | Median occupied cells | Births per death | Abundance CV | Thriving |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Wild grass | 347 | 276.255 | 346 | 1.001 | 0.025 | Yes |
| Thornbush | 264 | 213.123 | 259.5 | 1.011 | 0.032 | Yes |
| Glowcap | 214 | 174.717 | 206.5 | 1.002 | 0.045 | Yes |
| Slime | 37 | 45 | 43.5 | 0.991 | 0.113 | Yes |
| Horned boar | 54 | 51 | 49 | 1.011 | 0.055 | Yes |
| Armored beetle | 48 | 50 | 31.5 | 0.991 | 0.054 | Yes |
| Basilisk | 21 | 21 | 20 | 0.994 | 0.114 | Yes |
| Direwolf | 0 | 0 | 0 | — | — | Extinct |
| Drake | 0 | 0 | 0 | — | — | Extinct |

Median abundance uses biomass for plants and fungi and individuals for animals. The final window contained no qualifying drought setbacks, so drought recovery is unmeasured in this run. This is one native trajectory, and it fell short of both all-nine and eight-native persistence.

The year-2,000 checkpoint restored to world SHA-256 `59a089a05c22b259a1eca200e1cf3eb36e52675fddbb4c969d1a263329e43db9`. The demographic, biomass, occupied-cell, weather, and resource records matched the original checkpoint through year 502. Recalculating each final-window criterion independently reproduced every prosperity flag. The continuation used approximately 6,076 CPU seconds and made zero live AI calls. The report and checkpoint are in `runs/pass4c-2243-2000`.

To reproduce the continuation, copy the verified year-502 `plan.json` and checkpoint into a new run directory, then run this on Pass 4C:

```powershell
python -m woodland calibrate --seeds 2243 --ecologies woodland_coevolution --years 2000 --jobs 1 --resume --checkpoint-years 10 --out runs/pass4c-2243-2000-repeat
```

#### Seed 2243 extinction diagnostics

An instrumented headless replay from the exact year-502 state reproduced the annual population of every native through year 531 and the direwolf extinction at tick 25,511. The trace reads the existing contact selector and events without changing their decisions or consuming random draws. A hungry adult scan below the hunt energy threshold with no active satiety was counted as reachable when the selector returned a prey target. The feed and mortality columns cover all ages.

| Window | Hungry adult wolf scans | Reachable prey | Median nearest prey, tiles | Kill meals | Births | Starvation deaths |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Years 503–512 | 2,206 | 1,447 (65.6%) | 6.6 | 44 | 15 | 12 |
| Years 513–522 | 2,363 | 734 (31.1%) | 13.6 | 122 | 31 | 14 |
| Years 523–531.48 | 2,476 | 578 (23.3%) | 19.9 | 68 | 19 | 23 |

The wolves briefly rebounded from nine at year 512 to 15 at year 522. During the terminal window, they credited 34.83 energy from kills, sharing and carrion against 49.50 in upkeep and 3.30 in strike costs. Patrol occupied 2,248 wolf ticks. Only five recorded pursuits explicitly ended after losing contact, and none expired at the deadline. At year 531, 43 boars and 50 slimes were still alive. The collapse followed deteriorating local contact and a negative meal ledger despite ample prey on the map. Local access is a stronger lead than giving already-started chases more time in this case.

Drakes were still finding reachable prey on 1,064 of 1,164 hungry adult scans during the wolf's terminal window, and they persisted another 937.5 simulated years. The archived annual record changed from 84 drake births and 80 deaths in years 1,370–1,419 to 55 births and 70 deaths in years 1,420–1,469. Only seven drakes were born against 11 deaths after year 1,450. The final individual disappeared shortly after year 1,469. At every annual census in the last 50 complete years before extinction, the map still held boars, slimes, beetles and basilisks. Boars never fell below 17. The terminal demographic deficit is established, but the recorded census cannot identify the cause of the late feeding or breeding shortfall. The continuation overwrote its rolling checkpoint and retained no pre-extinction state near year 1,469. The year-502 replay supplies an early drake reference rather than a trace of that late failure.

Local diagnostics are in `runs/pass4c-2243-extinction-diagnostics`. The headless traces used no live AI calls and no ecology changes.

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
