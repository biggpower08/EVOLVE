# Pass 5B · Measuring inherited exposure and adaptive policy

Pass 5A remains a reproducible baseline at [`0b4b99b`](https://github.com/biggpower08/EVOLVE/tree/0b4b99bf596b50898d9563446138dc7b651bdf85). Pass 5B uses the same Longer Wolf Patrol ecology, Lantern slug founders, ten-year warm-up, four annual purchase opportunities and five years without new decisions. It uses the ambient condition to keep this methodological follow-up small. Pass 5A contains the paired drought procedure and evidence.

## Comparison plan

Use seed 211 for development and freeze the code before evaluating **5413, 5441, 5471 and 5501**. Each seed includes native-only, passive, 5A Random, 5A Expansionist, the 5A Ecologist heuristic, Adaptive Ecologist and a matched-spend random arm. Introduction arms branch from the same saved native-plus-founder checkpoint. Report every seed and retain extinctions or compromised backgrounds.

- **Budget-constrained policy comparison.** Each active policy can spend up to four points at the same annual opportunities. The 5A Random baseline still chooses at most one action. Portfolios in the other policies can use more points or queue more purchases. Follow-up results include both realized expenditure and inherited exposure.
- **Matched-spend comparison.** After measuring the Adaptive Ecologist's expenditure on a seed, sample a legal random portfolio at each corresponding opportunity with that exact point cost. Draw from compatible action sets and shuffle their acquisition order. The two treatments can buy different numbers of traits or achieve different exposure. An unavailable target produces a logged hold. Keep such seeds visible and exclude them from the exact-spend estimate.
- **Paired reporting.** Each reported effect keeps the signed difference in original units per seed. Summarize each metric with a mean paired difference, paired standard deviation, and a percentile interval from 4,000 deterministic seed-level bootstrap resamples. With four seeds, intervals describe this sample and are sensitive to each seed. At one pair or fewer, omit the interval. Keep native persistence, thriving, per-species abundance, replacement and volatility, slug persistence, replacement and abundance, and resource outcomes as separate measurements. There is no research winner score.

## How the Adaptive Ecologist decides

The controller reads up to three annual birth and death ledgers, native census changes, fungal biomass, fruit and carrion stocks, recent native feeding relationships and newcomer death causes. It enumerates compatible portfolios under the inherited-only budget, including hold. It computes separate directional proxies for slug replacement and native prosperity. Native decline increases the weight of the native proxy. Crowding a pressured fungal niche can favor a different food resource or lower upkeep over faster reproduction. Predation can favor defense while assigning a cost to reducing a prey link. Estimated acquisition delay discounts purchases farther back in the queue.

The decision log retains the signals, hold forecast, top alternatives, and candidate count. These proxies encode directional hypotheses about costs and benefits. They do not predict absolute population counts or represent validated causal coefficients. Use measured outcomes to judge policy performance.

## How purchases are measured

Each purchase has a numbered queue slot. Repeated purchases of the same trait are tracked separately. The evidence reader reconstructs actual inheritance from recorded birth and death events, checks the result against saved snapshots, and joins the queue slots to annual prefix counts. It records first acquisition delay, number of new acquisitions, births inheriting the slot, annual share of living carriers, and the final and peak annual share. Physiological and dietary traits also show the final measured physiological allele or digestive allocation in carrier and noncarrier groups. The event ledger compares their diets, births and mortality descriptively. Carrier groups differ by lineage and age, so these differences alone cannot isolate a trait's causal effect.

The original queue still advances at most one slot per birth. The experiment measures which interventions propagate in nine years and does not grant instantaneous expression or change generation lengths.

```powershell
python -m woodland.research_followup --cohort evaluation --seeds 5413 5441 5471 5501 --jobs 4 --out runs/pass5b-evaluation
```

The runner verifies both phases of each new policy by replaying the recorded decisions. Use `--verify` to replay every baseline arm as well. Raw logs, checkpoints, metric arrays and paired summaries are retained in ignored `runs/` research folders.

## Development evidence

Reconstructing the three archived 5A ambient Expansionist runs found that five of 24 purchases never reached a newborn. The first purchase reached all living slugs by the final census in each run. The seventh reached at most 5%, and the eighth reached none. Purchase count or points alone would overstate which interventions the runs actually tested.

On development seed 211, both new policies spent `3, 4, 2, 0` points, but Adaptive Ecologist queued five investments and exact-spend Random queued six. Adaptive Ecologist's armor reached 12.5% of surviving slugs. Random's last speed purchase never reached a newborn. Both finished with eight thriving natives. Slug replacement after decisions stopped was 73 births to 76 deaths for Adaptive Ecologist and 69 to 76 for exact-spend Random. These development observations established the measurement and matching behavior before reading the held-out results.

## Held-out results

All nine native lineages persisted in every arm on all four seeds. All introduced slug lineages also persisted. Each cell shows **native species thriving** and, for introduction arms, **slug births/deaths after decisions stopped**.

| Arm | 5413 | 5441 | 5471 | 5501 |
| --- | ---: | ---: | ---: | ---: |
| Native-only | 8 | 7 | 9 | 8 |
| Passive | 9 · 61/78 | 9 · 56/71 | 9 · 56/54 | 8 · 69/85 |
| 5A Random | 8 · 63/76 | 7 · 61/71 | 9 · 54/58 | 8 · 65/80 |
| 5A Expansionist | 7 · 57/65 | 9 · 57/66 | 9 · 52/60 | 8 · 54/74 |
| 5A Ecologist | 7 · 60/73 | 7 · 55/66 | 9 · 46/47 | 9 · 57/72 |
| Adaptive Ecologist | 8 · 56/71 | 7 · 58/74 | 8 · 44/59 | 8 · 63/80 |
| Exact-spend Random | 7 · 57/68 | 8 · 55/64 | 9 · 53/62 | 9 · 60/79 |

Only the passive arm on seed 5471 replenished its losses over the five-year withdrawal period. Adaptive Ecologist improved native prosperity over exact-spend Random on 5413 and lost one thriving native relative to that control on each of the other three seeds. All four annual spending schedules matched exactly. The point totals were 10, 10, 8 and 10, respectively.

| Adaptive Ecologist minus control | Metric | Mean paired difference | 95% seed-bootstrap interval |
| --- | --- | ---: | ---: |
| Native-only | Native species thriving | −0.25 | −0.75 to 0.00 |
| Passive | Native species thriving | −1.00 | −1.75 to −0.25 |
| Passive | Slug births minus deaths after decisions | −4.25 | −13.00 to +1.25 |
| Exact-spend Random | Native species thriving | −0.50 | −1.00 to +0.50 |
| Exact-spend Random | Final slug count | −3.50 | −5.50 to −1.25 |
| Exact-spend Random | Slug births minus deaths after decisions | −3.75 | −6.50 to 0.00 |
| Exact-spend Random | Mean glowcap biomass | −3.20 | −6.03 to −1.01 |

The local paired results retain each seed's raw outcomes and difference, paired standard deviations, and intervals for the separate population and resource metrics. These intervals are descriptive for four seeds. The study uses one ambient horizon and leaves disturbance-specific conclusions to the 5A pilot.

### What the lineages actually inherited

| Policy | Purchases | Never acquired | Reached at least half of the final slug census |
| --- | ---: | ---: | ---: |
| 5A Expansionist | 32 | 9 | 12 |
| Adaptive Ecologist | 20 | 0 | 12 |
| Exact-spend Random | 26 | 4 | 12 |

Adaptive Ecologist consistently bought metabolism and fruit digestion first. It later favored armor on seed 5471 and carrion digestion on the other three seeds. On 5413, 53 of 54 slugs carried the fruit purchase by the final census. Their mean fruit allocation was 0.181 versus 0.060 in the remaining noncarrier, and carriers consumed 11.02 units of fruit after the purchase. Only 13 of 54 carried the later carrion purchase, with mean carrion allocation 0.183 versus 0.060 for the others. These observations show expression and realized feeding within the horizon. They do not isolate the effects of a trait from the rest of its portfolio or estimate its benefit to native species.

**Disposition.** Keep the Adaptive Ecologist experimental and retain the original policies as baselines. Its shorter queues had a higher fraction of purchases propagate. Native prosperity and sustainable replacement still fell short of the comparison goals. The adaptive portfolios also left lower mean glowcap biomass than at equal spend, so the forecast proxies need validation before selecting or scaling a policy. Stop at the four-seed cohort.
