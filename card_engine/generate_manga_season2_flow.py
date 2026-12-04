#!/usr/bin/env python3
"""
GlimmerFall Manga Season 2 (Chapters 11–23, 20 Pages Per Chapter = 260 Pages)
Google Flow Prompt Exporter + Official Google Imagen 3 API Batch Generator + Vercel Blob Uploader.

Matches Season 1's canonical 20-page chapter format (001.jpg through 020.jpg).

Usage:
  1. Export clean Google Flow (labs.google/flow) copy-paste prompt sheets (260 pages + 13 Veo clips):
       python3 card_engine/generate_manga_season2_flow.py --export-flow-prompts

  2. Generate upright 9:16 manga pages directly via Google's Imagen 3 API and upload to Vercel Blob:
       export GEMINI_API_KEY="AIza..."
       export BLOB_READ_WRITE_TOKEN="..."
       python3 card_engine/generate_manga_season2_flow.py --generate-api --chapter 11 --pages 20 --upload
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

STYLE_LOCK = (
    "high-fantasy aether-punk Japanese seinen manga page illustration, crisp inked linework, "
    "dramatic cel-shading with volumetric lighting, rich obsidian shadows with sun-gold, "
    "violet, emerald, and cyan rim highlights, cinematic upright 9:16 composition, "
    "no text, no speech bubbles, no letters, no logos, no watermarks"
)

SEASON_2_CHAPTERS = [
    {
        "number": 11,
        "id": "ch-11",
        "title": "Ashes of the Convergence",
        "subtitle": "Season 2 Premiere • Beneath the Four Plates",
        "factionFocus": "solari",
        "builtInOstId": "ost-solari-dawn",
        "featuredCards": ["Emberwing Courier", "Sunspire Armory", "Solari Vanguard", "Luminous Guide", "Dawnblade Templar"],
        "scenes": [
            "Wide establishing manga splash of Haloed Bastion celebrating under a newly healed golden sky after the Astral Convergence",
            "Close-up of Emberwing Courier landing on a brass balcony beside his ember-feathered gryphon as golden confetti drifts",
            "Solari Vanguard and Luminous Guide looking over the gilded parapet as the Convergence beam suddenly turns crimson",
            "Shockwave cracking the sunstone plaza floor beneath cheering citizens as golden lanterns swing violently",
            "A jagged molten chasm tearing open across the underside of the Solari sky-plate, spewing ash and sparks upward",
            "Dawnblade Templar bracing citizens behind a glowing Radiant Shield as debris rains from broken archways",
            "Emberwing Courier strapping on brass flight goggles and vaulting onto his gryphon with determined amber eyes",
            "Dramatic downward aerial angle of Emberwing Courier diving headfirst into the glowing red fissure beneath the clouds",
            "Inside the upper crust: ancient forgotten Solari gears the size of cathedrals grinding awake for the first time in a millennium",
            "Streams of liquid starlight-gold magma pouring through carved basalt aqueducts illuminating ancient brass runes",
            "Emberwing Courier weaving between swinging bronze pendulums while ember-sparks trail his crimson-feathered cloak",
            "First reveal of The Sunken Sunforge: a colossal subterranean brass citadel suspended over a furnace heart",
            "Trapped Solari miners clinging to a collapsing iron bridge waving flare-lanterns through thick smoke",
            "Emberwing Courier swooping low to snatch a falling miner mid-air as magma geysers erupt below",
            "Automated brass furnace-golems igniting their eyes along the catwalks, blocking the escape tunnel",
            "Solari Vanguard leaping down from the upper fissure with halberd blazing, smashing a furnace-golem's shield",
            "Close-up of the giant central sun-anvil groaning as chains thicker than towers snap under molten tension",
            "A colossal silhouette rising out of the white-hot forge smoke, towering over the broken catwalks",
            "Full-body reveal of Ignis, Forgemaster of the Sunspire, armored in molten brass plates gripping a runic anvil-hammer",
            "Page-20 cliffhanger close-up of Ignis's blazing eyes and raised hammer as lava erupts behind him, engulfing the frame in gold and crimson",
        ],
        "flow_video_prompt": "Slow dramatic camera push-in through rising golden embers and forge smoke as a colossal molten brass blacksmith giant Ignis lifts a glowing runic anvil-hammer, dark-fantasy anime cinema, 24fps",
    },
    {
        "number": 12,
        "id": "ch-12",
        "title": "The Sunken Sunforge",
        "subtitle": "Act I • Hammer of the First Dawn",
        "factionFocus": "solari",
        "builtInOstId": "ost-warzone",
        "featuredCards": ["Sunfire Colossus", "Radiant Shield", "Emberwing Courier", "Zenith Inquisitor", "Solar Flare"],
        "scenes": [
            "Ignis slamming his sun-anvil hammer onto the bridge, sending a blinding shockwave of molten sparks toward the heroes",
            "Solari Vanguard planting his golden halberd into the steel decking to anchor himself against the blast",
            "Dawnblade Templar arriving with a squad of Sunspire knights descending on golden grappling lines",
            "Ignis gesturing toward the furnace alcoves as a phalanx of blazing Solar Lancers steps out in formation",
            "Solar Lancers lowering glowing spears as golden charge-lines ignite across the iron catwalk",
            "High-speed clash: Solari Vanguard parrying two Solar Lancers simultaneously in a shower of sparks",
            "Emberwing Courier banking hard around a furnace pillar, launching a spread of burning feathers from above",
            "Zenith Inquisitor channeling a beam of pure sunlight from a brass censer to shatter a lancer's armor",
            "The central catwalk buckling over the magma pit as molten chains snap one by one",
            "Dawnblade Templar holding the broken bridge span together with a massive Radiant Shield barrier",
            "Ignis striding forward through his own flames completely unharmed, raising a blazing Sunfire Colossus crest",
            "A towering molten wave surging toward the trapped evacuation lift carrying the miners upward",
            "Emberwing Courier diving vertically at supersonic speed, wings ablaze like a falling star",
            "Impact splash: Emberwing Courier splitting the molten wave in two with a blinding Solar Flare burst",
            "Solari Vanguard vaulting off a broken gear to strike directly at Ignis's armored shoulder plate",
            "Ignis catching Vanguard's halberd bare-handed in a gauntlet of white-hot brass, cracking the stone beneath them",
            "A sudden violet crack splitting the air right between Ignis and Solari Vanguard, freezing the flames",
            "Shattered obsidian mirror-shards spiraling out of the rift, reflecting an eerie purple eclipse",
            "Graveglass Oracle stepping calmly out of the mirror-tear in flowing obsidian-violet silk, hand raised",
            "Page-20 cliffhanger: Graveglass Oracle pointing past Ignis toward a glowing giant keyhole carved into the forge floor, warning that Ignis is guarding a prison",
        ],
        "flow_video_prompt": "High-speed anime tracking shot following a winged golden courier diving between swinging brass pendulums inside a subterranean magma cathedral, bursts of ember particles",
    },
    {
        "number": 13,
        "id": "ch-13",
        "title": "The Forgemaster's Bargain",
        "subtitle": "Act II • Steel Tempered in Truth",
        "factionFocus": "terra",
        "builtInOstId": "ost-sanctuary",
        "featuredCards": ["Gaia, The World-Soul", "Granite Behemoth", "Rootbound Mystic", "Forest Warden", "Wildshape Surge"],
        "scenes": [
            "Tense standoff inside the Sunforge: Ignis lowering his hammer slightly as Graveglass Oracle reveals the cracked First Lock beneath the lava",
            "A tremor shaking the cavern walls as massive emerald roots burst through the basalt ceiling",
            "Forest Warden and Rootbound Mystic descending on living woven-vine bridges surrounded by glowing spores",
            "Forest Warden slamming his emerald staff into the molten floor, sending a wave of cooling verdant energy",
            "Luminous green vines entangling the overheated brass gears, turning white-hot magma into steaming black obsidian",
            "Granite Behemoth lumbering forward to brace the cracking forge pillars before the ceiling collapses",
            "Steam clearing across the Sunforge floor, revealing an ancient First Age mosaic of four united continents",
            "Ignis kneeling beside his cooled anvil, striking it gently to project a holographic golden schematic into the air",
            "Flashback panel: ancient Solari, Umbri, Terra, and Aether architects forging three colossal cosmic locks",
            "Flashback panel: a towering four-winged obsidian-and-gold Sovereign sealed behind the Three Locks to end the First Fracture",
            "Close-up of the First Lock glowing red with a hairline crack caused by the Chapter 10 Astral Convergence",
            "Emberwing Courier looking down at his own scorched gauntlets in quiet realization of what their victory triggered",
            "Ignis hammering a glowing golden signet into Solari Vanguard's shield, forging a temporary truce",
            "Rootbound Mystic binding the cracked First Lock with living amber-sap roots to buy them time",
            "Graveglass Oracle clutching her mirror-staff in sudden pain as her orbiting glass shards turn blood-violet",
            "A vision flashing across her floating mirrors: shadowy figures moving inside a cathedral of black glass",
            "The heroes racing back up the lift shaft to the surface sky-docks of Haloed Bastion",
            "Wide panoramic shot looking across the cloud-sea toward the dark obsidian continent of Umbri",
            "A massive pillar of violet eclipse-light erupting straight up from Umbri, tearing through the clouds",
            "Page-20 cliffhanger: Graveglass Oracle whispering in horror as the second holographic lock shatters into dust in her palm",
        ],
        "flow_video_prompt": "Lush glowing emerald roots erupting from dark stone floor, cooling red-hot magma into obsidian steam, camera tilting upward to reveal a distant violet eclipse pillar piercing the clouds",
    },
    {
        "number": 14,
        "id": "ch-14",
        "title": "Shattered Court of the Ossuary",
        "subtitle": "Act III • Whispers in the Mirror-Crypt",
        "factionFocus": "umbri",
        "builtInOstId": "ost-umbri-graveglass",
        "featuredCards": ["Graveglass Oracle", "The Nightfall King", "Umbral Assassin", "Borrowed Face", "Void Gate"],
        "scenes": [
            "Establishing shot of the obsidian spires of Umbri bathed in an unnatural violet aurora",
            "Emberwing Courier, Graveglass Oracle, and Umbral Assassin gliding silently across a shadow-bridge into the canyon",
            "Entrance to the Graveglass Ossuary: two colossal skull-carved mirror gates reflecting a starry void",
            "Inside the Ossuary foyer: hundreds of tall floating black-glass mirrors suspended over a bottomless mist abyss",
            "Emberwing Courier's reflection inside a mirror grinning independently and stepping half-way out of the glass",
            "Umbral Assassin throwing twin obsidian daggers to shatter the rogue reflection before it strikes",
            "The shattered mirror fragments hovering mid-air and reassembling into a ring of Borrowed Face impostors",
            "Graveglass Oracle raising a violet ward as the impostors mimic the heroes' exact fighting stances",
            "Fast-paced duel across narrow obsidian walkways: Umbral Assassin vanishing in shadow-smoke between mirror panes",
            "Emberwing Courier igniting his cloak to tell real allies apart from shadowless reflections",
            "A chilling chime echoing through the cathedral as every mirror aligns toward a central glass throne",
            "Regal silhouette stepping smoothly out of the largest mirror: Lady Vespera, Graveglass Matriarch, in obsidian lace",
            "Close-up of Vespera wielding a curved glass scythe surrounded by orbiting violet mirror-petals",
            "Vespera sweeping her scythe to slice the walkway in half, sending Emberwing Courier diving into the mist",
            "Two translucent mirror-clones of Vespera flanking Graveglass Oracle from opposite angles",
            "Umbral Assassin taking a glancing slash across his shoulder to shield the Oracle from a mirror-beam",
            "Graveglass Oracle noticing a faint golden-violet reflection trapped behind the central throne mirror",
            "Umbral Assassin leaping straight through his own reflection mirror to strike the throne's hidden anchor",
            "The central mirror exploding outward in a cascade of glittering amethyst shards",
            "Page-20 cliffhanger: behind the shattered glass sits The Nightfall King bound in obsidian chains, crownless and stripped of his eclipse mantle",
        ],
        "flow_video_prompt": "Eerie slow orbital camera inside a hall of shattered floating black mirrors, violet mist swirling on the floor as a regal shadow matriarch steps out of a mirror pane, shards orbiting her crown",
    },
    {
        "number": 15,
        "id": "ch-15",
        "title": "The Crownless King",
        "subtitle": "Act IV • Enemy of My Enemy",
        "factionFocus": "umbri",
        "builtInOstId": "ost-ch09-abyss",
        "featuredCards": ["The Nightfall King", "Eclipse Ritual", "Duskblade Fiend", "Shadow Cloak", "Unmake"],
        "scenes": [
            "Close-up of The Nightfall King's skeletal jaw lifting in cold fury as Lady Vespera mocks him from above",
            "Vespera holding up the stolen Eclipse Crown, funneling its dark rays toward the glowing Second Lock beneath the throne",
            "Duskblade Fiends crawling out of the floor mirrors to pin down Emberwing Courier and Umbral Assassin",
            "Emberwing Courier flaring his solar wings to incinerate three Duskblade Fiends in a burst of gold",
            "Graveglass Oracle racing through flying glass shards toward the chained Nightfall King",
            "Tense eye-contact close-up: Graveglass Oracle offering an uneasy alliance to her fallen sovereign",
            "The Nightfall King gripping her mirror-staff with one chained hand as violet lightning cracks his manacles",
            "Explosive page: the obsidian chains shattering into glittering purple dust as The Nightfall King rises",
            "Vespera narrowing her eyes and commanding every mirror in the cathedral to fire converging violet beams",
            "The Nightfall King raising a massive shadow-cloak barrier while Emberwing Courier perches above his shoulder",
            "Unprecedented team-up splash: Solari sun-gold flame spiraling seamlessly with Umbri dark eclipse energy",
            "The dual gold-and-violet beam tearing straight through Vespera's mirror-clones",
            "Umbral Assassin lunging from the blind spot to knock the Eclipse Crown from Vespera's grip",
            "The Nightfall King catching his fallen crown mid-air as his regal shadow-mantle roars back to life",
            "Vespera's mirror-throne shattering completely under a combined Solar Flare and Unmake strike",
            "Vespera's body dissolving into a swirling storm of laughing amethyst glass shards",
            "Close-up of a single drop of glowing royal Umbri essence falling onto the Second Lock's keyhole",
            "Vespera's echoing voice mocking them from the mist: she only needed one drop of royal blood to turn the key",
            "The entire Graveglass Ossuary trembling as the Second Lock splits cleanly down the middle",
            "Page-20 cliffhanger: a blinding cyan distress flare shooting up from the Aether continent across the horizon—Lock Three is next",
        ],
        "flow_video_prompt": "Dramatic anime action shot of obsidian chains exploding into glowing purple glass dust as golden fire and dark shadow spiral together into a massive shockwave",
    },
    {
        "number": 16,
        "id": "ch-16",
        "title": "The Astral Rift Vault",
        "subtitle": "Act V • Where Time Flows Backwards",
        "factionFocus": "aether",
        "builtInOstId": "ost-aether-singularity",
        "featuredCards": ["Reality Fracture", "Nexus Weaver", "Chronomancer Sage", "Phasewing Drake", "Mirrorgate"],
        "scenes": [
            "High-altitude wide shot of Phasewing Drakes carrying Emberwing Courier, Graveglass Oracle, and Nexus Weaver into the Aether stratosphere",
            "First reveal of the Astral Rift Vault: inverted crystal spires hanging from a starry dome with waterfalls flowing upward",
            "Chronomancer Sage greeting the party at a floating glass dock as giant celestial clock-rings rotate slowly overhead",
            "Aether Prism Turrets humming with cyan light along crystalline walkways suspended over infinite starlight",
            "Nexus Weaver spotting familiar silver runes carved into the outer vault door—his former mentor's signature",
            "The giant Mirrorgate iris sliding open silently without resistance, revealing a serene indigo sanctum",
            "Archon Kaelen, Rift-Binder, standing calmly beneath the colossal rotating astrolabe of Lock Three",
            "Emotional close-up of Nexus Weaver confronting his old master Kaelen as glowing cyan threads hover between them",
            "Kaelen gesturing toward floating star-charts showing the four plates slowly drifting apart since the First Age",
            "Kaelen arguing coldly that releasing the Sovereign is the only way to erase the Fracture and end eternal war",
            "Chronomancer Sage stepping forward to cast a time-seal around the astrolabe keyhole",
            "Kaelen snapping his fingers: a golden-cyan Reality Fracture tears across the room in an instant",
            "Chronomancer Sage freezing mid-motion inside a floating crystalline hourglass bubble",
            "Nexus Weaver firing twin Aether lances that Kaelen effortlessly redirects through miniature Mirrorgates",
            "Emberwing Courier diving from above only to pass straight through a phase-shifted hologram of Kaelen",
            "Kaelen raising both hands as the floor beneath the heroes fractures into four glowing glass quadrants",
            "Each hero tumbling into a separate glowing timeline portal—gold, violet, emerald, and cyan",
            "Nexus Weaver reaching desperately for Emberwing Courier's outstretched hand as the rift snaps shut",
            "Kaelen turning back toward the trembling Third Lock, whispering that history will forgive him",
            "Page-20 cliffhanger: four separate split panels showing each hero waking up alone in an unrecognizable alternate world",
        ],
        "flow_video_prompt": "Cinematic slow-motion shot of glowing cyan crystal rings rotating in deep space while upward-falling luminous water droplets freeze mid-air as a Reality Fracture cracks across the screen",
    },
    {
        "number": 17,
        "id": "ch-17",
        "title": "Four Fractured Futures",
        "subtitle": "Act VI • What Could Have Been",
        "factionFocus": "nexus",
        "builtInOstId": "ost-nexus-overture",
        "featuredCards": ["Refracted Fate", "Astral Cartographer", "Voltage Savant", "Prism Courier", "Flowbook"],
        "scenes": [
            "Timeline 1 (Solari): Emberwing Courier standing in a blindingly spotless golden empire where the other three continents have been burned to ash",
            "An alternate iron-masked Solari Vanguard offering Emberwing absolute peace in exchange for burning his ember cloak",
            "Timeline 2 (Umbri): Graveglass Oracle walking through a silent violet metropolis where time and grief no longer exist—nor does life",
            "Spectral citizens smiling emptily behind unbroken mirrors, tempting the Oracle to surrender her painful visions",
            "Timeline 3 (Terra): Forest Warden standing in an endless primal jungle where mortals were erased to heal the earth",
            "A silent stone-overgrown Haloed Bastion crumbling under giant emerald vines with no voices left in the wind",
            "Timeline 4 (Aether): Nexus Weaver floating inside a sterile geometric machine-world where free will has been optimized away",
            "Voltage Savant standing motionless as a living battery inside a glass spire, warning Weaver this is Kaelen's utopia",
            "Outside the four illusions: Astral Cartographer opening the luminous Flowbook in the space between timelines",
            "Golden constellation threads leaping from the Flowbook pages, revealing the microscopic hairline seam linking all four cages",
            "Prism Courier igniting into a rainbow streak of pure light, carrying the Cartographer's beacon across the void",
            "Timeline 1: a tiny rainbow spark piercing the golden sky as Emberwing Courier rejects the tyrant crown",
            "Timeline 2: Graveglass Oracle shattering the silent mirror-sky with a defiant sweep of her staff",
            "Timeline 3: Forest Warden declaring that Terra thrives alongside mortals, slamming his staff into the illusion",
            "Timeline 4: Nexus Weaver severing the geometric chains with blazing Aether threads",
            "Four-quadrant synchronized splash page: all four heroes striking their respective timeline walls at the exact same millisecond",
            "Kaleidoscopic glass-shatter spread as gold, violet, emerald, and cyan worlds implode into blinding starlight",
            "Prism Courier bursting back into the Astral Rift Vault followed by all four heroes landing in formation",
            "Archon Kaelen turning around in genuine shock as his four-timeline prison collapses behind them",
            "Page-20 cliffhanger: Nexus Weaver stepping forward with glowing eyes and full prism halo, challenging his former master to a final duel",
        ],
        "flow_video_prompt": "Kaleidoscopic glass-shatter transition through four distinct color palettes (gold, violet, emerald, cyan) collapsing into a single blinding white-gold flash of unity",
    },
    {
        "number": 18,
        "id": "ch-18",
        "title": "Duel of the Rift-Binders",
        "subtitle": "Act VII • The Third Lock Breaks",
        "factionFocus": "aether",
        "builtInOstId": "ost-duel",
        "featuredCards": ["Counter Pulse", "Aether Sphinx", "Nexus Weaver", "Singularity Engine", "Starlight Sovereign"],
        "scenes": [
            "Wide shot of the Astral Rift Vault collapsing into floating crystal stepping-stones as Nexus Weaver and Archon Kaelen face off",
            "Kaelen summoning four rotating Aether cross-beams that slice through floating marble pillars",
            "Nexus Weaver vaulting across shattering glass slabs, weaving glowing cyan runes mid-air",
            "Emberwing Courier and Forest Warden freeing Chronomancer Sage from the crystalline hourglass bubble below",
            "Kaelen activating a miniature Singularity Engine, pulling debris into a blinding gravitational orbit",
            "Nexus Weaver sketching a colossal geometric sigil in space, summoning the majestic winged Aether Sphinx",
            "Aether Sphinx spreading translucent starlight wings to absorb Kaelen's volley of prism lances",
            "Kaelen blinking instantaneously behind Weaver with an indigo Rift-Blade aimed at his back",
            "Close-up of Weaver's calm eyes as he triggers Counter Pulse—reversing Kaelen's own momentum in a flash",
            "Explosive mid-air magic clash: twin cyan and indigo beams colliding and fracturing the starry dome",
            "Chronomancer Sage lending his recovered time-stream to steady Weaver's collapsing foothold",
            "Weaver weaving all four faction threads through the Aether Sphinx into a blinding prismatic lance",
            "Direct hit: Kaelen's silver mask shattering as he is knocked backward against the Third Lock astrolabe",
            "Quiet, tragic close-up of Kaelen smiling faintly at his former pupil, acknowledging Weaver has surpassed him",
            "Kaelen placing both hands on the astrolabe core—channeling his own fading spark into the vault's fail-safe",
            "Weaver lunging forward to stop him, too late by a single heartbeat",
            "Archon Kaelen dissolving into ascending cyan starlight as the giant astrolabe rings spin violently out of control",
            "Lock Three shattering with a deafening cosmic chime, opening a roaring black-and-gold vortex beneath the vault",
            "The heroes bracing against hurricane-force gravity as ancient golden chains snap across the abyss",
            "Page-20 cliffhanger: rising slowly from the black-and-gold vortex is the colossal four-winged silhouette of The Nexus Sovereign",
        ],
        "flow_video_prompt": "Epic anime magic clash as twin cyan and violet energy beams collide in mid-air, shattering floating runes while a massive golden-obsidian crown rises from a vortex below",
    },
    {
        "number": 19,
        "id": "ch-19",
        "title": "Awakening of the Nexus Sovereign",
        "subtitle": "Act VIII • The Architect of the Fracture",
        "factionFocus": "nexus",
        "builtInOstId": "ost-finale",
        "featuredCards": ["Reality Fracture", "Astral Convergence", "Tectonic Colossus", "Sunfire Colossus", "Void Leviathan"],
        "scenes": [
            "Monumental double-scale splash page: The Nexus Sovereign ascending above the cloud-sea dead-center between all four floating continents",
            "Close-up of the Sovereign's ornate obsidian-and-gold mask ringed by four rotating elemental halos (gold, violet, emerald, cyan)",
            "Citizens across Haloed Bastion, Umbri's glass terraces, Grove Sanctuary, and the Chronos Ring looking up in awe and terror",
            "The Sovereign raising one colossal armored hand as gravity reverses across the outer cloud-sea",
            "Shattered ruins and monoliths from the 24 World Atlas zones lifting skyward into glowing rings",
            "The rising stone and crystal assembling automatically into a towering celestial fortress: the Convergence Citadel",
            "Emberwing Courier and the exhausted Vault survivors barely escaping the collapsing Astral Vault on Phasewing Drakes",
            "Landing at Sanctuary Haven Courtyard where Herald Lyra and Commander Valerius sound the golden war-horns",
            "The sky turning twilight-gold as the Sovereign's resonant voice shakes every crystal spire",
            "Inside the Sunken Sunforge: Ignis quenching a massive starlight-steel war-axe, stepping onto a rising forge-platform",
            "Across the Verdant Fault: Gaia, The World-Soul rising in colossal emerald-and-gold majesty beside the Tectonic Colossus",
            "On the Obsidian Veil: The Nightfall King standing atop a fleet of violet shadow-skiffs, raising his reclaimed blade",
            "In the Chronos Ring: Voltage Savant and Astral Cartographer unlocking the full fleet of Aether phase-interceptors",
            "Solari golden sky-galleons unfurling sun-silk sails led by Aurora Marshal and Dawnblade Templar",
            "Wide panoramic war-council panel at Sanctuary Haven: all four faction legends standing together for the first time in history",
            "Ignis clasping forearms with Forest Warden while The Nightfall King exchanges a grim nod with Solari Vanguard",
            "Nexus Weaver projecting the Convergence Citadel's core layout onto the plaza fountain",
            "Emberwing Courier stepping to the front of the strike team, wings catching the golden stormlight",
            "A luminous bridge of four-colored light forming from Sanctuary Haven straight up to the Citadel gates",
            "Page-20 cliffhanger: all four armies raising their banners simultaneously beneath the looming shadow of the Convergence Citadel",
        ],
        "flow_video_prompt": "Sweeping aerial camera pulling back from a colossal floating golden-obsidian Sovereign with four glowing faction halos (gold, violet, emerald, cyan) as islands lift through storm clouds",
    },
    {
        "number": 20,
        "id": "ch-20",
        "title": "March on the Convergence Citadel",
        "subtitle": "Act IX • Four Banners, One Sky",
        "factionFocus": "terra",
        "builtInOstId": "ost-colossus",
        "featuredCards": ["Tectonic Colossus", "Gaia, The World-Soul", "Aurora Marshal", "Haloed Bastion", "Stampede"],
        "scenes": [
            "Grand fantasy war splash: golden sky-galleons, emerald stone colossi, violet shadow-skiffs, and cyan drakes charging up the sky-bridge",
            "The Citadel's outer battlements igniting with rows of Void Leviathans and Obsidian Juggernauts",
            "Sunfire Colossus and Tectonic Colossus striding shoulder-to-shoulder at the vanguard, deflecting artillery beams",
            "Emberwing Courier banking through flak clouds at the head of a squadron of Phasewing Drakes",
            "Lady Vespera re-forming from mirror-mist atop the outer gate to lead a counter-charge of Mirror-Wraiths",
            "The Nightfall King leaping from his flagship directly onto the gatehouse to intercept Vespera personally",
            "Fierce Umbri clash: The Nightfall King shattering Vespera's mirror-legions with sweeping eclipse waves",
            "On the bridge deck: Dawnblade Templar and Solari Vanguard forming a golden wedge through Obsidian Juggernauts",
            "Forest Warden unleashing a primal Stampede of glowing emerald beasts across the fractured causeway",
            "Ignis leaping from a sky-galleon and slamming his runic hammer straight into the Citadel's armored gate-seal",
            "The massive obsidian-and-gold gate doors cracking wide open in a blinding eruption of sparks",
            "Gaia, The World-Soul anchoring the trembling sky-bridge with colossal glowing roots so the vanguard can cross",
            "Nexus Weaver and Graveglass Oracle opening a synchronized Mirrorgate corridor past the inner turrets",
            "Aurora Marshal firing a blazing solar salvo to clear the upper stairways for the four-hero strike team",
            "Emberwing Courier, Solari Vanguard, Graveglass Oracle, and Nexus Weaver sprinting through the breach together",
            "The massive Sanctum doors looming ahead, etched with the four fractured faction emblems",
            "Ignis and Forest Warden holding the outer staircase behind them, shouting for the four heroes to finish it",
            "The four heroes pushing the Sanctum doors open into a vast circular chamber suspended inside a starry nebula",
            "At the center of the Sanctum floats The Nexus Sovereign, rewriting glowing constellations with sweeping gestures",
            "Page-20 cliffhanger: the Sovereign turning slowly toward the four heroes as all four elemental shield rings flare to life around it",
        ],
        "flow_video_prompt": "Dynamic sweeping battle shot of four-faction airships and ember-winged riders charging through golden clouds toward a colossal glowing sky-fortress, energy artillery lighting the sky",
    },
    {
        "number": 21,
        "id": "ch-21",
        "title": "Fourfold Resonance",
        "subtitle": "Act X • Prism, Blight, Molten, Void",
        "factionFocus": "nexus",
        "builtInOstId": "ost-warzone",
        "featuredCards": ["Solar Flare", "Voidling", "Primeval Direwolf", "Phasewing Drake", "Zenith Inquisitor"],
        "scenes": [
            "The Nexus Sovereign opening the final battle by unleashing a sweeping radial wave of golden solar beams",
            "Solari Vanguard vaulting ahead to deflect the beam, only for his single-faction counterstrike to bounce off the Sovereign's shield",
            "The Sovereign shifting stance to Umbri violet, summoning an orbiting storm of shadow-clones",
            "Graveglass Oracle blasting the clones with violet mirror-fire, yet the Sovereign absorbs pure Umbri energy effortlessly",
            "Nexus Weaver firing an Aether prism volley that fizzles harmlessly as the Sovereign cycles into cyan Aether stance",
            "The four heroes knocked back against the broken Sanctum pillars, realizing no single faction can pierce the Sovereign's shields",
            "Emberwing Courier catching sight of Nexus Weaver's glowing cyan threads intertwining with his own golden sparks",
            "Close-up of Emberwing Courier grinning through the ash: 'Not one faction at a time—all of us together!'",
            "Combo 1 — PRISM NOVA: Emberwing Courier diving through Nexus Weaver's cyan prism rings, igniting a blinding gold-and-cyan star-lance",
            "The Prism Nova slamming into the Sovereign's flank, violently shattering the first two elemental shield rings",
            "Combo 2 — MOLTEN BASTION: Solari Vanguard slamming his blazing halberd into Forest Warden's emerald root-shield, erupting in magma-plated armor",
            "Solari Vanguard tanking the Sovereign's colossal counter-slam head-on without yielding an inch",
            "Combo 3 — BLIGHT BLOOM: Graveglass Oracle weaving shadow-mist through glowing Terra vines to bind the Sovereign's four wings",
            "Combo 4 — VOID COLLAPSE: Nexus Weaver and Graveglass Oracle collapsing an indigo-and-violet gravity sphere directly onto the Sovereign's chest",
            "All remaining elemental shield rings exploding outward—the Sovereign STAGGERED for the very first time!",
            "Dramatic multi-angle action page: all four heroes launching upward from four cardinal points in perfect synchronization",
            "Fourfold Resonance climax: gold, cyan, emerald, and violet streams spiraling together into a single blinding supernova",
            "Impact frame: the supernova striking the Sovereign dead-center, filling the starry Sanctum with pure radiant light",
            "As the light clears, a sharp hairline crack runs straight down the Sovereign's ornate obsidian-and-gold mask",
            "Page-20 cliffhanger: half of the golden mask falling away in slow motion, revealing a tear-streaked, weary ancient face identical to the First Awakening's lost Guardian",
        ],
        "flow_video_prompt": "Four distinct streams of elemental light (gold, cyan, emerald, violet) spiraling together into a blinding supernova impact that cracks an ornate obsidian-gold mask in slow motion",
    },
    {
        "number": 22,
        "id": "ch-22",
        "title": "Heart of the First Awakening",
        "subtitle": "Act XI • Memory of the Broken Sky",
        "factionFocus": "solari",
        "builtInOstId": "ost-sanctuary",
        "featuredCards": ["Luminous Guide", "Emberwing Courier", "Gaia, The World-Soul", "Graveglass Oracle", "Nexus Weaver"],
        "scenes": [
            "Silence falling over the starry Sanctum as the shattered half of the Sovereign's mask drifts weightlessly past Emberwing Courier",
            "Luminous Guide stepping into the Sanctum behind the heroes, gasping as she recognizes the face of the First Guardian",
            "Golden memory-shards erupting gently from the Sovereign's cracked core, surrounding the chamber in floating visions",
            "Memory Vision 1: millennia ago, one peaceful united super-continent basking under a warm unbroken golden sun",
            "Memory Vision 2: a creeping outer-void corruption tearing through the distant stars toward the united world",
            "Memory Vision 3: the First Guardian weeping as they intentionally fractured the continent into four floating plates to quarantine the void",
            "Memory Vision 4: the three Seal-Keepers sealing the Guardian inside the Three Locks so the Guardian's fading mind could hold the quarantine alone",
            "Present day: the Sovereign kneeling amidst crumbling starlight, whispering that millennia of solitude eroded their memory into rage",
            "Outside the Sanctum dome, the distant outer-void horizon pulsing darkly—sensing the Guardian's weakening hold",
            "Graveglass Oracle realizing that killing the Sovereign would drop the sky-quarantine and doom all four plates",
            "Emberwing Courier sheathing his weapon and walking calmly through the swirling golden shards toward the trembling Guardian",
            "Luminous Guide joining beside Emberwing, extending both glowing hands toward the Sovereign's cracked core",
            "Solari Vanguard, Graveglass Oracle, Nexus Weaver, and Forest Warden placing their faction crests into a circle around the core",
            "Gaia, The World-Soul and Ignis channeling ancient Terra and Sunforge resonance up through the Citadel pillars",
            "The Nightfall King lifting his eclipse blade skyward to anchor the outer shadow boundary",
            "Warm golden light washing over the Sovereign as the heavy obsidian armor dissolves gently into drifting starlight",
            "Close-up of the First Guardian smiling in peaceful relief as the four factions shoulder the quarantine together",
            "The fractured core stabilizing into a radiant four-colored crystalline heart pulsing steadily at the center of the sky",
            "Beyond the outer starry veil, a sudden shimmer reveals an uncharted silver-and-crimson ring of distant floating worlds",
            "Page-20 cliffhanger: the Guardian's final whispered warning as they fade into starlight—the true source of the void lies beyond the Fractured Horizon",
        ],
        "flow_video_prompt": "Gentle emotional slow-motion scene as floating golden memory shards swirl around two outstretched hands, obsidian armor dissolving into warm starlight that drifts toward the cosmos",
    },
    {
        "number": 23,
        "id": "ch-23",
        "title": "Beyond the Fractured Horizon",
        "subtitle": "Season 2 Finale • Dawn of the Second Age",
        "factionFocus": "nexus",
        "builtInOstId": "ost-finale",
        "featuredCards": ["Astral Convergence", "Emberwing Courier", "Nexus Weaver", "The Nightfall King", "Reality Fracture"],
        "scenes": [
            "Breathtaking sunrise wide splash: the four healed floating continents orbiting a radiant golden Grand Nexus Spire under a clear sky",
            "The Convergence Citadel permanently stabilized into the shining Spire connecting all four realms by glowing sky-bridges",
            "In the restored Sunken Sunforge: Ignis hammering bright starlight-steel alongside young Solari and Terra apprentices",
            "Across the Verdant Fault: Gaia's golden blossoms covering the healed canyons as Forest Warden watches saplings bloom",
            "In the Graveglass Ossuary: The Nightfall King sitting quietly on a rebuilt obsidian throne as a reluctant warden of the shadows",
            "Graveglass Oracle placing an unbroken clear mirror beside the throne—reflecting dawn instead of eclipse",
            "In the rebuilt Chronos Ring: Nexus Weaver unveiling a monument to Archon Kaelen beneath a calm cyan astrolabe",
            "Chronomancer Sage and Astral Cartographer charting the newly revealed silver-and-crimson outer star-ring inside the Flowbook",
            "At Sanctuary Haven Courtyard: citizens from all four factions trading, laughing, and celebrating the Dawn of the Second Age",
            "Solari Vanguard and Dawnblade Templar raising a toast beside Forest Warden and Umbral Assassin",
            "Wide architectural reveal: Nexus Weaver opening the gleaming Grand Tournament Colosseum beneath the Nexus Spire",
            "Inside the Colosseum: holograms of all 322 Awakening cards glowing as duelists train to prepare for the outer void",
            "Emberwing Courier standing alone on the highest golden launch-pier of Haloed Bastion, wind whipping his crimson cloak",
            "Solari Vanguard, Graveglass Oracle, and Nexus Weaver walking up behind him with packed expedition satchels",
            "Close-up of Emberwing Courier's ember-feathered gryphon spreading blazing wings wider than ever before",
            "Emberwing Courier gripping a glowing golden First Edition signet and looking out toward the uncharted outer cloud-wall",
            "Dramatic launch panel: Emberwing Courier vaulting into the sunrise sky, leaving a blazing comet-trail of gold sparks",
            "Passing through the shimmering outer sky-mirror where the familiar four continents recede behind them",
            "First breathtaking glimpse of the uncharted silver-and-crimson sky-rings of Set 2: The Fractured Horizon",
            "Final Season 2 splash page: Emberwing Courier soaring fearlessly into the vast cosmic horizon as a mysterious new silhouette watches from a floating silver citadel",
        ],
        "flow_video_prompt": "Breathtaking sunrise anime finale shot pulling back as Emberwing Courier flies out of the golden Nexus clouds into a vast uncharted cosmic horizon filled with mysterious shimmering sky-islands",
    },
]


def export_flow_prompts(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "season2_flow_manifest.json"
    manifest_path.write_text(json.dumps(SEASON_2_CHAPTERS, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Google Flow Prompt Pack — GlimmerFall Manga Season 2 (Chapters 11–23 · 20 Pages/Chapter · 260 Pages Total)",
        "",
        "Paste these prompts directly into **Google Flow** (`labs.google/flow`) using **Imagen 3** (`9:16` upright still manga pages, `001.jpg`–`020.jpg` per chapter) and **Veo** (`16:9` animated motion panels).",
        "",
    ]
    for ch in SEASON_2_CHAPTERS:
        md_lines.append(f"## Chapter {ch['number']}: {ch['title']} (`{ch['id']}` — 20 Pages)")
        md_lines.append(f"*{ch['subtitle']}* — Faction Focus: `{ch['factionFocus']}`")
        md_lines.append("")
        md_lines.append("### Upright Manga Pages (`001.jpg` – `020.jpg`, 9:16)")
        for idx, scene in enumerate(ch["scenes"], start=1):
            md_lines.append(f"- **Page {idx:03d}:** `{scene}, {STYLE_LOCK}`")
        md_lines.append("")
        md_lines.append("### Google Flow Veo Motion Clip (16:9, 8s)")
        md_lines.append(f"- **Veo Prompt:** `{ch['flow_video_prompt']}`")
        md_lines.append("")

    pack_path = out_dir / "GOOGLE_FLOW_PROMPTS_CH11_23.md"
    pack_path.write_text("\n".join(md_lines), encoding="utf-8")
    total_pages = sum(len(c["scenes"]) for c in SEASON_2_CHAPTERS)
    print(f"Exported Google Flow manifest -> {manifest_path} ({len(SEASON_2_CHAPTERS)} chapters, {total_pages} pages)")
    print(f"Exported Google Flow prompt pack -> {pack_path}")


def generate_imagen_page(api_key: str, prompt: str, aspect_ratio: str = "9:16") -> bytes:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1, "aspectRatio": aspect_ratio, "outputMimeType": "image/jpeg"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    b64 = data["predictions"][0]["bytesBase64Encoded"]
    return base64.b64decode(b64)


def upload_to_blob(blob_token: str, pathname: str, img_bytes: bytes) -> str:
    url = f"https://blob.vercel-storage.com/{pathname}"
    req = urllib.request.Request(
        url,
        data=img_bytes,
        headers={
            "Authorization": f"Bearer {blob_token}",
            "x-api-version": "7",
            "x-add-random-suffix": "0",
            "x-content-type": "image/jpeg",
            "User-Agent": "vercel-blob-sdk/0.27.1",
        },
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["url"]


def main() -> int:
    parser = argparse.ArgumentParser(description="GlimmerFall Manga Season 2 (20 pages/chapter) Google Flow & Imagen 3 Generator")
    parser.add_argument("--export-flow-prompts", action="store_true", help="Export Google Flow prompt sheets & JSON manifest")
    parser.add_argument("--generate-api", action="store_true", help="Generate still manga pages via Google Imagen 3 API")
    parser.add_argument("--chapter", type=int, help="Chapter number (11–23) to generate")
    parser.add_argument("--pages", type=int, default=20, help="Number of pages per chapter to generate (default: 20)")
    parser.add_argument("--upload", action="store_true", help="Upload generated pages to Vercel Blob (requires BLOB_READ_WRITE_TOKEN)")
    parser.add_argument("--out-dir", type=Path, default=Path("/tmp/glimmerfall_manga_s2"), help="Output directory (defaults to /tmp)")
    args = parser.parse_args()

    if args.export_flow_prompts or not args.generate_api:
        export_flow_prompts(Path("launch_kit/manga_season2_flow"))

    if args.generate_api:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            print("ERROR: Set GEMINI_API_KEY (from Google AI Studio) before running --generate-api.", file=sys.stderr)
            return 1
        blob_token = os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip()
        if args.upload and not blob_token:
            print("ERROR: Set BLOB_READ_WRITE_TOKEN to upload pages to Vercel Blob.", file=sys.stderr)
            return 1

        targets = [c for c in SEASON_2_CHAPTERS if args.chapter is None or c["number"] == args.chapter]
        if not targets:
            print(f"ERROR: Chapter {args.chapter} not found (valid: 11–23).", file=sys.stderr)
            return 1

        for ch in targets:
            ch_dir = args.out_dir / ch["id"]
            ch_dir.mkdir(parents=True, exist_ok=True)
            scenes = ch["scenes"][: args.pages]
            for idx, scene in enumerate(scenes, start=1):
                prompt = f"{scene}, {STYLE_LOCK}"
                print(f"[{ch['id']}] Generating page {idx:03d}/{len(scenes):03d} via Imagen 3...")
                try:
                    jpg_bytes = generate_imagen_page(api_key, prompt)
                except urllib.error.HTTPError as exc:
                    print(f"  HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}", file=sys.stderr)
                    return 1
                out_file = ch_dir / f"{idx:03d}.jpg"
                out_file.write_bytes(jpg_bytes)
                print(f"  Saved {out_file} ({len(jpg_bytes):,} bytes)")
                if args.upload:
                    blob_url = upload_to_blob(blob_token, f"manga/{ch['id']}/{idx:03d}.jpg", jpg_bytes)
                    print(f"  Uploaded -> {blob_url}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
