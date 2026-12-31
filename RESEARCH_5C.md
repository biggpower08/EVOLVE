# Pass 5C · Isolated adaptation effectiveness

Pass 5C tests the individual inherited actions that the [5B Adaptive Ecologist](RESEARCH_5B.md) tried to forecast. The study uses Longer Wolf Patrol and Lantern slugs with the same engine, inheritance, natural mutation and reproductive gates as the frozen [Pass 5B baseline](https://github.com/biggpower08/EVOLVE/tree/bb56ad4286818e7097623901370efd10eec6b0c1). Every treatment and its passive control load the same untreated year-14 checkpoint. The checkpoint includes ten native-only years and four years of passive introduction.

## Protocol

1. Use seed 211 for development. Screen a single purchase of metabolism, fertility, speed, armor, camouflage, light frame, fruit digestion or carrion digestion. Offer no further decisions. Run the unchanged passive control and eight treatments for three years.
2. Freeze the protocol before reading seeds 5527, 5563, 5591 and 5623. Retain every seed. Report one passive-paired contrast per trait and seed. Keep the sign and magnitude in original units, and report the mean, paired standard deviation and 95% seed-bootstrap interval. These intervals describe a small sample. The three-year application of the existing native prosperity criteria is a short-window diagnostic.
3. Select at most two scientifically informative traits using the development screen. Extend those arms and passive for three additional years. For each arm, branch the exact end-of-screen checkpoint into another ambient run and a one-year drought followed by two ambient recovery years. The existing drought schedule is applied to spring and summer quarters. Report the matched interaction as the treatment's drought-minus-ambient change minus the equivalent change in passive. The long-window prosperity thresholds keep the common pre-purchase reference.
4. Keep each outcome separate. The analysis makes no changes to the Adaptive Ecologist, uses no additional purchases or portfolios, and stops after the selected follow-up.

### Legal actions and what they can test

The existing options and budget validator authorize each fixed purchase. The study selects legal one-time moves from the inherited catalog. Metabolism trades maintenance against movement. Fertility changes the energy threshold for reproduction and carries upkeep. Speed is paired with an upkeep cost. Armor reduces damage with movement and upkeep costs. Camouflage affects detection in cover and adds upkeep. Light frame trades speed for greater strike damage and more upkeep. It tests a combined faster-but-more-vulnerable phenotype, since no standalone vulnerability purchase exists. Fruit and carrion digestion shift capacity away from another food. They are the two directed dietary actions in this coevolutionary profile. The older scavenging shortcut is unavailable under these rules. Other legal options, including water storage, insulation, sensing and night vision, lie outside this initial screen.

### Evidence and interpretation

- **Purchase and inheritance.** Decision records retain the legal menu, charged cost and exact assigned trait. Birth events and saved descendant genotypes establish first acquisition and census exposure. Low exposure limits what the screen can conclude about fitness.
- **Expression.** Annual snapshots measure diet activation, the effective movement and maintenance factors, the birth threshold, and damage and visibility multipliers. Per-tick read-only observations measure actual displacement and net reserve change for slugs present at both ends of a tick. The food ledger records gross material and energy from each food. Gross intake and continuing-animal net reserves are different measurements. The latter excludes birth and death boundary ticks and cannot be read as a complete metabolic budget.
- **Performance and tradeoffs.** Compare births and deaths, age-specific mortality and causes, founder and native persistence, native prosperity, predator meals from slugs, native abundance, plant stocks, patch growth and decomposition. Carrier/noncarrier feeding and phenotype comparisons are descriptive. Within-seed treatment-minus-passive contrasts estimate the intervention effect over this specific horizon.
- **Context and forecasts.** Save pre-purchase energy, hydration, density, predator pressure, competing native food use and resource stocks. Use those baseline measures for exploratory comparisons across seeds. Only the drought schedule is manipulated independently. Query the frozen 5B proxy for each singleton from the same pre-purchase observations, and compare the signs of its two forecasts against net slug recruitment and counts of thriving natives. Keep neutral outcomes separate. The proxies were never calibrated to predict the magnitude of population changes.

```powershell
python -m woodland.adaptation_effects --cohort development --archive runs/pass5a-development --out runs/pass5c-dev
python -m woodland.adaptation_effects --cohort evaluation --followup fruit_digest light_frame --jobs 4 --out runs/pass5c-evaluation
```

The archive can be omitted to regenerate the development checkpoint. The runner writes matched checkpoints, annual observations, event logs, exposure, paired outcomes and frozen forecasts into ignored research folders. Recorded phases can be replayed with the existing verifier.

**Follow-up selection.** Seed 211's fruit treatment shifted recorded slug feeding from 93.01 to 75.51 material units of fungi and added 13.77 units of fruit. The final census fell from 47 to 42 slugs. This merits checking whether the dietary shift persists and affects resources under drought. Light frame ended with the same 47 slugs as passive and 27 recorded native meat meals from slugs versus 29 in passive. Extending it tests the question of prey accessibility when greater vulnerability trades against greater speed. These two selections were made from development evidence before opening the evaluation cohort.
