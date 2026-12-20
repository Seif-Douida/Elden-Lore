# Gate 5: `20261220-1243_m7a-control` (control) vs `20261220-1316_m7a-rerank` (shipping)

## Summaries

| field | control | shipping |
| --- | --- | --- |
| n | 67 | 67 |
| answered | 66 | 67 |
| answer_rate | 0.9850746268656716 | 1.0 |
| errors | {'pipeline': 1} | {} |
| latency_ms.first_word | {'p50': 2341, 'p95': 5541, 'n': 66} | {'p50': 2656, 'p95': 6060, 'n': 67} |
| latency_ms.gen_ttft | {'p50': 749, 'p95': 2934, 'n': 66} | {'p50': 683, 'p95': 3000, 'n': 67} |
| latency_ms.retrieval | {'p50': 74, 'p95': 215, 'n': 66} | {'p50': 125, 'p95': 234, 'n': 67} |
| latency_ms.router | {'p50': 1329, 'p95': 3816, 'n': 66} | {'p50': 1193, 'p95': 2536, 'n': 67} |
| latency_ms.total | {'p50': 3068, 'p95': 6502, 'n': 66} | {'p50': 3443, 'p95': 6724, 'n': 67} |
| router.call2_rate | 0.6212121212121212 | 0.5671641791044776 |
| router.entity_acc | {'value': 0.9318181818181818, 'n': 44} | {'value': 0.9545454545454546, 'n': 44} |
| router.intent_acc | {'value': 0.9354838709677419, 'n': 62} | {'value': 0.9516129032258065, 'n': 62} |
| router.when_routed | {'intent_acc': {'value': 0.9508196721311475, 'n': 61}, 'entity_acc': {'value': 0.9318181818181818, 'n': 44}} | {'intent_acc': {'value': 0.9516129032258065, 'n': 62}, 'entity_acc': {'value': 0.9545454545454546, 'n': 44}} |
| retrieval_page.hit@1 | 0.9090909090909091 | 0.75 |
| retrieval_page.hit@5 | 0.9772727272727273 | 0.9545454545454546 |
| retrieval_page.hit@8 | 0.9772727272727273 | 0.9545454545454546 |
| retrieval_page.mrr@8 | 0.9337121212121212 | 0.831439393939394 |
| retrieval_page.n | 44 | 44 |
| retrieval_page.when_routed | {'n': 44, 'hit@1': 0.9090909090909091, 'hit@5': 0.9772727272727273, 'hit@8': 0.9772727272727273, 'mrr@8': 0.9337121212121212} | {'n': 44, 'hit@1': 0.75, 'hit@5': 0.9545454545454546, 'hit@8': 0.9545454545454546, 'mrr@8': 0.831439393939394} |
| llm.call1 | {'gemini-3.5-flash-lite': 43, 'gemini-3.1-flash-lite': 21, 'gemini-2.5-flash-lite': 2} | {'gemini-3.5-flash-lite': 57, 'gemini-3.1-flash-lite': 10} |
| llm.call2 | {'gemini-decision-1': 41} | {'gemini-decision-1': 38} |
| llm.fallback_rate | 0.13636363636363635 | 0.07462686567164178 |
| llm.gen | {'gemini-3.5-flash-lite': 43, 'gemini-3.1-flash-lite': 19, 'gemini-2.5-flash-lite': 4} | {'gemini-3.5-flash-lite': 56, 'gemini-3.1-flash-lite': 10, 'gemini-2.5-flash-lite': 1} |
| llm.n | 66 | 67 |

## Reranker (shipping run)

- questions with a reranked pool: 65 of 67
- fell back to today's order: 7 (loc_alexander, dial_ranni, ambig_swords, user_dlc_first, user_dragons_lore, user_abyssal_woods, user_mandatory_bosses)
- fallback reasons: ['rerank fallback: quota', 'rerank fallback: quota', 'rerank fallback: quota', 'rerank fallback: quota', 'rerank fallback: quota', 'rerank fallback: quota', 'rerank fallback: quota']
- rerank_ms p50 517, p95 728, max 891
- total_ms p50: control 3077.0, shipping 3443

- questions whose retrieved list changed: 65 of 67

## List and count answers (for the maintainer)

### summ_great_runes: How many Great Runes are there in Elden Ring?

**control** (intent summary, group Great Runes, roster 11, ok True)

> There are 11 Great Runes in Elden Ring. 
>
> The complete list of 11 includes:
> 1. Godrick's Great Rune
> 2. Great Rune of the Unborn
> 3. Malenia's Great Rune
> 4. Mending Rune of Perfect Order
> 5. Mending Rune of the Death-Prince
> 6. Mending Rune of the Fell Curse
> 7. Miquella's Great Rune
> 8. Morgott's Great Rune
> 9. Phantom Great Rune
> 10. Radahn's Great Rune
> 11. Rykard's Great Rune

**shipping** (intent summary, group Great Runes, roster 11, ok True)

> There are 11 total Great Runes in Elden Ring. 
>
> The complete list includes:
> - Godrick's Great Rune
> - Great Rune of the Unborn
> - Malenia's Great Rune
> - Mending Rune of Perfect Order
> - Mending Rune of the Death-Prince
> - Mending Rune of the Fell Curse
> - Miquella's Great Rune
> - Morgott's Great Rune
> - Phantom Great Rune
> - Radahn's Great Rune
> - Rykard's Great Rune

### summ_legacy_dung: What are all the legacy dungeons in Elden Ring?

**control** (intent summary, group Legacy Dungeons, roster 8, ok True)

> Legacy Dungeons in Elden Ring are special fortresses and areas that home Lords, feature significant challenges and exploration rewards, and do not allow the use of Torrent. 
>
> The main legacy dungeons in the base game are:
> * Stormveil Castle
> * Raya Lucaria Academy
> * Volcano Manor
> * Leyndell, Royal Capital
> * Crumbling Farum Azula
> * Miquella's Haligtree / Elphael, Brace of the Haligtree
>
> Areas that are structured like Legacy Dungeons in the base game, though smaller in size or allowing Torrent, include:
> * Redmane Castle
> * Leyndell, Ashen Capital
> * Castle Morne
> * Caria Manor
> * Shaded Castle
> * Sol
> * Ruin-Strewn Precipice
> * Subterranean Shunning-Grounds
> * Ainsel River
> * Lake of Rot
> * Siofra River
> * Nokron, Eternal City
> * Mohgwyn Palace
> * Deeproot Depths
>
> In the Shadow of the Erdtree expansion, the main and minor legacy dungeons include:
> * Belurat, Tower Settlement
> * Shadow Keep (located at the heart of Scadu Altus, divided into the Main Plaza, Church District, and Specimen Storehouse)
> * Enir-Ilim (unlocked by defeating Romina, Saint of the Bud and burning the sealing tree with Messmer's Kindling)
> * Castle Ensis
> * Fort of Reprimand
> * Midra's Manse

**shipping** (intent summary, group Legacy Dungeons, roster 8, ok True)

> There are 26 legacy dungeons in total across the base game and the Shadow of the Erdtree expansion. They are divided into main legacy dungeons, minor legacy dungeons, and areas structured like legacy dungeons that allow the use of Torrent.
>
> **Main Legacy Dungeons:**
> - Stormveil Castle
> - Raya Lucaria Academy
> - Leyndell, Royal Capital
> - Volcano Manor
> - Miquella's Haligtree / Elphael, Brace of the Haligtree
> - Crumbling Farum Azula
> - Belurat, Tower Settlement
> - Shadow Keep
> - Enir-Ilim
>
> **Minor Legacy Dungeons:**
> - Castle Morne
> - Redmane Castle
> - The Shaded Castle
> - Caria Manor
> - Castle Sol
> - Ruin-Strewn Precipice
> - Leyndell, Ashen Capital
> - Subterranean Shunning-Grounds
> - Ainsel River
> - Lake of Rot
> - Castle Ensis
> - Fort of Reprimand
> - Midra's Manse
>
> **Legacy Dungeons where you can ride Torrent:**
> - Siofra River
> - Mohgwyn Palace
> - Nokron, Eternal City
> - Deeproot Depths

### user_somber_stones: I would like you tell me how many somber ancient dragon smithing stones are there in the DLC and provide me their location.

**control** (intent location, group Somber Ancient Dragon Smithing Stones, roster 0, ok True)

> The wiki doesn't list the number or locations of Somber Ancient Dragon Smithing stones in the DLC. 
>
> Would you like the locations for Somber Smithing Stone [9] or another upgrade material from the DLC instead?

**shipping** (intent location, group None, roster 0, ok True)

> There are 6 Somber Ancient Dragon Smithing Stones in the Shadow of the Erdtree expansion. The wiki lists the following locations:
>
> * **Gravesite Plain:** Dropped by the Ghostflame Dragon in the lake west of the Greatbridge, North Site of Grace.
> * **Scadu Altus:** Dropped by the Ghostflame Dragon found north of Fort Reprimand.
> * **Cerulean Coast:** Dropped by the Ghostflame Dragon found south of the Cerulean Coast Site of Grace.
> * **Jagged Peak (First):** Dropped by Ancient Dragon Senessax, located west from the Jagged Peak Summit Site of Grace.
> * **Jagged Peak (Second):** An additional location in the Jagged Peak zone.
> * **Enir-Ilim:** Found on a corpse at the edge of a broken staircase. From the altar with the elevator, head outside and go down past an enemy lurking in the area.

### user_dlc_bosses_1: How many main dlc bosses are there ?

**control** (intent None, group None, roster 0, ok False)


**shipping** (intent summary, group Bosses, roster 41, ok True)

> There are 41 total bosses in the expansion. Notable examples include:
>
> * Ancient Dragon Senessax
> * Ancient Dragon-Man
> * Bayle The Dread
> * Black Knight Edredd
> * Black Knight Garrew
> * Blackgaol Knight
> * Chief Bloodfiend
> * Commander Gaius
> * Count Ymir Mother of Fingers
> * Crucible Knight
> * Curseblade Labirith
> * Dancer of Ranah
> * Death Knight
> * Death Rite Bird
> * Demi-Human Queen Marigga
>
> Would you like the full list on the wiki?

### user_dlc_bosses_2: How many main bosses in the dlc are there?

**control** (intent summary, group Bosses, roster 29, ok True)

> There are 10 major bosses confirmed in the Shadow of the Erdtree DLC.

**shipping** (intent summary, group Bosses, roster 41, ok True)

> There are 10 major bosses in the Shadow of the Erdtree DLC.

### user_mandatory_bosses: Give me all the mandatory bosses to beat elden ring

**control** (intent summary, group None, roster 0, ok True)

> To finish the game, you must defeat the mandatory bosses encountered once you reach Leyndell, Royal Capital. The list includes:
>
> * Godfrey, First Elden Lord (Golden Shade)
> * Morgott, the Omen King
> * Fire Giant
> * Godskin Duo
> * Beast Clergyman
> * Sir Gideon-Ofnir, the All-Knowing
> * Godfrey, First Elden Lord
> * Radagon of the Golden Order
> * Elden Beast
>
> While the Draconic Tree Sentinel guarding Leyndell can technically be bypassed by using a waygate in Deeproot Depths (after defeating Fia's Champions), that path requires a minimum of two Shardbearer bosses to be defeated first in order to unlock the waygate.

**shipping** (intent summary, group None, roster 0, ok True)

> To beat the main game and reach the final fight against the Elden Beast, you must progress through Leyndell and defeat the mandatory bosses required for the late-game areas. 
>
> Here are the mandatory bosses encountered upon reaching Leyndell:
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
> Additionally, to enter Leyndell in the first place, you must possess at least two Great Runes from the available Shardbearers. While individual Shardbearers are technically optional, defeating a minimum of three bosses (Starscourge Radahn, Mohg, Lord of Blood, and the Draconic Tree Sentinel) is required to reach the capital and progress further.

### user_stormveil_items: I need the list of all important items in stormveil castle.

**control** (intent summary, group None, roster 0, ok True)

> Stormveil Castle holds a wide variety of key and valuable items. Notable items found within the castle include:
>
> * **Key Items & Tools:** Rusty Key, Stonesword Key, Iron Whetblade, Godskin Prayerbook, Godslayer's Seal
> * **Weapons:** Brick Hammer, Hookclaws, Miséricorde, Highland Axe, Pike, Marred Leather Shield, Hawk Crest Wooden Shield, Wooden Greatshield
> * **Talismans & Equipment:** Curved Sword Talisman, Boltdrake Talisman, Claw Talisman, Prince of Death's Pustule, Mimic's Veil, Exile Armor, Exile Greaves
> * **Skills:** Ash of War: Stormcaller (dropped by a Teardrop Scarab in the northern section before the Secluded Cell)
> * **Consumables & Upgrades:** Golden Seeds, Golden Runes, Fire Grease, Magic Grease, Stanching Boluses, Furlcalling Finger Remedy, Gold-Pickled Fowl Foot, Silver-Pickled Fowl Foot

**shipping** (intent summary, group None, roster 0, ok True)

> Stormveil Castle contains a wide variety of items for the Tarnished to discover. Below are the notable items found throughout the castle:
>
> **Talismans**
> *   Curved Sword Talisman
> *   Boltdrake Talisman
> *   Claw Talisman
> *   Prince of Death's Pustule
>
> **Weapons & Shields**
> *   Marred Leather Shield
> *   Brick Hammer
> *   Hookclaws
> *   Hawk Crest Wooden Shield
> *   Misericorde
> *   Highland Axe
> *   Pike
> *   Wooden Greatshield
> *   Godslayer's Seal
> *   Manor Towershield
> *   Arbalest
> *   Banished Knight's Halberd
> *   Omen Cleaver
>
> **Spells & Ashes**
> *   Rancorcall
> *   Aspect of the Crucible: Horns
> *   Ash of War: Stormcaller
> *   Ash of War: Storm Assault
>
> **Keys & Essential Tools**
> *   Rusty Key
> *   Iron Whetblade
> *   Stonesword Key (x2)
> *   Chrysalids' Memento
> *   Prophecy Painting
> *   Mimic's Veil
> *   Godrick's Great Rune
> *   Remembrance of the Grafted
> *   Shabriri Grape
> *   Godskin Prayerbook
> *   Nomadic Warrior's Cookbook [10]
>
> **Armor & Upgrade Materials**
> *   Commoner's Simple Garb
> *   Banished Knight Armor (Altered)
> *   Banished Knight Greaves
> *   Smithing Stones (various levels)
> *   Somber Smithing Stones (various levels)
>
> This list covers many of the significant finds, but Stormveil also contains various consumables, such as Golden Runes, Greases, and Boluses. If you are looking for the location of a specific item or need a walkthrough for a particular area, feel free to ask.

### user_count_katanas: How many katanas are there in elden ring?

**control** (intent summary, group Katanas, roster 10, ok True)

> There are 10 katanas in Elden Ring. Examples include the Dragonscale Blade, Hand of Malenia, Meteoric Ore Blade, Moonveil, Nagakiba, Rivers of Blood, Serpentbone Blade, Star-Lined Sword, Sword of Night, and Uchigatana.

**shipping** (intent summary, group Katanas, roster 10, ok True)

> There are 10 Katanas in Elden Ring. The complete list includes:
>
> 1. Dragonscale Blade
> 2. Hand of Malenia
> 3. Meteoric Ore Blade
> 4. Moonveil
> 5. Nagakiba
> 6. Rivers of Blood
> 7. Serpentbone Blade
> 8. Star-Lined Sword
> 9. Sword of Night
> 10. Uchigatana
>
> Note that the "Great Katana" category is distinct from these 10 Katanas. Would you like to know more about the Great Katanas added in the Shadow of the Erdtree expansion?

### user_list_katanas: List me all the katanas

**control** (intent summary, group Katanas, roster 10, ok True)

> There are 10 Katanas in total. The complete list includes:
>
> 1. Dragonscale Blade
> 2. Hand of Malenia
> 3. Meteoric Ore Blade
> 4. Moonveil
> 5. Nagakiba
> 6. Rivers of Blood
> 7. Serpentbone Blade
> 8. Star-Lined Sword
> 9. Sword of Night
> 10. Uchigatana

**shipping** (intent summary, group Katanas, roster 10, ok True)

> There are 10 katanas in total. Notable examples include:
>
> * Dragonscale Blade
> * Hand of Malenia
> * Meteoric Ore Blade
> * Moonveil
> * Nagakiba
> * Rivers of Blood
> * Serpentbone Blade
> * Star-Lined Sword
> * Sword of Night
> * Uchigatana
>
> Would you like the full list on the wiki, or information on where to find a specific one?

### user_count_talismans: How many talismans are there in elden ring?

**control** (intent summary, group Talismans, roster 116, ok True)

> There are 116 talismans in total (with 154 total available when including the Shadow of the Erdtree DLC). 
>
> Notable examples include:
> * Aged One's Exultation
> * Ailment Talisman
> * Ancestral Spirit's Horn
> * Arrow's Reach Talisman
> * Arrow's Soaring Sting Talisman
> * Arrow's Sting Talisman
> * Arsenal Charm
> * Assassin's Cerulean Dagger
> * Assassin's Crimson Dagger
> * Axe Talisman
> * Beloved Stardust
> * Blade of Mercy
> * Blessed Blue Dew Talisman
> * Blessed Dew Talisman
> * Blue Dancer Charm
>
> Would you like the full list of all 116 talismans on the wiki?

**shipping** (intent summary, group Talismans, roster 116, ok True)

> There are 116 talismans in Elden Ring.

### user_count_curved_swords: How many curved swords are there?

**control** (intent summary, group Curved Swords, roster 19, ok True)

> There are 19 curved swords in total. Notable examples include:
>
> * Bandit's Curved Sword
> * Beastman's Curved Sword
> * Dancing Blade of Ranah
> * Eclipse Shotel
> * Falchion
> * Falx
> * Flowing Curved Sword
> * Grossmesser
> * Horned Warrior's Sword
> * Magma Blade
> * Mantis Blade
> * Nox Flowing Sword
> * Scavenger's Curved Sword
> * Scimitar
> * Serpent-God's Curved Sword
>
> Would you like the full list or details on where to find a specific one?

**shipping** (intent summary, group Curved Swords, roster 19, ok True)

> There are 19 curved swords in total. Examples include the Bandit's Curved Sword, Beastman's Curved Sword, Dancing Blade of Ranah, Eclipse Shotel, Falchion, Falx, Flowing Curved Sword, Grossmesser, Horned Warrior's Sword, Magma Blade, Mantis Blade, Nox Flowing Sword, Scavenger's Curved Sword, Scimitar, and Serpent-God's Curved Sword.

### user_count_greatswords: How many greatswords are there?

**control** (intent summary, group Greatswords, roster 24, ok True)

> There are 24 Greatswords in total. Notable examples include:
>
> * Alabaster Lord's Sword
> * Banished Knight's Greatsword
> * Bastard Sword
> * Blasphemous Blade
> * Claymore
> * Dark Moon Greatsword
> * Death's Poker
> * Flamberge
> * Forked Greatsword
> * Gargoyle's Blackblade
> * Gargoyle's Greatsword
> * Golden Order Greatsword
> * Greatsword of Damnation
> * Greatsword of Solitude
> * Helphen's Steeple
>
> Would you like to see the rest of the list on the wiki?

**shipping** (intent summary, group Greatswords, roster 24, ok True)

> There are 24 Greatswords in Elden Ring. Notable examples include:
>
> * Alabaster Lord's Sword
> * Banished Knight's Greatsword
> * Bastard Sword
> * Blasphemous Blade
> * Claymore
> * Dark Moon Greatsword
> * Death's Poker
> * Flamberge
> * Forked Greatsword
> * Gargoyle's Blackblade
> * Gargoyle's Greatsword
> * Golden Order Greatsword
> * Greatsword of Damnation
> * Greatsword of Solitude
> * Helphen's Steeple
>
> Want the full list on the wiki?

### user_count_somber_dragon: How many somber ancient dragon smithing stones are available in the DLC?

**control** (intent summary, group None, roster 0, ok True)

> There are 6 Somber Ancient Dragon Smithing Stones available in Shadow of the Erdtree.

**shipping** (intent summary, group None, roster 0, ok True)

> There are 6 Somber Ancient Dragon Smithing Stones available in the Shadow of the Erdtree expansion. They are found in the following locations:
>
> * **Gravesite Plain:** Dropped by the Ghostflame Dragon in the lake west of the Greatbridge, North Site of Grace.
> * **Scadu Altus:** Dropped by the Ghostflame Dragon found north of Fort Reprimand.
> * **Cerulean Coast:** Found at the Ghostflame Dragon located south of the Cerulean Coast Site of Grace.
> * **Jagged Peak (Two locations):**
>   * Dropped by Ancient Dragon Senessax, west of the Jagged Peak Summit Site of Grace.
>   * A second location in the area.
> * **Enir-Ilim:** Found on a corpse at the edge of broken stairs, reached by heading outside from the elevator altar and going down past a lurking enemy.

### user_count_incantations: How many incantations are in the game?

**control** (intent summary, group Incantations, roster 138, ok True)

> There are 138 incantations in the game. Notable examples include Agheel's Flame, Ancient Dragons' Lightning Spear, Ancient Dragons' Lightning Strike, Aspects of the Crucible: Bloom, Aspects of the Crucible: Breath, Aspects of the Crucible: Horns, Aspects of the Crucible: Tail, Aspects of the Crucible: Thorns, Assassin's Approach, Barrier of Gold, Bayle's Flame Lightning, Bayle's Tyranny, Bestial Constitution, Bestial Incantations, and Bestial Sling.

**shipping** (intent summary, group Incantations, roster 143, ok True)

> There are 143 total incantations in the game. Notable examples include Agheel's Flame, Ancient Dragons' Lightning Spear, Ancient Dragons' Lightning Strike, Aspects of the Crucible: Bloom, Aspects of the Crucible: Breath, Aspects of the Crucible: Horns, Aspects of the Crucible: Tail, Aspects of the Crucible: Thorns, Assassin's Approach, Barrier of Gold, Bayle's Flame Lightning, Bayle's Tyranny, Beast Claw, Bestial Constitution, and Bestial Incantations. 
>
> Would you like the full list on the wiki?

