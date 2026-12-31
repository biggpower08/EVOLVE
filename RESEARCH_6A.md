# Pass 6A · Shared human and model experiment interface

Pass 6A freezes the [Pass 5A–5D research baselines](RESEARCH_5D.md) at [`15ddb0d`](https://github.com/biggpower08/EVOLVE/tree/15ddb0d92328766eeec9da8527c811abb8591f0d). No programmed Ecologist demonstrated consistent superiority. The study keeps the Longer Wolf Patrol preset, Lantern slugs, existing inheritance, and native prosperity criteria. The normal one-button spectator continues to use its existing launcher.

## Open a human experiment

```powershell
python -m woodland.participant_study --seed 211 --out runs/my-human-pilot
```

The terminal shows the population, births and deaths, and current action catalog. Type `inspect` for the complete permitted observation or `behavior` for recent sampled actions by species. Enter one or more comma-separated trait names or `hold`, then enter the ecological problem, expected benefit and cost, an alternative, and a directional prediction. A valid submission advances an exact number of simulation ticks headlessly. An invalid submission keeps the same observation and asks again. Human response time does not enter simulation time.

Use a new output folder on each run. After the session, the existing viewer can open the observed sequence and its recorded behavior.

```powershell
python -m woodland replay runs/my-human-pilot/human/decisions
python -m woodland verify runs/my-human-pilot/human/decisions
```

The replay is available after the session. During decisions, the terminal and provider adapter disclose only the shared observation. The human arm finishes before any peer arm starts. The engine and recorder keep private checkpoint state and randomness out of the decision packet. An operator should keep research directories private in a blinded study. A local participant with the same filesystem privileges as the operator can bypass the terminal boundary, so same-account use is suitable for development and demonstration.

## Contract and offline model

`woodland-experiment-decision-v1` includes the current and recent populations, births and causes of death, realized food and nutrient flows, local accessibility, feeding competition and predation, weather observed so far, sampled behavior, inherited carrier counts and acquisition delays, and current legal actions, costs and budget. The preceding two annual windows provide trend context. The first opportunity has no post-introduction history. Each participant gets a copy from the same projection at its equivalent tick.

The response contains the contract version, an invest or hold action, purchases, problem, expected benefit, expected ecological cost, one to four legal alternatives and a prediction. A prediction selects slug population, native richness or glowcap biomass and an increase, decrease or exact tie by the next scheduled tick. The runner stores the before and after values, computed direction and correctness separately from ecological prosperity. The shared validator rejects unavailable and repeated purchases, incompatible traits, excess budgets and malformed records before modifying the inheritance queue.

The provider-neutral adapter receives only the serialized observation in a compact prompt, the schema and a timeout. This pass registers only the deterministic offline mock. Its first decision deliberately returns malformed output twice to exercise retry and hold. The second can return a valid structured purchase. A timed-out call falls back to hold without another overlapping request. A late response has no route to the simulation. Model identifiers, prompt version, retries and accepted decisions are recorded. There are zero live requests or API expenses.

## Matched pilot protocol

Native-only uses the same pre-introduction world and random streams. All introduction arms load the exact same founder checkpoint. The runner verifies those matches, keeps independent controller randomness, and exposes the same four-point budget and opportunities. Frozen Python programs are adapted to the public records. Their existing implementations stay available under their original protocols. Optional Exact-spend Random draws a legal portfolio at each realized human expenditure. The spend target is an experimental assignment. Other participants' observations, choices and outcomes stay out of its inputs.

The default pilot uses two annual opportunities and four years without new decisions. At the start of withdrawal, all arms experience the same existing one-year drought schedule followed by three ambient years. Prior purchases can still reach newborns. The study reports native persistence and prosperity, slug persistence and replacement, spending and acquisition, resource and food-web measurements, and pre-pulse, pulse-end and recovery observations separately. Recovery is a within-arm trace because the pilot does not run a matched ambient fork.

```powershell
python -m woodland.participant_study --seed 211 --archive runs/pass5a-development --out runs/pass6a-pilot --human-script tests/fixtures/shared_human_pilot.json --arms human mock_model native_only passive random empirical_ecologist matched_spend_random --jobs 4
```

The scripted checkout exercises the interactive terminal path with reproducible input. It does not recruit or score an actual human participant. Drop `--archive` to generate the same seed from scratch, and drop `--human-script` for interactive input. The decision and interval options support a later 20-opportunity protocol. This pass uses one seed and draws no conclusions about strategy superiority.

The manifest records the protocol, seed, ecology, round schedule and checkpoint hashes. `study.json` records disclosures, legal menus, decisions, explanations, predictions, retries, spending, exposure, outcome metrics and replay verification. A derived event in the legacy replay format contains only the action needed to reconstruct the simulation, along with its validated catalog. Raw artifacts stay in ignored `runs/`.

## Seed 211 checkout

The scripted human exercised the exact terminal flow. The first entry attempted an unavailable movement behavior and was rejected without advancing. The retry bought metabolism for one point. The second opportunity included a review of sampled behavior and a hold. Metabolism first reached a newborn one tick after purchase and was present in every surviving slug at the final census. Exact-spend Random drew the same purchase at the same time and reproduced the human arm's state hashes in all three phases.

The mock first returned malformed output twice and fell back to hold. On the second opportunity it bought carrion digestion for two points. The purchase first reached a newborn after four ticks and was carried by 76% of surviving slugs at the final census. Both scripted human predictions matched their specified directions. Neither mock-arm prediction matched, including the prediction attached to the first fallback. These are implementation checks on two observations, with scripted inputs and a deterministic test double.

| Arm | Native species persisted / thriving | Slug births / deaths in withdrawal |
| --- | ---: | ---: |
| Native-only | 9 / 8 | — |
| Passive | 9 / 7 | 33 / 35 |
| Random | 9 / 8 | 34 / 40 |
| Exact-spend Random | 9 / 7 | 29 / 37 |
| Empirical Ecologist | 9 / 7 | 49 / 58 |
| Scripted human | 9 / 7 | 29 / 37 |
| Deterministic mock | 9 / 6 | 35 / 38 |

All introduced lineages persisted, and none reached replacement in the four-year withdrawal. Mean land moisture was about 0.364 at pulse end and about 0.472 after three recovery years across arms. The outcome file retains native abundance and prosperity by species, founder replacement, mean resource stocks and regeneration, realized food-web links, and the individual recovery series.

All 21 pilot phases reproduced their final hashes. The audit verified identical opening disclosures across introduction arms, correct legal charging, exact archived observables and predictions, matched weather and start hashes, and the human exact-spend schedule. Regenerating the native and introduced starts without the archive returned the same two hashes. The existing spectator viewer rendered the human recording successfully. No live AI calls were made.

## Before a real comparative experiment

Recruit participants, assign private operator-owned sessions, and predeclare the seed cohort, decisions, perturbation schedule and how abstentions and timeouts are scored. Use held-out seeds and matched controls sized for the separate ecological outcomes. A real model provider would need a transport implementation, locked model and prompt versions, and separately authorized cost limits. Replay and blind-disclosure checks should be repeated with that transport before collecting results.
