# Woodland Lab prototype evidence

## Native replay

The 10-year seed 42 recording is in `runs/woodland-demo`. Its opening frame contains all nine native lineages. The uninterrupted run, an independent repeat, and a resume from year five all ended at `97f5cb21577b0dfcad250cefa43e6ebf35fefbd128cf74fa4b7d1d4c210409cb`. Seed 43 changed the terrain. The per-year ledger checked births and deaths against the census, with biomass tracked separately.

The first loss was the horned boar at tick 122, about 2.54 years in. Its last death was predation. The replay timeline and event log keep that loss visible. The 10-year run took 6.84 seconds, peaked at 678 organisms and patches, and wrote about 2.35 MB. A 100-year headless profile took 22.51 seconds and wrote about 6.16 MB. Linear extrapolation gives about 7.5 minutes for 2,000 years at that profile's workload. Most of the profile ran after the animal population collapsed, so runtime for a populated trial remains open.

## Matched comparisons

The one-year desktop trial in `runs/human-desktop` recorded a Water storage choice and replayed to the same final state hash without a provider. Replaying the human arm in `runs/human-comparison` reproduced it under the same benchmark conditions.

| Seed 42, one year | Introduced survivors | Decision source |
| --- | ---: | --- |
| Human | 21 | Pygame input |
| Passive | 19 | Fixed Hold |
| Heuristic | 21 | Dry-season rule |
| Synthetic model | 15 | Mock response |
| Example Python policy | 23 | Recent-snow rule |

The human decision predicted population growth. The population fell from 24 to 21, including four Water storage carriers. Its exact-state Hold branch fell to 19. The directed branch also lost glowcaps during that interval. These figures are unscored observations from one seed. All five arms made zero API calls. Decision logs, prediction outcomes, and counterfactuals are saved beside the CSV.

The full three-seed smoke comparison in `runs/smoke` matched weather and starting states across passive, random, heuristic, and synthetic model strategies. On seed 43, the random arm finished with 140 newcomers. The other eleven arms lost the newcomers. No API calls were made, and the preset produced no ranking.

The standard seed 42 warm-up in `runs/woodland-standard` failed the native persistence screen. The score thresholds stayed fixed. There is no qualifying 2,000-year result or strategy ranking from this run. The 20-decision schedule was exercised separately in a deterministic test fixture. The optional Gemini transport was verified with synthetic valid, malformed, timed-out, and missing-usage responses. No live request or real API cost was measured.

## Checks

- Seven pytest tests passed, including deterministic resume, terrain and weather effects, food-web interactions, inherited genes, danger memory, decision validation, extinction, sustained scoring, and the live Pygame-to-replay flow. This Windows profile required an accessible temp directory. The verified command was `python -m pytest -q --basetemp runs/pytest-release`.
- The Pygame opening frame and intervention panel rendered in the Windows desktop driver. Native and human recordings reproduced their final state hashes offline.
- The package wheel built, installed dependencies passed `pip check`, and Git ignored `.env`, local env variants, and run outputs.

The [README](README.md) has the setup, play, replay, comparison, and optional model commands.

## Desktop programs and varied worlds

The resizable viewer now gives the map a 960 × 672 pixel drawing area and shares the controls between live play and replay. The seasonal terrain, canopy, and shores use the existing seeded tile data. The sidebar exposes seven named controllers. Forage Planner and Winter Warden also run headless using the same policy functions.

Nine pytest tests passed. Two unseeded CLI runs produced different seeds and lake footprints. A desktop trial selected Winter Warden through the sidebar, logged its insulation choice, and replayed to the same state hash. A separate unscored one-year seed 42 comparison ended with 18 newcomers for Forage Planner, 23 for Winter Warden, and 19 for Hold. All ran offline.

**PONYTAIL RESULT.** One engine owns simulation state and runs unchanged under Pygame and all controllers. Run artifacts contain versioned snapshots and observations. Replays consume those artifacts entirely offline. There was no prior implementation to consolidate. Pygame is the only runtime dependency. Ecological balance and populated long-run profiling remain open.

## Pass 3

- **Desktop.** A native, resizable launcher opens sandbox, human and automated experiments, comparison reports, replays and atlas settings. The map uses locally bundled [CC0 Kenney art](ASSETS.md), integer camera zoom, seasonal palettes, animated weather and an organism and species inspector. Desktop renders were visually checked for the menu, replay, editor, inspector and comparison.
- **Sandbox.** A native desktop trial spawned beetles, set rainfall, introduced 12 newcomers and selected Model Proxy. Its synthetic camouflage decision ran offline, resolved with three carriers among 36 newcomers and reproduced the final state hash. Checkpoints retain the live schedule and pending population ledger, and sandbox provenance excludes their recordings from ranked human arms.
- **Comparison.** A one-year seed 42 diagnostic under Dispersal preserved all nine natives in five paired arms. The newcomer counts were 84 for Hold, 84 for Forage Planner, 93 for Winter Warden, 80 for Model Proxy and 93 for the example Python program. Exact-state Hold branches and structured decision and prediction telemetry were saved. This was unscored and used zero API calls.
- **Standard eligibility.** Seed 42 was rejected at tick 258 after the last basilisk died. The standard warm-up ends early only when an irreversible native loss has already proved ineligibility. Eligible runs still require the locked 50-year warm-up.
- **Native prosperity.** The selected Dispersal profile improved the first-loss distribution across both seed sets. The 2,000-year native prosperity target remains unmet. [Calibration evidence](CALIBRATION.md) separates native persistence, late-window prosperity and short diagnostic measurements.
- **Validation.** Fourteen pytest tests passed. The wheel contained the packed PNGs, atlas manifest and license notices. Original native, edited sandbox and synthetic model recordings verified offline. All 30 selected-profile seeds lost at least two natives in the near-all persistence screen.

**PONYTAIL RESULT.** The engine still owns ecology and seeded state, the recorder owns run evidence, and the desktop uses the existing decision validator. Version 2 snapshots carry separate cooldowns, declared ecological profiles and sandbox provenance. Version 1 recordings still reproduce their original hashes. Local licensed assets, a bounded replay cache and a headless calibration harness were added without runtime dependencies or provider calls. Improving native recruitment and sustained prosperity remains open.

## Pass 3A

- **Native ecology.** Habitat introduces finite, weather-driven resources and soft carrying capacities, energy-funded density-dependent recruitment, prey switching, cover refuges and predator satiation. The size-only control still lost natives in all four trials. All nine natives thrived at year 100 on 20 development seeds and at year 500 on four unseen seeds. Seed 42 retained all nine through year 2,000, with eight thriving. The armored beetle fell below the drought recovery threshold. [Calibration evidence](CALIBRATION.md) contains per-species results and the commands used.
- **Offline introduction.** One preserved native state supplied matched starting and weather hashes for Passive, Wild Card and Habitat Scout. The arms integrated within the 20-year diagnostic window with 73, 70 and 78 newcomers and nine natives each. The structured report retains explanations, legal choices, predictions and their resolutions, and marks each arm unscored. Total provider calls were zero.
- **Desktop.** New seeded landscapes use 80×56 tiles, clustered vegetation, irregular shorelines, seasonal ground and smaller animated creatures. The map retains the dark green interface and cream type. The inspector marks variant inheritance and the founder baseline, and the population drawer, inspector and overlays can be toggled. Existing art sheets and license notices are bundled untouched.
- **Verification.** Twenty pytest tests passed. The built wheel contained the engine, artwork, atlas manifest and licenses. Installed dependencies passed `pip check`. Screenshots were inspected with winter terrain, the organism inspector, population graph and expanded map. Legacy and current recordings reproduced their final hashes.

**PONYTAIL RESULT.** Added one rules kernel that advances the existing world and entities, staying within the existing terrain, state, recorder and controller boundaries. Version 3 snapshots carry dimensions and satiation. Calibration checkpoints reuse snapshots and add the measurements required to reproduce the report. No new runtime dependencies. Longer experiments and the statistical reliability of any controller advantage remain open.

## Species recognition

The bundled atlas gives each species a distinct silhouette and palette on a 32×32 source grid. The map, census and inspector share those sprites. Zoomed animals and plants draw straight from the detailed source. The world supplies the organism’s map footprint and underlying traits. The default forest also has three evergreen and three autumn tree shapes. Select a census row and press **V** to locate that species at overview scale.

**PONYTAIL RESULT.** Reused the atlas loader, its supported 32-pixel format, inspector and overlay selector. Removed automatic recoloring and the intermediate downscale. One sprite sheet and one overlay mode were added. Simulation rules, saved state and controller inputs are unchanged.

**Seasonal outlines.** The viewer derives a cached, one-pixel border from each animal pose. It uses warm white on clear ground and dark red on snow. The border is drawn outside the authored sprite so species colors and pose details stay visible. This presentation change reuses the existing sprite and weather frame data.

## Pass 4 offline strategy results

Eleven controllers ran for eight simulated years each, with four two-year decisions. The 88 arms covered four scenarios and two established native checkpoints, seed 42 at year 70 and seed 101 at year 500. Within each seed and scenario, every controller had the same starting population and weather. These are two short matched replicates per scenario.

| Scenario | Highest mean newcomer population | Highest final newcomer population | Lowest mean native disturbance |
| --- | --- | --- | --- |
| Temperate | Adaptive, 75.69 | Natural Selection, 70.5 | Natural Selection, 3.83% |
| Drought | Opportunist, 71.00 | Opportunist, 69.5 | Minimalist, 3.98% |
| Winter | Expansionist, 71.88 | Expansionist, 73.5 | Custom Python, 3.74% |
| Scarcity | Wild Card, 76.63 | Ecologist, 73.0 | Minimalist, 4.07% |

The table averages each program across the two matched checkpoints. Native disturbance is the mean absolute relative deviation in yearly abundance against the native-only control, using biomass for plants and fungi. All 88 arms retained all nine natives. Twenty-four arms finished with living newcomers carrying at least two purchased adaptations. Of 80 decision-two comparisons against Hold from the exact pre-decision state, 24 interventions finished the interval with more newcomers, 24 with fewer and 32 with the same count. These results establish crossovers under the tested conditions. Longer schedules and more seeds are needed to measure their reliability.

Local evidence is under `runs/pass4-{seed}-{scenario}`. Each folder contains `results.csv`, yearly ledgers, decisions with costs and adoption, snapshots, and the decision-two Hold comparisons. The scenario path rejected the live provider, and the audit found zero API calls or invalid decisions in the matrix. Twenty-five tests passed, the wheel built, and sample Pass 3 and Pass 4 recordings reproduced their saved state hashes.

**PONYTAIL RESULT.** Extended the existing observation, validator, recorder and replay path. The opt-in snapshot stores a scenario, three reversible behavior settings, the ordered purchase plan, and each newcomer's adoption count. One rules module owns the shared budget and compatibility. It adds no dependency or separate simulation runner. Ordinary comparisons and the published Pass 3 snapshots keep their existing protocol.

### Tournament viewer

`woodland tournament-report` checks paired seeds, starting hashes, weather hashes, and decision schedules before exporting a standalone HTML report. It displays named strategies and tie-aware brackets by mean newcomer population, survival and native impact. The decision view uses the recorded justifications, point spend, inheritance adoption, and outcomes.

**PONYTAIL RESULT.** The report reads the existing comparison CSVs and replay logs. It adds a read-only CLI command and a bundled template. Twenty-six tests passed, the wheel packaged both report files, and browser checks covered metric switching, tied brackets, the decision view, and the mobile layout.

### 20-decision tournament results

Eleven named strategies completed 176 runs across temperate, drought, winter, and food scarcity. Each run used 20 one-year decision rounds. Seeds 1 and 2 started from their year-100 native checkpoints. Seeds 103 and 104 started from held-out year-500 native checkpoints. All four seeds were new to the Pass 4 strategy comparisons. Within a seed and condition, the arms shared their introduced state and weather. The different checkpoint ages are part of the seed comparison.

| Condition | Growth leader, all four seeds | Lowest native impact, all four seeds | Growth leader, held-out seeds |
| --- | --- | --- | --- |
| Temperate | Wild Card, 75.81 | Custom Python, 4.22% | Generalist, 75.85 |
| Drought | Preservationist, 67.38 | Preservationist, 4.53% | Preservationist, 67.00 |
| Winter | Wild Card, 69.06 | Custom Python, 4.55% | Expansionist, 69.68 |
| Food scarcity | Generalist, 75.36 | Minimalist, 4.31% | Adaptive, 76.08 |

Growth ranks by mean annual newcomer count from the same initial 24 founders. Native impact measures mean yearly abundance deviation from the native-only control. Survival was tied in all four conditions. Every newcomer population and all nine native species persisted for the full 20 years in every arm. These conditions distinguished growth and native impact more clearly than extinction resistance.

The local report is `runs/pass4-tournament-20/report.html`. It contains 3,520 named decisions with their recorded justifications, purchases, and outcomes. Filter the brackets by metric, condition, and seed cohort. All 176 arms had zero live AI calls and zero decision errors. The interrupted food-scarcity batch for seed 104 was rerun from its original checkpoint. Its eleven previously completed recordings, including the native control, reproduced their final hashes.

The comparisons used `--interval 1 --decisions 20` with each `--scenario`, one `--seeds` value, the matching `--native-checkpoint`, and `woodland/policy_example.py` for Custom Python. Run `woodland tournament-report runs/pass4-tournament-20 --held-out 103,104` to regenerate the HTML from the completed comparisons.

### In-game Strategy Library

The desktop Library reads the exported tournament and combines standings, brackets, strategy names, and decision justifications. Click a decision number for details or its year to start watching from that point. Wild Card defaults to its highest-growth run, temperate seed 2. Replays start by following a newcomer. The inspector shows current behavior and target, and the viewer can jump between recorded decisions.

Twenty-six tests passed. A desktop input check on the published tournament data opened Wild Card at year 109 while playing, followed its animal through a single-tick step, jumped to year 110, and returned to the library. The wheel includes the Library module.

**PONYTAIL RESULT.** The desktop reuses the report payload, existing Pygame viewer, and deterministic replay verifier. Detailed frames are indexed in a temporary in-process archive, and recorded choices drive playback without rerunning a controller. The saved tournament, original recordings, and simulation rules serve as the same source of truth.

Full-run playback now starts automatically. The library reports reconstruction progress and lets Escape cancel preparation. **Inspect this decision** opens paused. A desktop input check verified playback advancing from year 100 and a separate check verified cancellation returned to the library. The progress queue is local to the existing reconstruction job.

### Opening species choice and animal tracking

New unscored experiments ask the selected controller for a species and justification before introduction. Human players choose from the same three ecological niches. Meadow hare grazes grass, bramble boar browses thorns, and lantern slug feeds on fungi and litter. Founders are spaced near suitable resources. Their individual actions include feeding, resting, and seeking suitable cover. The matched passive arm starts from the selected species and identical founder snapshot. Existing ranked comparisons retain their original protocol.

An offline Model Proxy run chose meadow hare on seed 2. Across two one-year decisions its population grew from 24 to 80, and its matched passive arm ended at 78, with all nine native species present in both. This verifies the opening-to-recording flow. The short run does not establish long-term balance. The original temperate Wild Card tournament replay still reproduces its final hash. A Pygame input check verified human species selection, moving between replay decisions, following another newcomer, fitting the map, and exiting.

**PONYTAIL RESULT.** The controller reuses the existing decision schema and telemetry. The snapshot adds an optional species key, and frames identify the species for rendering. The engine retains one introduced lineage for census and inheritance. The viewer reuses existing camera and replay controls while exposing mouse-accessible navigation and the tracked animal’s current action. Custom atlases can supply species sprites or use the original silhouettes.

### Regional spectator prototype

The spectator desktop opens recorded 160×112 woodlands with Meadow, Wetland, Bramble Thicket and Deep Canopy habitats. Region labels derive from immutable terrain. Animals have a species-colored health bar and an amber hunger bar. Living vegetation has a species-colored vitality bar that tracks its biomass. Boar and wolves start in groups and regroup locally. Beetles and basilisks seek cover. The automated controller can introduce a small grazer or litter feeder, a large browser, or the rooted Amberleaf producer. Amberleaf recruits into suitable wet soil and supplies food to native grazers.

The menu now opens anonymous observations and saved recordings. Regional experiments capture every tick and reuse the replay reader for both directions, timeline seeks, and single steps. Older recordings use their saved frame cadence. The offline report retains strategy identity and decisions. A desktop input check advanced and rewound saved regional frames and confirmed that the strategy name and justification stayed out of the viewer. The established Wild Card recording reproduced its final hash.

In the seed 5 regional smoke run, Amberleaf grew from 24 founders to 86 patches in one simulated year. All nine natives were present at the end. Replay reproduced the final snapshot hash. The recorded frames include boar and wolf regrouping, beetle and basilisk hiding, and Amberleaf recruitment. A rendering check sampled the species colors for boar, grass, and Amberleaf along with the shared hunger color.

**PONYTAIL RESULT.** The regional preset owns the new dimensions and habitat rules. The producer uses the existing founder lineage, plant step, and inheritance. The spectator removes the configuration pages from the main menu and reuses the recording archive for playback. No new dependency or report storage was added. The new ecology has short-run checks, and long-term prosperity remains unmeasured.

### Permanent biomes and smoother playback

New spectator worlds use a seasonless 160×112 preset with permanent forest, desert, snowfield and wetland. A winding river connects the western edge to the lake. The map key shows the terrain palette. Snowfield travel slows locally and desert soil retains less moisture. Older records retain their original ecological rules.

On the same 49-frame 160×112 recording, median Pygame map drawing fell from 44.6 ms to 12.4 ms and the 95th percentile fell from 758 ms to 47 ms. This was a local rendering check, with the initial terrain raster included. A spectator input check verified that the map key toggles, movement reaches intermediate positions, and fast-forward and rewind visit the saved ticks. A new seed 2 run exercised the river and four biomes, retained all nine native species through its short run, and reproduced its final hash. The older regional recording and the Wild Card tournament replay also reproduced their final hashes.

**PONYTAIL RESULT.** The viewer caches backdrop pixels and bar sprites and interpolates recorded positions on one playback clock. The new ecology reuses the existing snapshot and weather shapes with an empty season field. Health and plant vitality reuse each species color, and the hunger bar uses its RGB complement. No report storage or dependency was added.

Fresh maps use seeded biome centers and a meandering river between two map edges. Floodplains and two shallow crossings follow the river. Six terrain previews showed different routes and snowfield placements. A new seed 18 run and a recording from the earlier lake layout both matched their final snapshot hashes.

### Spectator readability and replay pacing

New spectator runs keep weather fixed and use the biome to determine moisture and snow slowdown. The spectator uses a static backdrop for older recordings too. The reusable species key shows portraits and colors, and clicking an entry highlights and enlarges matching organisms in the overview. Status bars remain on by default and can be toggled for an unobstructed view.

The seed 5 run preserved all nine native species across two observed years, kept a single weather state across 97 frames, and reproduced its final hash. A Pygame input check verified play, rewind, fast-forward, timeline seek, the species key and highlighting, the status bar toggle, and animal focus. Over 98 warmed overview presentation intervals, the median was 16.8 ms, the 95th percentile was 23.0 ms, and the longest was 25.4 ms on the local SDL dummy display. Frame decoding measured separately fell from 7.54 ms to 2.11 ms at the median.

**PONYTAIL RESULT.** Stationary weather is a separate preset so historical simulation rules remain available. The display caches its sorted frame rows and draws vegetation beneath animals. The replay archive converts decoded frames to a private temporary format during loading. Saved files and deterministic verification still use the existing recording format. The species key and bar toggle are viewer-local controls.

### Lighter spectator populations

New spectator runs use 25% lower initial native animal counts and animal carrying capacities, with 18 introduced founders by default. Plant capacity is unchanged. At map-fit zoom, the seed 5 replay displayed 8-pixel beetle and lantern slug sprites alongside 16-pixel boars.

At the same horizon on seed 5, animal abundance fell from 422 to 316 with all nine native species still present. Native-only checks on seeds 2 and 18 showed 230 and 229 animals at year 2, compared with 297 and 325 under the preceding preset. Each retained all nine natives. These short checks do not establish long-term balance. The new recording and the preceding seed 5 recording both reproduced their final hashes.

**PONYTAIL RESULT.** A versioned ecology preset sets animal density for fresh runs. Existing population feedback and replay schemas are reused. The viewer uses species body sizes when applying a minimum sprite scale.

The next spectator preset reduced the default introduction from 18 to 14 founders and lowered native animal density further. The matched seed 5 run finished with 240 animals versus 316 in the preceding preset, with all nine natives present on both. Native-only seeds 2 and 18 also kept all nine through year 2. At map-fit zoom, the lantern slug grew from 8 to 12 pixels wide and the boar from 16 to 21. The engine uses the same movement and interaction distances.

### Clickable region census and event jumps

The spectator map key opens a biome's animal census and food patch counts and biomass at the current replay tick. Birth, hunt, and death lists are grouped by their recorded locations. Selecting an event pauses the timeline and marks its location. New hunt records distinguish pursuit starts from strikes. Older strikes can be located from the exact saved tick or an accompanying death record.

Desktop input checks opened the Wetland census and paged Forest births, then jumped to a birth at tick 98, a hunt at tick 159, and a death at tick 165. All three pauses showed their recorded map location. An older recording reproduced its final state hash, and the hunt test verified coordinates for both pursuit and strike telemetry.

**PONYTAIL RESULT.** The viewer reuses saved terrain and organism frames for region statistics. Event jumps use the existing frame index and camera. New pursuit and strike location data lives in the existing event log. The viewer stays read-only and simulation rules are unaffected.

### Species highlights and river crossings

Species rows in the regional and field censuses share the Species key highlight. Click again to clear it. The viewer draws a visible ring around matching organisms.

Slime and Lantern slug can swim in new spectator runs. They slow down and rehydrate in water, carry their destination across the channel, and return to land before breeding. Boars and other land species still require dry terrain. The crossing test exercised both swimmers and a boar. The seed 5 sample recorded Slime swimming, retained all nine natives, and reproduced its final hash. The earlier seed 5 recording also reproduced.

**PONYTAIL RESULT.** Swimming reuses the current movement, destination, and action fields with a versioned ecology preset. Census rows reuse the viewer's existing species filter.

### Followed-animal trails

The spectator draws a trail from the animal's last 48 saved samples. Recorded biome changes and feeding starts are clickable on the map and in the recent trail. A jump replays from two samples before the marked moment at normal speed with the same animal selected. Desktop input testing replayed Slime 243 crossing into the Snowfield and finding food, and the recording still reproduced its final hash.

**PONYTAIL RESULT.** A bounded, in-memory trail derives from the existing frame archive. Marker playback uses the existing frame index and follow camera. The log and simulation stay unchanged.

### Trail details, revised artwork, and regional strategy pilot

Footprints replace the trail line. Food markers use recorded meals, and hunt markers distinguish pursuits and strikes. Desktop input checks replayed a crossing, a named meal, and a Drake strike against an armored beetle. The bundled atlas replaces the Drake and Thornbush silhouettes.

The first regional pilot used seeds 5, 18, and 103, with two annual decisions after a two-year native warm-up. Arms shared 14 Lantern slug founders and a matched native-only reference on each seed. No controller made API calls. All arms kept the newcomers and nine natives through the short pilot, and all 12 arm recordings reproduced their final hashes.

| Program | Mean final newcomers | Mean native disturbance |
| --- | ---: | ---: |
| Natural Selection | 42.3 | 4.84% |
| Expansionist | 41.7 | 4.21% |
| Adaptive | 41.7 | 4.21% |
| Ecologist | 41.0 | 4.64% |

Native disturbance is the mean absolute fractional change from each seed's native-only reference. This pilot exercises the current spectator ecology and compares adaptation choices from a common founding state. It provides no long-term ranking or evidence about independent species selection.

**PONYTAIL RESULT.** The trail reads existing event names, the two sprites use the existing atlas, and the regional pilot reuses the comparison runner, investment model, recording format, and native-impact metric.
## Native food-web pilot

The `food_web` preset removes the shared understory food subsidy for predators. Diets determine feeding, predator births require recent predation, and encounters drop disproportionately as prey become scarce. Predator perception and search routes cover more of the 160×112 landscape. A larger primary-consumer founder population and recruitment capacity support the predator tier. Glowcap remains a decomposer, and litter continues to cycle through death and detritivore feeding. No population floor, fixed predator ratio, or reseeding is applied.

New spectator recordings use Hold after the newcomer is introduced by default. The same pre-existing inherited mutation mechanism applies to native offspring and the introduced lineage. Offline strategy arms can still intervene explicitly. Saved regional recordings retain their original ecology.

Native-only headless comparisons ran on seeds 5, 18, and 103 in both the previous `biomes_swimming` preset and the new `food_web` preset. At year 2 the old preset had 56–64 predators and 112–124 primary consumers. The new preset had 35–41 predators and 136–150 primary consumers. Across the 10-year measurement, the mean predator-to-primary-consumer ratio was 0.29–0.35 in `food_web` and 0.58–0.61 in `biomes_swimming`. Glowcap is counted separately from the producers.

| Seed | Producers at year 10 | Primary consumers | Predators | Predatory meals over 10 years | Native species thriving |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 618 | 122 | 36 | 278 | 8/9 |
| 18 | 619 | 102 | 50 | 263 | 8/9 |
| 103 | 611 | 124 | 42 | 241 | 8/9 |

All nine natives persisted through year 10 on all three seeds. Horned boar failed the recruitment criterion in every new run, with 0.78–0.87 births per death against the 0.90 threshold. The previous ecology passed the 10-year prosperity checks for all nine species on each seed. Each new food-web run logged over 2,000 births with natural mutations. This records heritable variation while survival and recruitment continue to depend on resource access, predation, condition, and inherited traits.

Four native-only runs reached year 50. Producers outnumbered primary consumers, which outnumbered predators at every sampled checkpoint. Seed 18 retained all nine native species. Seed 5 lost basilisk and drake, seed 103 lost drake, and the held-out seed 211 lost direwolf. The food web still needs work on rare-predator access to prey and boar replacement before longer prosperity trials. Fixed weather supplies no drought-recovery test.

```powershell
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 5,18,103 --ecologies biomes_swimming,food_web --years 10 --jobs 3 --out runs/food-web-calibration
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 5,18,103,211 --ecologies food_web --years 50 --jobs 4 --out runs/food-web-50
```

## Tracking and boar foraging

The `food_web_tracking` pilot keeps committed hunts on a reachable target, gives hungry predators multi-tick patrols, and lets sated predators rest. Boar prioritize reachable vegetation and can root for finite invertebrate food in woodland litter when hungry. Both mechanics use existing targets, destinations, and energy accounts. The older preset remains available for replay and matched controls.

In the seed 5 movement trace, wolves spent 264 organism-ticks on patrol, kept one course for 12.5 tiles, and spent no ticks regrouping or exploring. The control logged 100 regroup and 549 explore ticks. The tracking run recorded 95 boar rooting ticks.

| Previously unseen seed | Previous food web at year 50 | Tracking at year 50 | Boar births per death, tracking |
| --- | ---: | ---: | ---: |
| 269 | 7 thriving | 9 thriving | 0.94 |
| 347 | 8 thriving | 9 thriving | 0.95 |
| 461 | 7 thriving | 9 thriving | 0.97 |
| 593 | 6 thriving | 8 thriving | 0.96 |

All four boar populations met the prosperity criteria on the tracking preset. All four retained basilisk, direwolf, and drake. Seed 593 lost armored beetles at tick 1520. In separate diagnostic runs, seed 5 reached nine thriving species and seed 211 lost armored beetle and basilisk. These outcomes distinguish the movement and boar improvement from the remaining beetle and basilisk stability problem.

```powershell
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 269,347,461,593 --ecologies food_web,food_web_tracking --years 50 --jobs 4 --out runs/tracking-comparison
```

## Woodland refuges and predator recovery

The new regional default, `food_web_refuges`, keeps the tracking and boar behavior. Beetles seek reachable food under cover and can consume finite fungi in dense litter. That cover makes beetles and basilisks harder for drakes to spot. Dry-terrain water trips start based on time to the nearest shore. Drakes save their costly heat attack for strikes it can finish. Predation, defense, food, and reproduction still use the existing state and inherited traits.

The cover-only diagnostic exposed a separate cause of predator loss. On seed 947, six of seven initial drakes died of dehydration and the lineage was gone by tick 148. Earlier water seeking restored that lineage, but food shortages still eliminated drakes on seeds 211 and 1301. Both persisted through year 50 after the attack change.

| Final held-out seed | Natives thriving at year 50 | Boar births per death | Producers / primary consumers / predators at year 50 |
| --- | ---: | ---: | ---: |
| 1601 | 9/9 | 0.948 | 614 / 58 / 57 |
| 1723 | 9/9 | 0.983 | 591 / 106 / 61 |
| 1847 | 9/9 | 0.983 | 609 / 120 / 58 |
| 1973 | 9/9 | 0.972 | 592 / 104 / 59 |

All nine native species persisted on those four untouched seeds and the four earlier challenge seeds. Seven of eight runs met every prosperity criterion for all nine species. Seed 211 ended with two boar. Its boar birth-to-death ratio passed at 0.913, but its annual population volatility was 0.637 against the 0.55 threshold. Producers outnumbered primary consumers and primary consumers outnumbered predators in 406 of 408 annual samples, including starting populations. Two transient inversions occurred on seed 1601. The model uses natural fluctuations and has no population floors or reseeding.

The trials cover native-only, fixed-weather worlds through year 50. Drought recovery and longer-horizon prosperity remain open. A separate default spectator recording on seed 1601 reproduced its final state hash, and the earlier food-web and tracking recordings retained their saved hashes.

```powershell
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 1601,1723,1847,1973 --ecologies food_web_refuges --years 50 --jobs 4 --out runs/refuge-heldout-final
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 211,593,947,1301 --ecologies food_web_refuges --years 50 --jobs 4 --out runs/refuge-challenge-final
```

## Year-100 continuation

All eight `food_web_refuges` runs resumed from copies of their original year-50 checkpoints at tick 2400 and finished at tick 4800. The simulation used the ecology from commit `e7f3e88`. Each restored world reproduced its saved state hash. The resumed runs preserved every year-0-to-50 abundance, occupied-range, recruitment, and mortality sample. Prosperity was assessed over years 51–100 using the existing thresholds.

| Seed | Cohort | Natives alive / thriving at year 100 | First losses by species |
| --- | --- | ---: | --- |
| 1601 | Held-out | 9 / 9 | None |
| 1723 | Held-out | 8 / 8 | Armored beetle, year 97.85 |
| 1847 | Held-out | 9 / 9 | None |
| 1973 | Held-out | 9 / 9 | None |
| 211 | Challenge | 7 / 7 | Horned boar, year 52.56. Basilisk, year 98.29 |
| 593 | Challenge | 9 / 9 | None |
| 947 | Challenge | 8 / 8 | Basilisk, year 68.71 |
| 1301 | Challenge | 7 / 6 | Basilisk, year 57.54. Armored beetle, year 91.81 |

Seed 211 began the continuation with two horned boar. They died of aging at ticks 2434 and 2523, both at the modeled lifespan of 290 ticks. Their lineage produced zero offspring during the continuation. The other seven boar populations met the prosperity criteria, with 0.961–1.022 births per death over the final 50 years. On seed 1301, nine drakes remained at year 100 and their birth-to-death ratio was 0.888, below the 0.90 replacement threshold.

Four of the eight runs retained nine thriving species. Producers outnumbered primary consumers, which outnumbered predators, in all 400 annual samples from years 51–100. The tier ordering held even where individual species disappeared. The year-500 stage was conditional on nine-species prosperity and seed 211's boar recovery at year 100. The continuation ended at year 100.

The commands use copies of the original checkpoints. Resume validates the saved seed order in each `plan.json`.

```powershell
Copy-Item runs/refuge-heat-heldout-50 runs/refuge-100-heldout -Recurse
Copy-Item runs/refuge-heat-challenge-50 runs/refuge-100-challenge -Recurse
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 1601,1723,1847,1973 --ecologies food_web_refuges --years 100 --jobs 4 --resume --out runs/refuge-100-heldout
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 211,1301,593,947 --ecologies food_web_refuges --years 100 --jobs 4 --resume --out runs/refuge-100-challenge
```

## Active hunts and breeding territories

The `food_web_hunting` pilot gives basilisks a pause in cover before a lunge, wolves an interception move toward a fleeing animal's destination, and drakes a stalk and short, costly burst. Adult drakes move away from nearby rivals before breeding. Drake hunting grounds start near open river terrain, and hungry drakes can hunt exposed slime there. Dense forest blocks drakes from pursuing beetles and basilisks. Beetles can locate food farther away and draw down finite litter fungi in suitable cover. Boar react to targeted pursuits with an initial escape burst.

A two-year seed 211 recording logged 119 wolf interception ticks, four basilisk ambush ticks, 188 drake stalking ticks, 47 drake lunge ticks, and 21 drake territory ticks. Those are individual animal-ticks. The viewer shows the action and named target, with an optional target overlay. The recording reproduced its final hash `dd42d00f56f4`.

Starting the new rules at seed 211's original year-50 checkpoint left two boar already near the end of their lives. Both aged out at the original ticks. Fresh runs on the same terrain seeds are necessary to test whether the behavior prevents that bottleneck earlier in the run.

Fresh headless runs on the same eight terrain seeds reached year 100. Six retained nine thriving species, compared with four with `food_web_refuges`. Seed 211's boar grew from 22 at year 50 to 34 at year 100 with 1.023 births per death in the final window. The mean drake population across the eight runs during years 51–100 fell from 16.675 to 12.355. Armored beetle and basilisk still disappeared on seeds 593 and 1847, so this pilot fell short of the 500-year gate.

## Burrow refuges and year-100 results

The `food_web_burrows` preset lets a threatened beetle sheltered by dense litter break a pursuit and feed from the finite fungal reserve beneath it. Drakes generally pass over healthy basilisks unless short of energy. Open terrain still exposes small prey, and predators track and kill living prey. The preset reuses existing health, terrain, food, and movement state. Recruitment, mortality, and migration still determine population sizes.

Fresh simulations used the same eight terrain seeds as the previous year-100 continuation, with the hunting preset's river-edge drake placement. Prosperity uses the unchanged years-51-to-100 criteria.

| Seed | Natives alive / thriving at year 100 | Boar | Armored beetle | Basilisk | Other result |
| --- | ---: | ---: | ---: | ---: | --- |
| 1601 | 9 / 9 | 29 | 12 | 21 | |
| 1723 | 9 / 9 | 38 | 38 | 18 | |
| 1847 | 9 / 9 | 8 | 61 | 20 | |
| 1973 | 9 / 9 | 19 | 53 | 4 | |
| 211 | 9 / 9 | 35 | 13 | 17 | |
| 593 | 7 / 7 | 20 | 38 | 22 | Drake and direwolf disappeared in year 54 |
| 947 | 9 / 8 | 32 | 49 | 22 | Drake volatile at 0.603 against the 0.55 threshold |
| 1301 | 9 / 9 | 31 | 14 | 11 | |

Horned boar, armored beetle, and basilisk met the prosperity criteria on all eight seeds. Seed 211 boar went from 27 at year 50 to 35 at year 100, with 1.018 births per death over the final 50 years. On seed 593, drakes and wolves disappeared at ticks 2564 and 2577 after a period with few boar. Across the whole run, starvation accounted for 40 of 73 drake deaths and 81 of 141 wolf deaths.

Across years 51–100 of the eight runs, mean drake abundance fell from 16.675 with `food_web_refuges` to 10.633, about 36%. Mean total predators fell from 49.670 to 45.995. Producers outnumbered primary consumers, which outnumbered predators, at all 400 annual samples in that window. Seven seeds retained all nine natives, and six met the nine-species prosperity gate. The 500-year extension was deferred.

```powershell
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 1601,1723,1847,1973 --ecologies food_web_burrows --years 100 --jobs 4 --out runs/burrows-heldout-100
& .\.venv\Scripts\python.exe -m woodland calibrate --seeds 211,1301,593,947 --ecologies food_web_burrows --years 100 --jobs 4 --out runs/burrows-challenge-100
```

## Pass 4B animal behavior

The desktop opens a fresh `woodland_behavior` world with circadian activity, fatigue and sleep, persistent hunts, local groups, and bounded memories. The inspector can show each animal's objective, target, fatigue, nearby companions, and remembered locations. Playback can move backward within a rolling in-memory window and advance beyond the initial frames. The desktop writes no session files. Historical ecology presets and captures remain available through the research commands.

All nine natives persisted to year 10 on seeds 5, 211, 593, and 947. All nine species thrived on seed 5. The other seeds each fell short for direwolves, so longer runs were deferred. A short offline winter matchup exercised the activity settings and inherited night vision. The viewer was checked in daylight, at night, during sleep, during a hunt, and with local group indicators enabled. See [behavior and controls](BEHAVIOR.md) and [calibration methods and results](CALIBRATION.md#pass-4b-behavioral-diagnostics).

The follow-up adds exact reproductive blocker combinations and sleep counters to native calibration. The opt-in `woodland_nutrition` preset tests breeding on post-birth reserves. It improved wolf replacement on three of four year-10 seeds. Both behavior variants lost a native before year 50 on every seed, while all nine thrived on all four field control seeds. The desktop continues to start `woodland_behavior`. See the [matched reproduction and sleep results](CALIBRATION.md#reproduction-and-sleep-follow-up).

## Pass 4C predator checkpoint

The opt-in `woodland_pursuit` preset adds candidate meal scoring, sustainable movement, short-range interception, and fatigue proportional to the traveled distance. Headless predator budgets showed 417 wolf kills and 45 wolf starvation deaths across four year-10 seeds, compared with 243 kills and 78 starvation deaths in Behavior. Seed 593 passed the year-50 prosperity gate and lost wolves before year 100. Seed 947 lost drakes before year 50. The desktop and original control rules retain their existing behavior. See [the matched pursuit results](CALIBRATION.md#pass-4c-predator-energy-and-pursuit).

The `woodland_strike` follow-up limits drake lunges to current strike reach. All nine thrived on three of four year-10 seeds. Seed 947 reached year 50 with all nine thriving, then lost basilisks in year 52.31. The long-horizon stability gate remains open. Flexible diets, plant reproduction, nutrient cycling, and coevolution are still pending under the staged validation order.

The `woodland_ambush` follow-up changed when a concealed basilisk waits, approaches, or lunges. A four-year fork from the exact Strike year-50 checkpoint on seed 947 finished with seven basilisks, while the original arm lost all three. Fresh year-50 screens still lost a predator before year 50 on both qualifying seeds. The fork verifies the local behavior change and leaves the native ecosystem gate open.

The `woodland_search` follow-up guides patrols with local terrain cues and keeps routes across fatigue breaks. The verified action fix keeps walking effort distinct from stationary recovery. All nine natives persisted through year 10 on four matched seeds. Seeds 593 and 947 met all-nine prosperity through year 50 and provide behavioral controls for food-web experiments.

## Pass 4C flexible diet checkpoint

`woodland_diets` adds heritable digestive allocation, context-dependent food choice, prey switching, and finite carcass transfers. All nine natives persisted on the three matched two-year pilot seeds. Conservation, mutation, and replay round-trip tests pass. Search seed 947 subsequently met all-nine prosperity at year 100. Search seed 593 lost basilisks before that horizon. See [diet measurements and commands](CALIBRATION.md#flexible-diet-pilot).

## Pass 4C plant and nutrient cycle checkpoint

`woodland_web` adds finite fruit crops, carried seeds, funded seedling establishment, fungal mineral release and soil uptake. All nine natives persisted on the three two-year pilot seeds. Viable seed pickup occurred in each run. A controlled test verified establishment after the parent died. Integrated long-horizon prosperity and comparative lineage selection remain open. See [the nutrient and reproduction pilot](CALIBRATION.md#plant-and-nutrient-cycle-pilot).

## Pass 4C coevolution checkpoint

`woodland_coevolution` adds local seed establishment, inherited plant and fungal investments, native soil mixing and resource-funded host feeding. The offline experiment can branch animal, plant, and fungal introductions against matched passive and native-only arms. Recorded field notes and annual reports show diet and interspecies transfers. All eight integrated seeds kept all nine natives through year 10. Seed 2243 qualified and had all nine natives thriving at years 50 and 100 in both Coevolution and Search. The full suite passed 70 tests. Archived Diets and Web checkpoints, the earlier Nutrition and Search recordings, and the directed Amberleaf and Sporecap recordings reproduced. See [integrated results and horizons](CALIBRATION.md#coevolution-validation).

`woodland_coevolution` later reached year 500 with all nine natives thriving on held-out seed 2243. The matched Search arm lost armored beetles at year 202.65. This completed the gated 500-year continuation on the single qualifying seed. See the [archived result and remaining limits](CALIBRATION.md#coevolution-validation).

## Pass 4D ecological stabilization

The opt-in `woodland_stabilization` profile gives wolves bounded approach time for distant prey and helps hungry patrols keep moving through walkable terrain after brief interruptions. It uses the existing pursuit timer, motion, terrain checks, and coevolution rules. Headless calibration records hungry adult contact scans, visible prey, and reachable prey alongside the existing pursuit, feeding, and energy counters. The spectator launch preset and offline strategy workflow remain as before.

Both profiles kept all nine natives on every ten-year trial. All-nine prosperity rose from zero of four development seeds to three of four and from one of four held-out seeds to three of four. Adult direwolf starvation still increased on three individual seeds. See the [paired diagnostic and calibration evidence](CALIBRATION.md#pass-4d-direwolf-meal-acquisition).

At year 50, seeds 2243 and 2293 met all-nine prosperity under both profiles. Pass 4D lost the wolves on seed 2203 at year 14.48, while Pass 4C kept all nine thriving through year 50. The loss followed 1,789 hungry adult scans without a visible prey contact. Two paired forage disturbances showed mixed recovery. The 4D preset remains opt-in and the longer validation stages are gated off. The next ecological priority is preventing long separations between wolves and prey through local habitat search cues. [Year-50 and disturbance evidence](CALIBRATION.md#matched-year-50-screen)

**PONYTAIL RESULT.** The ecology reuses the existing pursuit timer, motion history and route checks. The implementation adds one preset and calibration counters, with no new snapshot fields or runtime dependencies. The full pytest run passed 71 tests and the additional patrol test passed separately. Fresh seed-947 calibration matched the archived hashes for both profiles, and newer and older recordings verified offline.

### Riparian search follow-up

`woodland_habitat_search` favors reachable patrol legs toward humid shoreline habitat when wolves are hungry. In the seed-2203 checkpoint fork, 13 wolves remained at the original extinction tick and had made 24 fresh-meat feeds. In the run from founding conditions, wolf extinction was delayed to year 17.42. Only seed 2243 met all-nine prosperity at year 50. Seed 2293 lost drakes at year 24.35. The shoreline cue stays opt-in, and the desktop default stays unchanged. [Matched results and replay evidence](CALIBRATION.md#riparian-search-follow-up)

**PONYTAIL RESULT.** The experimental preset reuses patrol legs, the terrain shoreline index, and existing pursuit and hunger rules. It adds no saved state or dependencies. All 73 tests passed, including the new check for preference for a walkable shoreline route and fallback when that route is blocked. The new and prior 4D recordings both verified offline.

### Predator access follow-up

On seed 2293, the declining drakes found few reachable targets and received too little energy to breed or replace losses. Shoreline patrol and short-swim pilots were discarded. On 2203, the opt-in `woodland_prey_access` rule let wolves act on already-visible, reachable prey within close approach range. It increased kill meals from 16 to 31 in the matched checkpoint fork. [Diagnostic evidence](CALIBRATION.md#predator-access-diagnostics)

At year 50, 2203 sustained all nine natives with eight thriving, and 2293 sustained all nine thriving. Wolves died out at year 34.25 on 2243, so the experimental cohort met all-nine prosperity on one of three seeds. The desktop default remains unchanged. [Matched year-50 screen](CALIBRATION.md#matched-year-50-prey-access-screen)

**PONYTAIL RESULT.** The opt-in rule reuses the existing target selector, approach range, and pursuit behavior. It adds no saved state or dependency. All 74 tests passed, including the new check that nearby targets can trigger a hunt while distant and legacy-profile targets still use the existing gate. Both the prior and experimental recordings verified offline.

### Predator tracks and land detours

The opt-in `woodland_detour_search` profile lets hungry predators follow recent local prey tracks around land obstacles when their energy permits. It uses the current movement history and patrol destination, with no new saved state or dependencies. It preserves the original ecology profiles and desktop default. Three development seeds reached year 100 with all nine natives thriving. On the held-out year-50 screen, all three detour runs retained all nine natives and two met all-nine prosperity. Two of the three matched Coevolution runs lost wolves. Longer runs remain in validation. All 76 tests passed, and archived and new recordings verified offline. [Matched calibration and limits](CALIBRATION.md#bounded-land-detours)

### Five-hundred-year continuations and targeted follow-ups

Young-Wolf Dispersal on seed 3061 and Detour Search on held-out seed 3541 reached year 500 with all nine natives thriving. Three other qualifying trajectories lost either basilisks or boars before year 500. The two successful checkpoints advanced to year 2,000 with annual measurements and regular snapshots. The Basilisk Meals pilot corrected a one-tick feeding issue and reached all-nine prosperity through year 100 on three development seeds. It passed the held-out year-50 screen on two of four seeds, compared with three of four for its control.

Longer Wolf Patrol passed all five development starts and all four unseen seeds through year 50. The paired dispersal control passed on two of four unseen seeds. At year 100, three of four unseen patrol runs met all-nine prosperity and advanced to year 500. All three were still thriving at year 200. Two older profiles qualified at year 500 and were later screened out after a second native loss, at year 855.44 on seed 3061 and year 1,115.125 on seed 3541. A short forage disturbance at those year-500 checkpoints caused setbacks that recovered in each fork.

Young-Boar Dispersal and small-meal timing together helped in exact late checkpoint forks on 3623 and 3541. The opt-in Foraging profile kept all nine alive through year 10 on five development seeds. Three met all-nine prosperity and advanced to year 50. The full suite passed 80 tests. The desktop launch preset remains unchanged. [Calibration and remaining limits](CALIBRATION.md#young-wolf-dispersal)

## Pass 4D convergence closeout

The best prospective profile, Longer Wolf Patrol, kept all nine natives on two of three qualifying unseen runs through year 500. All nine thrived on one. A fourth unseen run failed before it could advance. Year-425 replays reproduced the wolf loss on 4073 and the contrasting persistence on 4001. The failure combined fewer reachable contacts, a negative energy budget and adult starvation, with six juvenile starvation deaths. Older runs on 3061 and 3541 each reached year 500 with all nine thriving before losing two natives at longer horizons. Convergence remains unverified. The pass ends at this gate. [Matched results and proposed simplifications](CALIBRATION.md#pass-4d-convergence-closeout)

The existing spectator renderer was inspected offscreen at its normal 0.75× scale using recorded states for stalking, pursuit, feeding, exhaustion, recovery, and sleep. The selected animal's map label and inspector made the action readable. Unselected sprites and bars alone did not consistently distinguish those states. An exhausted wolf displayed “Abandon” and 96% fatigue. The inspection identified two targeted follow-ups for a validated ecology: show the recorded reason for ending a hunt and the resource consumed during feeding in the existing action label. The viewer and desktop default remain unchanged.

The latest ecology implementation passed 80 tests. The Patrol, Foraging, Boar Dispersal, and Pass 4C Search Walking recordings reproduced their saved hashes. The older `pass4c-search-replay` recording failed its final hash check on both the Pass 4C base commit and this branch. All analysis and replay checks were offline. Work remained within Pass 4D.

## Pass 4E energy-aware hunting

The opt-in Energy-aware Hunt profile evaluates local hunt cost and edible return against finite carrion and plant alternatives. A committed predator keeps its target until the existing pursuit ends. The four exact-state comparisons kept all nine natives alive under the candidate. Wolves recovered relative to Patrol on 4073 and 211, with differing energy, replacement, and prey impacts. The 4C forks reached the same ending wolf counts on those seeds. Patrol had better results on spatially isolated 2203. The desktop default remains unchanged. [Matched energy ledgers and causes](CALIBRATION.md#pass-4e-energy-aware-hunting)

The existing spectator inspector shows the latest recorded hunt outcome and food resource at or before the viewing tick. An offscreen normal-zoom review showed “Exhausted” and “carrion” for a real tracked wolf. Targeted tests passed for the decision and historical event display. The Energy-aware, Longer Wolf Patrol, and Pass 4C Search Walking replays reproduced their saved hashes. No live AI calls were made.

The full suite passed 82 tests. The new profile met all-nine prosperity on two of five development seeds and three of four unseen seeds at year 10. All nine survived in every one of those trials. The same three unseen seeds also qualified in the Patrol control and advanced with the Coevolution control to a matched 50-year screen.

The three qualifying unseen Energy-aware runs all passed year 50. At year 100, all three retained all nine species and only seed 4201 met all-nine prosperity. Drakes on 4211 and 4253 missed replacement. Patrol retained all nine on those same three seeds and passed all-nine prosperity on two. One of the four original unseen Energy-aware seeds therefore passed all-nine prosperity through year 100, below the three-seed gate. The 500-year stage did not start. No tuning followed the unseen results. [Validation and remaining limits](CALIBRATION.md#fifty--and-100-year-gates)

**PONYTAIL RESULT.** The ecology uses the existing contact selector, fatigue and hunt memory, finite feeding transfers, and event stream. The one new preset adds no saved fields or dependencies. The inspector reads the existing bounded observation and replay history and reuses its per-organism cache. No separate activity log or interface was added.

## Pass 4F reproductive ecology diagnostic

Eighteen exact year-100 forks compared the original reproductive rules, a post-birth energy reserve requirement, and removal of the drake fertility veto. Each unchanged Energy-aware and Patrol fork retained all nine and met the existing prosperity criteria at year 110. The reserve test reduced drake births in all six pairs. Removing the veto increased births but did not improve net drake replacement on both failing Energy-aware seeds relative to their controls. It also caused basilisk prosperity misses on two Patrol seeds. The tested constraints remain in place. No combined ablation or new cohort advanced. [Measured causes and fork comparisons](CALIBRATION.md#pass-4f-reproductive-ecology-diagnostic)

**PONYTAIL RESULT.** The standalone diagnostic reuses the existing simulation, snapshot, and prosperity scorer. It changes only the drake eligibility mask inside the requested experimental fork. No engine, default, stored field, dependency, graphics, or controls changed. Five focused tests passed. Nutrition, Patrol, and Energy-aware recordings verified offline. All six measured controls matched plain headless final hashes. All 18 forks reproduced their hashes during a repeat pass, and the maturity-tick case reconciled after a targeted observer check. Zero live AI calls were made.
## Pass 5A directed evolution pilot

The offline runner freezes Longer Wolf Patrol and uses the existing inheritance queue, decision validator, recorder and native prosperity thresholds. Native-only, passive, Random, Expansionist and Ecologist arms start from matched worlds. Each arm splits into ambient and drought continuations after the decision phase. [Research protocol and outcomes](RESEARCH.md)

**Validation.** All 85 tests passed across the initial run and a targeted rerun of 16 tests after moving the pytest temporary directory into the workspace. All 60 pilot segments and three historical replays reproduced their saved hashes. An independent execution of seed 211's Random decision phase reproduced its final hash. The shared scorer also matched 36 archived native-prosperity determinations from Pass 4C and Longer Wolf Patrol. The environment audit flagged vulnerabilities in the pre-existing local pip version and found none in the published project dependencies it checked.

**Outcome.** All native and introduced lineages persisted over the short horizon. Only Random on evaluation seed 5279 met the slug replacement check after decisions stopped, in both conditions. Expansionist on that seed improved native prosperity beyond both controls while missing slug replacement. The pilot made zero live AI calls and stopped after the planned cohort.

**PONYTAIL RESULT.** The runner owns the experiment schedule and comparisons. The engine still owns ecological rules and inheritance. Both headless runners share one prosperity calculation. The pilot adds three policy files and versioned local research artifacts using the existing engine state, dependencies and spectator controls. Longer horizons and producer-specific interventions remain outside the pilot.

## Pass 5B · Adaptive decisions and inherited exposure

The follow-up compares observed-state portfolio forecasts, exact-spend random portfolios and the frozen Pass 5A policies. Slot-level inheritance evidence, paired ecological effects and uncertainty are documented in [the Pass 5B report](RESEARCH_5B.md).

**Validation.** The full suite passed 89 tests. Re-running the frozen Pass 5A Random decision segment reproduced its original state hash. The dependency audit repeated the pre-existing local pip findings. The project adds no dependency.

**Outcome.** Four previously unused seeds completed the ambient follow-up. All annual spending targets matched. Replay verification reproduced the 16 evaluation segments for Adaptive Ecologist and exact-spend Random. No active controller achieved post-intervention replacement on those seeds. Adaptive Ecologist remains experimental. Zero live AI calls were made.

**PONYTAIL RESULT.** The engine and recorder still own biological state and event history. The researchers reuse the pilot's checkpoint construction, stepping, decision validation and prosperity scoring. Derived exposure, expression and paired effects live in the offline report. There are no new engine fields, ecological rules or desktop controls. Observation proxies remain uncalibrated.

## Pass 5C · Isolated adaptation effectiveness

The study uses one legal inherited purchase per treatment from the exact same resident checkpoint as its passive control. The read-only observer separates acquisition, physiological expression, feeding, reserve changes and ecological outcomes. [Protocol and evidence](RESEARCH_5C.md)

**Validation.** The regression run passed 92 tests. The targeted run also passed the added founder-extinction event case and the other study and prior exposure tests. Representative Pass 5A Random and Pass 5B Adaptive Ecologist replays reproduced their archived hashes. The environment audit repeated the pre-existing local pip findings.

**Outcome.** Eight adaptations were isolated across four held-out seeds. All purchases reached descendants. Fruit digestion shifted diet, with opposite near-term effects on slug recruitment and native prosperity. Light frame's recruitment effect worsened after drought on each seed. The study audited the frozen forecast and stopped after the two planned follow-ups. The nine representative held-out replays matched, and all four seed ledgers and matched start hashes verified. Zero live AI calls were made.

**PONYTAIL RESULT.** The study reuses existing replay, recording, scoring and investment ownership. It adds an optional read-only observer to the headless segment, derives energy and expression from observed states, and corrects the event reader to retain an extinction without an organism ID. There are no engine-state, dependency, ecology, inheritance or viewer changes. Paired forecasts and effects are research evidence outside the simulation.

## Pass 5D · Empirically informed adaptive evolution

The controller uses weak priors from 5C, local access and realized feeding, and an expression gate before the next purchase. It preserves a separate native objective and logs the forecast, alternatives, uncertainty, and before/after correction. The seven-arm protocol runs for twelve years after introduction. [Protocol and outcomes](RESEARCH_5D.md)

**Verification.** All 95 tests passed. The archived 5B Adaptive Ecologist selection phase and 5C fruit-digestion drought replay reproduced their saved hashes. The curated priors matched the archived 5C outputs. The environment audit repeated the pre-existing local pip findings.

**Outcome.** All three held-out seeds completed the seven-arm comparisons and exact-spend matching. No introduction arm achieved replacement in withdrawal. On 5743, the only distinct exact-spend pair, the empirical policy gained one thriving native species and four net slug recruits relative to random. All new decisions regenerated from their saved observations, and 16 held-out and four development replay segments matched. The study stopped at the planned cohort and made zero live AI calls.

**PONYTAIL RESULT.** The new policy owns experiment-local probe state. The headless study reuses checkpoint construction, option validation, the read-only lineage ledger, outcome scoring and exact-spend comparisons. It adds no simulation state, ecological rules, desktop controls or package dependencies. Before/after updates remain observational and bounded.

## Pass 6A · Shared human and model experiment interface

A separate terminal experiment presents the versioned ecological disclosure and accepts validated inherited decisions. The shared runner supports native-only, passive, random, frozen Python programs, human and deterministic mock arms, plus an optional human exact-spend comparator. Provider requests stay offline. The established viewer can replay completed research recordings. [Protocol and seed-211 evidence](RESEARCH_6A.md)

**Pilot.** One seed, two decision opportunities, and a four-year withdrawal completed in all seven selected arms. The scripted terminal retry, model fallback, later valid model purchase, prediction scoring and exact-spend controls are in the archived evidence. All 21 segment hashes, the shared opening disclosures and climate schedule verified. The human recording rendered in the existing viewer. There were zero live API calls.

**Validation.** The regression suite passed 103 tests. The final focused run passed nine tests, including the quiet-recording case added after regression collection. Regenerated start hashes matched the archive, and representative Pass 5A and 5D replays reproduced their saved hashes. The environment audit repeated the pre-existing local pip findings.

**PONYTAIL RESULT.** The public contract owns the permitted disclosure and validated decision shape. The engine still owns simulation state and the legal catalog. The runner reuses checkpoint creation, controller logic, lineage observations, scoring and replay. The existing recorder gains a quiet option to avoid disclosing extra between-decision events. No package dependency, ecological rule or spectator screen was added. A blinded real study still needs separate participant access from operator artifacts.

## Pass 6B · Human-first pilot and Gemini readiness

The terminal now shows ecological trends and legal choices, allows draft revision, and seals the human recording before peer arms run. The matched offline checkout completed all seven arms on development seed 211. A simulated HTTP response also exercised Gemini's transport and billing log. [Commands and engineering outcomes](RESEARCH_6B.md)

**Verification.** The regression suite passed 111 tests. The final focused run passed 18 tests, including the additional HTTP transport and dotted model ID checks. All 21 engineering checkout replay segments matched. The dependency audit repeated the existing local pip findings.

**Operating limits.** Live generation requires explicit authorization and a completed human research session. Unbilled mode requires operator verification of the project's tier and uses zero-dollar local ceilings. Timeouts and unverified billing halt provider requests for the study. The development checkout made zero live requests. A real participant comparison remains pending.

**PONYTAIL RESULT.** The new pilot orchestrates the existing participant runner, validation, scoring and replay. The terminal formatter renders the shared observation. The Gemini adapter adds one ignored per-study billing journal with model usage and request status, while reusing local credential loading. It adds no ecological state, engine rules, dependency or spectator control. Blinding still relies on keeping operator artifacts private.

**Human usability follow-up.** The terminal introduces the Lantern slug objective, numbers the legal adaptations and corrects mistyped inputs at the current field. Revision keeps previous answers available. The checkout completed both decisions offline, verified the recorded corrections, and reproduced the original 6B checkout's three replay hashes with the same applied choices. All 18 focused tests passed. Presentation and draft handling stay in the human console. The shared contract, simulator, and provider adapter retain their existing ownership. The dependency audit repeated the existing local pip findings.

**Visual briefing.** The human console renders one local browser page from the shared observation per decision. It reuses the terminal's adaptation descriptions and adds no observation fields, ecological state, model calls or frontend dependencies. The opening and year-12 examples rendered offline in Chromium at desktop and mobile widths. All 19 focused tests passed, and a headless human startup generated the briefing before the first input.

**Browser decisions.** The `human --browser` mode adds a temporary loopback server for the existing briefing. Trait selection, draft editing and review stay on the page. The server accepts one validated confirmation for the current decision, and the existing participant runner applies it. No study files, credentials or other arms are served. The shared action contract and recording format are reused, with no simulator changes or new dependencies. All 20 focused tests passed. The browser engineering checkout confirmed both decisions and reproduced the terminal checkout's three replay hashes. The readiness screen was also checked from a briefing section link through completion.

## Pass 7A · Woodland sandbox redesign

The desktop shortcut opens the normal launcher. **Start sandbox** leads to a paused 80×56 woodland with the established pixel sprites, visible animal status bars, a species list, the inherited trait editor, and live population and feeding charts. **Watch classic woodland** retains the 160×112 spectator. The compact map includes all nine native species and Lantern slugs from the start.

Players can change one organism or nudge the trait of each living member of a species. The adjustment steps are bounded and retain individual variation within the species. The sandbox uses the existing genes and digestive allocations. Body size, defense and aggression add three inherited values only in the compact preset. Reproductive investment affects energy spent and provisioned. Fitness costs come from the ecology, including upkeep, offspring provisioning, available foods and predation. Research participants still use the Pass 6B observation and validation contract.

Shorter search routes and less roaming when animals are fed make local behaviors easier to follow. The opening-population scales and density-dependent plant recruitment keep the map readable with the smaller world. A short headless diagnostic recorded the following results.

| Seed | Opening organisms and patches | At year 3 | Native species present at year 3 | Feed events | Hunts started |
| --- | ---: | ---: | ---: | ---: | ---: |
| 42 | 230 | 570 | 9/9 | 3,173 | 249 |
| 211 | 226 | 542 | 9/9 | 3,376 | 259 |
| 593 | 228 | 571 | 9/9 | 3,663 | 263 |

These are prototype checks. Long-term replacement and prosperity in the compact preset remain unmeasured. Survival still depends on finite food, successful breeding and avoidance of predation or starvation.

**PONYTAIL RESULT.** The Pygame view reuses the established camera, sprite atlas, renderer, sandbox edits and replay verification. The compact preset owns the new scales and applicability of trait edits. The shared run format and existing preset snapshots remain usable. Windows testing at the default zoom exercised play, step, speed, individual and species targets, digestion, population and recorded feeding links. A sandbox recording with edits replayed exactly, as did the completed Pass 6B human decision segment. Artist-created assets remain under their existing terms, and the checks made zero model calls.

**Regression checks.** All 87 tests covering sandbox, behavior, food webs, desktop workflows and shared participants passed. A final focused run also passed the render-scaling and inherited-trait replay checks.
