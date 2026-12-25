# Pass 4B animal behavior

The desktop starts a native `woodland_behavior` world. The engine advances the same fixed ticks headlessly or in the desktop. Older ecology keys keep their original rules and recording format. The desktop buffers a few simulated years of playback in memory and extends the run when playback reaches the latest frame. `FIELD_REWIND_YEARS` controls the rewind budget.

## How an animal chooses what to do

`ecology.animal_step` still owns food, water, predation, reproduction, and movement. The [behavior module](woodland/behavior.py) supplies species profiles, circadian perception, fatigue, and short-term objectives. The current action, organism target, and movement destination are still the engine's existing fields. An animal's additional state holds fatigue, one preferred shelter, recent locations, a pursuit deadline, a local group identifier, and the four most recent action changes.

Threats can interrupt ordinary activity or wake a sleeper immediately. Thirst can interrupt a pursuit or a trip to shelter. Animals with enough reserves seek a resting place when tired. Exhausted hunters can pause to recover even when hungry, provided they have enough energy and water to make the pause viable. An animal that sees a viable target can continue an approach while it remains reachable, or abandon it when it loses contact, runs out of time, or becomes exhausted. A wolf can follow the last observed location for a few ticks. Its memory holds no updates about prey it can no longer sense.

Litter and plant feeding, drinking, successful hunts, failed hunts, and threats leave finite-lived location cues. One entry per category bounds storage. Sensory genes affect the useful lifetime of a cue. Recent failures reduce the appeal of hunting in the same spot, and an animal uses up a remembered food destination after revisiting it. Offspring inherit genes and existing directed adaptations. They start with their own location memory and activity history.

## Daylight, fatigue, and shelter

A behavioral cycle takes **12 existing simulation ticks** by default. Dawn occupies two ticks, daylight five, dusk two, and night three. A simulated year still contains 48 ticks, so it contains four compressed activity cycles. These represent repeated opportunities to forage or rest across a season. They are not a weather calendar or a count of real days. The engine advances exactly one step per tick. `BEHAVIOR_DAY_TICKS` controls the cycle length.

Light changes visual reach and the terrain tint. Sleeping further reduces sensory reach, makes prey easier to detect when in view, restores fatigue, and saves energy. Fast escapes, attacks, pursuit, poor weather, and prolonged movement add fatigue. Exhaustion reduces movement, perception, and readiness to breed. The screen emphasizes sleep using a grounded pose and waking using a raised pose. Walking and running use different animation rates, with the artwork's existing source sizes.

The normal woodland has fixed regional weather. Explicit behavioral research arms can use the existing drought, winter, and scarcity scenarios. Drought lowers soil moisture and increases water stress. Snow and rain reduce detection, and exposure raises fatigue. Older weather scenarios and the Habitat baseline retain their rules.

| Animal | Rhythm and behavior |
| --- | --- |
| Direwolf | Favors twilight. Approaches prey, follows last-seen positions, and intercepts fleeing prey. Nearby packmates can share the unused portion of a real kill. |
| Basilisk | Favors night and dense cover. Waits before lunging and uses venom on contact. Avoids drakes and rests close to vegetation when it can. |
| Drake | Favors daylight and open hunting grounds. Weighs prey condition and food return, stalks, and lunges. Its heat attack has an energy cost and breeding still requires room away from an adult rival. |
| Horned boar | Favors daylight with loose groups. Browses and roots, remembers food and water, flees from local alarms, and can defend nearby offspring with its horns. |
| Armored beetle | Favors night, covered food, and sheltered resting sites. Burrows in dense litter and braces with its armor when trapped close to a predator. |
| Slime | Responds to damp ground and food. Follows nearby moisture and litter gradients when hungry or dry, swims, and spends energy to regenerate after injury. |
| Newcomer | Uses general survival objectives with the selected species' diet. A controller can shift activity toward daylight or night through a budgeted behavior setting. |

Group cues come from nearby organisms during the current tick. The group indicator describes a local association rather than a permanent pack assignment. Shelter use is approximate and can shift when another rest site offers better cover. Animals can remember drinking sites or sense a shore within range. With neither cue, they search nearby damp ground. Movement starts from a limited pace and sudden turns during fast movement retain some of the previous step's direction.

## Observing and testing

The desktop uses `woodland_behavior`, where predators need active satiety and low enough fatigue to reproduce. The headless `woodland_nutrition` research preset uses the same behavior and replaces the meal-timer prerequisite with a reserve check. After paying the usual birth cost, the parent must still have enough energy to meet its inherited threshold. The [follow-up diagnostics](CALIBRATION.md#reproduction-and-sleep-follow-up) cover eligibility overlaps, sleep occupancy, and the mixed effect on prosperity.

In the headless `woodland_pursuit` profile, hunters compare perceived prey using approach distance, likely strike cost, injury risk and energetic return. A long approach uses an economical gait. Wolves only sprint to intercept prey when close and aim one step ahead of the target. Vegetation can conceal a quiet approach. Moving effort depends on the distance actually traveled, while attacking, ordinary upkeep, and harsh conditions still cost energy. Exhausted hunters can strike prey in reach, and they still break off distant pursuits. The profile leaves the native roster and reproduction rules in place. See the [pursuit calibration](CALIBRATION.md#pass-4c-predator-energy-and-pursuit).

`woodland_strike` also limits a drake's lunge to prey it can reach on the current step. Acceleration and momentum still govern the actual movement, and the attack must land within the existing strike range.

`woodland_ambush` applies that reach check to basilisks in cover. A basilisk can wait briefly for approaching prey. It closes the distance on subsequent steps if the strike is still out of reach.

`woodland_search` lets predators use nearby moisture and cover to choose a walkable patrol direction when searching for food. A fatigue break can preserve the route. It still takes time to travel, and a promising habitat may be empty.

`woodland_diets` adds heritable capacity for meat, carrion, fruit, seeds, leaves, roots, fungi, insects and detritus. A small mutation redistributes existing capacity between two foods. Active pathways raise maintenance, and predator digestion of leaves and roots has a lower anatomical ceiling. Root and leaf feeding debit living tissue, and hunting and scavenging compete for finite meals. Food choice depends on what is nearby, accessible, and worth the effort.

`woodland_web` activates fruit and seed feeding. Thornbush and Amberleaf invest biomass in finite fruit crops. Their descendants inherit growth, fruit investment, root depth, seed dispersal and defensive tendencies. Tough thornbush tissue is harder to digest than its fruit. Eating fruit can deliver energy and leave a viable seed. Eating seeds consumes the material directly, and stronger digestion can also lower seed survival during fruit feeding. A carrier can deposit a seed after traveling, with establishment limited by habitat, local occupancy and existing density pressure. Depleted and dry plants can go dormant. Fungi and background decomposition move organic material into a soil pool that plants draw on while growing.

`woodland_coevolution` judges a carried seed's competition at its destination. A seed deposited far from the parent can land in an open patch. Thorn and fungal defenses debit biomass upkeep. A sufficiently adapted beetle can feed on a nearby living boar, debiting the host's energy and health. Boar rooting moves some litter into soil nutrients. Sporecap competes with native fungi for real organic stock and releases nutrients as it grows.

The founder's controller can direct fruit investment, saprotrophy, or a shift toward fruit or carrion digestion when the chosen lineage is eligible. These options use the shared investment budget and take effect in newborns. Native feeding and reproduction still follow the same local rules. In the replay inspector, scroll below the basic attributes for digestive efficiency, recent food choices, meal returns, fruit, and seed transport. The annual recording includes interaction edges by actor, resource, and source species.

Select an animal, then press **F** or click **Follow**. The inspector shows activity and target, fatigue, current phase, preferred rhythm, memories, and local group when applicable. **Targets** draws the route or tracked organism. **Sense** reflects the current light and fatigue. **Memory** marks recent resources and dangers, **Shelter** marks the preferred rest site, and **Group** links local companions. Health and hunger markers are enabled on entry.

New research choices use the established investment budget. **Day active** and **Night active** share one immediate setting and cost one point. **Night vision** costs two points, improves dim-light perception once inherited, and raises upkeep 10%. Rooted Amberleaf does not receive mobile behavior settings. Existing physiology investments still change inherited genes that affect movement, perception, and effort. A strategy can be edited in `woodland/policy_example.py` and run with `compare --regional --behavioral --strategies python --policy FILE`. The game menu uses no strategy file or live service.

The model approximates shelter with terrain and movement with local steering. Social behavior covers nearby groups and juvenile protection. Permanent pack hierarchies, long-distance seasonal migration, and extended parental care remain outside this implementation. Extinction remains possible. See [CALIBRATION.md](CALIBRATION.md#pass-4b-behavioral-diagnostics) for measured readiness and limits.
