# GlimmerFall — Official Discord Server Blueprint & Founding Collector Architecture

**Language:** English Only  
**Server Name:** `GlimmerFall Official Nexus`  
**Primary Destinations:** `https://www.glimmerfalltcg.com` · `https://www.glimmerfall.online` · `https://www.manga.glimmerfall.online` · `https://www.idle.glimmerfall.online` · `https://www.crypts.glimmerfall.online` · `https://www.jrpg.glimmerfall.online`

---

## 1. Server Architecture: Categories & Channels

All channels follow GlimmerFall's clean dark aesthetic, tight anti-spam slowmodes, and clear routing between casual players, competitive TCG brewers, physical collectors, and 6-world Nexus explorers.

### Category 1: `WELCOME & NEXUS GATE`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#welcome-and-rules` | Read-Only Text | `@everyone` (View) | No messages · Reaction/Onboarding buttons | Server rules, English-only communication standard, anti-scam notice, and official 6-domain link directory. |
| `#announcements` | Announcement | `@everyone` (View) | Auto-thread disabled (clean feed) | Major releases, balance patches, 300-box waitlist milestones, and Season 1 tournament calls. |
| `#patch-and-card-updates` | Announcement | `@everyone` (View) | Public threads allowed (`15s` slowmode) | AWK errata, simulator balance reports, Arena updates, and Nexus SSO quest drops. |
| `#choose-your-faction` | Onboarding / Button UI | `@everyone` | Bot-driven role selector | Self-assign faction role (`Solari`, `Umbri`, `Terra`, `Aether`), Ping preferences (`Tournaments`, `Waitlist`, `Nexus Quests`), and region tag. |
| `#founding-claim` | Verification Portal | `@everyone` | Ticket/Bot modal (`60s` slowmode) | Automated & mod-assisted verification for **Founding Collector** tiers (Waitlist, `/redeem`, Kickstarter, Champions). |

### Category 2: `FOUNDING COLLECTORS` *(Role-Gated)*
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#founders-lounge` | Text | Any Founding Collector tier | `5s` slowmode · Threads enabled | Private hangout for physical box owners, waitlist backers, Kickstarter supporters, and early champions. |
| `#founders-sneak-peeks` | Announcement / Read-Only | Box Founder, Kickstarter, Champion | Threads enabled (`10s` slowmode) | Early card art previews, tuck-box print proofs, and Season 2 lore/mechanics teasers before public X drops. |
| `#founders-feedback-council` | Forum | All Founding Collector tiers | 1 post / 10m per user | Structured product feedback on physical print quality, card balance, and cross-world Glimmer Pass perks. |

### Category 3: `THE TCG ARENA`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#arena-general` | Text | `@Verified Summoner` | `5s` slowmode | General TCG chat (`www.glimmerfalltcg.com/play`), match stories, and daily quest chat. |
| `#deck-codes` | Forum | `@Verified Summoner` | Tags: `[Solari]`, `[Umbri]`, `[Terra]`, `[Aether]`, `[Budget]`, `[Competitive]` | Share 1-click Base64 deck codes and `www.glimmerfalltcg.com/decks?code=...` import URLs. |
| `#deck-tech` | Text | `@Verified Summoner` | `10s` slowmode · Auto-thread on deck links | Deep-dive card tuning, mana-curve (`1–12` Energy Resonance) reviews, and mulligan theory. |
| `#booster-pulls` | Media Text | `@Verified Summoner` | `15s` slowmode · Images/GIFs allowed | Screenshots of digital `/booster` openings, Founders Foil pulls, and holographic reveals. |
| `#rules-and-rulings` | Forum | `@Verified Summoner` | Tags: `[Keywords]`, `[Timing/Flash]`, `[Void]`, `[Bug Report]` | Edge-case keyword rulings (`Guard`, `Evasive`, `Stealth`, `Echo`, `Overwhelm`, `Lethal`). |
| `#arena-puzzles` | Text | `@Verified Summoner` | `10s` slowmode · Spoiler tags enforced | Weekly Lethal puzzles and turn-sequencing challenges. |
| `#lfg-casual-arena` | Text | `@Verified Summoner` | `15s` slowmode | Matchmaking room codes for casual best-of-1 and best-of-3 Arena playtests. |

### Category 4: `FACTIONS OF THE AWAKENING`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#solari-sunspire` | Text | `@Verified Summoner` (highlighted for `@Solari`) | `5s` slowmode | *Solar Singularity* aggro tuning, *Emberwing Courier* & *Blazing Seraph* lines. |
| `#umbri-graveglass` | Text | `@Verified Summoner` (highlighted for `@Umbri`) | `5s` slowmode | *The Graveglass Veil* Void recursion, *Void Stalker* & *The Nightfall King* tech. |
| `#terra-worldsoul` | Text | `@Verified Summoner` (highlighted for `@Terra`) | `5s` slowmode | *Gaia's Loop* Resonance ramp, *Primordial Growth* & *Gaia, The World-Soul* builds. |
| `#aether-continuum` | Text | `@Verified Summoner` (highlighted for `@Aether`) | `5s` slowmode | *Fractured Continuum* Flash control, *Reality Fracture* & *The Infinite Loop* combos. |

### Category 5: `THE 6-WORLD NEXUS`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#nexus-crossworld` | Text | `@Verified Summoner` | `5s` slowmode | Glimmer Pass SSO help (`www.glimmerfall.online`), cross-world quest coordination, and reward unlocks. |
| `#mmorpg-nexus` | Text | `@Verified Summoner` | `5s` slowmode | `www.glimmerfall.online` — 24 World Atlas zones, Mythic Keystone Crypts, and 3v3 Outpost Sieges. |
| `#lore-and-manga` | Text | `@Verified Summoner` | `10s` slowmode · Spoiler threads | `www.manga.glimmerfall.online` — Season 1 Manga (Ch.01–10) discussion, OST reactions, and *Solari Card Sleeve* unlock help. |
| `#idle-and-jrpg` | Text | `@Verified Summoner` | `5s` slowmode | `www.idle.glimmerfall.online` (Lv.99 squads) & `www.jrpg.glimmerfall.online` (CTB 10-chapter campaign & 322 card sockets). |
| `#crypts-roguelike` | Text | `@Verified Summoner` | `5s` slowmode | `www.crypts.glimmerfall.online` — Twin-stick builds, Floor 3 clear runs (`+500 Glimmer` quest), and speedrun times. |

### Category 6: `TOURNAMENTS & COMPETITIVE`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#tournament-feed` | Read-Only Webhook | `@Verified Summoner` | Automated webhook posts only | Live feed from `www.glimmerfalltcg.com/tournaments`: new events, bracket starts, match results, and champions. |
| `#tournaments-chat` | Text | `@Verified Summoner` | `5s` slowmode | Check-ins, round pairings chatter, and competitor questions during live cups. |
| `#meta-and-balance` | Text | `@Verified Summoner` | `15s` slowmode | 6,000-match simulator breakdowns, faction win-rate discussion, and tournament Top-8 meta reports. |
| `#hall-of-fame` | Read-Only Archive | `@everyone` (View) | Locked archive | Permanent record of Founding Collector Open champions, winning 1-click deck codes, and seasonal rank leaders. |
| `Arena Stage` | Stage Voice | `@Verified Summoner` | Moderated speakers + Raise Hand | Live tournament finals casting, Developer Meta AMAs, and Launch Townhalls. |
| `Match Voice 1–4` | Voice (Max 6 each) | `@Verified Summoner` | Text-in-voice enabled | Co-op testing, streamed Arena bo3 sets, and 3v3 MMORPG Outpost Siege parties. |

### Category 7: `PHYSICAL RELEASES & LGS`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#waitlist-updates` | Read-Only / Ping | `@Verified Summoner` | `30s` slowmode for replies | Live 300-Box Collector Waitlist allocation status (`www.glimmerfalltcg.com/shop`) and print-run milestones. |
| `#redeem-showcase` | Media Text | `@Verified Summoner` | `15s` slowmode | Physical-to-digital `/redeem` showcase (`GF-AWK-`, `GF-STR-`, `GF-FND-` pulls, Founder Badges, physical tuck-box photos). |
| `#lgs-store-finder` | Forum | `@Verified Summoner` | Tags: `[North America]`, `[Europe / Nordics]`, `[UK]`, `[APAC]`, `[Nominate LGS]` | Player nominations for local game stores and official Sanctioned Store locator (`www.glimmerfalltcg.com/stores`). |

### Category 8: `CREATORS & COMMUNITY`
| Channel | Type | Access | Slowmode / Thread Settings | Purpose |
|---|---|---|---|---|
| `#creator-hub` | Text | `@Creator Partner` + Applicants | `15s` slowmode | Press Kit (`www.glimmerfalltcg.com/media-kit`), thumbnail assets, TikTok/Shorts collab hooks, and creator announcements. |
| `#clip-submissions` | Media Text | `@Verified Summoner` | `60s` slowmode | Submit raw Arena/Crypts/pack-opening clips to be featured in official weekly TikTok & YouTube Shorts recaps. |
| `#community-spotlight` | Read-Only | `@everyone` (View) | Curated highlights | Weekly showcase of top community brews, fan art, and clip winners. |

### Category 9: `STAFF & MODERATION` *(Private)*
| Channel | Type | Access | Purpose |
|---|---|---|---|
| `#mod-queue` | Private Text | `@Moderator`, `@Admin` | Automod alerts, flagged messages, and spam quarantine logs. |
| `#founding-verification-logs` | Private Text | `@Moderator`, `@Admin` | Audit trail of every Founding Collector verification (waitlist email hash, `/redeem` badge check, Kickstarter tier, or Tournament ID). |
| `#webhook-health` | Private Text | `@Admin` | Delivery status for `/tournaments`, `/redeem`, and weekly telemetry digest webhooks. |

---

## 2. Automated Onboarding & Verification Flow

### Step 1: Discord Native Onboarding (Zero Friction, < 30 Seconds)
1. Member joins `GlimmerFall Official Nexus` and completes Discord's **Rules Screening** (acknowledging English-only chat, zero phishing/scam links, and fair play).
2. Automated Onboarding asks 3 quick questions:
   - **Q1 — Which Faction Calls You?** -> Assigns `@Solari`, `@Umbri`, `@Terra`, or `@Aether` (purely cosmetic + faction channel highlight).
   - **Q2 — What Do You Play?** -> Multi-select: `TCG Arena`, `2D MMORPG`, `Season 1 Manga`, `Idle / Crypts / JRPG`, `Physical Collector`.
   - **Q3 — Opt-In Pings:** `Tournaments`, `300-Box Waitlist`, `Cross-World Quests`.
3. Completing onboarding automatically grants `@Verified Summoner` and unlocks Categories 3–8.

### Step 2: Founding Collector Verification Flow (`#founding-claim`)
1. User clicks **"Claim Founding Collector Role"** inside `#founding-claim`.
2. Bot opens an ephemeral verification modal asking the user to select their **Eligibility Path**:
   - **Path A — 300-Box Collector Waitlist:** Enter the email used on `www.glimmerfalltcg.com/shop` (bot checks backend waitlist verification hash via one-time OTP email or admin verification queue).
   - **Path B — Physical `/redeem` Holder (`GF-FND-`, `GF-STR-`, `GF-AWK-`):** Enter Glimmer Pass Handle + screenshot/API lookup confirming the account holds a verified **Box Founder Badge** (`GF-FND-`) or **First Edition Founder Badge** (`GF-STR-` / `GF-AWK-`) on `www.glimmerfalltcg.com/redeem`.
   - **Path C — Kickstarter Backer:** Submit backer tier email / backer ID once Kickstarter campaign is live (matched against backer export).
   - **Path D — Tournament Champion:** Automatically granted when a verified user wins or places Top 8 in a sanctioned cup on `www.glimmerfalltcg.com/tournaments`.
3. On approval, bot assigns the corresponding **Founding Collector** role, logs an immutable record in `#founding-verification-logs`, and posts a celebratory welcome card in `#founders-lounge`.

---

## 3. Bot & Webhook Integrations

| Integration | Target Channel(s) | Trigger / Data Source | Behavior |
|---|---|---|---|
| **Tournament Live Webhook** | `#tournament-feed` | `www.glimmerfalltcg.com/tournaments` events | Posts rich embeds when a tournament opens, Round 1 starts, matches finish, and final Top-4 standings + winning Base64 deck codes lock. |
| **Redeem & Founder Milestone Feed** | `#redeem-showcase` | `www.glimmerfalltcg.com/redeem` milestones | Announces anonymized/opt-in milestones (e.g., *"Summoner @Nova just redeemed a Founder Collector Box (`GF-FND-`) and unlocked the Box Founder Badge!"*). |
| **Weekly Meta & Balance Digest** | `#meta-and-balance` | Unified Telemetry & 6,000-Match Simulator | Weekly Monday `16:00 UTC` embed: Top 4 Archetype Win Rates, First-vs-Second Player Parity %, Top Copied Deck Codes, and 300-Box Waitlist Progress (`X / 300`). |
| **`/glimmer` & `/deck` Slash Commands** | Any TCG / Nexus channel | Glimmer Pass SSO (`www.glimmerfall.online`) | `/glimmer` displays linked Glimmer Pass balance, pending cross-world quests, and rank; `/deck <code>` decodes a Base64 deck code into a clean 40-card Discord embed. |
| **300-Box Waitlist Tracker** | `#waitlist-updates` | `www.glimmerfalltcg.com/shop` waitlist counter | Posts milestone alerts at `50`, `100`, `150`, `200`, `250`, `275`, and `300 / 300` boxes reserved. |

---

## 4. Founding Collector Role Tier System

The **Founding Collector** program rewards early physical supporters, Kickstarter backers, waitlist pioneers, and inaugural competitive champions. Role colors match GlimmerFall's canonical palette.

### Role Hierarchy & Color Hexes (Top to Bottom)

| Tier Priority | Role Name | Hex Color | Theme Match | Hoisted? | How Earned |
|---|---|---|---|---|---|
| `1` (Highest) | **Apex Founder** | `#E040FB` | Founders Foil Holo | Yes | Holds **both** a verified Collector Box (`/redeem` `GF-FND-` or Kickstarter Box Tier) **and** either 300-Box Waitlist or Top-8 Tournament finish. |
| `2` | **Founding Champion** | `#00BFFF` | Aether Cyan | Yes | Winner or Top-4 finisher in an official Season 1 cup on `www.glimmerfalltcg.com/tournaments` (e.g., *Founding Collector Open*). |
| `3` | **Box Founder** | `#F2A900` | Solari Gold | Yes | Redeemed a physical **Founder Collector Box** (`GF-FND-XXXX-XXXX` -> +15 digital packs, +1,500 Glimmer, Box Founder Badge) OR backed a Kickstarter Box+ tier. |
| `4` | **First Edition Founder** | `#9B30FF` | Umbri Violet | Yes | Redeemed a physical **Starter Deck** (`GF-STR-`) or **Awakening Booster Pack** (`GF-AWK-`) at `/redeem`, OR backed Kickstarter Starter+ tier. |
| `5` | **Waitlist Vanguard** | `#22E07B` | Terra Emerald | Yes | Joined and verified on the **First Edition 300-Box Collector Waitlist** (`www.glimmerfalltcg.com/shop`) before the 300-box cap closes. |
| `6` | **Creator Partner** | `#FFD700` | Radiant Gold | No | Approved TikTok / YouTube / Twitch / Press creators producing English GlimmerFall coverage. |
| `7` | **Faction Allegiance** (`@Solari`, `@Umbri`, `@Terra`, `@Aether`) | `#F2A900` / `#9B30FF` / `#22E07B` / `#00BFFF` | Faction Palette | No | Self-assigned in `#choose-your-faction`. |
| `8` | **Verified Summoner** | `#9BA1A6` | Obsidian Silver | No | Completed Discord Onboarding. |

### Permissions Matrix

| Permission / Perk | `@Verified Summoner` | `@Waitlist Vanguard` | `@First Edition Founder` | `@Box Founder` / `@Founding Champion` | `@Apex Founder` |
|---|---|---|---|---|---|
| Public TCG, Faction & 6-World Channels | Yes | Yes | Yes | Yes | Yes |
| `#founders-lounge` & `#founders-feedback-council` | No | Yes | Yes | Yes | Yes |
| `#founders-sneak-peeks` (Art & Set 2 Previews) | No | No | Read-Only | Full Access + Threads | Full Access + Threads |
| External Stickers / Custom Soundboard / Embed Links | Embed Links Only | Yes | Yes | Yes | Yes |
| Priority Tournament Waitlist / Tiebreaker Seeding | No | No | Yes | Yes | Yes |
| Quarterly Dev Roundtable Voice (`Stage` Speaker Queue) | Listener | Listener | Listener | Priority Q&A | Priority Q&A + Poll Vote |
| Physical-to-Digital Verification Flair (`[FND]` / Crest) | No | Waitlist Crest | First Edition Crest | Box / Champion Crest | Apex Holo Crest |

### Exclusive Perks Summary
1. **Permanent Legacy Status:** Founding Collector roles are **never sold** and **never re-issued** after the First Edition (*The Awakening*) launch window closes.
2. **Pre-Allocation Priority:** `@Waitlist Vanguard` and `@Box Founder` receive 24-hour early checkout links when the 300-box physical allocation and Kickstarter Early Bird tiers open.
3. **Closed Playtest Access:** `@Box Founder`, `@Founding Champion`, and `@Apex Founder` get first-wave invites to pre-release balance tests before Set 2 cards hit the 322+ card Oracle.
4. **Hall of Fame Immortality:** `@Founding Champion` winners have their Glimmer Pass handle and winning Base64 deck code permanently archived in `#hall-of-fame`.

---

## 5. Moderation, Anti-Scam & Escalation Rules

### Core Server Rules (`#welcome-and-rules`)
1. **Strict English-Only:** All public channels, forum posts, and voice stages operate strictly in English so moderation and tournament rulings remain transparent.
2. **Zero Unsolicited DMs / Fake Mint Scams:** GlimmerFall staff will **never** DM you asking for passwords, payment info, or "mint" links. All purchases happen strictly on `www.glimmerfalltcg.com/shop` or sanctioned retail partners listed on `/stores`.
3. **Single-Use `/redeem` Integrity:** Buying, selling, or phishing for unredeemed `GF-AWK-`, `GF-STR-`, or `GF-FND-` codes in Discord channels results in an immediate ban.
4. **Constructive Meta Debate:** Critique cards, archetypes, and balance data freely—never attack fellow players, LGS owners, or creators.
5. **Approved Links Only:** Only official GlimmerFall public domains (`www.glimmerfalltcg.com`, `www.glimmerfall.online`, `www.manga.glimmerfall.online`, `www.idle.glimmerfall.online`, `www.crypts.glimmerfall.online`, `www.jrpg.glimmerfall.online`) and verified creator video links are permitted without mod approval.

### Automated Guardrails (AutoMod)
- **Link Filter:** Blocks unapproved URLs, Discord invite spam, and common phishing domains.
- **Code/Pattern Guard:** Flags messages matching `GF-(AWK|STR|FND)-[A-Z0-9]{4}` outside `#founding-claim` to prevent accidental public leakage of unredeemed user QR codes!
- **Rate Limit:** 5+ messages in 5 seconds triggers a 60-second automatic timeout + alert in `#mod-queue`.

### 4-Tier Escalation Matrix
| Level | Trigger Example | Action | Logged In |
|---|---|---|---|
| **Tier 1 — Nudge** | Wrong channel, missing spoiler tag, minor off-topic | Friendly mod reply + message move/delete | No strike |
| **Tier 2 — Formal Warning** | Repeated spam, heated personal insult, non-English bypass after reminder | Official bot DM warning + `1-hour` timeout | `#mod-queue` |
| **Tier 3 — Suspension** | Harassment, tournament match-fixing attempt, repeat Tier 2 within 30 days | `7-day` timeout + temporary removal from tournament queue | `#mod-queue` |
| **Tier 4 — Permanent Ban** | Phishing/scam DMs, selling/stealing `/redeem` codes, hate speech, ban evasion | Immediate ban + purge last 24h messages + revoke tournament eligibility | `#mod-queue` + Admin review |
