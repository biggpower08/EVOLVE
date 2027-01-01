# Woodland evolution simulator
**Codex master document · Two implementation passes · Prototype specification**

Can a player, a program or an AI help a newly introduced species integrate faster than natural selection alone, while the entire woodland continues to evolve?

Put this file in the repository root. Send Codex the first prompt below. Review the replay, then send the second prompt in the same repository. Tickets are work items inside each pass. A pass is one implementation request, including testing and fixes. Track completed work in BUILD_STATUS.md.

**GitHub description** · A pixel-art evolution sandbox where players, algorithms and AI compete to help an introduced species find its niche in a changing fantasy woodland.

**Platform** · Python and Pygame, local desktop. Keep the engine independent of the display. Use a headless CLI for benchmarks, pytest for tests and a terminal for diagnostics.

## Pass 1 prompt · Watch the woodland evolve

```text
Read ECOSYSTEM_MASTER.md and the applicable AGENTS.md files. Inspect the repository, preserve existing work and implement W01 through W05 in this pass. Build and run the code. A plan alone does not complete the pass.

Get one seeded simulation visible early. Wire actual engine events to the terminal and a local Pygame desktop replay, then complete the food web and inheritance. Keep the path from a fresh checkout to the demo short. No API key, downloaded art or network access should be needed to run the demo.

Run the pass 1 acceptance checks, fix failures and inspect the replay in a desktop window if available. Record actual test results, timings, any extinctions and unfinished checks in BUILD_STATUS.md. Check off only verified tickets there. End with the exact commands to reproduce the demo and the first behavior worth inspecting. Do not start pass 2.
```

**What you should see** · A lake, moving animals, changing vegetation, seasonal weather and population histories. Scrub to a population decline and inspect the deaths, births and inherited traits behind it. The terminal should tell you what happened even with the viewer closed.

## Pass 2 prompt · Play against the baselines

```text
Read ECOSYSTEM_MASTER.md, BUILD_STATUS.md and applicable AGENTS.md files. Run the pass 1 demo and tests. Repair any blocking regression, then implement W06 through W10 in this pass against the same engine. Preserve replay compatibility or provide a migration.

Make a playable native-to-introduction run. Add century decisions, matched baselines, explanations, scoring, a live local viewer and cost telemetry. Run a complete comparison offline and test the model adapter with recorded or synthetic responses. Do not spend money, use a real key or claim a live model result during acceptance. If asset provenance is uncertain, retain the labeled diagnostic view and record the missing assets.

Run the pass 2 checks and fix failures. Update BUILD_STATUS.md with evidence per ticket, measured performance, results by seed, limitations and exact commands for play, comparison and replay. State which results are simulated, mocked or live. Return the next concrete action for the owner.
```

**What you should see** · Make one decision, watch its carriers and descendants, and compare the result with the same world left alone. A strategy that loses the introduced species must remain visible in the results.

## Rules shared by both passes

### The world and its clock

- Generate one continuous 2D woodland from a seed. Terrain tiles store local moisture, vegetation, shelter and walkability. Animal positions are floating-point coordinates. Put one connected lake in one area of the map with reachable shoreline. Spawn on valid terrain.
- Cycle through four seasons. Track wet and dry conditions separately from wind, rain and snow. Rain raises moisture, dry periods increase water stress, snow slows movement, and wind changes spore dispersal. The lake replenishes hydration. Every weather variable must affect a rule.
- Use a fixed simulation step. Start with 12 steps per season and profile it. Each step represents aggregate activity. A year has 48 steps at this setting. Rendering can skip frames. Simulation rules stay identical at every playback speed.
- Run natives first. Save an eligible starting snapshot, then branch all strategies from it. Introduce the same founding population in every intervention arm. Decision 1 occurs at introduction, decision 20 at year 1,900. Resolve its outcome at year 2,000. Make interval and count configurable. Use short presets for development.
- Keep separate random streams for terrain, weather, life events and strategy choices. Save their states, clock, populations, resource fields, config version and lineage counters. A model retry, UI action or extra log entry must never change the weather.

### The nine natives

All nine lineages reproduce with inherited variation. Plants spread through local recruitment, fungi through spores. Track patch ancestry for both. Keep special abilities cheap to simulate.

| Native | Food or resource | First implementation of its special trait |
| --- | --- | --- |
| Wild grass | Light and soil moisture | Regrows quickly after grazing, limited by moisture |
| Thornbush | Light and soil moisture | Berries feed grazers, browsing risks thorn damage |
| Glowcap | Moisture and dead organic matter | Wind disperses spores, growth consumes detritus |
| Slime | Glowcaps and detritus | Spends stored energy to heal |
| Horned boar | Grass and thornbush berries | Horns can injure an attacker |
| Armored beetle | Grass and glowcaps | Shell reduces physical damage at a movement cost |
| Basilisk | Slimes and beetles | Ambush and short-lived venom damage |
| Direwolf | Boars and slimes | Nearby wolves improve capture odds with diminishing returns |
| Drake | Boars, beetles and basilisks | Short heat attack with an energy cost and cooldown |

Deaths return remaining biomass to local detritus. Prevent duplicate consumption. Keep food links, rates, ranges and costs in one editable configuration. Never silently respawn extinct species or inject food to stabilize a run.

### Behavior, inheritance and special traits

Animals use local observations to flee, drink, forage, hunt, rest, reproduce or explore. Priorities respond to urgency. A thirsty animal can take a risk. Give each action a short rule code so inspection can explain it. No model calls for movement.

**Behavior changes within a lifetime.** For example, an animal that survives an attack near the lake temporarily avoids that stretch of shore. The avoidance fades. Its offspring inherit risk tolerance, never that incident. Keep one recent danger location per animal for the prototype.

**Genetic change spreads through offspring.** Track parent identifiers, generation, species, heritable traits and variant identifiers. Give species different maturity ages, lifespans and reproduction costs. Keep variation bounded. Adults reproduce only if mature and able to pay the energy cost. Use one-parent inheritance initially for simplicity. Selection follows actual survival and reproduction. A century can contain many generations.

Track speed, maintenance energy, senses, water use, reproductive threshold and species-specific trait strength where relevant. Start with small mutations to existing traits. Make at least one special trait variable in every native lineage. Keep a configurable opportunity for naturally acquiring the same new traits offered to directed strategies. Log trait frequency at birth and among survivors separately.

## Pass 1 tickets · Observable without an API

| ID | Depends on | Work and evidence required |
| --- | --- | --- |
| W01 | None | Create a Python package, configuration, CLI, deterministic clock and run directory. Fix entity update order. Save and restore a snapshot. A resumed run and an uninterrupted run must produce the same state hash with the same code and configuration. |
| W02 | W01 | Generate the terrain, lake and weather. Add continuous movement with bounded steering and a simple spatial grid for neighbor searches. Test shoreline access, map bounds and every weather effect. Changing display speed must leave the final hash unchanged. |
| W03 | W02 | Implement the nine natives and their food web. Start with grass, boar and direwolf to verify feeding and predation, then complete the table. Test each special ability in a small controlled scenario. Reject impossible diets. Verify hunger, thirst, injury, aging and reproduction affect outcomes. |
| W04 | W03 | Add ancestry, mutation, inheritance and short-term danger memory. Force a mutation in a test fixture and track its inheritance. Verify offspring do not inherit the parent's remembered danger. Report births, deaths by cause and trait distributions by species. |
| W05 | W01–W04 | Produce terminal summaries, structured logs and a local Pygame replay from recorded states. Add play, pause, scrub, speed, a species legend, population trends and click-to-inspect. Distinguish a genuine extinction from missing data. Verify a selected frame against the log. |

### Pass 1 acceptance

Target CLI contract for a fresh checkout after the documented setup. Include Windows PowerShell commands in the README.

```sh
python -m pytest -q
python -m woodland run --seed 42 --years 10 --out runs/demo
python -m woodland replay runs/demo
```

- [ ] These commands run offline. The replay command opens the desktop viewer. Its first frame shows all nine species, with plants and fungi visible as patches.
- [ ] Run seed 42 twice and seed 43 once. Compare state hashes excluding timestamps and run IDs. Seed 42 repeats, and 43 changes the map. Restore midway and verify the final hash.
- [ ] Check a full year's population ledger for each species. Opening count plus recruits minus deaths equals closing count. For plant and fungal patches report biomass separately.
- [ ] Use a controlled case to show one feeding event, a death, inherited variation and a changed behavioral choice. Leave normal runs untouched.
- [ ] Report wall time, peak population and output size. Time a longer headless run to estimate the cost of 2,000 years. Do not promise a runtime before measuring it.

A collapsing ecosystem is a valid diagnostic result. It is ineligible for competitive claims. Report the first extinct species, when it happened and the recorded causes.

## Pass 2 tickets · Play, explain and compare

| ID | Depends on | Work and evidence required |
| --- | --- | --- |
| W06 | W05 | Save a native snapshot after the warm-up check below. Clone it for a native-only reference and an introduction. Verify the same starting hash and weather schedule for each matched strategy. Flag failed warm-ups. |
| W07 | W06 | Add the founder population, legal options and a common decision validator. Track a new variant from birth to spread or disappearance. Test that no existing adult changes and that abstaining grants no resources. |
| W08 | W07 | Implement passive, random, rule-based, human and model controllers. Include an example player-written Python policy. Log every choice, including holds and failures. Test valid, malformed and timed-out model responses offline. |
| W09 | W07, W08 | Extend the desktop replay into a live game. Pause at decisions, show the same observation and choices as the policy API, collect a reason and prediction, then advance. Show trait carriers, descendants, timeline markers, outcome and comparison. |
| W10 | W06–W09 | Run paired seeds, score sustained integration and export results to CSV. Compare one intervention with a passive branch from the exact decision snapshot. Demonstrate replay without an API key or new model call. |

### Proposed defaults to tune in development

The founder, rates, thresholds and costs below are game design assumptions. Keep them in versioned config. Publish changes and freeze them before comparing strategies on fresh seeds.

**Start conditions** · Warm up for 50 years. Require all nine species to persist for the last 20 years. For each species, compare the mean count in the first and second ten-year windows. Use biomass for grass, bushes and fungi. Reject a shift greater than 30% relative to the first window or a zero denominator. Report rejected seeds. Save the world immediately before introduction. Keep a native-only branch running under the same weather for comparison.

**Founders** · Start with 24 small generalists that can eat berries and glowcaps, drink at the lake and be hunted by basilisks and direwolves. Use no unique starting power. All introduced populations undergo natural selection, including the passive control. Native evolution never pauses.

**Interventions** · Once per century, spend one nonbankable choice on a variant or hold. Give the selected change to the next three eligible newborns within that interval. It can spread through inheritance or disappear. Do not spawn bonus individuals. Log unused slots. Allow one tier per trait initially and enforce prerequisites on each newborn. Show the expected trade-off and eligible count before selection.

| Choice | Benefit for carriers | Cost |
| --- | --- | --- |
| Water storage | 20% slower dehydration | 5% slower movement |
| Camouflage | 15% shorter detection range in dense cover | 8% higher maintenance energy |
| Scavenging | Can consume detritus | 10% less energy from berries and fungi |
| Insulation | Half the cold penalty | 10% higher water use in hot weather |
| Hold | No directed change | Opportunity expires |

**Every decision gets an explanation.** A player enters a short reason and a prediction. A rule reports the measured value, threshold and rule ID. A random policy reports the sampled option, eligible pool and draw. The passive policy records its fixed hold rule. For natural selection, describe observed reproductive differences without assigning intent. A model returns a concise justification tied to a supplied observation. Keep model explanations separate from measured results.

### The agent contract

Use one read-only observation and one function, `decide(observation) -> decision`. Supply current populations, recent trends, causes of death, trait frequencies, previous choice and outcome, resource and weather history, current legal actions and their costs. The first turn receives founder stats and native history. Hide future weather, seed, benchmark branches and future outcomes. Keep unrestricted inspection in replay and sandbox mode. Use only trusted local Python policies.

Illustrative response for a later turn, using an observed 18% dehydration share among deaths last century.

```json
{
  "action": "water_storage",
  "justification": "Dehydration accounted for 18% of deaths. I accept slower travel to reduce water loss.",
  "prediction": {"metric": "dehydration_death_share", "direction": "down"}
}
```

Validate options, fields and budget in Python. Log a rejected response and apply a clearly labeled fallback hold on invalid output or timeout. Never pass arbitrary model text to the engine as code. One request per eligible decision, no automatic retries by default. Stop calls on extinction. Gemini is the first optional adapter. Keep live calls explicitly opt-in, secrets in environment variables and raw keys out of logs and Git.

**Terminal and files** · Print a compact summary at each decision and resolution. Save run metadata, yearly statistics, sampled replay frames, checkpoint hashes and structured JSONL events. Join each observation, response and outcome by run and decision ID. Include model ID, provider, prompt version, latency, attempt count, errors, reported token categories, per-call and cumulative cost. Track billed cost when known and the equivalent paid estimate from a dated rate table separately. Unknown is null. Local rules use zero API calls. Log a mock as a mock. Replaying recorded decisions must never contact a provider.

**Test the choice** · At one selected decision, clone the world. Apply the chosen trait in one branch and hold in the other. Simulate one interval with the same weather. Show predicted direction, actual before/after values, passive outcome, carrier count and native losses. A fall from 18% to 12% looks promising until the passive branch falls to 8%. Mark undefined ratios as unavailable. A single pair is illustrative.

### How a strategy wins

At each year-end after introduction, test a trailing 20-year window. Require the introduced count to stay at or above 12, births to equal or exceed deaths over the window, and all nine natives to persist. For each native, require mean abundance to stay within 30% of the matched native-only branch over that window. Use biomass for the three patch species. Flag native-only extinctions as compromised comparisons and report them separately.

Record the earliest qualifying window end that remains qualified through the run's end. Continue after first qualification to catch collapse. Count extinction and timeout as failures. Rank by success rate on the same eligible seeds, then median integration year among successes, then smaller mean native disturbance. Show the denominator, individual seeds and failures alongside medians. Keep API cost separate. Reserve unseen seeds for evaluation. Never declare a winner from a smoke test.

### Desktop viewer and assets

Use a large top-down map, compact clock and weather display, population sparkline and a collapsible inspector. Highlight the selected trait's carriers and show their share of the population over time. Click a decision marker to compare its prediction with the outcome. Let the user pause, step, accelerate and replay. Keep the window responsive while waiting on a model.

Load locally stored, artist-made terrain chunks and sprite sheets. Single sprites can use facing flips and small movement offsets. Use crisp integer scaling. No AI-generated imagery or ripped assets. Record creator, source, license and attribution in ASSETS.md. If verified art is missing, render labeled diagnostic symbols and document the gap. Keep model details in the terminal.

### Pass 2 acceptance

```sh
python -m pytest -q
python -m woodland play --seed 42 --preset smoke
python -m woodland compare --seeds 42,43,44 --strategies passive,random,heuristic --preset smoke --out runs/compare
python -m woodland compare --seeds 42 --strategies passive,heuristic --preset standard --out runs/long
```

- [ ] Smoke uses three 10-year decisions and a short warm-up, explicitly labeled unscored. Allow diagnostic play on unstable maps. Standard uses the full warm-up, 20 decisions and 100-year intervals. Report skipped or shortened runs honestly.
- [ ] Run a deterministic test fixture through all 20 decisions, even if natural runs fail. Test stable integration, late collapse, loss of a native, invalid decisions, extinction, missing usage metadata and prevention of extra calls during replay.
- [ ] Compare live and replay state hashes for a recorded human choice. Demonstrate one mock API decision, one rule trigger and one counterfactual comparison. Report the command and saved run path for each.
- [ ] If no standard seed qualifies, deliver working diagnostics, explain the observed failure and leave balance open. Preserve failed runs. Do not silently lower thresholds.

## References for the developers

- [Vilmonic Lite](https://bludgeonsoft.itch.io/vilmonic-lite) and [The Bibites](https://thebibites.itch.io/the-bibites) offer ideas for making inherited variation and lineage visible.
- [Kivo's WorldBox experiment](https://www.youtube.com/watch?v=PKkr7fwBMKY) illustrates century-paced interventions. [Markami's kingdom mod](https://www.youtube.com/watch?v=zOX6GI9w62w) illustrates the observation, model decision and command loop.
- [The Bibites' 100-hour experiment](https://www.youtube.com/watch?v=sEPh6bAQVP0) and [The Life Engine](https://www.youtube.com/watch?v=4XEklaH9k6k) offer examples of how to present evolutionary changes over time.

These references inform mechanics and presentation. Keep the woodland, interface and assets original or independently licensed.

## Pass 4C · Ecological stability and coevolution

The current research question is whether an introduced lineage can become self-sustaining and contribute to a prosperous food web. The controller acts through the introduced lineage's existing budget. Native responses come from inheritance, mutation, and the consequences of local interactions. Dominance and integration are different outcomes.

1. Resolve the behavioral predator regression. Compare matched trajectories with the versioned Field, Behavior, and Nutrition controls. Use short diagnostics to separate prey access, expenditure, food intake, and replacement before extending any run.
2. Give dietary choice and digestive efficiency separate roles. Require bounded inherited changes and physiological costs. Measure feeding on live prey, plants, fungi, and finite carrion as distinct resource transfers.
3. Model plant reproduction and nutrient cycling with finite biomass. Distinguish tissue consumption from fruit consumption, viable seed transport, and fungal nutrient acquisition. Test the resource ledger before interpreting population outcomes.
4. Test coevolution with and without an introduced lineage. Measure changes in heritable traits and interactions under each branch. Favor relationships that arise from actual feeding, dispersal, and habitat changes.
5. Validate on development and untouched native-only seeds. Progress through 10, 50, 100, and 500 years as the existing prosperity gates allow. Prepare resumable 2,000-year trials from qualified evidence.

The desktop uses a single entry point and session-only spectator controls. Experimental policies and reports stay outside the desktop workflow. This pass uses offline simulation and excludes competitive tournaments. Track implementation and open gates in [BUILD_STATUS.md](BUILD_STATUS.md) and measured outcomes in [CALIBRATION.md](CALIBRATION.md).

The Search checkpoint provides verified behavioral controls on seeds 593 and 947 through year 50, and on 947 through year 100. The integrated Coevolution profile measures native relationships and matched native-only, passive, and directed arms separately. Keep the development and validation cohorts distinct. For long runs, the existing `calibrate --checkpoint-years` and `--resume` options preserve the exact world, seed order, ecology identity, and measurement history.

## Pass 4D · Ecological convergence

The Coevolution control on seed 2243 reached year 500 with all nine natives thriving. Its later failure and the failing development and held-out seeds provide distinct cases for prey access, hunt conversion, and generational replacement. Use exact checkpoint forks and unchanged controls to distinguish which stage fails. Record prey visibility, land access, hunt and feeding events, the net energy ledger, and deaths before and after maturity. Keep persistence, prosperity, and disturbance recovery as separate outcomes.

Longer Wolf Patrol passed the 10-, 50-, and 100-year validation sequence. At year 500, two of the three qualifying unseen continuations retained all nine natives, and one met all-nine prosperity. The original unseen cohort comprised four seeds. Pass 4D closes without a default promotion. The [calibration report](CALIBRATION.md#pass-4d-convergence-closeout) records ablations, complete denominators, and remaining limits. [Build status](BUILD_STATUS.md#pass-4d-convergence-closeout) records verification and the spectator check.

Future convergence work should simplify the existing predator decision path around physical access, affordable pursuit, and usable nutrition. Test one change against exact failing and successful windows before any new cohort. Keep finite resources, heritable digestion, mutation, nutrient cycling, natural recruitment, and genuine extinction risk. Preserve versioned rules for old replays. Resume long validation from independent qualifying runs, and consider desktop promotion only after repeatable prosperity. This pass uses zero live AI calls.

## Pass 4E · Energy-aware hunting

Use the existing sensory and land checks before estimating whether a predator can afford a pursuit. Compare the expected edible return against the cost of approaching and striking and against nearby finite food alternatives. Keep the existing defenses, scarcity odds, fatigue exits, and reproductive rules. Preserve historical ecology keys and keep the new rules opt-in.

Compare exact checkpoint forks for seeds 4073, 4001, 2203 and 211 against Longer Wolf Patrol and Coevolution. Use development seeds 5, 211, 593, 947 and 3061 and freeze the rule before testing validation seeds 4201, 4211, 4231 and 4253. Keep the four-seed unseen denominator through every horizon. Advance qualifying snapshots only when at least three of the four unseen seeds meet the existing all-nine prosperity criteria at the preceding gate. Stop at the first failed gate or after year 500. Keep the desktop ecology unchanged until repeatability is established.

Report reachable encounters, pursuit conversion, energy intake and expenditure, starvation by maturity, and replacement. Use recorded events to show the last hunt outcome and consumed resource in the existing spectator inspector. See [Pass 4E calibration](CALIBRATION.md#pass-4e-energy-aware-hunting).

Pass 4E stopped at the 100-year gate. The rule improved wolf kill conversion on the unseen 10-year cohort, but only one of four original unseen seeds met all-nine prosperity through year 100. Two continued runs missed drake replacement despite preserving all nine species. Keep Energy-aware Hunt as an opt-in experimental preset.

## Pass 4F · Reproductive ecology diagnostic

Separate the number of mature animals, overlapping eligibility failures, priority actions, and the density-dependent birth draw. Measure the life histories after births, and track prey and resources alongside predator replacement. Compare independent ablations from exact snapshots on both Energy-aware Hunt and Longer Wolf Patrol. Maintain the existing reproductive cost, resource transfers, mortality, and prosperity criteria.

The year-100 forks showed a natural recovery in each unchanged control. The reserve test reduced drake births in all six comparisons. Removing the drake fertility veto increased births, with increased starvation or weaker prey prosperity in some forks. Retain the existing reproductive architecture. No combination or new calibration cohort advanced, and Pass 5 remains outside this pass. See the [Pass 4F evidence](CALIBRATION.md#pass-4f-reproductive-ecology-diagnostic).

## Pass 5A · Directed evolution research pilot

Compare offline Random, Expansionist and Ecologist decisions against native-only and passive-introduction controls. The versioned Longer Wolf Patrol baseline retains natural extinction and the Pass 4F reproductive architecture. Use identical Lantern slug founders and inherited-only interventions under a shared budget. After decisions end, fork each arm into ambient and drought conditions to measure replacement and recovery. Preserve native and newcomer outcomes separately, and keep the research runner outside the spectator. See the [pilot protocol and evidence](RESEARCH.md). This pass ends with the small matched cohort.

## Pass 5B · Adaptive decisions and inherited exposure

Measure which queue slots reach descendants and compare an observation-based Ecologist against the frozen 5A policies. Run a separate random arm at the Adaptive Ecologist's realized point expenditure to distinguish full-policy performance from equal spending. Report per-seed outcomes and uncertainty over a small held-out cohort. See the [5B protocol](RESEARCH_5B.md).

## Pass 5C · Isolated adaptation effectiveness

Test individual inherited purchases against matched passive checkpoints before considering any new controller. Measure expression, food and mortality, native outcomes and ecological tradeoffs. Use a small held-out cohort and selective disturbance forks to check where the frozen 5B forecast proxies agree with measured effects. See the [5C protocol](RESEARCH_5C.md).

## Pass 5D · Empirically informed adaptive evolution

Use the isolated 5C effects as uncertain priors. Observe local food access and realized energy, compare inherited actions against hold, and wait for expression before making another purchase. Evaluate a bounded held-out cohort with the original and exact-spend controls, then report native prosperity and slug replacement separately. See the [5D protocol](RESEARCH_5D.md).

## Pass 6A · Shared human and model experiment interface

Freeze 5A–5D and use the same versioned ecological observation and inherited action contract for humans, programs, and an offline mock. Give the human a separate terminal experiment and existing replay viewer. Verify matched starts, spending, predictions and replay on a small pilot before involving actual participants or live models. See the [6A protocol](RESEARCH_6A.md).

## Pass 6B · Human-first live-ready pilot

Finish and seal the readable human session before running other arms. Validate Gemini generation and cost controls offline under the same shared contract. Use one locally configured key on an unbilled project for a future free-tier comparison. Stop after the engineering checkout. See the [6B workflow](RESEARCH_6B.md).

## Pass 7A · Woodland sandbox redesign

Pause comparative research development while the desktop sandbox receives a playability pass. The main launcher opens a compact, unscored woodland where players select any species, see what organisms are doing, and edit applicable inherited traits in place. The existing pixel art, historical presets, classic spectator, and 6B participant workflow remain available.

Use the separate `woodland_sandbox_7a` preset for display and behavior experiments. Evaluate first at normal zoom and on short offline runs. Favor short, purposeful movement and observable feeding. Keep inherited edits bounded and let survival, competition and population change emerge. Player sandbox edits need no written rationale. The controlled participant contract still records structured reasoning. Stop at the playable prototype for human review. See [build status](BUILD_STATUS.md#pass-7a--woodland-sandbox-redesign).
