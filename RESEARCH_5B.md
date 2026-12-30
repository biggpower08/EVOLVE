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
