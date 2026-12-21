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
