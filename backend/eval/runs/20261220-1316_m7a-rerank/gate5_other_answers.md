# Gate 5: the other 54 `v1` answers, side by side

Control `20261220-1243_m7a-control` (production setup) and shipping `20261220-1316_m7a-rerank`.
The 13 list and count questions are in [gate5_answers.md](gate5_answers.md).

## Claude's read (all 54)

- **Worse (4):**
  - `user_dms_build`: clearly worse: points to a build guide instead of giving a build (top passages: the sword's tips, Godfrey Icon, a Stargazer Heirloom build)
  - `user_castle_ensis`: clearly worse: stops at the bridge's Troll Knight; the control gives the route to the checkpoint (top 3: early parts of the walkthrough)
  - `m3c_heaviest_armor`: worse: opens with Bull-Goat Armor, then lists Leyndell Knight Set first (same roster; Bull-Goat's notes ranked first)
  - `user_milady`: slightly worse: 'a ladder at the top of a watchtower' instead of the route
- **Better (8):**
  - `drops_radahn`: both Radahns' drops
  - `loc_moonveil`: the route to Gael Tunnel
  - `user_dlc_access`: the requirements, Leda and the arm
  - `user_malenia_rune`: how to reach the Isolated Divine Tower
  - `dial_melina`: answers; the control says the records don't mention it
  - `m3c_followup_ranni`: the right next step (Carian Inverted Statue, Study Hall)
  - `dial_ranni`: her actual first lines
  - `user_midra_lore`: tells the lore; the control mixes in boss tactics
- **About the same (42):** the rest, including the 6 that fell back to today's order (quota).

## Answers

### drops_radahn (better): What does Radahn drop?

**control**

> Starscourge Radahn drops:
>
> * 70,000 runes
> * Remembrance of the Starscourge
> * Radahn's Great Rune

**shipping**

> Radahn's drops depend on which version of the boss you defeat:
>
> * **Starscourge Radahn** drops:
>   * 70,000 Runes
>   * Remembrance of the Starscourge
>   * Radahn's Great Rune
>
> * **Promised Consort Radahn** drops:
>   * 500,000 Runes
>   * Remembrance of a God and a Lord

### drops_malenia (same): What does Malenia drop?

**control**

> Defeating Malenia, Blade of Miquella awards:
>
> * 480,000 Runes
> * Remembrance of the Rot Goddess
> * Malenia's Great Rune

**shipping**

> Defeating Malenia, Blade of Miquella rewards you with the following:
>
> *   480,000 Runes
> *   Malenia's Great Rune
> *   Remembrance of the Rot Goddess

### drops_godrick (same): What does Godrick drop?

**control**

> When defeated, Godrick the Grafted drops:
>
> * 20,000 runes (5,000 in NG co-op)
> * Godrick's Great Rune
> * Remembrance of the Grafted

**shipping**

> Upon defeating Godrick the Grafted, you will receive the following:
>
> *   **20,000 Runes** (or 5,000 Runes if playing in Co-op)
> *   **Godrick's Great Rune**
> *   **Remembrance of the Grafted**

### drops_fire_giant (same): What does the Fire Giant drop?

**control**

> Upon defeat, the Fire Giant drops:
>
> * 180,000 Runes
> * Remembrance of the Fire Giant

**shipping**

> The Fire Giant drops the following upon defeat:
>
> *   180,000 Runes
> *   Remembrance of the Fire Giant

### strat_malenia (same): How do I beat Malenia?

**control**

> Defeating Malenia, Blade of Miquella requires careful preparation for her unique mechanics and mastery of dodging her deadliest moves. Here are the key strategies to overcome her:
>
> ### 1. Defensive Preparation & Damage Reduction
> * **Stack Physical Defense:** All of Malenia's damage is physical. Aim for 50–60% damage reduction by using the Dragoncrest Greatshield Talisman, Boiled Crab, the Opaline Hardtear in your Flask of Wondrous Physick, or incantations like Black Flame's Protection and Golden Vow.
> * **Understand Her Healing:** Malenia heals herself on every successful hit, even if you block her attacks. Avoid tank-heavy summons, as she will simply use them as health packs.
>
> ### 2. Exploiting Weaknesses & Staggering
> * **Status Effects:** She has low resistance to Hemorrhage (bleed) and is weak to Frost. Inflicting bleed helps outpace her self-healing (making the Rivers of Blood skill *Corpse Piler* a strong option), while Frostbite deals 7% of her max health and lowers her damage negation. Both Frost and Hemorrhage can also be used to stun her out of her infamous Waterfowl Dance.
> * **Poise & Knockdowns:** Malenia has low poise, making it easy to break her stance with good physical damage (helped by the Stonebarb Cracked Tear). She is also vulnerable to knockdown attacks during her first phase.
> * **Spellcasting:** Because she tends to dodge spells, incantation users can rely on *Flame of the Fell God*. Casting it forces her to dodge, but she cannot avoid the subsequent explosion, which knocks her down in phase one.
>
> ### 3. Effective Spirit Ashes
> * **Redmane Knight Ogha:** His great arrows often stagger Malenia and can interrupt her Phantom Spirits attack while he stays safely at a distance.
> * **Black Knife Tiche:** Excellent at dodging Malenia's attacks and limiting her self-healing.
> * **Dragon Knight Kristoff:** Very tanky, stays alive well, and can reliably stagger her (especially when chain-casting Thunderbolt).
> * **Latenna the Albinauric:** Can be summoned safely by the boss fog door while you keep Malenia's attention away from her.
>
> ### 4. Countering Key Attacks
> * **Counter Kick (Phase Two):** If she counters your attack with a kick, she will stand still for a full second afterward. Roll backwards when she lifts her leg to avoid it, then punish her with a running attack, quick weapon skill, or a simple attack if your weapon has good reach.
> * **Grab Attack:** Unblockable and unparriable. Dodge roll to the sides (or backwards with precise timing) when she lunges. Be ready for a follow-up flying sweep + thrust in phase two.
> * **Phantom Spirits (Phase Two):** When she flies into the air and leaves a scarlet rot pool, dodge in this exact sequence:
>   1. Roll backwards twice (with a slight delay between them).
>   2. Roll forward twice (immediately after one another).
>   3. Roll to the left twice (immediately after one another).

**shipping**

> To defeat Malenia, Blade of Miquella, you must navigate a challenging two-phase boss fight. Here are the core strategies for overcoming her:
>
> ### Phase 1: General Strategy & Staggering
> * **Attack Openings:** Attack her when she is not in an attack animation—typically right after she finishes a combo—to stagger her. Continue attacking to maintain the stagger, but watch out for her side hops, which interrupt the stagger. If she side hops, roll away, keep your distance, and wait for the next opening.
> * **Avoid Relying on Shields:** Blocking her attacks is generally discouraged because she heals a significant amount of HP whenever her attacks connect with a shield. 
> * **Ash of War Options:** A weapon with the Ash of War: Wild Strikes and blood affinity can trivialize the first phase. Alternatively, Ash of War: Golden Parry offers an increased parry range and window to help parry her attacks.
>
> ### Key Attacks & How to Handle Them
> * **Waterfowl Dance (Her signature multi-slash combo):** 
>   * If distanced four or more meters away, immediately run back as she leaps; the first two slashes will miss. Stop after the second slash and roll towards her to cause the third slash to miss behind you.
>   * If caught close up, start running back immediately, then jump or roll away as her foot touches the ground for the first slash. Watch her sword arm for the second slash, roll towards her left arm (right from your POV), roll towards her again for the third, and away from her for the fourth.
>   * Using Ash of War: Bloodhound's Step lets you dash away from the first two flurries and toward her for the third. High bleed build-up (such as dual curved swords with Seppuku) can also stagger her out of the attack.
> * **Uppercut + Slam or Charge + Spin:** Watch for her holding her sword back. For the close-range uppercut and slam, roll backwards from the uppercut and then forward-left or forward-right when she slams. For the long-range charge and spin, roll twice as soon as she charges to avoid both the spin and slam. Both leave her wide open for a charged strong attack or skills like Lion's Claw or Spinning Slash.
> * **Lunging Grab:** Dodge roll to the sides or backwards when she lunges. Do not try to block or parry this attack.
>
> ### Phase 2: Surviving the Transition & New Threats
> * **Triggering Phase 2:** Getting Malenia to 0 health triggers a cutscene, and Phase 2 begins with her at 80% health. **Critical attacks will not trigger Phase 2**—she must be hit with a non-critical attack to start the transition.
> * **Scarlet Aeonia:** Phase 2 always opens with Malenia diving down in a giant flower explosion that inflicts Scarlet Rot. Run towards her and get behind her while she charges to avoid it. Wait out the lingering rot (about 4–5 seconds), then use this large recovery window to heal, buff, or hit her with a skill or charged strong attack. 
> * **Health Management:** Keep your HP topped up to full. Many of her basic combo attacks in Phase 2 can deal well over 1000 damage very quickly, even to heavy armor users.
> * **Preparation:** Ensure you carry Preserving Boluses to cleanse Scarlet Rot.
>
> ### Magic and Ranged Strategies
> * **Incantation Users:** Summon Black Knife Tiche Ashes and use *Swarm of Flies* while Malenia is focused on Tiche. Other effective incantations include *Borealis's Mist* (for Frostbite), *Giantsflame Take Thee*, *Aspect of the Crucible: Tail/Horns*, and *Dragonmaw* (all of which can knock her down). Buff with *Golden Vow* and *Black Flame's Protection*. Avoid offensive Holy incantations, as she has a 40% damage reduction against Holy.
> * **Sorcery Users:** Start the fight with *Ranni's Dark Moon* to lower her magic resistance and deal frostbite damage.

### strat_margit (same): How do I beat Margit the Fell Omen?

**control**

> To defeat Margit the Fell Omen, who defends the entrance to Stormveil Castle, you can utilize the following strategies and items:
>
> * **Margit's Shackle:** Purchase this reusable consumable item from Patches in Murkwater Cave for 5,000 Runes (after he becomes a merchant) or from the Twin Maiden Husks at the Roundtable Hold after giving them Patches's Bell Bearing. When used during the boss fight, it causes Margit to slam into the floor and stuns him for a few seconds. This can only be activated twice per fight and exclusively during his first phase.
> * **Combat Approaches:** 
>   * Take advantage of his stunned periods to land the maximum amount of hits without risk of damage, but immediately create distance once the stun wears off.
>   * Magic players can select mid-ranged heavy attacks and take an aggressive approach to wear down his HP bar.
>   * Wield weapons with the Bleed (Hemorrhage) effect to deal great damage.
>   * Use Spirit Ashes to help distract and manage the boss.
> * **Boss Weaknesses & Strengths:** Margit is weak to Slash Damage, while he is very strong against Holy damage and is also strong against all status effects.

**shipping**

> To defeat Margit the Fell Omen, use a combination of strategic preparation, summons, and proper combat tactics based on your playstyle.
>
> ### Preparation & Items
> * **Margit's Shackle:** Purchase this from Patches in Murkwater Cave for 5,000 Runes (or from the Twin Maiden Husks at Roundtable Hold after giving them Patches's Bell Bearing). It binds Margit to the ground and stuns him, interrupting his actions. It can be used up to two times, but **only during his first phase**.
> * **Spirit Ashes:** 
>   * **Lone Wolf Ashes:** Great for distracting Margit, allowing you to attack or cast spells, and can help break his stance for a critical hit.
>   * **Spirit Jellyfish:** Acts as a tanky distraction (available by speaking to Roderika in Stormhill).
>   * **Godrick Soldiers:** Another multi-summon option found in the graveyard surrounded by Spirit Jellyfish in Stormhill.
> * **Weapons & Buffs:** Weapons with the Bleed effect deal great damage. Melee players can use the Ash of War: Barricade Shield to block more easily (though chip damage applies from his summoned weapons), or slot Ash of War: Bloody Slash for quick long-range burst damage. High HP is also recommended since Margit deals Physical and Holy damage.
>
> ### Melee Strategy
> * Dodge roll through most of his attacks rather than blocking everything, as his long combos drain stamina.
> * **Best Openings:** Wait for his leaping hammer/plunge attack, roll towards him during his landing animation, and get in a hit or two. Do not get greedy—attacking too many times will leave you vulnerable.
> * Watch your positioning: rolling to his left during a Staff Stab avoids potential dagger combos, whereas his right side allows them. 
> * Parry strategy: It takes two parries to put him in a riposte state. Most of his staff attacks can be parried, but his magic weapon attacks cannot.
>
> ### Magic & Ranged Strategy
> * Keep your distance and use spells like **Glintstone Pebble** or **Glintstone Stars** while he is in a less aggressive phase. Ensure proper spacing due to their mid-range cast times.
> * Pair your spells with the Lone Wolf Ashes: let the wolves draw his aggro, unleash a barrage of spells, and pause when he targets you so the wolves can retake aggro. Keep an eye out for his Blade Toss attack.

### strat_radahn (same): What are the best tips to defeat Starscourge Radahn?

**control**

> To defeat Starscourge Radahn effectively, utilize the following strategies and tips:
>
> * **Use Summons:** Keep Radahn busy by summoning available NPCs using their signs found on the peaks of the sand dunes. Use the debris next to the signs for cover as you advance. When allies fall, find their signs to resummon them. 
> * **Exploit Weaknesses:** Radahn is extremely weak to Scarlet Rot. Inflicting it once will quickly bring him down to half health, and inflicting it again near the start of the second phase will quickly kill him. The easiest way to apply this is by using Rotten Breath (which requires two successful hits) or the Antspur Rapier. He is also weaker to Pierce damage and stronger versus Holy.
> * **Inflict Status Ailments:** Riding around on Torrent while using projectiles to cause poison, bleed, or other ailments is an effective way to chunk down his HP. Fast weapons with bleed effects like the Uchigatana, Bloodhound's Fang, or Hookclaws work well in the first phase.
> * **Bypass Ranged Attacks:** As soon as you load into the arena, you can run away in the opposite direction until Radahn's model unloads from the screen. When you head back and he reappears, he will automatically pull out his swords and approach in melee mode, sparing you from dealing with his deadly arrow attacks.
> * **Manage Distance and Mobility:** If you prefer to ride out the opening sequence normally, use your horse and sprint perpendicularly to dodge his magic rocks and spheres, and block or use i-frames against his magic arrows. Stay at a safe distance to avoid his arrow wall attack.

**shipping**

> To defeat Starscourge Radahn effectively, utilize the following strategies and mechanics available during the fight:
>
> * **Exploit Scarlet Rot:** Radahn is extremely vulnerable to Scarlet Rot. Using two fully charged casts of Rotten Breath will drain his HP rapidly. The first cast brings him down quickly, and a second cast near the start of the second phase can finish him off. 
> * **Leverage the Festival Summons:** You can summon allies from the festival an unlimited number of times. Their signs reappear on the peaks of the sand dunes after they fall. Let them draw Radahn's aggro so you can safely strike, use projectiles, or re-apply status effects from a distance.
> * **Fight on Horseback:** Torrent can be summoned and ridden in the arena. Horseback allows you to easily outrun his arrow barrages, close distance, or retreat to heal chip damage.
> * **Handle the Opening Ranged Phase:** Radahn fires deadly homing magic arrows upon entering the arena. Use the battlefield debris for cover while approaching the first summon signs. Alternatively, you can run backward until Radahn's model unloads off-screen; when you head back, he will automatically switch to his melee stance, bypassing the arrow barrage entirely.
> * **Effective Weapons and Magic:** Fast weapons with bleed effects—such as the Uchigatana, Bloodhound's Fang, Hookclaws, or the Antspur Rapier—work well during melee openings. Ranged options like Rock Sling with the Meteorite Staff, Magic Glintblade, or Loretta's Greatbow on horseback are also effective. 
> * **Phase 2 Precautions:** When Radahn drops back down as a meteor at 50% HP, dodge him on horseback to avoid instant death, and watch out for the boulders and drill attack that immediately follow.

### strat_rennala (same): How do I defeat Rennala Queen of the Full Moon?

**control**

> To defeat Rennala, Queen of the Full Moon, approach the fight in two distinct phases:
>
> ### Phase 1
> * **Objective:** Break Rennala's glowing golden shield by finding and attacking the singing Juvenile Scholars.
> * **Strategy:** Use a fast-attacking weapon like Fists or Throwing Daggers to quickly hit the glowing scholars. A single hit stops them from reinforcing her bubble. 
> * **Tips:** Stay alert to room hazards (like falling chandeliers indicated by burning floor circles). Once Rennala falls, switch to your main weapon, charge a heavy attack to strike her while vulnerable, and retreat before she triggers her powerful Light Explosion.
>
> ### Phase 2
> * **Objective:** Deal physical damage directly to Rennala while managing her spells and spirit summons.
> * **Strategy:** Rennala has extremely high Magic negation, so approach this as a melee fight. Use physical damage options such as Rock Sling (if casting spells), Bestial Incantations, or melee weapons that scale with Intelligence or Faith (such as the Moonveil or Carian Knight's Sword). 
> * **Tips:** 
>   * Melee players have an advantage here because she staggers easily. Use consecutive hits with a lighter weapon to disrupt her attacks without draining your stamina.
>   * Summon Lone Wolf Ashes to help stagger her repeatedly.
>   * When she summons spirits (such as wolves, a Bloodhound Knight, a Troll, or a Dragon), focus on dodging or blocking them and wait for them to disappear before resuming your attack.
>   * Watch out for her full moon transformation: run away and stay outside the ripples in the water to avoid its explosion.

**shipping**

> Defeating Rennala, Queen of the Full Moon requires navigating two distinct phases. She is an optional boss, but defeating her is required to achieve a certain ending and to use Larval Tears for character respecs. The closest Site of Grace is the Debate Parlor, multiplayer is allowed, and Spirit Ashes can be summoned.
>
> ### Phase 1: Breaking the Barrier
> Rennala is protected by a bubble and surrounded by Juvenile Scholars. 
> * **The Objective:** Find the specific scholar maintaining the barrier. Look for a child with a golden aura around their head who is chanting a lullaby spell. Strike that child once, then find the next one. Repeat this three times to shatter her bubble and drop her to the floor.
> * **Tactic:** Bring **Lone Wolf Ashes** to summon three wolves; they will run around attacking the children and can help you easily spot and track down the active barrier host, or reach children hiding behind bookshelves and in corners. 
> * **Scholars & Hazards:** Use a fast-attacking weapon (like Fists) or **Throwing Daggers** to quickly hit scholars and stop them from reinforcing the bubble. Watch out for hazards like the Chandelier Drop (indicated by burning circles on the floor) and flying books or globes thrown by the singing scholars.
> * **Attacking Rennala:** Once she crashes to the ground, sprint over and strike her with a melee weapon. Retreat as soon as you see a gold aura begin to gather around her to avoid her **Light Explosion**, then repeat the process until Phase 2 triggers.
>
> ### Phase 2: The Interdimensional Duel
> The second phase takes place in an interdimensional area filled with water, where Rennala becomes much more aggressive and casts various magic spells.
> * **Combat Style:** Rennala has extremely high Magic negation and is immune to magic, but she is vulnerable to all physical attacks and staggers easily. Melee players have an advantage here. 
> * **Recommended Gear:** 
>   * Use physical-damage weapons, or melee weapons that scale with Intelligence (such as the Carian Knight's Sword or Moonveil) or Faith.
>   * Use the **Rock Sling** spell or **Bestial Incantations** for effective physical damage.
>   * Summon Lone Wolf Ashes to help stagger her repeatedly and interrupt her spellcasting.
> * **Managing her Attacks:**
>   * **Comet Azur:** When she charges a direct energy beam, close in while circling her at a 45° angle to avoid it, then attack during her long recovery.
>   * **Rennala's Full Moon:** When she transforms into a full moon and sends it floating toward you, run away and stay outside the ripples in the water to avoid the explosion.
>   * **Projectiles & Summons:** Her other spells (like Star Shower, Glintstone Cometshard, Shattering Crystal, and Glintstone Pebbles) feature slow projectiles that you can dodge or roll through. When she summons spirits below 60% HP (Wolves, a Bloodhound Knight, a Dragon, or a Troll), maintain your distance, focus on dodging, and wait for them to vanish on their own.

### loc_meteorite (same): Where can I find the Meteorite Staff?

**control**

> You can find the Meteorite Staff in the Street of Sages Ruins, located in the Aeonia Swamp of Caelid. It is found on a corpse hanging from a ledge inside a small room with poison flowers and a rune. Note that it is located in the southwestern building of the ruins, not in the room beneath the staircase.

**shipping**

> You can find the Meteorite Staff in Caelid's Aeonia Swamp, specifically within the Street of Sages Ruins:
>
> * Head to the southwestern building of the ruins.
> * Look for a small room containing poison flowers and a rune.
> * The staff is located on a corpse hanging from a ledge or window in that room.

### loc_alexander (same): Where is Alexander the Iron Fist?

**control**

> Iron Fist Alexander moves across the Lands Between as his questline progresses. You can find him in the following locations:
>
> *   **Northern Stormhill:** West of the Saintsbridge Site of Grace and north of the Agheel Lake North Site of Grace, stuck in the ground.
> *   **Gael Tunnel:** Located in the border region between Caelid and Limgrave.
> *   **Redmane Castle:** He arrives here for the Radahn Festival and can be found scavenging at the Starscourge Radahn Site of Grace after the boss fight.
> *   **Liurnia of the Lakes:** South of the Carian Study Hall, along the path from the Artist's Shack. He is stuck in a hole here and requires an Oil Pot to be freed. (This step can be skipped if you visit Mt. Gelmir first).
> *   **Mt. Gelmir:** Located in a lava lake south of Fort Laiedd, near the Seethewater Terminus Site of Grace.
> *   **Crumbling Farum Azula:** His final location. He is found atop a large ruin as you descend toward the Dragon Temple. You can reach him by platforming across debris near the Dragon Temple Lift.
>
> Would you like the full step-by-step walkthrough for his questline?

**shipping** (fell back: quota)

> Iron Fist Alexander is found in multiple locations throughout the Lands Between as his questline progresses:
>
> 1. **Northern Stormhill**: West to the river and north of the Agheel Lake North Site of Grace (or west of the Saintsbridge Site of Grace), stuck in the ground.
> 2. **Gael Tunnel**: On the border between Caelid and Limgrave, past a door.
> 3. **Redmane Castle**: Preparing for the Radahn Festival.
> 4. **Wailing Dunes**: Just south of the Starscourge Radahn Site of Grace, scavenging after the boss fight.
> 5. **Liurnia of the Lakes**: Just south of the Carian Study Hall, stuck in a hole where he asks you to make him "slippery" with an Oil Pot (this step is optional and can be skipped).
> 6. **Mt. Gelmir**: In a lava pool behind a Magma Wyrm, near the Seethewater Terminus Site of Grace and south of Fort Laiedd.
> 7. **Mountaintops of the Giants**: Available as a summon inside the Fire Giant boss arena.
> 8. **Crumbling Farum Azula**: Standing atop a large flat ruin/span of debris, where he challenges you to a final duel.
>
> Would you like the full step-by-step walkthrough for completing his quest?

### loc_nokron (same): How do I get to Nokron Eternal City?

**control**

> To reach the main region of Nokron, Eternal City, you must first defeat Starscourge Radahn. Once he is defeated, a star will fall and create the Starfall Crater in the southern Mistwood, located west of Fort Haight.
>
> Follow these steps to enter:
> *   Travel to the Starfall Crater in Mistwood.
> *   Descend the crater carefully using the platforms found on its eastern side; jumping randomly into the hole may result in death.
> *   Once you reach the outskirts, head northeast toward the toppled building.
> *   Scale the building to the north and enter through a window to reach a cavern.
> *   Clear the Fallen Hawks Soldiers and proceed through the doorway to the north to reach the Nokron, Eternal City Site of Grace, which marks the heart of the city.
>
> Note that while there is a waygate at The Four Belfries in Liurnia of the Lakes that leads to a small, optional portion of Nokron, it requires an Imbued Sword Key and does not grant access to the full city.

**shipping**

> To reach Nokron, Eternal City, you must first defeat Starscourge Radahn. Once he is defeated, a falling star creates the Starfall Crater in southern Mistwood (west of Fort Haight). 
>
> Follow these steps to descend into the area:
> 1. Head to Mistwood and travel south-southeast of the Mistwood Ruins to find the huge crater.
> 2. Descend the crater carefully by using the platforms found on its eastern side to avoid fatal falls. 
> 3. At the bottom, you will arrive in the outskirts of Nokron.
>
> *(Note: There is also an optional waygate at The Four Belfries in Liurnia of the Lakes that requires an Imbued Sword Key, but it only teleports you to a small, isolated section with a Lesser Crucible Knight rather than the main city.)*

### loc_moonveil (better): Where can I find the Moonveil katana?

**control**

> The Moonveil katana can be found by defeating the Magma Wyrm located in Gael Tunnel in Caelid.

**shipping**

> You can find the Moonveil katana by heading to Gael Tunnel in Caelid. To reach it, return to the Smoldering Wall site of grace just south of the telescope icon, and travel west back toward Limgrave on the lower level. 
>
> Once inside Gael Tunnel, you will need to defeat the Magma Wyrm boss. Defeating it rewards you with 1 Dragon Heart and the Moonveil katana, along with a Dragon Heart.

### lore_marika (same): Tell me the story of Queen Marika.

**control**

> The history of the Lands Between is anchored to Queen Marika, a Numen from beyond its shores who ascended to godhood at the Gate of Divinity. As the vessel of the Elden Ring and carrier of the Greater Will’s vision, she established the Golden Order, a law that sought to govern the world without the specter of True Death. To secure this order, she sealed the Rune of Death, entrusting it to her shadow, Maliketh.
>
> Her origins lie in Shaman Village, where she and her kin lived before being subjected to the cruelty of the Hornsent. These past rulers of the Land of Shadow sought to forge saints through ritual, trapping the Shaman in jars, their flesh possessing an innate property that allowed them to merge with others. This history of suffering fueled a deep-seated hatred within Marika, shaping her later reign. After becoming a god, she enacted a genocidal crusade against the Hornsent, led by her son, Messmer the Impaler. He was tasked to be a symbol of fear, bearing the weight of her ire and grief, ultimately veiling their history in shadow.
>
> Marika’s life was defined by shifting alliances and complex bloodlines. Her first consort, Godfrey, led her armies to quell opposition, including the war against the Fire Giants. Together, they bore Godwyn the Golden and the twin Omens, Mohg and Morgott—the latter two shunned and hidden deep beneath the capital, reflecting Marika’s disdain for the Omen and the Crucible.
>
> Her duality with Radagon remains a profound mystery. Through this union, and his previous marriage to Rennala, a vast lineage of demigods emerged, each claiming shards of the Elden Ring after it was shattered. Her children with Radagon—the Empyreans Malenia and Miquella—bore the marks of their heritage, afflicted by the consequences of broken vows. Messmer and his sister, Melina, represent yet another facet of her hidden legacy.
>
> Marika’s reign ended in a singular act of rebellion: she shattered the Elden Ring. For this trespass, she was imprisoned within the Erdtree, a god shackled by the very order she had created. Though she remains the vessel of the vision, she has vanished from the world, leaving behind a legacy of grace, war, and a struggle that continues unto eternity. Even in the silence of her absence, the weight of her choices persists, and the road to the throne remains paved with the hopes—and the curses—she bestowed upon the lands.

**shipping**

> The history of Queen Marika begins among the Numen, a people originating from outside the Lands Between. Long before her ascension, she and her kin—the Shamans—settled in a village of that name. There, they suffered a cruel oppression at the hands of the Hornsent, the past rulers of the Land of Shadow. Driven by rituals aimed at turning Shamans into saints, the Hornsent subjected them to whips and stuffed them into jars, giving rise to the jar innards found imprisoned in the gaols of that shadowy realm. Shaman flesh possessed an innate property allowing it to easily merge with others—a trait visible in later descendants like Godwyn, whose corpse birthed Deathroot, and Godrick the Grafted. 
>
> At an indeterminate point, Marika became an Empyrean chosen by the Fingers, receiving a shadowbound half-brother and protector named Maliketh who was loyal only to her. She eventually reached the Gate of Divinity in the Land of Shadow, where she ascended to godhood, created the Erdtree and the Scadutree, and veiled the Land of Shadow from the world. As the vessel for the Elden Ring and the Greater Will, Marika established the Golden Order to govern the world through the ring's runes, earning the title of the Eternal.
>
> To spread the influence of this new order, Marika and her followers waged a series of wars against competing factions and gods. With her first consort, Godfrey—who became the first Elden Lord—she fought against the Storm Lord, the dragons, the Godskin Apostles and their deity the Gloam-Eyed Queen, the Academy of Raya Lucaria, and the Carian royal family. She also led a war against the Fire Giants, slaying their fell god. Finding that the flame of ruin atop the giants' forge could never be extinguished, she cursed the final surviving giant to guard it for eternity. Later, she would also wage a genocidal war of vengeance against the Hornsent in the Land of Shadow, led by Messmer the Impaler.
>
> Marika and Godfrey had three children together: Godwyn the Golden, and the Omen twins, Mohg and Morgott. Because of her deep-seated hatred for the Hornsent and the Crucible, Marika shunned her Omen sons, casting them far below the capital of Leyndell. Yet, once her wars of expansion concluded, the hue faded from Godfrey’s eyes. Marika stripped him and his warriors of their grace, driving them from the Lands Between to wage war in distant lands—an exile that created the first Tarnished. 
>
> Following Godfrey's departure, Radagon—described as her other half and her loyal hound—became her second consort and the second Elden Lord. Together, Marika and Radagon had the twin Empyreans, Malenia and Miquella, both born with severe afflictions, which pastor Miriel hints were the dire consequences of Radagon severing his prior vows to the Carian Queen Rennala. Marika also bore hidden children: Messmer and, as hinted by Messmer's kindling, her younger sister Melina.
>
> As her reign wore on, doubts concerning the Greater Will and the Golden Order took root within Marika. She sought to understand the depths of the Order, declaring that the blissful early days of blind belief had passed. Her relationship with the cosmic forces fractured further. She removed the Rune of Death from the Elden Ring, entrusting its security to Maliketh, though a fragment of it was eventually stolen during the Night of the Black Knives—an event rumored to involve Marika herself. 
>
> Marika's final, defiant act against the Greater Will was the shattering of the Elden Ring itself, plunging the Lands Between into turmoil and civil war among her demigod offspring. For this trespass, the Greater Will—through its vassal, the Elden Beast—delivered a heavy sentence, crucifying and imprisoning her within the Erdtree. Even bound in shackles, she remains a god and the vessel of the vision. Before her imprisonment, she called upon her grace to summon the banished Tarnished back to the Lands Between, bidding them grow strong, brandish the Elden Ring, and ultimately claim the mantle of the third Elden Lord by her side.

### lore_ranni (same): Who is Ranni the Witch?

**control**

> Ranni, the Lunar Princess, is a figure of cold mystery and deep-seated rebellion. Born to Queen Rennala of the Carian Royal Family and Radagon, she is a daughter of both sorcery and the Golden Order. When Radagon departed to become the consort of Queen Marika, Ranni and her siblings were elevated to the status of demigods. Yet, Ranni’s path diverged from her kin; she was identified by the Two Fingers as an Empyrean, a potential successor to the goddess Marika. To serve this destiny, she was granted a shadow, the half-wolf Blaidd.
>
> Her nature was forged in the woods of her youth, where she encountered a mysterious snowy crone. From this mentor, a practitioner of heretical arts, Ranni learned the secrets of cold sorcery and beheld her own dark moon—a celestial presence cold, veiled, and occult. This mentor would later serve as the template for the artificial, four-armed doll body Ranni inhabits today, a vessel for her spirit after the casting aside of her original flesh.
>
> Ranni’s history is defined by a singular act of defiance: the rejection of the fate imposed upon her by the Two Fingers. To break these shackles, she orchestrated the Night of the Black Knives, an event in which Black Knife Assassins stole a shard of the Rune of Death to murder Godwyn the Golden. In this dark rite, Ranni’s own body was willingly slain, leaving her to exist as a spirit. 
>
> She is not alone in her endeavors. She keeps close company with those she holds dear: the loyal Blaidd, the war counselor Iji, and the sorcerer Seluvis. Even the dragon Adula, once a devourer of mages, was bested by her and bound by a knightly oath to her dark moon. 
>
> Ranni seeks a hidden treasure, a quest that places her in opposition to the Greater Will. She is a princess of the Carian line, a master of dark sorceries, and an architect of a fate she intends to claim for herself, far from the influence of those who would see her serve as a mere successor to a god. Whether she is truly the architect of the night that shattered the peace of the Lands Between, or merely a participant in a grander, more obscure design, remains a matter of the cold, solitary path she walks.

**shipping**

> Born of the Carian Royal Family, the princess known as Ranni is the child of Queen Rennala and Radagon. When Radagon left to become Queen Marika's second Elden Lord, Ranni and her siblings were elevated to the status of demigods. Among them, only Ranni, alongside Miquella and Malenia, was chosen as an Empyrean by the Two Fingers—making her a potential candidate to succeed Marika and usher in a new age. 
>
> From her mother, she learned powerful sorceries, discovering her own dark moon, veiled in occult mystery. In her youth, she also encountered a mysterious snow witch deep in the woods, who became her true mentor in the ways of cold sorceries. Since childhood, she has held her loyal companions close: War Counselor Iji, Preceptor Seluvis, the Glintstone Dragon Adula who swore allegiance to her, and her shadow-bound beast, Blaidd—a vassal tailored for an Empyrean, though bound entirely to Ranni herself.
>
> Yet, Ranni came to despise the fate mapped out for her, refusing to be controlled by the Two Fingers. Seeking freedom from her path, she masterminded the Night of the Black Knives. She stole a fragment of the Rune of Death from Maliketh, imbued it into a series of daggers for a group of assassins, and orchestrated the simultaneous death of two demigods. On that fateful night, Godwyn the Golden perished in soul alone, while Ranni discarded her own flesh, breaking the cursemark of death into two half-wheels. 
>
> Shedding her original body, she transferred her spirit into an artificial doll fashioned after her former mentor, the snow witch. Returning to the Carian Manor of her youth, she operates in deep discretion with her comrades, continuing to work in secret—and in a state of mutual cursing with the Two Fingers and their prowling Baleful Shadows—to change her ultimate fate.

### lore_godwyn (same): What happened to Godwyn the Golden?

**control**

> In an age long before the shattering of the Elden Ring, during the height of the Erdtree's golden era, a fragment of the Rune of Death was stolen from Maliketh, the Black Blade. On a bitter, fateful night known as the Night of the Black Knives, shrouded killers led by Alecto assassinated Godwyn the Golden. 
>
> As a son of Queen Marika the Eternal and Godfrey the First Elden Lord, Godwyn was a central member of the royal Golden Lineage. His assassination marked the first recorded death of a demigod in all history. Yet, the manner of his passing was fractured: while his soul perished and a hallowbrand—the half-wheel wound of the centipede—was carved into his flesh, he could not be granted a true death. Concurrently, Ranni the Witch discarded her own flesh bearing the opposing mark of the centipede. 
>
> Denied a proper martyrdom to Destined Death, Godwyn’s living corpse was entombed deep beneath the capital at the roots of the Erdtree. There, his misshapen form twisted profoundly. He became the Prince of Death, the First of the Dead among the demigods. An aspect of his corrupted corpse even manifested beneath Stormveil Castle, where it reached out and claimed the legs of Rogier. 
>
> In the wake of his unnatural state, Godwyn's condition resisted all cure. His half-brother Miquella tried in vain to heal him, and his former foe-turned-companion, the ancient dragon Fortissax—whom Godwyn had once befriended after defeating him in battle—fought long and hard against the Death within his master's body. Fortissax achieved no victory, ultimately succumbing to corruption. Meanwhile, Godwyn's personal guard of Death Knights and his ancient dragon cultists quested to find their transfigured master's surrogate cadaver in anticipation of an age of the Duskborn.
>
> From his subterranean resting place, Godwyn's influence warped the roots of the Erdtree, sending forth Deathroot that spread across the Lands Between. This rot gave rise to a grotesque fate for those touched by it, birthing Those Who Live in Death—undead wanderers hunted mercilessly by the fundamentalists of the Golden Order. 
>
> Yet, among the living, the deathbed companion Fia sought to alter his fate. Aided by a Tarnished, she recovered the missing hallowbrand and traveled deep to Godwyn's side. By lying with the golden prince, Fia conceived a new rune born from their union, intended to grant Godwyn a second, illustrious life as the Prince of the Dead and to stay the persecution of Those Who Live in Death under a new Elden Lord. Above all, Godwyn's unprecedented and unpunished murder served as the ultimate catalyst, precipitating the Shattering—the devastating war between the demigods that fractured the kingdom and left the Lands Between in its current, ruined state.

**shipping**

> In the golden age of the Erdtree, long before the shattering of the world, a dark conspiracy took root. Godwyn the Golden—scion of the royal Golden Lineage, son of Queen Marika the Eternal and Godfrey the First Elden Lord, and victor over the ancient dragons in the early wars of the divine reign—met an unprecedented end. 
>
> Lunar Princess Ranni, seeking to cast off her fate as a pawn of the Greater Will and shed her Empyrean body while preserving her spirit, orchestrated a theft. A fragment of the Rune of Death was stolen from Maliketh, the Black Blade, and used to imbue the weapons of Numen assassins. On a bitter night known as the Night of the Black Knives, these shrouded killers—led by Alecto—fell upon the Royal Capital and murdered Godwyn.
>
> The assassination was structured to divide the burden of death. Two demigods perished simultaneously, splitting the Cursemark of Death—a circular hallowbrand shaped like a half-wheel wound of the centipede—into two halves. Ranni perished in body while her spirit survived, and Godwyn perished in soul alone. As the first demigod in history to die since Marika's ascension, his fate was agonizingly incomplete; he was denied a true death as a martyr to Destined Death. 
>
> His living, soulless corpse was laid to rest deep beneath the roots of the Erdtree, but it could not rest. Branded with half of the cursemark, his body began to corrupt the great tree. Deathroot sprouted from the underground roots, spreading across the Lands Between and causing others to rise in undeath, birthing Those Who Live in Death. An aspect of his corrupted corpse eventually manifested in the depths of Stormveil Castle, a sacred yet horrifying relic of the plot that brought the loss of Rogier’s legs.
>
> Despite the efforts of many—including his half-brother Miquella and his former foe-turned-companion Fortissax, who became corrupted in his failed attempt to purge the Death within—Godwyn remained trapped in his condition. Fortissax became the Lichdragon, and Godwyn was revered by the undead as the Prince of Death, who believed he would one day return to lead them.
>
> Eventually, the deathbed companion Fia journeyed to the depths to reach Godwyn's corpse. Aided by a Tarnished who retrieved Ranni's half of the cursemark, Fia lay with the fallen prince. Through their union, she conceived a rune intended to reimbuing the principle of death within the Golden Order, seeking to grant him a second, illustrious life as the Prince of Death and secure a throne for those who live in undeath. 
>
> That unprecedented murder of Godwyn the Golden served as the catalyst for all that followed. Without the guidance of the Greater Will, the shattering of the Elden Ring soon followed, plunging the Lands Between into the devastating war of the Shattering from which the realm has yet to recover.

### lore_elden_ring (same): What is the Elden Ring and what happened to it?

**control**

> The Elden Ring was the root of the Golden Order, an anchor for all lands, a wellspring of joy, and the source of the Erdtree itself. As the vessel of this Ring, Queen Marika the Eternal stood as a god, the carrier of a vision that defined the Golden Age of the Erdtree.
>
> The decline of this era began with the theft of a fragment of the Rune of Death from Maliketh, the Black Blade. On a night of profound tragedy, this stolen power was used to murder Godwyn the Golden, marking the first recorded death of a demigod in history. This act of assassination served as the catalyst for the unraveling of the world.
>
> Queen Marika, in a decision that appeared to be premeditated, shattered the Elden Ring. In doing so, she challenged the Order she once upheld, leaving the realm in ruin. The consequences were immediate and severe: the Greater Will abandoned the Lands Between, and Marika was imprisoned within the Erdtree. Despite her godhood, she was shackled—a grim sentence for her trespass against the Order.
>
> In the wake of this destruction, the Elden Ring lay in pieces. Marika’s demigod offspring claimed these shards, known as the Great Runes. The resulting power, a mad taint, drove them into a tumultuous and brutal war of succession—a conflict known as the Shattering. Marika had once bid her children to become Lords or Gods, or else be forsaken as mere sacrifices, but the war that followed yielded no clear victor. Instead, it left the Lands Between a broken place where foul curses and misery spread unabated, its history now defined by the corruption of an order that once anchored all existence.

**shipping**

> Long ago, the Greater Will sent a golden star bearing a beast into the Lands Between, and from this came the Elden Ring—the anchor of all lands, the source of the Erdtree, and the root of the Golden Order. 
>
> As the vessel of the Elden Ring and carrier of its vision stood Queen Marika the Eternal, a god in truth. Yet this foundational order was broken when the rune of death was stolen and the demigods began to fall, starting with Godwyn the Golden. Driven to the brink, Queen Marika committed a premeditated trespass and shattered the Elden Ring herself. 
>
> The consequences were immediate and catastrophic. Marika's act of shattering the Order brought a grim punishment: despite her godhood, she was imprisoned within the Erdtree, bound by the heavy sentence her trespass demanded. 
>
> Across the realm, life fell to pieces as the tragic corruption of the Order took its toll, spreading foul curses and misery unabating. Marika's demigod offspring claimed the fragments of the ruined ring—the Great Runes—and the mad taint of this newfound strength ignited a tumultuous, brutal conflict known as The Shattering. This war meant abandonment by the Greater Will. 
>
> The demigods warred endlessly, a roster of shardbearers that included Godrick the Grafted, Rennala, Starsourge Radahn, Morgott, Rykard, Mohg, Miquella, and Malenia, while Lunar Princess Ranni also obtained a Great Rune before discarding it. None of them could claim victory or become Elden Lord. Left in the wake of the war are ruins, unending life that produced wandering undead aristocrats who abandoned the capital, and a realm left without a clear victor. Because the demigods failed to ascend, grace was ultimately extended once more to the Tarnished, guiding them across the foggy sea to brandish the power of the shattered Elden Ring.

### quest_ranni (same): How do I progress Ranni's questline?

**control**

> Progressing Ranni’s questline involves a multi-stage journey across the Lands Between. If you missed your initial encounter with her at the Church of Elleh, you can proceed directly to Ranni's Rise in the Liurnia region after defeating Royal Knight Loretta at Caria Manor.
>
> **Phase 1: Serving the Witch**
> *   **Initial Tasks:** Speak with Ranni at Ranni's Rise. She will task you with finding the hidden treasure of Nokron. You must speak with her three servants—War Counselor Iji, Blaidd, and Preceptor Seluvis—who appear as spectral projections in the tower. 
> *   **Troubleshooting:** If she refuses to recruit you, visit Rogier at the Roundtable Hold to learn about her curse mark, then return to her.
> *   **Finding Nokron:** Speak with Blaidd in the Siofra River area and Sorceress Sellen at the Waypoint Ruins to learn that you must defeat Starscourge Radahn to restore the movement of the stars.
> *   **The Festival:** Once Radahn is defeated, a fallen star will strike Limgrave, creating an entrance to Nokron. Explore this area to find the Fingerslayer Blade.
>
> **Phase 2: The Fingerslayer Blade and Renna's Rise**
> *   **Deliver the Blade:** Return the Fingerslayer Blade to Ranni. She will reward you with the Carian Inverted Statue and depart. Note that giving her this blade will render Preceptor Seluvis a lifeless puppet, so finish his questline first if you desire his rewards.
> *   **Renna's Rise:** Use the Carian Inverted Statue at the Carian Study Hall to reach the Divine Tower of Liurnia and obtain the Cursemark of Death. Afterward, the seal on Renna's Rise will vanish.
> *   **The Waygate:** Climb Renna's Rise and use the waygate at the top to reach Ainsel River Main. Loot the Miniature Ranni doll nearby, rest at the Site of Grace, and select "Talk to miniature Ranni" three times.
>
> **Phase 3: The Baleful Shadow and Dark Moon Ring**
> *   **Confrontation:** Tasked by the doll, travel to Nokstella, Eternal City, and defeat the Baleful Shadow found beyond the Nokstella Waterfall Basin. You will receive the Discarded Palace Key.
> *   **The Ring:** Use the key to open the chest in the Raya Lucaria Grand Library next to Rennala to obtain the Dark Moon Ring.
> *   **The Final Path:** Travel to the Lake of Rot, traverse the Grand Cloister, and defeat Astel, Naturalborn of the Void. With the Dark Moon Ring in your possession, the seal blocking the path to the Moonlight Altar will open.
>
> **Phase 4: Conclusion**
> *   **Cathedral of Manus Celes:** Head to the Cathedral of Manus Celes and drop into the hole near the Site of Grace. Interact with Ranni’s doll body to place the ring on her finger. 
> *   **Final Reward:** After she appears and speaks with you, she will vanish, leaving behind the Dark Moon Greatsword.
> *   **The Ending:** After defeating the Elden Beast, you may interact with a blue summon sign near Marika’s remains to trigger the "Age of the Stars" ending.
>
> Would you like the specific details on where to find the three servants at Ranni's Rise, or perhaps a guide to the Nokron, Eternal City map?

**shipping**

> Here is the step-by-step sequence to progress and complete Ranni the Witch's questline:
>
> 1. **First Meeting:** Meet Ranni at the Church of Elleh at night (or later at the top of Ranni's Rise in Liurnia if you miss this initial encounter, which requires defeating Royal Knight Loretta at Caria Manor). Agree to enter her service. *(Note: If Ranni tells you to begone, visit Rogier at the Roundtable Hold to speak with him, then return to her).*
> 2. **Consult her Servants:** At Ranni's Rise, speak to her three spectral servants on the lower floor—War Counselor Iji, Half-Wolf Warrior Blaidd, and Preceptor Seluvis—until their dialogue is exhausted, then report back to Ranni.
> 3. **Find Blaidd & Sellen:** Find Blaidd in the Siofra River area (Mistwood). Visit Seluvis to receive Seluvis's Introduction, and take the item to Sellen in Waypoint Ruins. *(Optional note for Seluvis's quest: If you want the Magic Scorpion Charm, complete his tasks and acquire it before proceeding further).*
> 4. **Defeat Radahn:** Defeat Starscourge Radahn. This causes a falling star to crash into a field south of Mistwood. 
> 5. **Retrieve the Fingerslayer Blade:** Drop down into the resulting crater, navigate to Nokron Reach Night's Sacred Ground, and collect the Fingerslayer Blade.
> 6. **Return the Blade & Get the Statue:** Return the Fingerslayer Blade to Ranni. She will reward you with the Carian Inverted Statue. (Giving her the blade also causes Preceptor Seluvis to become a lifeless puppet).
> 7. **Acquire the Cursemark of Death:** Go to the Carian Study Hall, use the Carian Inverted Statue on the pedestal at the entrance to reach the top of the Divine Tower of Liurnia, and acquire the Cursemark of Death from Ranni's severely burnt original body.
> 8. **Acquire Miniature Ranni:** Head to Ainsel River Main and collect the Miniature Ranni doll. Rest at the Ainsel River Main Site of Grace, select "Talk to miniature Ranni" three times until she speaks, and she will task you with defeating the Baleful Shadow.
> 9. **Defeat the Baleful Shadow:** Travel along Ainsel River to Nokstella, Eternal City. Defeat the Baleful Shadow found just beyond the Nokstella Waterfall Basin Site of Grace to receive the Discarded Palace Key from Ranni.
> 10. **Unlock the Dark Moon Ring:** Use the Discarded Palace Key to unlock the chest in the Raya Lucaria Grand Library next to Rennala to acquire the Dark Moon Ring.
> 11. **Navigate the Grand Cloister & Astel:** Travel back to the Lake of Rot in Ainsel River, continue to the Grand Cloister, and interact with the stone coffin to access and defeat Astel, Naturalborn of the Void.
> 12. **Reach the Moonlight Altar:** Proceed through the exit path into the southern-most section of Liurnia (the Moonlight Altar) and make your way to the Cathedral of Manus Celes.
> 13. **Final Encounter:** Drop down the hole near the Site of Grace, follow the tunnel to the recent battle site, and interact with Ranni's doll body to place the Dark Moon Ring on her finger. Once she vanishes, loot the Dark Moon Greatsword from where she stood. 
>
> *(Following this completion, after defeating the Elden Beast, you can interact with the blue summon sign near Marika's broken remains to claim the "Age of the Stars" ending).* 
>
> Would you like a more detailed breakdown for any specific leg of this journey, such as preparing for Starscourge Radahn or navigating Nokron?

### quest_fia (same): How do I complete Fia's questline?

**control**

> To complete Fia’s questline, follow these steps:
>
> 1.  **Initial Interactions:** Find Fia at the Roundtable Hold and accept her hug. After reaching the Altus Plateau and activating the Grand Lift of Dectus, talk to her again to receive the Weathered Dagger. Give this dagger to D, Hunter of the Dead at the Roundtable Hold.
> 2.  **The Knifeprint:** Speak to Sorcerer Rogier about the Black Knives, then return to Fia to receive the Knifeprint Clue. Travel to the Black Knife Catacombs, defeat the Black Knife Assassin to obtain the Black Knifeprint, and return it to Rogier.
> 3.  **Deeproot Depths:** Reload the Roundtable Hold and enter the newly opened room near the blacksmith. Afterward, make your way to the Deeproot Depths (accessible via the coffin in the Valiant Gargoyles' arena or illusory walls near the Frenzied Flame Proscription). 
> 4.  **Fia's Champions:** Head to the Prince of Death's Throne in the Deeproot Depths and defeat the boss, Fia's Champions. 
> 5.  **The Cursemark:** Speak to Fia at the back of the arena and choose to be hugged. Provide her with the Cursemark of Death (obtained from Ranni’s questline). Exhaust her dialogue and reload the area until she falls asleep.
> 6.  **Lichdragon Fortissax:** Inspect the sleeping Fia to enter the Deathbed Dream and defeat the boss, Lichdragon Fortissax.
> 7.  **Conclusion:** Upon returning from the dream, collect the Mending Rune of the Death-Prince from where Fia lies. Reload the area to loot Fia's Set (Fia's Hood and Fia's Robe). If you gave the Twinned Set to D's brother, you can also retrieve the Twinned Set and the Inseparable Sword from him after reloading the area.
>
> Note that if you progress the main game to the point of burning the Erdtree, Fia will automatically relocate to the Deeproot Depths, skipping the earlier steps in the Roundtable Hold.

**shipping**

> To complete Fia the Deathbed Companion's questline, follow these steps:
>
> 1. **Initiate the Quest:** Talk to Fia after defeating Godrick the Grafted or starting the Radahn festival at Redmane Castle. Accept her hug at the Roundtable Hold to receive the Weathered Dagger. 
> 2. **Involve D and Rogier:** 
>    - Give the Weathered Dagger to D, Hunter of the Dead at the Roundtable Hold, then reload the area and visit the newly opened room near the blacksmith.
>    - Speak to Sorcerer Rogier about his interest in the Black Knives, then return to Fia to receive a Knifeprint Clue. Obtain the Black Knifeprint from the Black Knife Catacombs and give it to Rogier, then talk to Fia again and reload the area.
>    *(Note: Progressing the main game up to burning the Erdtree or gaining access to Crumbling Farum Azula will skip these early steps and cause Fia to relocate automatically to Deeproot Depths).*
> 3. **Reach Deeproot Depths:** Make your way to the Deeproot Depths (either by defeating the Valiant Gargoyles and taking the coffin, or by navigating through the Subterranean Shunning-Grounds via hidden paths).
> 4. **Defeat Fia's Champions:** Head to the arena past the "Across the Roots" site of grace and defeat Fia's Champions across their three waves of combat. 
> 5. **Meet Fia and Give the Cursemark:** Speak to Fia at the back of the arena, have her hold you, and hand over the Cursemark of Death (obtained from the Divine Tower of Liurnia during Ranni's questline). 
> 6. **Enter the Deathbed Dream:** Exhaust her dialogue, reload the area, and talk to her again. Reload once more to find her asleep. Inspect her to enter the dream and defeat the boss Lichdragon Fortissax.
> 7. **Obtain the Rune:** Return from the dream and pick up the Mending Rune of the Death-Prince from Fia to unlock an alternate ending. 
> 8. **D's Twin Brother (Optional):** If you previously gave the Twinned Set to D's twin brother in Nokron, you can find him next to Fia after her quest ends. Exhaust his dialogue and reload the area to receive the Twinned Set back along with the Inseparable Sword.

### quest_alexander (same): How do I advance Alexander's questline?

**control**

> To advance Iron Fist Alexander’s questline, you must find him in a series of locations and interact with him until his dialogue is exhausted. His journey proceeds as follows:
>
> 1.  **Northern Stormhill:** Find him stuck in the ground north of the Agheel Lake North Site of Grace. Strike him from behind with any weapon to free him. He will reward you with Exalted Flesh.
> 2.  **Gael Tunnel:** Locate him past a door in this tunnel on the border of Limgrave and Caelid. He will mention heading to the combat festival at Redmane Castle.
> 3.  **Redmane Castle:** Meet him in the plaza with other participants of the Radahn Festival. You can summon him as a cooperator for the fight against Starscourge Radahn.
> 4.  **Wailing Dunes:** After defeating Radahn, find Alexander just south of the Starscourge Radahn Site of Grace, where he is scavenging remains. You must exhaust his dialogue here to proceed.
> 5.  **Liurnia of the Lakes:** Find him stuck in a hole south of the Carian Study Hall. Use an Oil Pot or Roped Oil Pot on him, then strike him to free him. He will reward you with Exalted Flesh.
> 6.  **Mt. Gelmir:** Locate him in a lava lake south of Fort Laiedd, near the Seethewater Terminus Site of Grace. He is behind a Magma Wyrm; you can speak to him safely from the rocks. He will give you the Jar item.
> 7.  **Fire Giant Boss Fight:** You can summon him as an NPC cooperator for the battle against the Fire Giant. His summon sign is located inside the arena near the entrances.
> 8.  **Crumbling Farum Azula:** After defeating the Fire Giant and progressing the story, find him atop a large ruin as you descend toward the Dragon Temple. He will challenge you to a final duel. Defeat him to receive the Shard of Alexander and Alexander's Innards.
>
> Note that some steps, such as the Liurnia hole or the Gael Tunnel visit, can be skipped if you progress through other areas like Mt. Gelmir or trigger the Radahn Festival early. Would you like the specific directions for navigating to his location in Crumbling Farum Azula?

**shipping**

> To advance Iron Fist Alexander's questline, follow these ordered steps:
>
> 1. **Northern Stormhill**: Find Alexander stuck in the ground north of the Agheel Lake North Site of Grace. Free him by hitting him a few times on the back with any weapon (or with heavy attacks). He will reward you with the Triumphant Delight gesture and Exalted Flesh. *(Note: Do not skip this first step, as doing so locks him into Radahn's Arena and halts the quest).*
> 2. **Gael Tunnel**: Find him past a door on the border between Limgrave and Caelid, where he expresses his desire to move on to Redmane Castle. *(This step can be skipped if you trigger the Radahn Festival early).*
> 3. **Redmane Castle**: Talk to him in the plaza among the festival participants, then summon him for the boss fight against Starscourge Radahn.
> 4. **Starscourge Radahn's Site of Grace**: After defeating Radahn, exhaust all of his dialogue while he scavenges the battlefield.
> 5. **Liurnia of the Lakes**: Find him stuck in a hole just south of the Carian Study Hall. Free him by using an Oil Pot (or Roped Oil Pot) and hitting him. *(This step is optional and can be skipped if you visit Mt. Gelmir first).*
> 6. **Mt. Gelmir**: Find him sitting in a lava lake behind a Magma Wyrm, near the Seethewater Terminus Site of Grace and south of Fort Laiedd. Talk to him safely from the rock in the lava lake and exhaust his dialogue to receive the Jar.
> 7. **Fire Giant (Optional)**: Summon him as a cooperator for the Fire Giant boss fight. His sign appears inside the arena after entering through either chain. You must defeat the Fire Giant and progress the story before Alexander moves to his final location.
> 8. **Crumbling Farum Azula**: From the Dragon Temple Lift grace, platform across the debris to a flat arena area. Alexander will challenge you to a warrior's duel. Defeat him to complete his quest and receive the Shard of Alexander and Alexander's Innards.

### dial_ranni (better): What does Ranni say when you first meet her?

**control**

> When first encountered in her guise, Ranni the Witch does not immediately reveal her identity. She dismisses the notion of speaking to a doll, feigning ignorance until pressed. Upon acknowledging her true self, she speaks of her past as an Empyrean—a title she shared only with Miquella and Malenia, as one of the candidates chosen by the Two Fingers to succeed Queen Marika.
>
> Her path, however, diverged from the order expected of her. Refusing to be controlled by the Two Fingers, she stole the Rune of Death and slew her own Empyrean flesh, casting it away to tread a dark path of her own choosing. Since that act, she and the Two Fingers have remained locked in a mutual curse, with the Baleful Shadows serving as the assassins sent by the Fingers to hunt her. In this, she demands service as recompense for her reveal, tasking the player with the elimination of those shadows.

**shipping** (fell back: quota)

> When you first meet Ranni at the Church of Elleh, she asks if you have business with her, wondering how you came all this way since she has no memory of giving you an invitation. If you choose "No reason in particular," she finds it intriguing and asks if fate steered you to the reunion, inviting you into her service. 
>
> If you instead tell her whether or not you can call the spectral steed, her dialogue depends on your answer:
>
> * **If you say you can call the spectral steed:** She is pleased and says she was entrusted with something for you by Torrent's former master—a bell for calling forth spirits from ash unreturned to the Erdtree. She remarks that the spirits will obey your command briefly as they recall past battles, and tells you it is now yours to do with as you wish before parting ways.
> * **If you say you cannot call the spectral steed:** She tells you not to trifle with her, asking if you merely forgot the name of the steed you call, and repeats her question about your power to call Torrent. She notes your stubbornness and wise mistrust, observing that the Lands Between are home to liars and cheats, and leaves the item for you to take should you overcome your suspicion.

### dial_melina (better): What does Melina say about the Two Fingers?

**control**

> The available records contain no mention of Melina offering any direct commentary or judgment regarding the Two Fingers. While she speaks at length of her purpose, her origins at the foot of the Erdtree, and the nature of the thorns that bar the way to the Elden Ring, the Two Fingers remain outside her discourse. She serves as a guide for the Tarnished, turning runes into strength and facilitating the journey toward the Erdtree, but she does not weigh in on the envoys of the Greater Will.

**shipping**

> Melina explains that Finger Maidens serve the Two Fingers by offering guidance and aid to the Tarnished. She notes that because you are maidenless, she can play the role of a maiden to turn runes into strength and aid you in your search for the Elden Ring.

### ambig_greatsword (same): Where can I find the Greatsword?

**control**

> The Greatsword can be found in Caelid. It is located inside the chest at the back of a carriage north-west of the Caelem Ruins Site of Grace, guarded by Giant Dogs.

**shipping**

> The Greatsword can be found in Caelid. Head north-west from the Caelem Ruins Site of Grace to find it inside a chest at the back of a carriage guarded by Giant Dogs.

### ambig_swords (same): What are the best swords in Elden Ring?

**control**

> The term "best" is subjective in the Lands Between, as different blades serve different combat styles. However, the available records highlight several notable options across various categories:
>
> *   **Straight Swords:** These are noted for being among the easiest weapons to use, offering a balance of slashing and thrusting attacks. They are highly versatile, compatible with nearly all Ashes of War, and feature the unique "Square Off" skill. Notable additions in the *Shadow of the Erdtree* expansion include the Sword of Darkness, Sword of Light, Stone-Sheathed Sword, and Velvet Sword of St. Trina.
> *   **Greatswords:** You can find a Greatsword in Caelid, inside a chest on the back of a carriage northwest of the Caelem Ruins Site of Grace.
> *   **Thrusting Swords:** The Great Épée can be found in a chest near the Agheel Lake South Site of Grace, while the Sword Lance is obtained by trading the Remembrance of the Wild Boar Rider with Enia at the Roundtable Hold.
> *   **Crystal-based Swords:** The Crystal Sword is located in the Village of the Albinaurics, resting on a body near the edge past the bridge. The Rotten Crystal Sword is located in Elphael, Brace of the Haligtree, found in a chest guarded by Lesser Crystallians.
> *   **Claymore:** This classic weapon is located in Castle Morne; it is inside a chest within the building found by hugging the right wall of the main courtyard.
> *   **Twinned Knight Swords:** These can be found in a burning corpse pile in front of the East Windmill Pasture in the Altus Plateau.
>
> If you are looking for specific damage stats or a breakdown of a particular weapon class, I can provide those details for you. Would you like a step-by-step guide on how to acquire a specific sword from this list?

**shipping** (fell back: quota)

> I don't have a ranked list of the best swords overall. However, Elden Ring features 308 weapons in total, including several distinct sword categories:
>
> * **Straight Swords:** Reliable weapons combining slashing and thrusting attacks. Patch 1.09 and 1.14 updates improved their attack speed, recovery time, and guard counters, and the Shadow of the Erdtree DLC added 4 new options (Sword of Darkness, Sword of Light, Stone-Sheathed Sword, and Velvet Sword of St. Trina).
> * **Greatswords:** High-risk, high-reward weapons capable of massive damage and staggering enemies, with 3 new additions in the DLC (Greatsword of Damnation, Greatsword of Solitude, and Lizard Greatsword).
> * **Great Katanas:** Added in the Shadow of the Erdtree DLC, scaling primarily with Dexterity and Strength with extended reach and high base damage.
>
> Would you like a detailed breakdown of a specific sword category, such as Straight Swords or Greatswords?

### typo_malenia (same): How do I beat Melania?

**control**

> Defeating Malenia, Blade of Miquella is a difficult challenge due to her ability to heal herself on every hit, even when her attacks are blocked. Because her damage is entirely physical, you can significantly improve your survivability by stacking physical damage reduction.
>
> ### Preparation and Strategy
> *   **Damage Mitigation:** Use the Dragoncrest Greatshield Talisman, Boiled Crab, or the Opaline Hardtear in your Flask of Wondrous Physick. Incantations like Golden Vow or Black Flame's Protection can also provide necessary defense.
> *   **Status Effects:** Malenia is weak to Frost, which deals 7% of her max health and lowers her damage negation. She also has relatively low resistance to Hemorrhage (Bleed); using weapons like Rivers of Blood can help you outpace her self-healing.
> *   **Stance Breaking:** She has low Poise, so aggressive physical builds or the Stonebarb Cracked Tear can help break her stance for critical attacks.
> *   **Spacing:** In Phase One, if you do not target-lock her, she will often walk calmly back and forth, providing an opportunity to heal. Be aware that she will rush you if you use projectiles.
>
> ### Key Attack Counters
> *   **Waterfowl Dance:** Triggered when she goes below 75% HP, she leaps into the air and performs a flurry of cuts. If you are at least four meters away, run backward immediately to avoid the first two flurries. After the second, stop running and roll toward her to avoid the third.
> *   **Grab Attack:** This is her most dangerous move, dealing massive damage and healing her for 10.6% of her max HP. It cannot be blocked or parried; dodge to the side when she lunges. 
> *   **Uppercut/Charge:** Watch for her holding her sword back. If she uppercuts, roll backward then wait to roll forward toward her during her slam. If she charges, roll twice to clear both the spin and the slam, which leaves her open for your attacks.
> *   **Parrying:** Several of her standard sword attacks can be parried if you are close enough, though this requires precise timing.
>
> ### Phase Two
> The second phase begins immediately when her health reaches zero. She will always start this phase by leaping into the air and summoning a giant flower that explodes, leaving a lingering mist that applies Scarlet Rot. Maintain your distance and focus on dodging her increased aggression while continuing to utilize Bleed or Frostbite to manage her healing.
>
> Would you like a more detailed breakdown of how to dodge specific attack combos?

**shipping**

> To conquer Malenia, Blade of Miquella, you need to prepare your defenses, manage her self-healing, and master the counters to her deadliest attacks. 
>
> ### Preparation & Defense
> * **Stack Physical Defense:** Malenia's damage is purely physical. Aim for 50-60% damage reduction by using items and buffs such as the Dragoncrest Greatshield Talisman, Boiled Crab, the Opaline Hardtear in your Flask of Wondrous Physick, or incantations like Black Flame's Protection and Golden Vow (which stack with each other). 
> * **Status Effects:** Inflict Frostbite and Hemorrhage. Frost deals 7% of her max health and lowers her damage negation, while bleed helps outpace her self-healing. Bleed, frost, or heavy status buildup can also stun her out of her Waterfowl Dance. 
> * **Poise and Stances:** Malenia has low poise, making her stance easy to break. Builds with high physical damage can use the Stonebarb Cracked Tear, and she is vulnerable to knockdown attacks in her first phase.
> * **Health Management:** In Phase 2, keep your HP completely topped up. Many of her basic combos deal well over 1000 damage, even to heavy armor users.
>
> ### Recommended Summons
> * **Redmane Knight Ogha:** Great arrows often stagger Malenia and can interrupt her Phantom Spirits attack. He stays at a distance while you hold aggro.
> * **Black Knife Tiche:** Excellent at dodging attacks and limiting Malenia's self-healing.
> * **Dragon Knight Kristoff:** Very tanky, stays alive well, and can reliably stagger Malenia by chain-casting Thunderbolt.
> * *(Note: Avoid pure tanking summons, as Malenia will simply heal herself by hitting them.)*
>
> ### Handling Key Attacks
> * **Waterfowl Dance (The Flurries):** If she leaps and you are four or more meters away, immediately sprint backward to outrange the first two slashes, then roll toward her on the third to let her fly past you. If you are caught at close range, equipping the Ash of War: Bloodhound's Step lets you dash away from the first two flurries and toward her for the third. Alternatively, high bleed weapons can stagger her out of the windup entirely. Never block this attack, as she heals massive amounts of HP from blocked hits.
> * **Lunging Grab:** She raises her hand, then lunges in a straight line for a high-damage thrust. Dodge roll to the sides or backward with proper timing. (Heals her for 10.6% max HP if it connects).
> * **Scarlet Aeonia (Phase 2 opening):** She dives down to create an exploding flower that leaves a lingering scarlet rot mist. Roll as she lifts her sword, sprint away briefly, and roll away again. Do not attack immediately; use the lingering 4–5 second window to heal, buff, or cast spells. Once the rot clears and the flower disappears, she is unable to move for a while, leaving her wide open for a charged strong attack or skill.
>
> ### Strategy by Build Type
> * **Melee:** Use fast staggering skills and attacks, or abuse knockdown weapons/ashes in Phase 1. Weapons with Blood affinity and Wild Strikes can trivialize the first phase. Golden Parry is also useful for an increased parry range and window.
> * **Incantations:** Cast *Flame of the Fell God* to trick her dodge input, catching her in the explosion. Other strong options include *Swarm of Flies* (especially paired with Black Knife Tiche), *Borealis's Mist* for frost, and knockdown spells like *Giantsflame Take Thee*, *Dragonmaw*, or *Aspect of the Crucible: Tail/Horns*. Avoid offensive Holy incantations, as she has 40% holy damage reduction.
> * **Sorceries:** Use spells that bypass her input reading, such as *Night Comet*, or open the fight with *Ranni's Dark Moon* to lower her magic resistance and apply frostbite.

### typo_morgott (same): Where do I fight Morgot the Omen King?

**control**

> To reach the arena where you fight Morgott, the Omen King, follow these steps:
>
> *   Head east from the arena of Godfrey, First Elden Lord.
> *   Locate the branch near the balcony that leads to the second level of the room.
> *   Cross the bridge heading toward the Queen's Bedchamber Site of Grace.
> *   Continue south up the stairs to reach the fog gate.

**shipping**

> You fight Morgott the Omen King at the Elden Throne, located in Leyndell, Royal Capital. 
>
> To reach his arena:
> 1. Head to the Queen's Bedchamber Site of Grace.
> 2. Go southeast up the stairs to the fog gate leading to the boss fight.

### chat_hello (same): Hello, I just started playing Elden Ring!

**control**

> Well, hello there, Tarnished! Welcome to the Lands Between! 
>
> It's a vast and wonderfully terrifying world out there, but you're going to do just fine. Just remember to heed the guidance of grace (and don't feel bad about dying—we all do, a lot!). 
>
> If you ever get stuck, need help finding a hidden path, or just want to chat about weapons, bosses, or lore, just let me know. What kind of character are you thinking of playing?

**shipping**

> Greetings, Tarnished! Welcome to the Lands Between—it's dangerous out there, but oh so breathtaking. 
>
> Don't you dare go hollow! Let me know if you ever need tips on surviving, weapon advice, or just want to chat about your adventures. What class did you pick to start your journey?

### chat_help (same): What kind of questions can you help me with?

**control**

> Well met, Tarnished! I can help you with just about anything across the Lands Between. 
>
> Need to find a specific weapon, figure out how to beat a brutally tough boss like Malenia, navigate a tricky legacy dungeon, or untangle some of that famously confusing lore? Just ask! 
>
> What's on your mind today?

**shipping**

> Greetings, Tarnished! I can help you with just about anything across the Lands Between. 
>
> Whether you're lost and need directions, struggling to beat a tough boss like Malenia, looking for a specific weapon or spell build, or just want to dive into the lore—I've got your back. 
>
> What's on your mind today?

### user_mohgwyn (same): I am in the mountain top of the giants, How can I reach Mohgwyn Palace?

**control**

> From your location near the Mountaintops of the Giants, you can reach Mohgwyn Palace in two ways:
>
> 1. **Via the Consecrated Snowfield (Waygate Teleporter):** Travel to the frozen west of the Consecrated Snowfield (found by heading northwest of the Yelough Anix Ruins and west of the area where a Sanguine Noble invades you). Locate the active gateway teleporter nestled down a couple of ledges near some white logs that form a ramp. Using this waygate will teleport you to a set of caves southeast of Mohgwyn Palace.
> 2. **Via White Mask Varré's Questline:** Use the **Pureblood Knight's Medal** given to you by White Mask Varré at the end of his questline to teleport directly to the region. 
>
> *Note:* Because Mohgwyn Palace is an advanced area recommended for characters at level 100+ with +20 to +24 weapon upgrades, it is generally advised to be well-prepared before heading there.

**shipping**

> To reach Mohgwyn Palace from your current position near the Mountaintops of the Giants, you can use one of two methods:
>
> * **The Gateway Teleporter:** Head to the frozen west of the Consecrated Snowfield (which is reached by acquiring both halves of the Haligtree Secret Medallion and using the Grand Lift of Rold). Northwest of the Yelough Anix Ruins, you will find a circular, rocky trunk-like spire on the map. Directly west of that spire, after defeating the Sanguine Noble who invades nearby, you can drop down a couple of ledges near some white logs to find an active waygate. This teleporter takes you to a cave southeast of Mohgwyn Palace. Follow the path out and down to reach the Palace Approach Ledge-Road Site of Grace, then head north-northwest toward the blood lake and ruins.
> * **White Mask Varré's Questline:** If you have progressed White Mask Varré's questline—completing the required three invasions and exhausting his dialogue after receiving the reusable Bloody Finger—he will give you the **Pureblood Knight's Medal**. Using this item will teleport you directly to the entrance of Mohgwyn Palace near the Dynasty Mausoleum Entrance Site of Grace. *(Note: Using this early will place you among tough enemies; a recommended level of 100+ with +20 to +24 weapon upgrades is suggested for the area.)*
>
> Once at the palace, head through the bloody water or past the Albinaurics to the Dynasty Mausoleum, navigate its interior stairs, use the lever to activate the lift, and proceed to the boss arena to face Mohg, Lord of Blood.

### user_dlc_first (same): Where should I go first in the DLC?

**control**

> To begin your journey into the Realm of Shadow, you must first travel to the boss arena of Mohg, Lord of Blood. Once you have defeated both Mohg and Starscourge Radahn, you can access the new content by interacting with the withering arm located on the cocoon within that arena.
>
> Once you have entered the Land of Shadow, you may wish to consult the Game Progress Route for a recommended path that minimizes backtracking while you search for Miquella. Would you like me to provide the sequence of objectives for that progression path?

**shipping** (fell back: quota)

> To begin your journey into the Realm of Shadow, you must first travel to the cocoon located in the back of Mohg’s boss arena in the Lands Between. This serves as the necessary warp to enter the new territory.
>
> Once you have arrived in the Land of Shadow, you will find yourself in the Gravesite Plain region. From there, you have the freedom to explore the expansive map, which includes various points of interest such as Prospect Town. You can reach Prospect Town by heading southeast from the Main Gate Cross Site of Grace, or by traveling west from the Gravesite Plain and south from the Cliffroad Terminus.
>
> As you venture forth, keep an eye out for Scadutree Fragments and Revered Spirit Ashes, as these are essential for increasing your damage output, survivability, and the potency of your spirit summons within this new realm. Would you like to know more about the locations of specific items or how to find other areas like Scaduview or the Scadutree Base?

### user_dlc_access (better): How do I access the DLC starting point from the base game?

**control**

> To access the Land of Shadow, you must journey to Mohgwyn Palace. Once there, proceed to the boss arena where you fought Mohg, Lord of Blood. The entrance to the DLC is located at the iconic cocoon situated at the back of this arena.

**shipping**

> To access the Realm of Shadow, you must first defeat two specific bosses in the base game: Starscourge Radahn and Mohg, Lord of Blood. 
>
> Once both are defeated, follow these steps:
>
> 1. Travel to Mohg’s boss arena at the Mohgwyn Dynasty Mausoleum.
> 2. Rest at the new Site of Grace that appears in the battlefield.
> 3. Locate the white-robed character named Leda near the cocoon and interact with her to learn about Miquella the Kind.
> 4. Approach the cocoon at the back of the room and interact with the withered arm.
>
> This action will transport you to the Realm of Shadow, beginning your journey in the Gravesite Plain. Would you like a step-by-step guide for navigating the Gravesite Plain once you arrive?

### user_milady (worse): Hello. I am looking for the milady sword in the dlc. where can I find it?

**control**

> The Milady light greatsword can be found in Castle Ensis, within the Shadow of the Erdtree DLC.
>
> To find it:
> 1.  Follow the stairs going up within Castle Ensis.
> 2.  You will encounter an Exile Soldier and a Rotten Stray.
> 3.  Head up the stairs to the left of these enemies.
> 4.  In this area, you will find a ladder.
> 5.  Climb the ladder, and you will find a chest containing the Milady.

**shipping**

> The Milady light greatsword can be found in Castle Ensis. You will need to climb a ladder at the top of a watchtower to find the chest containing the weapon.

### user_castle_ensis (worse): How do I access Castle Ensis?

**control**

> Castle Ensis is a Minor Legacy Dungeon exclusive to the Shadow of the Erdtree DLC. It is located north-northeast of the Three Path Cross checkpoint (Site of Grace). 
>
> To approach and enter the castle:
> 1. Head toward the bridge leading to Castle Ensis. 
> 2. Before crossing, go underneath the left side of the bridge to find a room where you can loot the Spelldrake Talisman +3 from a dead body.
> 3. Return to the bridge and cross it, collecting x3 Black Pyrefly from a corpse in the middle.
> 4. Defeat the Troll Knight guarding the far end of the bridge.
> 5. Enter the structure on the right to defeat a Lazuli Sorcerer and loot a Shadow Realm Rune [4] from a corpse, plus a Somber Smithing Stone [3] from a body behind the building.
> 6. Follow the path to a staircase heading up. Along the way, you can loot a Somber Smithing Stone [1] from a cliff on the west side and a Broken Rune from a cliff in the middle of the stairs.
> 7. Defeat the enemies guarding the stairs (including Messmer or Exile Soldiers and Rotten Strays), then climb the stairs to reach the top of the wall structure.
> 8. Climb the ladder in the area and open the chest to obtain the Milady light greatsword.
> 9. Head back down and follow the cavern opposite the stairs. Exit the cavern, loot x2 Flight Pinion from a corpse, and head up the ramp.
> 10. Defeat the Messmer Soldiers gathering around a fire, then proceed past the ramps where you will encounter a Black Knight. 
> 11. Continue up the ramps to reach the closed gate at the top, where you can pick up a Castle Cross Message and a Scadutree Fragment, and activate the Castle Ensis Checkpoint Site of Grace.

**shipping**

> To access Castle Ensis, you will first explore Gravesite Plain. From there, you will approach the area via a bridge that separates Castle Ensis from the mainland. 
>
> Before crossing the bridge, you can head underneath the left side to follow a path of illuminated stoneheads leading to a room with the Spelldrake Talisman +3. Once you return to the bridge and cross it, you will face a Troll Knight guarding the entrance.

### user_frenzied_ending (same): I would like to get the frenzied flame ending

**control**

> To obtain the Lord of the Frenzied Flame ending, you must meet with the Three Fingers beneath the capital and inherit the Flame of Frenzy. Here is the path to achieve it:
>
> 1. **Locate the Three Fingers:** Make your way down to the Cathedral of the Forsaken in the Subterranean Shunning-Grounds beneath Leyndell. Behind the altar, strike the illusory wall and navigate the tombstone platform labyrinth down to the Frenzied Flame Proscription Site of Grace.
> 2. **Inherit the Flame:** Strip off all your armor and approach the locked door. Interacting with the Three Fingers will burn your character and grant you the Frenzied Flame, which locks you into this ending. *(Note: This will cause Melina to leave your company, and Shabriri will leave behind the Ronin's Set if you haven't killed him yet).*
> 3. **Complete the Game:** Defeat the final boss of the game, then touch Fractured Marika and choose the option to "Become the Lord of Frenzied Flame."
>
> Would you like a step-by-step guide on how to reverse this ending using Miquella's Needle if you change your mind later?

**shipping**

> To achieve the Lord of the Frenzied Flame ending, you must meet with the Three Fingers far below the Erdtree Capital. Here is the step-by-step path:
>
> 1. **Descend to the Subterranean Shunning-Grounds:** Navigate the depths beneath the capital down to the Cathedral of the Forsaken. Behind the altar, find the hidden path leading to the platforming labyrinth and the Frenzied Flame Proscription.
> 2. **Meet the Three Fingers:** Approach the sealed door leading to the Three Fingers. To open it and receive an audience, you must **unequip all of your armor and clothing**. 
> 3. **Receive the Flame of Frenzy:** Interacting with the Three Fingers will sear your character with burn scars, turn your eyes yellow, and lock you into the Frenzied Flame ending. This also prompts Melina to leave your party, warning that she will hunt you down.
> 4. **Complete Hyetta's Quest:** If you progress Hyetta's questline to this area, speak to her after inheriting the flame to hear her final dialogue, then reload the area to collect the Frenzied Flame Seal where she stood.
> 5. **Claim the Ending:** After defeating the final boss, touch Fractured Marika and choose to "Become the Lord of Frenzied Flame." If you inherited the flame before the events at the Forge of the Giants, Melina will sacrifice herself instead and appear in an extra final scene to deliver Destined Death.
>
> **Important Note on Reversal:** 
> Meeting the Three Fingers locks you out of all other ending choices. If you wish to reverse this and choose a different ending, you must use **Miquella's Needle** inside Dragonlord Placidusax's arena at Crumbling Farum Azula.

### user_dragons_lore (same): I am fascinated about the dragons in elden ring. Can you tell more about them?

**control**

> In an age before the Erdtree took root, an ancient dragonlord sat as Elden Lord, residing within a storm beyond time. When that lord's god eventually fled, the dragonlord continued to wait in solitude for its return. These ancient dragons shared their domain with beasts who had gained intelligence—bestowed with a five-fingered form symbolic of that awakening—and wielded stones as their earliest weapons. 
>
> Farum Azula, now a slowly crumbling ruin suspended in the skies, stands as the remains of a giant mausoleum enshrining an ancient dragon. Within these shattered heights, chosen beastmen still guard the ruins, wielding weapons clad in lightning. 
>
> In later epochs, conflict arose between the ancient dragons and the Golden Order. This war culminated in the Ancient Dragon War, a fierce struggle that ultimately ended with peace forged through unexpected bonds. Godwyn the Golden, a prominent demigod of the Golden Lineage born to Queen Marika and Lord Godfrey, fought victoriously in this war. Upon its conclusion, Godwyn befriended the dread dragon Fortissax, a bond that birthed the Ancient Dragon Cult. Through this religious sect, the worship of ancient dragons took root among the people, coexisting without conflict alongside belief in the Erdtree, and allowing mortals to wield the dragon's lightning much as Godwyn did. 
>
> Beyond these sky-bound rulers, other dragon kinds once held dominion over the rugged heights of the Lands Between. The ice dragons were once lords of the mountaintops long ago, before they were defeated by the Fire Giants and chased from the peaks. What led to the final decline of these ancient factions remains veiled in the mists of time, preserved only in the silent, crumbling stones of Farum Azula and the lingering echoes of a forgotten age.

**shipping** (fell back: quota)

> Dragons occupy a profound and varied place within the history of the Lands Between, tied to ancient wars, quiet devotions, and dark, forgotten practices. 
>
> Long ago, a great War of the Ancient Dragons was fought. Its conclusion brought about a surprising peace, marked by Godwyn the Golden befriending the dread dragon Fortissax. Out of this alliance emerged the Ancient Dragon Cult, a religious sect dedicated to the worship of these magnificent creatures. Notably, this devotion to the ancient dragons did not conflict with the prevailing belief in the Erdtree, allowing the cult's practices to find a place within the existing order.
>
> Yet, other forms of relation to dragons exist, far removed from courtly friendship or holy worship. There is a seldom-known and grim practice known as the Dragon Communion. Those who partake in it feast upon the remains of dragons—specifically requiring Dragon Hearts obtained from a variety of draconic foes, including named dragons, Glintstone Dragons, Ghostflame Dragons, Jagged Peak Drakes, and Magma Wyrms such as Makar and Theodorix. By consuming these remains, individuals exchange the hearts at select locations for Dragon Communion Incantations, absorbing the power and features of the beasts. So profound is this transformation that after obtaining four such spells, the practitioner's eyes permanently turn draconic, though this physical change can be undone at Fia's Mirror within the Roundtable Hold. 
>
> Beyond these interactions, the precise nature of the oldest draconic eras remains shrouded in the mystery that blankets much of the world's history, leaving the full extent of their dominion open to interpretation.

### user_placidusax (same): Who is the nemesis of placidusax?

**control**

> In the age before the Erdtree, long before the reign of Marika, the massive, multi-headed Dragonlord Placidusax sat as Elden Lord, his seat held at the heart of a storm beyond time within the crumbling ruins of Farum Azula. 
>
> His nemesis was Bayle the Dread. A bitter betrayal and rebellion marked this enmity, as Bayle rose against the Dragonlord and struck him down in a vicious conflict. The battle ended in a devastating stalemate, but not without exacting a heavy toll: Placidusax suffered grievous injuries and the loss of multiple heads, though he inflicted severe wounds upon his mortal foe in return. 
>
> In the aftermath of this treason, Placidusax and his followers retaliated. The Dragonlord's loyal subjects—including worshippers such as the Dragon Communion Priestess, Ancient Dragon Florissax—encouraged warriors to partake in Dragon Communion, hunting down Bayle's brood to feast upon their hearts. To this day, the scale of that ancient violence remains etched into the very body of the Dragonlord, who now lingers in his eternal storm, nursing his wounds and awaiting the return of the god who fled.

**shipping**

> The nemesis of Dragonlord Placidusax is Bayle the Dread. 
>
> Bayle was a foul traitor who turned upon the Dragonlord in a long time past, assailing their master and inflicting a grievous wound before making a hasty retreat. The fierce battle resulted in both combatants being severely wounded and left them at a stalemate. During the fight, Bayle lost the entirety of his left leg and most of his wings, while Placidusax lost two of his heads (which remain biting down on Bayle's neck even after being severed). 
>
> Following this betrayal, Placidusax and his followers encouraged warriors to partake in Dragon Communion and hunt down Bayle's brood—the drakes—to feast on their hearts as sacrifices.

### user_messmer_lore (same): Tell me the story of Messmer the Impaler.

**control**

> Deep within the obscured realms of shadow, secreted away and abandoned by Queen Marika, lies her son: Messmer the Impaler. He is a demigod who stands as an equal among the children of the Erdtree, yet his existence is bound to a heavy and painful fate. 
>
> A malevolent, base snake writhed within him from birth, a cursed form that compelled his mother to pluck out his eye and replace it with a seal of grace. Fearing what she had wrought, Marika hid him away in the Land of Shadow, leaving him to keep company with a primordial sin and a hatred that could not be confined. Yet, the winged serpents—his constant companions through an eternity of suffering—remained with him, serving as wise friends that kept the base serpent at much of a distance and held its power in check. 
>
> Messmer shared a vision of fire with his younger sister, who is implied to be Melina. Despite this shared affliction, Messmer despised his own fire, hoping time and time again to rid himself of the dark kindling burning inside him, though it ever burned in dark and slender ribbons of flame. To soothe her son's burden, Queen Marika once crafted special physicks capable of completely restoring health and healing all ailments, but she did so no more. Following her wishes, and taking up the burden of a cleansing crusade, Messmer made himself a symbol of fear. He commanded his forces to direct all maledictions, ire, and grief toward him alone, leading the merciless destruction that razed the Tower Settlement and slaughtered the Divine Beasts of the Hornsent people. 
>
> Surrounding him were those drawn to his accursed banner. Commander Gaius, who was like an elder brother to the lion and similarly cursed from birth, became Messmer's friend and the leader of his men. Alongside Gaius stood Rellana, a Carian princess who disavowed her birthright to stand at Messmer's side as his sword, knowing full well that not even the brilliance of the moon could grant him succor. Beneath them served the elite Fire Knights—the only ones who truly knew Messmer—and the Black Knights, whose primary force was led by Andreas, a man endowed with great strength and mastery over the Crucible. Messmer's soldiers marched beneath the golden motif of the Scadutree, clad in rusted chainmail and iron helms, leaving a trail of ash and fiery butterflies in their wake.
>
> Those who are stripped of the Grace of Gold are destined to meet death in the embrace of Messmer's flame. Yet the tragedy of his existence remains absolute; bound to the dark kindling of his ruined eye and the serpentine horrors within, he ultimately destroyed the very grace granted by his mother, unleashing a hideous new form where serpent and demigod share a singular, inescapable destiny.

**shipping**

> Deep within the realm of shadow, hewn into the very substance of the Scadutree, lies a remembrance of blood, fire, and abandonment. Messmer the Impaler—a demigod who wields a greatspear and incantations of a flame he himself despised—was born the son of Queen Marika. Yet his existence was marked by an affliction from the start: a malevolent, base serpent writhed within him. 
>
> Consumed by fear of this inner creature, his mother took action. She plucked out his eye and placed in its socket a seal of grace, sealing the serpent away behind it. But the grace could not erase the dread. Driven by that same fear, Marika secreted her child away into the shadowy realm, hidden alongside an original sin and a hatred that refused to be confined.
>
> Crowned with a black helm bearing two intertwined winged serpents—companions that had been with him through the sealing of the base serpent, through his long suffering, and onward into the hideous new form he assumed when he finally destroyed his mother's grace—Messmer bore a heavy mantle. On Marika's direct wishes, he made himself a symbol of fear, commanding his followers to direct all their maledictions, ire, and grief toward him alone. 
>
> He became the leader of a brutal, unseen purge. Queen Marika commanded Sir Messmer to wage war against the tower folk, the hornsent, in a cleansing by fire. It was a war without grace or honor, a tyranny of flame that burned the Tower Settlement and killed their Divine Beasts. The hornsent, stripped and hunted, came to hold the Erdtree and its emissary in deep contempt, though history remembers them not as saints, but simply as those who fell on the losing side of a conquest born of human nature. Fire knights fought at his side, bolstered by the helm and flame of their leader, marching to a rhythm of vengeance and fire.
>
> For all his terrible duty, Messmer’s existence was defined by a profound burden. He despised his own fire, time and again hoping to rid himself of it, yet ever did it burn within him. Those who crossed his path in the Shadow Keep faced a grim decree: all who are stripped of the Grace of Gold shall meet death in the embrace of Messmer's flame. He could never suffer a lord devoid of light, questioning even the ambitions of those who sought lordship without it.
>
> Yet, in his final moments, as the illusion stripped away and the tangle of snakes was revealed upon his end, his last words carried a bitter invocation toward the one who made him: a curse cast upon his mother, Marika.

### user_greatsword (same): Where can I find the Greatsword?

**control**

> The Greatsword can be found in Caelid, north-west of the Caelem Ruins Site of Grace, inside a chest in the back of a carriage that is guarded by Giant Dogs.

**shipping**

> The Greatsword can be found in Caelid. Head north-west from the Caelem Ruins Site of Grace to find it inside a chest at the back of a carriage guarded by Giant Dogs.

### user_bloodhound_fang (same): Give me the stats of the Bloodhound fang

**control**

> The Bloodhound's Fang is a Curved Greatsword with the following statistics and requirements:
>
> **Attack Power & Defense**
> * **Physical Attack:** 141
> * **Magic, Fire, Lightning, Holy Attack:** 0
> * **Critical:** 100
> * **Guard:** Physical 68; Magic, Fire, Lightning, and Holy 36
> * **Guard Boost:** 44
>
> **Attributes & Weight**
> * **Stat Scaling:** Strength (D), Dexterity (C)
> * **Stat Requirements:** Strength 18, Dexterity 17
> * **Weight:** 11.5
>
> **Unique Attributes**
> * **Weapon Skill:** Bloodhound's Finesse
> * **Upgrades:** Reinforced using Somber Smithing Stones
> * **Infusion:** Cannot be infused with Ashes of War, but can be enchanted with Magic or buffed by Consumables
> * **Sell Value:** 500 Runes

**shipping**

> The Bloodhound's Fang is a Curved Greatsword that deals physical damage and causes a blood loss buildup effect. 
>
> **Base Requirements & Attributes**
> * **Attribute Requirements:** Strength 18, Dexterity 17
> * **Base Attack Power:** Physical 141
> * **Base Scaling:** Strength D, Dexterity C
> * **Weight:** 11.5
> * **Critical Boost:** 100
> * **Passive Effect:** Blood loss buildup (55)
> * **Sell Value:** 500 Runes
>
> **Base Damage Reductions**
> * **Physical:** 68%
> * **Magic:** 36%
> * **Fire:** 36%
> * **Lightning:** 36%
> * **Holy:** 36%
> * **Guard Boost:** 44
> * **Resistance:** 21
>
> **Max Standard Upgrade Values (+10, using Somber Smithing Stones)**
> * **Attack Power:** Physical 345
> * **Scaling:** Strength C (73), Dexterity B (108)
> * **Stability (Sta):** 128
> * **Weight:** 11.5
> * **Damage Reductions:** Physical 68%, Magic 36%, Fire 36%, Lightning 36%, Holy 36%, Guard Boost (Bst) 48.4, Resistance (Rst) 21
>
> Would you like to know more about its weapon skill, unique jumping attack motion values, or upgrade path?

### user_abyssal_woods (same): How do I reach the abyssal woods?

**control**

> To reach the Abyssal Woods in the *Shadow of the Erdtree* DLC, follow this path starting from the Shadow Keep:
>
> 1. **Descend into the Recluse River:**
>    - Head to the Main Gate Plaza in the Shadow Keep and progress until you find the first Fire Knight.
>    - Look for a ladder among the glowing boats (do not go up into the Specimen Storehouse) and descend it onto a narrow walkway.
>    - Go under the first waterfall to enter a room with the Domain of Dragons Painting.
>    - Roll against the wall opposite the painting to reveal a secret passageway, walk down the waterway, and rest in the coffin to be transported to the Castle Watering Hole Grace near the Ruins of Unte.
>    - Dash southwest past the awakening Furnace Golem to reach the Recluses' River Upstream Grace.
>
> 2. **Navigate Downstream:**
>    - Continue south using Torrent to jump across gaps and avoid Man-Flies until you reach the Recluses' River Downstream Grace.
>    - From there, hug the right wall, cross to the platform with Greatbirds, and carefully descend the ledges (collecting the Dryleaf Seal and a Smithing Stone (8) from a Teardrop Scarab along the way).
>    - Descend the waterfall by platforming across the gravestones jutting from the cliff face (defeating two Hippopotamus below to claim two Scadutree Fragments).
>
> 3. **Complete the Darklight Catacombs:**
>    - From the hippos' area, look south and descend more gravestone platforms into a poorly-lit area with Shadow Militiamen. 
>    - Find the entrance to the **Darklight Catacombs** at the foot of the cliffs (or alternatively continue south past the Recluses' River Downstream Grace through the Village of Flies past a Curseblade to reach the catacombs).
>    - Clear the dungeon and defeat the boss at the end, **Jori, Elder Inquisitor**.
>
> 4. **Enter the Abyssal Woods:**
>    - After defeating Jori, use the freshly-spawned **Forsaken Graveyard - Site of Grace**.
>    - Head through the archway and walk south. Torrent cannot be summoned here because the spectral steed is too terrified, so you must proceed entirely on foot.
>    - Continue south until you reach the **Woodlands Trail - Site of Grace** in front of a thick tree, formally entering the region.
>
> Would you like the full step-by-step walkthrough for exploring the Abyssal Woods and reaching Midra's Manse?

**shipping** (fell back: quota)

> To reach the Abyssal Woods in the Shadow of the Erdtree expansion, you must navigate an intricate path from Shadow Keep down through the Recluses' River, clear the Darklight Catacombs, and defeat its boss. 
>
> Here is the step-by-step route:
>
> 1. **Travel to Shadow Keep:** Start at the Main Gate Plaza and progress forward until you see the first Fire Knight. 
> 2. **Find the Secret Passage:** Instead of heading up into the Specimen Storehouse, look for a ladder among the glowing boats. Descend it onto a narrow walkway, walk under the first waterfall, and enter the room with the Domain of Dragons Painting. Roll against the wall opposite the painting to reveal a secret passageway.
> 3. **Take the Coffin Transport:** Walk down the waterway and rest in the coffin to be transported to the Castle Watering Hole Grace in front of the Ruins of Unte.
> 4. **Navigate Recluses' River:** Dash southwest past the Furnace Golem to reach the Recluses' River Upstream Grace. Continue along the path using Torrent to hop across gaps while avoiding Man-Flies, leading you to the Recluses' River Downstream Grace.
> 5. **Descend to the Catacombs:** From the Recluses' River Downstream Grace, you can take two paths down:
>    - **Path A:** Turn around, hug the right wall, and cross over to the platform with Greatbirds. Carefully descend the ledges (picking up the Dryleaf Seal and a Smithing Stone [8] from a Teardrop Scarab on the way). Continue down the waterfall by platforming across cliffside gravestones to face two Hippopotamus (each holding a Scadutree Fragment). From the hippos, look south, descend more gravestone platforms into a poorly-lit area with Shadow Militiamen, and find the Darklight Catacombs at the foot of the cliffs.
>    - **Path B:** Continue south from the Recluses' River Downstream Grace past a Curseblade guarding the Village of Flies. Go downhill into a drop onto a ledge, descend further while fighting Man-Flies, make a jump across to a platform with Shadow Militiamen, and head to the cliff face to find the Darklight Catacombs.
> 6. **Clear Darklight Catacombs:** Complete the catacombs and defeat the boss at the end, **Jori, Elder Inquisitor**.
> 7. **Enter the Abyssal Woods:** After defeating Jori, activate the freshly-spawned Forsaken Graveyard Site of Grace, head through the archway, and head south on foot (Torrent is too terrified to be summoned in this region). Continue south until you reach the Woodlands Trail Site of Grace, marking your formal arrival in the Abyssal Woods.

### user_duskborn_ending (same): How do I achieve the Age of the Duskborn Ending?

**control**

> To achieve the "Age of the Duskborn" ending, you must complete Fia's questline to obtain the Mending Rune of the Death-Prince. Here are the steps to follow:
>
> 1. **Start Fia's Quest:** Talk to Fia after defeating Godrick the Grafted and allow her to hold you at the Roundtable Hold. 
> 2. **Retrieve the Weathered Dagger:** After the festival at Redmane Castle to fight Starscourge Radahn begins, return to Fia and embrace her to receive the Weathered Dagger. *(Note: If you progress far enough in the game to burn the Erdtree before interacting with her, the beginning of her questline is skipped, and she will relocate directly to Deeproot Depths).*
> 3. **Give the Dagger to D:** Take the Weathered Dagger to D, Hunter of the Dead at the Roundtable Hold.
> 4. **Obtain the Black Knifeprint:** Talk to Sorcerer Rogier about his interest in the Black Knives, then speak to Fia again. She will give you a Knifeprint Clue leading to the Black Knife Catacombs, where you can find the Black Knifeprint.
> 5. **Progress Fia's Departure:** Return the Knifeprint to Rogier, talk to Fia, and reload the area. Find Fia in the newly opened room near the blacksmith before she disappears from the Roundtable Hold.
> 6. **Reach Deeproot Depths:** Make your way to the Prince of Death's Throne Site of Grace in Deeproot Depths. You can reach this area by defeating the Valiant Gargoyles and resting in the coffin in their boss arena, or by revealing two illusory walls south of the Frenzied Flame Proscription Site of Grace.
> 7. **Defeat Fia's Champions:** Enter the boss arena to the north, defeat Fia's Champions, and speak with Fia at the back of the arena, choosing to be hugged.
> 8. **Deliver the Cursemark of Death:** Give Fia the Cursemark of Death (a key item obtained from Ranni's questline). Exhaust her dialogue, then reload the area to find her asleep.
> 9. **Defeat Lichdragon Fortissax:** Inspect Fia to enter the Deathbed Dream and defeat Lichdragon Fortissax. 
> 10. **Claim the Mending Rune:** Return to her body to loot the Mending Rune of the Death-Prince (along with Fia's Hood and Fia's Robe).
> 11. **Reach the Ending:** After defeating the final boss and interacting with Fractured Marika, choose the option to "Use Mending Rune of the Death-Prince." 
>
> *(Prerequisite note: Ensure you do not inherit the Frenzied Flame when touching Fractured Marika, as that will lock you out of this ending).*

**shipping**

> To achieve the Age of the Duskborn Ending, follow these steps:
>
> 1. **Complete Fia's Questline**: 
>    - Interact with Fia at the Roundtable Hold (accept her hug), obtain the Black Knifeprint from the Black Knife Catacombs, give it to Sorcerer Rogier, and progress until she gives you a weathered dagger to hand to D, Hunter of the Dead. 
>    - Travel to Deeproot Depths (reaching it via the Valiant Gargoyles' coffin route, the Subterranean Shunning-Grounds illusory walls, or by progressing the main game until the Erdtree burns, which moves her there automatically).
>    - Defeat Fia's Champions at the Prince of Death's Throne.
>    - Give Fia the Cursemark of Death (obtained from the Divine Tower of Liurnia via Ranni's questline). 
>    - Exhaust her dialogue, reload the area, and inspect her while she sleeps to enter the Deathbed Dream.
>    - Defeat Lichdragon Fortissax.
>    - Return from the dream and loot the Mending Rune of the Death-Prince from Fia's body.
>
> 2. **Fulfill the Final Condition**: 
>    - Do not inherit the Frenzied Flame when touching Fractured Marika.
>    - After defeating the final boss, interact with Fractured Marika and choose the option to "Use Mending Rune of the Death-Prince".

### user_fia_quest (same): guide me through Fia's questline

**control**

> Here is the complete step-by-step guide to Fia, Deathbed Companion's questline:
>
> 1. **Meet Fia at Roundtable Hold:** Find her in a small bedroom and allow her to hold you to receive a Baldachin's Blessing.
> 2. **Receive the Weathered Dagger:** After starting the festival at Redmane Castle to fight Starscourge Radahn, return to Fia, embrace her, and exhaust her dialogue to receive the Weathered Dagger. 
> 3. **Progress with D and Rogier:** Take the dagger to D, Hunter of the Dead at the Roundtable Hold. Talk to Sorcerer Rogier about the Black Knives, then speak to Fia again. She will give you a Knifeprint Clue leading to a Black Knifeprint. Reload the area to find Fia near the blacksmith before she disappears.
> 4. **Reach Deeproot Depths:** Make your way to the Across the Roots Site of Grace in Deeproot Depths. You can reach this area by defeating the Valiant Gargoyles and resting in the coffin in their boss arena, or by revealing two illusory walls south of the Frenzied Flame Proscription Site of Grace. *(Note: If you progress the main game up to burning the Erdtree without doing these steps, Fia will automatically relocate here, skipping earlier events).*
> 5. **Defeat Fia's Champions:** Head to the arena to the north and approach the disabled waygate to trigger a three-wave boss fight against Fia's Champions. Defeating them rewards you with the Fia's Mist sorcery.
> 6. **Give the Cursemark of Death:** Speak with Fia seated at the back of the arena and choose to be hugged. Hand over the Cursemark of Death (a key item from Ranni's questline). She will give you a Radiant Baldachin's Blessing.
> 7. **Fight Lichdragon Fortissax:** Exhaust her dialogue and reload the area to find her asleep. Inspect her to enter the Deathbed Dream and defeat Lichdragon Fortissax, which rewards you with the Remembrance of the Lichdragon.
> 8. **Obtain the Mending Rune:** Return from the dream and speak with Fia to receive the Mending Rune of the Death-Prince, which unlocks an alternate ending.
> 9. **Conclude with D's Twin Brother:** If you gave the Twinned Armor Set to D's brother earlier, he will appear next to Fia. Reload the area to loot Fia's Set (along with Fia's Hood and Fia's Robe at Godwyn's corpse) and retrieve the Twinned Set and Inseparable Sword left behind by D's brother.

**shipping**

> Here is the step-by-step guide to completing Fia, Deathbed Companion's questline:
>
> 1. **Initial Meeting:** Talk to Fia after defeating Godrick the Grafted and accept her hug at the Roundtable Hold. 
> 2. **The Black Knifeprint:** Speak to Sorcerer Rogier about the rotting face found beneath Stormveil Castle. Then return to Fia, choose to be held, and select the secret dialogue options (including asking "About the Black Knifeprint") to receive a clue. Alternatively, you can head directly to the Black Knife Catacombs, find the Black Knifeprint behind an illusory wall, and defeat the Black Knife Assassin.
> 3. **The Weathered Dagger:** Start the festival at Redmane Castle to fight Starscourge Radahn, then return to Fia and embrace her to receive the Weathered Dagger. Take this dagger to D, Hunter of the Dead at the Roundtable Hold. 
> 4. **Fia's Departure:** Reload the area and find Fia in the newly opened room near the blacksmith, exhaust her dialogue, and she will disappear. *(Note: Progressing the main game up to burning the Erdtree or reaching Crumbling Farum Azula will skip the early steps and automatically relocate Fia to Deeproot Depths).*
> 5. **Deeproot Depths:** Make your way to the Across the Roots Site of Grace in Deeproot Depths. Enter the boss arena to the north to defeat Fia's Champions (a three-wave invader encounter). 
> 6. **The Cursemark of Death:** Speak with Fia seated at the back of the arena and ask to be hugged. Hand over the Cursemark of Death (obtained from Ranni's questline via the Divine Tower of Liurnia). 
> 7. **Lichdragon Fortissax:** Exhaust Fia's dialogue, reload the area, and she will be asleep. Inspect her to enter the Deathbed Dream and defeat Lichdragon Fortissax.
> 8. **Completion:** Return from the dream to pick up the Mending Rune of the Death-Prince from Fia. Reload the area once more to find Fia's Set (including Fia's Hood and Fia's Robe) where she lay. 
> 9. **D's Twin Brother (Optional):** If you previously gave the Twinned Set to D's brother, you will find him standing over Fia. Exhaust his dialogue and reload the area to recover the Twinned Set and the Inseparable Sword.

### user_vyke_lore (same): Who is Vyke?

**control**

> Among the Tarnished who sought the grace of the Lands Between, none came closer to the throne of the Elden Lord than Roundtable Knight Vyke. 
>
> In what is remembered as his prime—preserved within the confines of the Lord Contender’s Evergaol in the Mountaintops of the Giants—Vyke stood untainted by the frenzied flame, wielding his unique greatspear alongside the Dragon Cult incantations of his past. Among all the ancient dragons and knights, Vyke the Dragonspear was the one the dragon Lansseax loved the most. In battle, he commanded red lightning through incantations such as Vyke's Dragonbolt and Fortissax's Lightning Spear, coating his body and armaments to bolster his might, even as it left him more vulnerable to the strikes of the storm.
>
> Yet, a darker fate overtook this champion. Without announcement, Vyke journeyed far beneath the capital, where he was scorched by the flame of frenzy. Whether he made that terrible choice for the sake of his maiden, or whether some other unseen force lured him with suggestion, remains unrecorded by history. 
>
> That descent left its permanent mark. Elsewhere in the world—such as along the path toward the Church of Inhibition in Liurnia of the Lakes—an invader known as Festering Fingerprint Vyke still wanders, clad in iron armor singed and blistered by fingers, wielding a war spear similarly tormented from within by the yellow flame.

**shipping**

> Roundtable Knight Vyke (also known as Vyke, Knight of the Roundtable or Vyke the Dragonspear) is a Tarnished champion and a former knight who was closer to the throne of the Elden Lord than any other. 
>
> Key details about Vyke:
> * **The Frenzied Flame:** Vyke traveled far below the capital and was scorched by the flame of frenzy, becoming touched by the Three Fingers. This left a permanent mark on his armor (blistered by fingers) and forever stained his mind. It is suggested he may have done this to prevent his maiden from perishing at the Forge of the Giants or as a way to avoid her sharing the fate of the kindling maiden. He was also one of the many who weren't able to become the Lord of Frenzy.
> * **Relations:** Of all the knights, Vyke the Dragonspear was the one the ancient dragon Lansseax loved the most. 
> * **Encounters & Combat:** 
>   * As a boss, he appears as Roundtable Knight Vyke in the Lord Contender's Evergaol (likely in his prime, with no trace of the frenzied flame), where he fights using a unique Greatspear and Dragon Cult Incantations. Defeating him rewards 75,000 Runes, the Fingerprint Set, and Vyke's Dragonbolt.
>   * As an NPC Invader, Festering Fingerprint Vyke invades players on the path towards the Church of Inhibition in Liurnia of the Lakes, wielding his namesake War Spear and dropping a Furlcalling Finger Remedy, a Fingerprint Grape, and Vyke's War Spear upon defeat.

### user_midra_lore (better): Explain to me who was Midra?

**control**

> Within the history of the Lands Between, the name Midra is associated with the Frenzied Flame. He is known as Midra, Lord of Frenzied Flame, and is an optional, legendary boss encountered in Midra's Manse, located within the Abyssal Woods.
>
> The true form of Midra is revealed to be an embodiment of the Frenzied Flame itself. He wields a spear fashioned from a weapon that once impaled him. His attacks are potent, capable of inflicting Madness and spreading frenzied flame in various patterns, from straight beams to arcs. He can lunge, pin his targets, and perform wide, flailing arm sweeps. In his second phase, these attacks become more relentless, with repeated beams and delayed follow-up slashes.
>
> The incantation known as Midra's Flame of Frenzy conjures an apparition of the Lord of Frenzied Flame's head, which spews frenzied flame. This power is described as embodying torment and despair, melting away sin and curses. However, the lore suggests that Midra, like others before him, proved too weak to fully claim the title of Lord.
>
> During his ordeal, as golden barbs inflicted agony, Midra held onto an entreaty from someone named Nanaya: "Endure." This word, however, is described as a curse. Upon his defeat, the Remembrance of the Lord of Frenzied Flame is obtained, a testament to his power and suffering.

**shipping**

> Deep within the shadowed expanse of the Abyssal Woods, far to the east of the Gravesite Plain, lies a thick forest untouched by sunlight. Within this forbidden region stands Midra's Manse, a corrupt manor that was once a place of learning, filled to the brim with books. Here dwelt Midra, a sage of some sort, master of the manse, and a man whose fate would become intertwined with the yellow flame of frenzy.
>
> Before his fall into madness and his encounter with the hornsent's inquisition, an important figure named Nanaya arrived at the manor bearing a torch of frenzy—crafted by attaching a dying flame of frenzy to a small spinal column—and words of poison. In a distant land, in an age long past, a man had been born who failed to become the Lord of Frenzied Flame, and all that remained of him was cradled gently by Nanaya. 
>
> The presence of the Frenzied Flame did not go unnoticed. The devout hornsent of Belurat Tower deemed the abyss a sanctum forbidden to them, and they sent an inquisition to stomp out any hint of the frenzied corruption. The inquisitors showed no mercy, destroying the manor's libraries and subjecting the inhabitants to torture. Even among their own kin, the inquisitors offered only cruelty; a spirit within the manor cries out in anguish, questioning the punishment dealt to one of their common line and asking what crime great Midra had committed.
>
> For Midra himself, the hornsent reserved their harshest retribution. They executed him with a golden greatsword of damnation, piercing his body with moving barbs designed to wind gently from within and ensure excruciating, eternal agony. Because the frenzied flame melts away even the eternal essence of spirits, and because the golden barbs inflicted endless torment without granting the release of death, Midra was subjected to a punishment like no other. 
>
> Through it all, Nanaya asked only one thing of him: that he endure. This singular entreaty became a curse, holding him fast to his suffering as the golden barbs pierced him. Though the Lord of Frenzied Flame is said to take away torment, despair, affliction, sins, and curses, Midra—like others before him—was ultimately deemed too weak to become a true Lord. Yet, trapped within his unending agony, he endured more than enough, eventually uttering a plea for forgiveness to his dearest Nanaya before his tragic legacy culminated in the embodiment of the Frenzied Flame itself.

### user_dex_build (same): Help me build a dex build?

**control**

> To build a Dexterity-focused character, you will want to prioritize weapons that scale well with Dexterity. Some weapons that fit this description include:
>
> *   Hookclaws (Dexterity scaling: C)
> *   Rotten Greataxe (Dexterity scaling: C)
> *   Swift Spear (Dexterity scaling: C)
> *   Main-gauche (Dexterity scaling: C)
> *   Icerind Hatchet (Dexterity scaling: C)
> *   Forked Hatchet (Dexterity scaling: C)
> *   Lucerne (Dexterity scaling: C)
> *   Sword of Night (Dexterity scaling: C)
>
> There are 50 weapons in total that are listed as matching results for a Dexterity build. Notable examples include the Bloodhound's Fang, Butchering Knife, Celebrant's Sickle, Claws of Night, Clinging Bone, Cross-Naginata, Curseblade's Cirque, Dagger, Dancing Blade of Ranah, Dragonscale Blade, Estoc, Family Heads, Firespark Perfume Bottle, Flamberge, and Forked Hatchet.

**shipping**

> To set up a Dexterity build, you can utilize weapons that scale primarily with Dexterity and benefit from your stat investment. 
>
> ### Key Dexterity Weapons by Requirement
> * **12 Dexterity:** Misericorde, Great Knife, Knight's Greatsword, Rapier, Halberd, Banished Knight's Halberd
> * **13 Dexterity:** Reduvia, Claymore, Estoc, Scimitar, Backhand Blade
> * **14 Dexterity:** Flamberge, Scavenger's Curved Sword, Lance, Scythe, Hookclaws, Dueling Shield
> * **15 Dexterity:** Uchigatana, Magma Blade, Spear, Falx, Main-gauche
> * **16 Dexterity:** Warhawk's Talon, Dismounter, Icerind Hatchet, Guardian's Swordspear, Winged Scythe, Euporia
> * **17 Dexterity:** Bloodhound's Fang, Godskin Stitcher, Wing of Astel, Milady
> * **18 Dexterity:** Moonveil, Rivers of Blood, Twinblade, Great Katana (added in Shadow of the Erdtree, scaling primarily with Dexterity and Strength)
> * **20+ Dexterity:** Antspur Rapier, Cross-Naginata, Nagakiba (22), Hand of Malenia (48), Bolt of Gransax (40)
>
> ### Talismans for Dexterity
> * **Prosthesis-Wearer Heirloom:** Raises Dexterity by 5.
> * **Radagon's Soreseal:** Greatly raises Vigor, Endurance, Strength, and Dexterity by 5, but increases all damage taken by 15%.
>
> Would you like the full step-by-step guidance for planning your specific weapon selection or stats?

### user_radagon_soreseal (same): Where can I find the Radagon's Soreseal Talisman?

**control**

> You can find Radagon's Soreseal in Fort Faroth. It is located on a corpse within the fort, accessible by dropping from the roof onto wooden walkways. From the Fort Faroth Site of Grace, proceed into the fort, past bats and harpies, and climb the ladder. Turn right and jump onto the scaffolding and then the roof. Continue past the first two large floor openings and descend the ladder at the third. Facing away from the ladder, follow the wall to your right until you find planks. Break these planks to reveal a room. After passing a large rat, jump down to where a ladder is. Turn left twice from the ladder, and you will find the talisman on a corpse.

**shipping**

> You can find the Radagon's Soreseal Talisman at **Fort Faroth** in Caelid. 
>
> Here is how to reach it:
> 1. From the Fort Faroth Site of Grace, head inside and make your way past the bats and harpies.
> 2. Climb the ladder to the top of the tower.
> 3. Make a right and jump down the scaffolding onto the main roof.
> 4. Run past the first two large holes on the floor, and go down the ladder through the third opening.
> 5. Facing away from the ladder, follow the wall to your immediate right until you find some resting planks. Break the planks and drop into the room behind them.
> 6. Continue past the small rat and drop down where the next ladder is located.
> 7. Facing away from that ladder, turn left twice to find the corpse holding the talisman.

### user_malenia_rune (better): How to activate Malenia's Great Rune

**control**

> To activate Malenia's Great Rune, you must take it to the **Isolated Divine Tower**. 
>
> Here are the details for Malenia's Great Rune:
> * **Location:** Obtained as a reward for defeating Malenia, Blade of Miquella at the Haligtree Roots Site of Grace in Miquella's Haligtree (Elphael, Brace of the Haligtree). Defeating her also grants 48,000 Runes and the Remembrance of the Rot Goddess.
> * **Effect:** Attacks recover HP for a short time after taking damage.

**shipping**

> To activate Malenia's Great Rune, follow these steps:
>
> 1. **Defeat the Shardbearer:** You must first defeat Malenia, Blade of Miquella, located at Miquella's Haligtree (Elphael, Brace of the Haligtree), which rewards you with Malenia's Great Rune. Like all Divine Towers, the respective shardbearer must be killed before the tower doors can be opened.
> 2. **Reach the Isolated Divine Tower:** Access the Isolated Divine Tower via a waygate located at the Divine Bridge in Leyndell, Royal Capital. 
>    * *Note on progress:* After completing Crumbling Farum Azula, the Divine Bridge waypoint can only be reached via a teleportation trap located at the Tower of Return in the Capital Outskirts.
> 3. **Restore the Rune:** Ascend the Isolated Divine Tower to restore the power of Malenia's Great Rune.
>
> Once restored, you can equip the Great Rune from the "Great Runes" menu while resting at any Site of Grace. To activate its active effect, consume a Rune Arc, which will grant you its power until death.

### user_hornsent_lore (same): Hello I want to know about the Hornsent.

**control**

> In the shadowed reaches beyond the familiar world, the history of the Hornsent is written in smoke, stone, and bitter resentment. Hailing from the Realm of Shadow as representatives of an ancient religion that predates the rule of Queen Marika, they are a tower-dwelling people whose lineage is tied to the Omens of the Lands Between. Their civilization, anchored in places like the ancient settlement of Belurat, was subjected to a merciless, genocidal purge orchestrated by Queen Marika and executed by the hands of Messmer the Impaler. The devastation left their people set to the torch and scattered, leaving behind broken remnants such as the shadow undead—soulless wights cursed to roam eternally, retaining only faint, sorrowful echoes of lives once lived.
>
> Amidst this ruin stands the individual known as the Hornsent, an emissary of his persecuted race found gathering alongside the warrior Redmane Freyja at the Three-Path Cross in the Gravesite Plain. Marked by immense pride, the Hornsent refuses alms or gifts, yet aids travelers by sharing maps of sacred crosses that mark the landscape, provided one aligns with the goals of Miquella. For a time, this fractured group of followers—including Needle Knight Leda, Freyja, and Sir Ansbach—moved in unison under Miquella's charm, until the intentional breaking of a rune arc severed the spell and exposed the darker, manipulative currents beneath Miquella's ambitions.
>
> The Hornsent’s allegiance, however, is ultimately bound to a singular, consuming purpose: vengeance. Bearing an unyielding hatred for the Erdtree and Queen Marika—whom they view as the ultimate betrayers—their primary wrath is fixed upon Messmer. This shared animosity can draw the Hornsent into battle as a summoned cooperator against the Golden Hippopotamus and Messmer himself within the depths of Shadow Keep. 
>
> Yet their path is unstable, winding through choices that dictate whether they remain an ally or turn into an adversary. Depending on the traveler's decisions, the Hornsent may be fought alongside Needle Knight Leda, intercepted in an invasion outside the arena of Romina, Saint of the Bud, or faced in a final, fateful clash within Enir-Ilim. Even after the fall of Messmer brings a grim satisfaction, the thirst for retribution persists, stretching far beyond the Impaler to encompass the entire lineage of the Erdtree. Deep within the storied towers of Belurat, elders such as the Hornsent Grandam still bear witness to the ancient fires, bridging the tragic legacy of a people who remain bound to their suffering and their war.

**shipping**

> The Hornsent is an NPC exclusive to the *Shadow of the Erdtree* DLC, found in the Realm of Shadow. He represents the Hornsent people, a race that was purged by Messmer the Impaler under the command of Queen Marika. Harboring a deep grudge against the Erdtree and Marika, he seeks vengeance for the suffering of his clan.
>
> ### Key Details and Locations
> *   **Initial Location:** You can find him at the Three-Path Cross in Gravesite Plain, alongside Redmane Freyja.
> *   **Movement:** He later moves to the Highroad Cross Site of Grace after you enter Scadu Altus.
> *   **Purpose:** He provides maps of Miquella's crosses and seeks to slay Messmer the Impaler. While he was charmed by Miquella, he maintains his own agenda of retribution.
> *   **Optional Interaction:** If you defeat the Divine Beast Dancing Lion, you can obtain Scorpion Stew from the Hornsent Grandam (by wearing the Divine Beast Head). Giving this to the Hornsent rewards you with three Furnace Visages.
>
> ### Questline and Choices
> His questline involves a significant confrontation in the Shadow Keep where Needle Knight Leda decides to target him. You must choose how to intervene before entering Messmer’s boss room:
>
> *   **Help Leda (Red Summon):** You kill the Hornsent. You receive the Falx, the Hornsent Set, and the Lacerating Crossed-Tree talisman (after speaking to Leda). This prevents him from assisting you against Messmer and locks you out of the Ash of War: Swift Slash.
> *   **Help Hornsent (Gold Summon):** His questline continues. You receive the Ash of War: Swift Slash and Leda's Rune. This locks you out of the Lacerating Crossed-Tree, Retaliatory Crossed-Tree, and Ansbach's Longbow.
> *   **Help Neither:** Both questlines continue, but you lose access to the Lacerating Crossed-Tree and the Ash of War: Swift Slash.
>
> ### Combat and Rewards
> The Hornsent can be summoned for two boss fights: the Golden Hippopotamus and Messmer the Impaler. Depending on your decisions, you may later fight him as an invader outside the arena of Romina, Saint of the Bud, or during the NPC battle in Enir-Ilim. Defeating him in these encounters drops the Falx and the Hornsent Set.
>
> Note that it is impossible to obtain all unique items associated with his questline in a single playthrough; you will need at least two runs to collect everything. Would you like a detailed step-by-step guide for one of his quest paths?

### user_age_of_stars (same): How to get the age of stars ending?

**control**

> To achieve the Age of the Stars ending, you must complete the questline of Ranni the Witch and ensure the Frenzied Flame is not inherited (or is quelled using Miquella’s Needle).
>
> Follow these steps to finalize the requirements:
>
> *   **Locate Ranni:** Progress through her questline until you can access the Cathedral of Manus Celes.
> *   **Place the Ring:** Drop down into the cave located amongst the rubble in the Cathedral of Manus Celes to find the body of Ranni. Approach her and place the Dark Moon Ring on her finger to initiate a cutscene.
> *   **Receive the Reward:** After the cutscene, Ranni will appear and grant you the Dark Moon Greatsword. This confirms you are her consort.
> *   **Initiate the Ending:** Defeat the final boss, the Elden Beast. Instead of interacting with Marika’s remains to mend the Elden Ring, look for a blue summon sign on the ground nearby. Interact with this sign to trigger the Age of the Stars ending.
>
> Note that if you have listened to the hidden dialogue by speaking to Ranni’s doll at Ranni's Rise after her quest is fully cleared, the final line of the ending cutscene will be altered.

**shipping**

> To achieve the "Age of the Stars" ending, follow these steps:
>
> 1. **Complete Ranni's Questline:** Finish the full questline of Ranni the Witch. 
> 2. **Obtain the Dark Moon Ring:** Progress through her quest to the Cathedral of Manus Celes. Drop down into the cave beneath the Cathedral, approach Ranni's body on the fingers, and use the Dark Moon Ring on her finger to trigger a cutscene and receive the Dark Moon Greatsword.
> 3. **Manage the Frenzied Flame:** Ensure the Frenzied Flame has not been inherited. If you have been branded by the Three Fingers, you must permanently remove it beforehand by using Miquella's Needle while standing in the Dragonlord Placidusax boss arena at Crumbling Farum Azula.
> 4. **Summon Ranni:** After defeating the final boss (the Elden Beast), do not interact with Fractured Marika's remains. Instead, interact with the blue summon sign that appears on the ground near Marika's remains to initiate the ending.

### user_dms_build (worse): Can you give me a build using Dark Moon Greatsword?

**control**

> To wield the Dark Moon Greatsword effectively, you must meet the base requirements of 16 Strength, 11 Dexterity, and 38 Intelligence. As the weapon scales with these stats—with an emphasis on Intelligence—prioritizing your Intelligence investment will maximize your damage output.
>
> Because the sword cannot be infused with Ashes of War or enchanted with magic, your build should focus on enhancing its unique skill, "Moonlight Greatsword," and the resulting buffed R2 projectiles.
>
> ### Recommended Talismans
> To optimize the damage of your charged R2 projectiles, consider equipping these talismans:
> *   **Godfrey Icon:** Enhances the power of your charged spells and skills.
> *   **Shard of Alexander (or Warrior Jar Shard):** Greatly boosts the attack power of skills.
> *   **Magic Scorpion Charm:** Increases your Magic damage, which benefits both the sword's base affinity and the projectile.
>
> ### Combat Strategy
> *   **Skill Usage:** Activate the Moonlight Greatsword skill to imbue the blade. This allows you to fire magical projectiles using the R2 button.
> *   **Stance Damage:** A standard projectile deals 22 stance damage, while a charged projectile deals 35, making it highly effective for breaking enemy poise.
> *   **Synergy:** If you are performing charged attacks at close range, the blade itself now possesses damage detection. This allows the **Axe Talisman** and **Spiked Cracked Tear** to contribute to your damage output, provided the physical blade makes contact with the enemy.
>
> Would you like the full step-by-step walkthrough for Ranni's questline to obtain the sword?

**shipping**

> For a build centered around the Dark Moon Greatsword, you can look to the **Darkmoon Spellblade** written guide, which is listed alongside several other builds such as the Warrior Wizard Build. 
>
> Would you like to explore the specific gear or talismans associated with the Dark Moon Greatsword, such as the Godfrey Icon or Stargazer Heirloom?

### user_bloodhound_category (same): What weapon category is the bloodhound fang?

**control**

> The Bloodhound's Fang is a Curved Greatsword.

**shipping**

> The Bloodhound's Fang belongs to the **Curved Greatsword** weapon category.

### user_mandatory_bosses_base (same): What bosses are mandatory to finish the base game?

**control**

> To reach the ending of the base game, you must defeat a specific sequence of mandatory bosses once you reach Leyndell, alongside meeting the prerequisite of defeating at least two Shardbearers to access the capital. 
>
> The mandatory bosses required to complete the main campaign are:
> * Godfrey, First Elden Lord (Golden Shade)
> * Morgott, the Omen King
> * Fire Giant
> * Godskin Duo
> * Beast Clergyman
> * Sir Gideon-Ofnir, the All-Knowing
> * Godfrey, First Elden Lord
> * Radagon of the Golden Order
> * Elden Beast

**shipping**

> To finish the base game's main campaign, you must defeat the following sequence of mandatory bosses found in Leyndell and beyond once you reach the capital:
>
> - Godfrey, First Elden Lord (Golden Shade)
> - Morgott, the Omen King
> - Fire Giant
> - Godskin Duo
> - Beast Clergyman
> - Sir Gideon-Ofnir, the All-Knowing
> - Godfrey, First Elden Lord
> - Radagon of the Golden Order
> - Elden Beast (the final boss of the game)
>
> Additionally, to gain entry to Leyndell in the first place, you must defeat at least two of the five optional Shardbearers (Godrick the Grafted; Rennala, Queen of the Full Moon; Starscourge Radahn; Mohg, Lord of Blood; or Rykard, Lord of Blasphemy) to remove the barrier blocking the capital.

### m3c_loc_messmer (same): Where do I find Messmer the Impaler?

**control**

> Messmer the Impaler can be found in the Shadow Keep Specimen Storehouse, near the Dark Chamber Entrance Site of Grace.

**shipping**

> Messmer the Impaler is located in the Shadow Keep within the Specimen Storehouse. You can reach him by heading to the Dark Chamber Entrance Site of Grace; a door nearby leads directly to his boss arena.

### m3c_followup_ranni (better): what is the next part?

**control**

> To continue progressing Ranni's questline after giving her the Fingerslayer Blade, follow these steps:
>
> 1. **Speak with Iji:** Talk to War Counselor Iji to learn that Ranni has departed, which also unblocks access to Renna's Rise and adds the Carian Filigreed Crest to Iji's merchant inventory (if not already unlocked).
> 2. **Explore Renna's Rise:** Head to the top of Renna's Rise and open the chest containing the Snow Witch Set. Use the waygate at the top of the tower to teleport to Ainsel River Main.
> 3. **Find the Miniature Ranni Doll:** Loot the Miniature Ranni doll nearby. Rest at the Ainsel River Main Site of Grace and select "Talk to miniature Ranni" three times until she speaks to you and tasks you with defeating the Baleful Shadow.
> 4. **Defeat the Baleful Shadow:** Travel to Nokstella, Eternal City, and find the Baleful Shadow just beyond the Nokstella Waterfall Basin Site of Grace. Defeating it earns you the Discarded Palace Key.

**shipping**

> After delivering the Fingerslayer Blade to Ranni, she will reward you with the Carian Inverted Statue and depart to continue her quest alone. Here is the sequence to proceed:
>
> 1.  **Carian Study Hall:** Travel to the Carian Study Hall in Liurnia. Place the Carian Inverted Statue on the pedestal at the entrance to invert the tower.
> 2.  **Divine Tower of Liurnia:** Ascend the tower to reach the top. You will find the Cursemark of Death on the remains of Ranni’s original body.
> 3.  **Renna’s Rise:** With Ranni gone, the seal blocking Renna’s Rise in the Three Sisters will vanish. Climb the ladder inside to the top to find the Snow Witch Set, then use the waygate to travel to Ainsel River Main.
> 4.  **Miniature Ranni:** Near the waygate arrival point, loot the Miniature Ranni doll. Rest at the Ainsel River Main Site of Grace and select "Talk to miniature Ranni" three times until she speaks to you.
> 5.  **Baleful Shadow:** Ranni will task you with defeating the Baleful Shadow, located just beyond the Nokstella Waterfall Basin Site of Grace in Nokstella, Eternal City.
> 6.  **Discarded Palace Key:** Upon defeating the Baleful Shadow, Ranni will reward you with the Discarded Palace Key and depart.
> 7.  **Dark Moon Ring:** Use the Discarded Palace Key to open the chest in the Raya Lucaria Grand Library next to Rennala to obtain the Dark Moon Ring.
> 8.  **Grand Cloister and Astel:** Travel to the Lake of Rot, make your way to the Grand Cloister, and interact with the stone coffin to reach and defeat Astel, Naturalborn of the Void.
> 9.  **Moonlight Altar:** Pass through the area behind Astel to reach the Moonlight Altar and the Cathedral of Manus Celes. Within the cathedral, you can use the Dark Moon Ring to conclude the questline.
>
> Would you like the full step-by-step walkthrough for a specific area, such as navigating the Grand Cloister or finding the Cathedral of Manus Celes?

### m3c_heaviest_armor (worse): What is the heaviest armor in the game?

**control**

> The heaviest armor is the Leyndell Knight Set at 28.1. Following that, the top entries include:
>
> 1. Leyndell Knight Set (28.1)
> 2. Bull-Goat Armor (26.5)
> 3. Verdigris Armor (25.9)
> 4. Raya Lucarian Soldier Set (24.7)
> 5. Fire Prelate Armor (24.7)
> 6. Armor of Solitude (24.0)
> 7. Fire Prelate Armor (Altered) (23.6)
> 8. Armor of Solitude (Altered) (23.2)
> 9. Omen Armor (23.1)
> 10. Lionel's Armor (21.2)
> 11. Lionel's Armor (Altered) (20.2)
> 12. Gaius's Armor (20.1)
> 13. Tree Sentinel Armor (18.9)
> 14. Veteran's Armor (18.9)
> 15. Tree Sentinel Armor (Altered) (18.1)

**shipping**

> The heaviest armor is the Bull-Goat Armor (though the Bull-Goat Set also ties for the highest poise and physical defense in the game with the Verdigris Set). 
>
> Here are the top 15 heaviest armor sets:
>
> 1. Leyndell Knight Set (28.1)
> 2. Bull-Goat Armor (26.5)
> 3. Verdigris Armor (25.9)
> 4. Fire Prelate Armor (24.7)
> 5. Raya Lucarian Soldier Set (24.7)
> 6. Armor of Solitude (24.0)
> 7. Fire Prelate Armor (Altered) (23.6)
> 8. Armor of Solitude (Altered) (23.2)
> 9. Omen Armor (23.1)
> 10. Lionel's Armor (21.2)
> 11. Lionel's Armor (Altered) (20.2)
> 12. Gaius's Armor (20.1)
> 13. Tree Sentinel Armor (18.9)
> 14. Veteran's Armor (18.9)
> 15. Tree Sentinel Armor (Altered) (18.1)

