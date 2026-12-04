# GlimmerFall Season 2 Manga (Chapters 11–23) & AI Studio Upgrade Master Plan

> **Public Universe Domains:** `www.glimmerfalltcg.com` · `www.glimmerfall.online` · `www.manga.glimmerfall.online` · `www.idle.glimmerfall.online` · `www.crypts.glimmerfall.online` · `www.jrpg.glimmerfall.online`
> **Language:** Strictly English-only.

---

## PART 1 — 3-Wave Google AI Studio Upgrade Plan (Crypts & Chronicles JRPG)

To avoid context-window truncation in Google AI Studio Build while keeping Firebase Auth (`glimmerfall-shared`), the Twin-Chevron (`^` / `v`) landing splash, and Touch/Equipment controls 100% intact, run upgrades in **3 focused waves** (always clicking **Pull from GitHub** before each wave):

### Wave 1 — Core Content & Visual Overhaul *(Ready Right Now)*
- **Crypts (`www.crypts.glimmerfall.online`):** Paste `cryptprompt.txt` (8 floors + Endless Abyss, 24 canonical relics, 10 new enemies + Elites, 4 new multi-phase bosses, layered sprites & combat juice).
- **Chronicles JRPG (`www.jrpg.glimmerfall.online`):** Paste `jrpgprompt.txt` (Chapters 11–12, Shield Break / Stagger, Nexus Overdrive Limit Breaks, 4 Cross-Faction Resonance finishers, 2 new heroes, Forge +1–+5 upgrades, battle/field polish).
- **Important Preservation Note to prepend in AI Studio:**
  > *"Preserve the unified `glimmerfall-shared` Firebase Auth & Firestore `GlimmerPassWidget` (`src/lib/firebase.tsx` and `src/components/GlimmerPassWidget.tsx`) untouched."*

### Wave 2 — Endgame Replayability & Live Firestore Leaderboards *(Run After Wave 1 Deploys)*

#### Wave 2 Prompt — Crypts (`www.crypts.glimmerfall.online`)
```text
Keep everything strictly in English, refer only to the 6 public GlimmerFall domains, and preserve GlimmerFallLanding.tsx, src/lib/firebase.tsx, and src/components/GlimmerPassWidget.tsx intact.

Add Endgame Replayability & Live Firestore Leaderboards to GlimmerFall: Crypts:
1. Soul Forge Meta-Upgrades (Title/Select screen): Let players spend earned Glimmer between runs on permanent upgrades (+Max HP, +Crit Chance, +Starting Relic Reroll, +Rite Charge Rate) synced to Firestore `users/{uid}/stats/crypts` when signed in & verified (localStorage fallback for guests).
2. Daily Seeded Crypt Run: Deterministic daily seed (`YYYY-MM-DD`) so every player gets the exact same 8-floor dungeon layout and relic pedestals, with a "Daily Run" toggle on Champion Select.
3. Live Firestore Leaderboard: On run completion (victory or gameover), if signed in and email-verified via `useFirebaseAuth()`, submit the run's score, floor reached, champion, and clear time to Firestore `worlds/crypts/leaderboards/{uid}` (keeping the player's personal best) and display a crisp Top 10 Leaderboard modal.
4. Unlock persistent Firestore Achievements (`users/{uid}/achievements/*`) for: First Blood, Floor 3 Delver, Floor 5 Sunforge Victor, Floor 8 Sovereign Slayer, and No-Hit Boss Clear.
5. Confirm `npm run lint`, unit tests, and `npm run build` pass with zero errors.
```

#### Wave 2 Prompt — Chronicles JRPG (`www.jrpg.glimmerfall.online`)
```text
Keep everything strictly in English, refer only to the 6 public GlimmerFall domains, and preserve motion/react, GlimmerFallLanding.tsx, src/lib/firebase.tsx, and src/components/GlimmerPassWidget.tsx intact.

Add Endgame Mastery, Campfire Bonds & Live Firestore Sync to GlimmerFall Chronicles:
1. Sanctuary Campfire Bond Scenes: Add 6 optional character-bonding vignettes at Sanctuary Haven (between Solari Vanguard, Emberwing Courier, Graveglass Oracle, Nexus Weaver, Forest Warden, and Phasewing Archivist) that unlock permanent passive Synergy Perks.
2. Boss Rush & Mythic Keystone Leaderboard: Add a Boss Rush Arena mode at Sanctuary Haven and, when signed in & email-verified via `useFirebaseAuth()`, save the player's highest Mythic Keystone clear & Boss Rush score to Firestore `worlds/jrpg/leaderboards/{uid}` and display a Top 10 Hall of Chronicles modal.
3. Cloud Save Sync to Firestore: Add "Sync Save to Glimmer Pass Cloud" inside PartyMenu / TitleScreen storing the JSON save safely under `users/{uid}/stats/jrpg` (keeping localStorage fully backward-compatible).
4. Unlock persistent Firestore Achievements (`users/{uid}/achievements/*`) for: Chapter 1 Clear, First Shield Break, First Cross-Faction Resonance, Chapter 10 Finale, Chapter 12 Convergence, and Mythic +10 Clear.
5. Confirm all tests and `npm run build` pass with zero errors.
```

### Wave 3 — Season 2 Manga Cross-Event Tie-In *(Run When Chapters 11–23 Launch)*
- Add a **"Season 2: The Sunken Sunforge"** limited-time event banner linking Manga Chapters 11–23 (`www.manga.glimmerfall.online`) with Crypts Floors 5–8 and JRPG Chapters 11–12 so reading Chapter 15 unlocks a special Sunforge title in Firestore `users/{uid}/inventory/title_sunforge_witness`.

---

## PART 2 — Manga Season 2 Complete Story Bible: Chapters 11–23
### Arc Title: *Season 2 — The Sunken Sunforge & The Sovereign's Return*

**Continuity Anchor (Picking Up Directly After Chapter 10: *Astral Convergence*):**
At the end of Season 1, **Nexus Weaver**, **Gaia the World-Soul**, **Emberwing Courier**, **Graveglass Oracle**, and **Luminous Guide** wove all four continents' surviving relics into a single Astral Convergence, halting **The Nightfall King's** eclipse and forging the Bridge Between Worlds.
**The Season 2 Hook:** The Convergence healed the sky—but its shockwave plunged deep *beneath* the four floating plates, awakening three ancient Seal-Keepers (**Ignis, Forgemaster of the Sunspire**; **Lady Vespera, Graveglass Matriarch**; and **Archon Kaelen, Rift-Binder**) and cracking the vault of **The Nexus Sovereign**—the forgotten architect who fractured the world in the First Age.

### Consistent Character Anchors (Paste Into Google Flow "Ingredients / Reference" Slots)
- **Emberwing Courier (Solari):** Young aerial messenger in burnished sun-gold & ivory brass armor, crimson-ember feathered cloak, diving alongside a blazing ember-winged gryphon; bright amber eyes, determined expression.
- **Solari Vanguard (Solari):** Stalwart dawn-armored knight with radiant sun-crest pauldrons and a glowing gilded halberd/blade.
- **Graveglass Oracle (Umbri):** Cloaked mystic in obsidian-violet silk with floating shattered mirror-glass shards orbiting her shoulders and pale luminescent eyes.
- **Nexus Weaver (Aether):** Tall chronal mage in deep indigo-and-cyan geometric robes, glowing Aether threads spinning between his fingertips, floating prism halo.
- **Forest Warden / Gaia Avatar (Terra):** Emerald-and-bark armored guardian draped in living golden moss, glowing root-staff, ancient verdant runes.
- **Art Style Lock (Append to Every Still/Motion Prompt):**
  `high-fantasy aether-punk Japanese seinen manga illustration, crisp inked linework, dramatic cel-shading with volumetric lighting, rich dark-obsidian shadows with sun-gold, violet, emerald, and cyan rim highlights, cinematic composition, no text, no speech bubbles, no watermarks`

---

### Chapter 11 — *Ashes of the Convergence*
- **Subtitle:** Season 2 Premiere • Beneath the Four Plates
- **Faction Focus:** `solari` | **Featured Cards:** `Emberwing Courier`, `Sunspire Armory`, `Solari Vanguard`, `Luminous Guide`, `Dawnblade Templar`
- **Story Breakdown:**
  - *Act I:* Celebrations on Haloed Bastion are cut short when the golden Convergence beams sink into the crust beneath the Solari plate, turning the sky-docks ash-red.
  - *Act II:* Emberwing Courier scouts the fissure and discovers a colossal subterranean forge—**The Sunken Sunforge**—re-igniting after a thousand years of silence.
  - *Act III (Cliffhanger):* A molten brass giant steps out of the furnace smoke, gripping a sun-anvil hammer: **Ignis, Forgemaster of the Sunspire**, declaring the four factions have stolen his fire.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Wide establishing manga splash page of Haloed Bastion's golden sky-bridges trembling as a molten crimson chasm splits open beneath the floating island, Emberwing Courier hovering on an ember-feathered gryphon looking down into glowing magma gears, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Slow dramatic camera push-in through rising golden embers and forge smoke as a colossal molten brass blacksmith giant Ignis lifts a glowing runic anvil-hammer, lava sparks drifting past the foreground, dark-fantasy anime cinema, 24fps`

### Chapter 12 — *The Sunken Sunforge*
- **Subtitle:** Act I • Hammer of the First Dawn
- **Faction Focus:** `solari` | **Featured Cards:** `Sunfire Colossus`, `Radiant Shield`, `Emberwing Courier`, `Zenith Inquisitor`, `Solar Flare`
- **Story Breakdown:**
  - *Act I:* Solari Vanguard and Dawnblade Templar descend into the Sunforge's clockwork catwalks to evacuate trapped miners and recover the First Dawn Core.
  - *Act II:* Ignis unleashes waves of **Solar Lancers** and molten shockwaves across the bridge; Emberwing Courier executes a supersonic dive to deflect a furnace blast.
  - *Act III (Cliffhanger):* Graveglass Oracle arrives through a mirror-tear, revealing a chilling truth: Ignis isn't invading—he is forging a *cage* to hold something worse.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Dynamic action manga page, Solari Vanguard raising a glowing golden shield against a wave of molten fire from a brass colossus on a suspended forge bridge, Emberwing Courier streaking diagonally across the upper frame in trails of sparks, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `High-speed anime tracking shot following a winged golden courier diving between swinging brass pendulums inside a subterranean magma cathedral, bursts of ember particles, dramatic backlit silhouettes`

### Chapter 13 — *The Forgemaster's Bargain*
- **Subtitle:** Act II • Steel Tempered in Truth
- **Faction Focus:** `terra` | **Featured Cards:** `Gaia, The World-Soul`, `Granite Behemoth`, `Rootbound Mystic`, `Forest Warden`, `Wildshape Surge`
- **Story Breakdown:**
  - *Act I:* Forest Warden and Rootbound Mystic cool the Sunforge's core with living Terra roots, forcing a ceasefire with Ignis.
  - *Act II:* Ignis reveals the First Age oath: the Sunforge, the Graveglass Ossuary, and the Astral Rift Vault are the **Three Locks** sealing **The Nexus Sovereign**. The Chapter 10 Convergence cracked Lock One.
  - *Act III (Cliffhanger):* Far above, a violet eclipse beam shoots up from the Umbri continent—Lock Two has already been shattered from the inside.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Emotional manga spread, emerald glowing roots entangling a towering molten brass anvil while Forest Warden and Ignis stand face-to-face in steam and golden light, a violet beam piercing the distant ceiling, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Lush glowing emerald roots erupting from dark stone floor, cooling red-hot magma into obsidian steam, camera tilting upward to reveal a distant violet eclipse pillar piercing the clouds`

### Chapter 14 — *Shattered Court of the Ossuary*
- **Subtitle:** Act III • Whispers in the Mirror-Crypt
- **Faction Focus:** `umbri` | **Featured Cards:** `Graveglass Oracle`, `The Nightfall King`, `Umbral Assassin`, `Borrowed Face`, `Void Gate`
- **Story Breakdown:**
  - *Act I:* Graveglass Oracle leads Emberwing Courier and Umbral Assassin into the **Graveglass Ossuary**, a floating labyrinth of cursed mirrors beneath Umbri.
  - *Act II:* **Lady Vespera, Graveglass Matriarch**, traps the party inside reflection-chambers where every mirror spawns hostile shadow-copies of the heroes.
  - *Act III (Cliffhanger):* Umbral Assassin shatters his own reflection to save the Oracle—only to reveal **The Nightfall King** chained in glass, stripped of his crown by Vespera.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Gothic dark-fantasy manga page inside a cathedral of towering floating obsidian mirrors, Graveglass Oracle back-to-back with Umbral Assassin surrounded by glowing violet mirror-clones holding crescent scythes, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Eerie slow orbital camera inside a hall of shattered floating black mirrors, violet mist swirling on the floor as a regal shadow matriarch steps out of a mirror pane, shards orbiting her crown`

### Chapter 15 — *The Crownless King*
- **Subtitle:** Act IV • Enemy of My Enemy
- **Faction Focus:** `umbri` | **Featured Cards:** `The Nightfall King`, `Eclipse Ritual`, `Duskblade Fiend`, `Shadow Cloak`, `Unmake`
- **Story Breakdown:**
  - *Act I:* Vespera mocks the fallen Nightfall King and prepares to feed his remnant eclipse power into Lock Two's keyhole.
  - *Act II:* In a shocking twist, Graveglass Oracle frees the Nightfall King's right hand; for the first time, Solari flame and Umbri shadow combine to shatter Vespera's mirror-throne.
  - *Act III (Cliffhanger):* Vespera dissolves into a swarm of glass shards laughing—she only needed *one drop* of royal Umbri blood, and Lock Two shatters completely.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `High-impact manga climax page, The Nightfall King breaking obsidian mirror chains with one skeletal hand while Emberwing Courier ignites golden fire beside him against a storm of violet glass shards, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Dramatic anime action shot of obsidian chains exploding into glowing purple glass dust as golden fire and dark shadow spiral together into a massive shockwave`

### Chapter 16 — *The Astral Rift Vault*
- **Subtitle:** Act V • Where Time Flows Backwards
- **Faction Focus:** `aether` | **Featured Cards:** `Reality Fracture`, `Nexus Weaver`, `Chronomancer Sage`, `Phasewing Drake`, `Mirrorgate`
- **Story Breakdown:**
  - *Act I:* Racing to protect Lock Three, the heroes fly aboard Phasewing Drakes into the **Astral Rift Vault**—an inverted Aether sanctuary where waterfalls fall upward and clocks spin backward.
  - *Act II:* **Archon Kaelen, Rift-Binder**, welcomes Nexus Weaver as an old mentor-turned-zealot, arguing that releasing the Sovereign is the only way to erase the Fracture forever.
  - *Act III (Cliffhanger):* Kaelen freezes Chronomancer Sage mid-spell and splits the Vault into four parallel timelines—scattering the party into separate realities.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Surreal Aether-punk manga splash page of inverted floating crystal spires, waterfalls flowing upward into a starry cyan void, Phasewing Drakes carrying heroes toward a giant rotating astrolabe gate, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Cinematic slow-motion shot of glowing cyan crystal rings rotating in deep space while upward-falling luminous water droplets freeze mid-air as a Reality Fracture cracks across the screen`

### Chapter 17 — *Four Fractured Futures*
- **Subtitle:** Act VI • What Could Have Been
- **Faction Focus:** `nexus` | **Featured Cards:** `Refracted Fate`, `Astral Cartographer`, `Voltage Savant`, `Prism Courier`, `Flowbook`
- **Story Breakdown:**
  - *Act I:* Inside four split timelines, each hero faces their worst temptation: a Solari empire of tyranny, an Umbri world of eternal silence, an overgrown Terra with no mortals, and a sterile Aether machine-world.
  - *Act II:* Astral Cartographer uses the canonical **Flowbook** to map the hidden seam connecting all four illusions, sending Prism Courier streaking across the timeline walls.
  - *Act III (Cliffhanger):* The heroes shatter their illusions in unison, converging back into the prime timeline right behind Archon Kaelen.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Four-quadrant split-panel manga page showing four contrasting faction worlds—blazing gold citadel, violet moonlit ruins, emerald jungle titan, cyan clockwork void—with a glowing prismatic messenger streaking through the center crack uniting all four, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Kaleidoscopic glass-shatter transition through four distinct color palettes (gold, violet, emerald, cyan) collapsing into a single blinding white-gold flash of unity`

### Chapter 18 — *Duel of the Rift-Binders*
- **Subtitle:** Act VII • The Third Lock Breaks
- **Faction Focus:** `aether` | **Featured Cards:** `Counter Pulse`, `Aether Sphinx`, `Nexus Weaver`, `Singularity Engine`, `Starlight Sovereign`
- **Story Breakdown:**
  - *Act I:* Nexus Weaver duels his former master Archon Kaelen in a breathtaking chess-like Aether spell battle across collapsing star-bridges.
  - *Act II:* Weaver counters Kaelen's rotating cross-beams using **Counter Pulse** and **Aether Sphinx**, defeating Kaelen—but Kaelen sacrifices his own spark to trigger the Vault's fail-safe.
  - *Act III (Cliffhanger):* Lock Three collapses into a roaring black-and-gold vortex; from the abyss rises the colossal silhouette of **The Nexus Sovereign**.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Intense manga duel page, two Aether mages suspended on shattered crystal slabs hurling intersecting cyan and indigo geometric laser beams, glowing arcane sigils filling the sky, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Epic anime magic clash as twin cyan and violet energy beams collide in mid-air, shattering floating runes while a massive golden-obsidian crown rises from a vortex below`

### Chapter 19 — *Awakening of the Nexus Sovereign*
- **Subtitle:** Act VIII • The Architect of the Fracture
- **Faction Focus:** `nexus` | **Featured Cards:** `Reality Fracture`, `Astral Convergence`, `Tectonic Colossus`, `Sunfire Colossus`, `Void Leviathan`
- **Story Breakdown:**
  - *Act I:* The Nexus Sovereign floats above the center of all four plates—wearing fragments of all four faction crests—and speaks directly to every soul across GlimmerFall.
  - *Act II:* With a single gesture, the Sovereign lifts the sea of clouds and pulls the 24 World Atlas zones into a spiraling **Convergence Citadel** in the sky.
  - *Act III (Cliffhanger):* Gaia, The World-Soul awakens in full colossal form alongside Ignis and the Nightfall King—the four factions' legends assemble for the first time in history.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Double-page-style epic manga spread, a towering four-winged obsidian-and-gold deity hovering above four floating fantasy continents pulling islands upward into a celestial citadel, tiny sky-ships below for massive scale, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Sweeping aerial camera pulling back from a colossal floating golden-obsidian Sovereign with four glowing faction halos (gold, violet, emerald, cyan) as islands lift through storm clouds`

### Chapter 20 — *March on the Convergence Citadel*
- **Subtitle:** Act IX • Four Banners, One Sky
- **Faction Focus:** `terra` | **Featured Cards:** `Tectonic Colossus`, `Gaia, The World-Soul`, `Aurora Marshal`, `Haloed Bastion`, `Stampede`
- **Story Breakdown:**
  - *Act I:* Solari sky-galleons, Terra colossi, Umbri shadow-skiffs, and Aether phase-interceptors launch a coordinated assault up the sky-bridges of the Convergence Citadel.
  - *Act II:* Lady Vespera's mirror-legions and Obsidian Juggernauts guard the outer gate; Dawnblade Templar and Forest Warden carve a blazing corridor for the strike team.
  - *Act III (Cliffhanger):* Emberwing Courier, Solari Vanguard, Graveglass Oracle, and Nexus Weaver breach the Sanctum doors just as the Sovereign begins rewriting the world's laws.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Grand fantasy war manga spread, golden airships, towering mossy stone colossi, violet shadow-vessels, and cyan drakes charging upward along a glowing bridge of light toward a floating citadel, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Dynamic sweeping battle shot of four-faction airships and ember-winged riders charging through golden clouds toward a colossal glowing sky-fortress, energy artillery lighting the sky`

### Chapter 21 — *Fourfold Resonance*
- **Subtitle:** Act X • Prism, Blight, Molten, Void
- **Faction Focus:** `nexus` | **Featured Cards:** `Solar Flare`, `Voidling`, `Primeval Direwolf`, `Phasewing Drake`, `Zenith Inquisitor`
- **Story Breakdown:**
  - *Act I:* Inside the Fractured Nexus Sanctum, the Sovereign cycles through all four faction stances—negating every single-faction attack.
  - *Act II:* Realizing no faction can win alone, the heroes invent **Cross-Faction Resonance**: *Prism Nova* (Solari + Aether), *Blight Bloom* (Umbri + Terra), *Molten Bastion* (Solari + Terra), and *Void Collapse* (Umbri + Aether)—cracking the Sovereign's shields!
  - *Act III (Cliffhanger):* Staggered for the first time, the Sovereign shatters its own mask—revealing a tragic face identical to the First Awakening's lost Guardian.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Explosive manga battle page, four heroes launching synchronized elemental attacks—golden beam, cyan prism, emerald vine-burst, violet void-slash—converging on a masked armored Sovereign whose golden mask cracks in half, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Four distinct streams of elemental light (gold, cyan, emerald, violet) spiraling together into a blinding supernova impact that cracks an ornate obsidian-gold mask in slow motion`

### Chapter 22 — *Heart of the First Awakening*
- **Subtitle:** Act XI • Memory of the Broken Sky
- **Faction Focus:** `solari` | **Featured Cards:** `Luminous Guide`, `Emberwing Courier`, `Gaia, The World-Soul`, `Graveglass Oracle`, `Nexus Weaver`
- **Story Breakdown:**
  - *Act I:* Through the cracked mask, the heroes witness the truth: the Sovereign didn't fracture the world out of malice—it split the Nexus to *quarantine* an outer-void corruption threatening to devour all life.
  - *Act II:* The Sovereign's mind was eroded by millennia of holding the quarantine alone; Emberwing Courier and Luminous Guide reach into the core to shoulder the burden together across all four factions.
  - *Act III (Cliffhanger):* The outer-void horizon pulses beyond the stars—revealing the distant silhouette of **Set 2: The Fractured Horizon** waiting beyond the sky-mirror.
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Poetic, radiant manga page, Emberwing Courier extending a glowing hand toward a weary, cracking celestial guardian amidst floating memory-shards of a peaceful ancient united continent, warm golden tears of light, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Gentle emotional slow-motion scene as floating golden memory shards swirl around two outstretched hands, obsidian armor dissolving into warm starlight that drifts toward the cosmos`

### Chapter 23 — *Beyond the Fractured Horizon*
- **Subtitle:** Season 2 Finale • Dawn of the Second Age
- **Faction Focus:** `nexus` | **Featured Cards:** `Astral Convergence`, `Emberwing Courier`, `Nexus Weaver`, `The Nightfall King`, `Reality Fracture`
- **Story Breakdown:**
  - *Act I:* With the Sovereign laid to rest, the Convergence Citadel stabilizes into the permanent **Grand Nexus Spire**, linking Sanctuary Haven, the Sunken Sunforge, the Graveglass Ossuary, and the Astral Vault.
  - *Act II:* Ignis becomes Master of the Forge; the Nightfall King reclaims Umbri as a reluctant warden; Gaia's blossoms cover the healed fault lines; Nexus Weaver opens the **Grand Tournament Colosseum** to train champions for what lies beyond the stars.
  - *Act III (Season 3 / Set 2 Teaser):* On the final page, Emberwing Courier launches past the outer cloud-wall into an uncharted silver-and-crimson sky—**Season 3 & TCG Expansion Set 2: *Fractured Horizon*** begins!
- **Google Flow Prompts:**
  - *Still Panel (9:16):* `Iconic manga finale splash page, the four healed floating continents orbiting a radiant golden Nexus Spire under a clear sunrise sky, Emberwing Courier soaring outward toward an uncharted silver-and-crimson horizon of distant floating rings, [Art Style Lock]`
  - *Flow Veo Motion Clip (16:9, 8s):* `Breathtaking sunrise anime finale shot pulling back as Emberwing Courier flies out of the golden Nexus clouds into a vast uncharted cosmic horizon filled with mysterious shimmering sky-islands`

---

## PART 3 — Connecting to Google Flow & Automated API Pipeline

### How Google Flow Works vs. Direct API Automation
- **Google Flow** (`labs.google/flow`) is Google Labs' creative studio powered by **Imagen 3** (still frames/ingredients) and **Veo** (cinematic video/motion panels). Flow itself is a web UI without a standalone public REST API—**however**, Google exposes the exact same underlying engines (**Imagen 3 / Gemini Image** + **Veo**) via the official **Gemini API (`GEMINI_API_KEY`)** and **Vertex AI API**!
- Use our new companion script **`card_engine/generate_manga_season2_flow.py`** for BOTH workflows:
  1. **Google Flow Studio Export (No API Cost):**
     ```bash
     python3 card_engine/generate_manga_season2_flow.py --export-flow-prompts
     ```
     Generates clean, ready-to-paste per-chapter prompt packs + character-anchor cards for Google Flow's **Ingredients to Video** & **Scene Builder**.
  2. **Direct Gemini / Imagen 3 API Batch Render + Auto-Upload to Vercel Blob:**
     ```bash
     export GEMINI_API_KEY="your-google-ai-studio-api-key"
     python3 card_engine/generate_manga_season2_flow.py --generate-api --chapter 11 --pages 6 --upload
     ```
     Batch-generates upright `9:16` manga pages via Google's official Imagen 3 API and uploads them straight to `manga/ch-11/001.jpg` ... `006.jpg` on Vercel Blob so `www.manga.glimmerfall.online` displays them immediately!
