# Pass 6B · Human-first live-ready pilot

Pass 6B starts from [`9e21524`](https://github.com/biggpower08/EVOLVE/tree/9e215248c86d83eac53284e6ce064cc25332195b). It keeps the 6A observation and action contract, native priorities, inherited budget, Lantern slug founders and Longer Wolf Patrol ecology. The normal spectator launcher and historical research commands remain available.

## Make decisions in the browser

```powershell
python -m woodland.real_pilot human --browser --seed 5861 --purpose research --out runs/pass6b-browser-human
```

The command opens a local briefing in your browser. If it does not open automatically, use the decision-page address printed in the terminal. Keep the terminal process running. The page shows the food web and available adaptations from the same observation as the terminal. Click one or more trait cards, or click **Hold**. The cards show the tradeoffs and the selection counter shows how many points you are using. Answer the short research prompts, click **Review decision**, and choose **Back to edit** or **Confirm and advance**. The simulation waits for the confirmation, then the next briefing appears automatically.

This browser session makes no live API calls. Unconfirmed answers live on the current page. Back to edit keeps them, while refreshing the page discards the draft. Once the completion page appears, the human recording is sealed. Keep the study folder and local decision-page address private during participation.

## Use the terminal instead

```powershell
python -m woodland.real_pilot human --seed 5861 --purpose research --out runs/pass6b-human
```

Pick and record the study seed before the session. You guide the introduced Lantern slug population through traits its descendants can inherit. Slugs and native animals continue to move, eat and breed on their own. The opening briefing shows slug abundance, native species still present and available food.

1. Pick an adaptation by number. The menu shows its point cost, effect and tradeoff. Separate multiple numbers with commas. Choose `0` to observe without buying a trait. Earlier purchases can still reach descendants.
2. In one short sentence per prompt, explain what you noticed, how your choice might help and what might get worse. Pick an alternative from the same menu and explain why you considered it.
3. Pick one prediction target and enter `up`, `down` or `same`. The session shows the census year when it will check the prediction.
4. Review the answers. Type `advance` to apply the choice and run the simulation, or `revise` to edit it. While revising, Enter keeps the previous answer. If you mistype a number, name or prediction, the session stays on that field and retains your earlier answers.

At the selection prompt, type `visual` to open the current briefing in a browser. It shows food-to-eater arrows from the observed feeding events, the slugs' energy from each food, and a guide to finding food, digesting it and using energy. Food stocks and reachable-food samples are shown separately. The first decision has food stocks and the trait guide. Feeding links and energy bars appear after feeding has been observed. The session updates the same local `briefing.html` file at each decision. Refresh the browser after advancing.

`menu` repeats the adaptations, `status` shows the detailed ecosystem snapshot, `trends` shows recent censuses, `behavior` shows slug activity samples, and `details` reveals the full permitted observation in a readable outline. Input corrections and revised drafts are preserved in the decision metadata. If the process is closed before completion, use a new `--out` folder for a fresh attempt. The interrupted folder remains on disk.

Two opportunities at years 10 and 12 are followed by five years with no new decisions, starting with the matched drought pulse. Earlier purchases may still propagate. The human phase writes a completion record with start and replay hashes. No peer arm runs until the human finishes. The operator should keep the session directory private from participants because it includes simulator checkpoints. This local terminal workflow does not isolate two users sharing the same filesystem account.

Afterward, the existing viewer opens a browser session recording with `python -m woodland replay runs/pass6b-browser-human/human/decisions`. Use `runs/pass6b-human` for the terminal example.

## Complete an engineering checkout without network calls

```powershell
python -m woodland.real_pilot human --seed 211 --purpose engineering --archive runs/pass5a-development --out runs/pass6b-checkout
python -m woodland.real_pilot complete --session runs/pass6b-checkout --model mock
```

The second command verifies the sealed human decisions and checkpoints, then runs the deterministic mock and the native-only, passive, Random, exact-spend Random and Empirical Ecologist controls. Taking an existing development checkpoint is only available for engineering. The mock never loads a credential.

## Complete a free-tier real-model study when authorized

Use the one local `GEMINI_API_KEY` and set `GEMINI_MODEL=gemini-3.1-flash-lite` in ignored `.env` or the environment. Confirm that the key belongs to a Free Tier project with Cloud Billing disabled. Billing belongs to the project, and the adapter cannot infer it from the key. Gemini Flash-Lite has a listed Free Tier, subject to account eligibility and quota. Free mode cannot upgrade or fall back to a paid request. [Gemini billing and project tiers](https://aistudio.google.com/docs/billing#verify-billing) · [Flash-Lite pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite)

```powershell
python -m woodland.real_pilot complete --session runs/pass6b-human --model gemini-3.1-flash-lite --authorize-free --confirm-unbilled-project
```

Use the folder that contains the completed human session, such as `runs/pass6b-browser-human` for the browser example.

The confirmation attests to the provider project setup and sets both local USD ceilings to zero. A separate paid mode requires `--authorize-paid`, `--per-request-usd` and `--study-usd` together. It is mutually exclusive with free mode. Leave paid authorization off for this pilot. Completing any live run also requires a previously completed human session marked `research`. The tool never authorizes a second live run in the same study directory.

The adapter sends text and a derived structured-output schema to one fixed Gemini endpoint. It enables no tools, file access, grounding, or history across turns. The provider receives only the canonical disclosed observation. The adapter journals the request before sending it, and it logs exact prompt, model identifier, generation configuration, available usage counts and estimated cost. It never logs the API key. For paid authorization it reserves about USD 0.362 per request at the documented standard text rates and default configuration, using the whole model token window as a conservative bound. Settled usage is reconciled before a retry. Local estimates and limits cover documented token rates, while the provider owns invoicing, quota and eligibility. [Gemini model limits](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) · [Gemini request and usage reference](https://aistudio.google.com/api-reference/generate-content)

Invalid but settled model output may be retried once. A timeout, ambiguous transport failure, or missing usage accounting triggers hold and disables further provider attempts in that study. This prevents overlapping calls even when the provider's first request might still be running. The request journal retains the uncertainty. Free mode records token use and a separate paid-rate equivalent for research. That equivalent is not a bill.

## Interpretation

The report records the exact observation, legal menu, submitted actions, explanations, invalid attempts, point spends and acquired exposure. It records the prediction target and the realized change separately. Ecology outcomes include lineage persistence, replacement, native prosperity, resource regeneration, food-web interaction totals and recovery observations. Review ecological reasoning independently of prediction accuracy and ecological outcomes. No automatic reasoning grade or one-seed performance ranking is produced.

## Offline engineering checkout

The operator completed both decisions in a terminal on archived development seed 211. The first opportunity rejected an illegal option and retained a revised metabolism draft before advancing with Hold. At the second opportunity the operator inspected trends and behavior, then chose metabolism. Both population-growth predictions matched the target census. The mock exercised a malformed-response fallback and later bought carrion digestion. The human and exact-spend Random spent zero points and then one point.

| Arm | Native species persisted | Native species thriving | Slug births | Slug deaths |
| --- | ---: | ---: | ---: | ---: |
| Native-only | 9 | 8 | — | — |
| Passive | 9 | 9 | 64 | 72 |
| Random | 9 | 9 | 64 | 67 |
| Exact-spend Random | 9 | 8 | 70 | 74 |
| Empirical Ecologist | 9 | 8 | 81 | 87 |
| Operator checkout | 9 | 9 | 70 | 76 |
| Deterministic mock | 9 | 9 | 67 | 78 |

Slug births and deaths cover the five-year withdrawal, including the drought pulse. Every introduction arm finished below replacement over that window. This checkout validated the workflow on a development seed. All 21 replay segments reproduced their saved hashes, and the arms shared the same weather schedule. The six introduction arms received identical opening observations. A separate simulated HTTP response exercised the real adapter with the same decision validator and replay path. The checkout made zero live model calls. No human research participant or live model result has been collected.
