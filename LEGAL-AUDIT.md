# LEGAL AUDIT — Pre-Publication Review, 2026-12-09

Audit of the complete publish tree (32 games, 3 lobbies, 4 hubs, the
client bus/gamepad/wiring scripts, and the server source published for
reference) performed before this repository went public. Ordered by
James Cochrum: "make sure all the fucking legal paperwork is done" and
"don't miss shit nothing."

## Asset and library audit — what is actually in the files

| # | Item | Where | Form found | License / status |
|---|------|-------|-----------|------------------|
| 1 | All 32 games, 3 lobbies, 4 hubs, `sovereign-arcade-bus.js`, `sovereign-gamepad.js`, `sovereign-wiring.js`, `thefiltylumexbot-webhook-v3.js` | whole tree | Original self-contained HTML/CSS/JS, written for this arcade | Project terms (`LICENSE`); house rule R-001 |
| 2 | Embedded media | whole tree | **None.** Zero `data:` URIs, zero image files, zero audio files. All art is procedural Canvas/CSS/SVG; all sound is Web Audio synthesis (35 files use `AudioContext`) | Nothing to license |
| 3 | Google Fonts | 39 files link the Google Fonts CSS API | Runtime CDN link only; font files **not** redistributed | Archivo, EB Garamond, Geist Mono, Inter, JetBrains Mono, Josefin Sans, Literata, Lora, Nunito Sans, Plus Jakarta Sans, Press Start 2P, Sora, Space Grotesk, Space Mono, Work Sans — all SIL Open Font License 1.1 |
| 4 | Lucide icons `lucide@1.43.0` | 11 files (slots, blackjack, fighter-1v1, pixel-kingdom-1, all 3 lobbies, all 4 hubs) | Runtime CDN script (unpkg); **not** copied into the repo | ISC License |
| 5 | Chart.js `chart.js@4.5.1` | `hubs/manager-brain-hub.html` only | Runtime CDN script (jsDelivr); **not** copied into the repo | MIT License |
| 6 | Freedoom Project | `games/freedoom-retro-shooter.html` | **Inspiration only.** The game ("AGM Sector: Breach") is original procedural code; no Freedoom assets, WADs, levels, sounds, or code present. In-file attribution already present in the page | Freedoom material is BSD 3-Clause (verified against the project's COPYING / DoomWiki, 2026-12-09); attribution carried in `NOTICE.md` |
| 7 | LittleJS, YokosukaJS, NetplayJS | named in copy in `lobbies/lobby-full-multiplayer-fighter-edition.html` and `hubs/manager-brain-hub.html` | **Names only** — described as design blueprints. Verified: the only external scripts in the entire tree are Lucide and Chart.js; no engine code from these projects is present | No material included; nothing to license. Noted in `NOTICE.md` |
| 8 | Kenney assets | — | **None found anywhere in the tree** (searched by name and by asset reference) | Not present |
| 9 | Server source | `backend/thefiltylumexbot-webhook-v3.js` | Original zero-dependency Node.js. References the Telegram Bot API and the Groq API by endpoint only; all credentials are read from environment variables | No credential values exist in the tree (see secret scan) |
| 10 | Telegram links | lobby pages | `t.me` links to the house bot | Nominative use |

## D&D product-identity scan

Method: case-insensitive full-tree search of every published file for
Wizards of the Coast product identity — named settings (Forgotten
Realms, Eberron, Ravenloft, Dragonlance, Greyhawk, Dark Sun,
Spelljammer, Planescape, Faerûn, the Sword Coast, Waterdeep, Baldur's
Gate, Neverwinter, Icewind Dale, the Underdark), named characters
(Strahd, Drizzt, Elminster, Vecna, Acererak, Lolth, Tiamat, Khelben),
product-identity monsters (beholder, mind flayer / illithid, githyanki,
githzerai, yuan-ti, displacer beast, slaad, umber hulk, carrion
crawler, kuo-toa, myconid, flumph, modron, baatezu, tanar'ri, grell,
hook horror, grimlock, neogi, elder brain, eye tyrant, death tyrant,
gauth), and named-spell authors (Mordenkainen, Bigby, Tasha, Melf,
Otiluke, Leomund, Tenser, Evard, Nystul, Drawmij).

**Result: ZERO product-identity hits.** (The only substring matches
were code identifiers such as `dRow` / `midRow` in card-rendering
code — not the word "drow", which does not appear.)

What the D&D files actually contain:

- Rules grounding stated in-file as SRD 5.1 + SRD 5.2.1 (CC-BY-4.0),
  with attribution blocks already present in
  `hubs/sovereign-hearth.html` ("CC-BY-4.0 SRD Attribution"),
  `lobbies/multi-room-directory-campaign-configurator.html`
  ("Sources & Legal Attribution"), and
  `lobbies/lobby-full-multiplayer-fighter-edition.html` (footer).
- All campaign content is original to the project (Skyshard Salvagers
  and the other presets are original worlds; the configurator states
  "zero copyrighted settings" in its own copy).

Borderline note, recorded for completeness: the word **"artificer"**
appears in two campaign-preset descriptions in the Multi-Room
Directory ("gunslinger/artificer SRD reflavors") as a flavor label.
The Artificer class is not part of SRD 5.1/5.2.1 — but no class text,
mechanics, or any protected expression is reproduced; the single word
appears as a descriptive label in original campaign copy. Disposition:
flagged here, no file change, no exclusion.

**Disposition for the whole D&D wing: nothing excluded, nothing
renamed — there was nothing to exclude.**

## Descriptive style references (non-D&D)

Honest inspiration credits and genre descriptors found in copy. No
assets, code, art, or titles were taken; no shipped game carries a
third-party name. Left as-is and recorded here:

- `games/combo-breaker-fighter.html` — in-page credit: mechanics
  inspired by Killer Instinct's Opener / Auto-Double / Linker / Ender
  system.
- `games/weapon-duel-fighter.html` — in-page credit: mechanical
  inspiration from Soulcalibur (8-Way Run, Guard Impact, Ring-Out) and
  Virtua Fighter.
- `games/star-dive.html` — code comment: "Classic Galaga-style 5-row
  formation."
- `lobbies/lobby-full-multiplayer-fighter-edition.html` — catalog
  labels for classic cabinet genres ("Vector Asteroids", "Neon
  Centipede Split") in the lineup data.
- `hubs/manager-brain-hub.html` — catalog genre descriptors
  ("Zelda-Style", "Mega Man 2-Style", "Metroid-Style",
  "Castlevania III-Style", "Dragon Quest-Style") on placeholder
  lineup entries for games **not** included in this publication, and a
  "Doom-engine" descriptive phrase in one catalog description. The
  published FPS itself is titled "AGM Sector: Breach" and uses no id
  Software marks in its own content.

## Secret scan

Full-tree scan for Telegram bot-token patterns
(`[0-9]{8,10}:…`), Groq/OpenAI-style key patterns (`gsk_…`, `sk-…`),
and hardcoded `BOT_TOKEN` / `API_KEY` assignments with values.

**Result: CLEAN — no credential values anywhere in the publish tree.**
The server source reads `BOT_TOKEN`, `GROQ_API_KEY`, `WEBHOOK_SECRET`,
`OWNER_CHAT_ID`, `PORT`, `ARCADE_URL`, `LOBBY_URL`, and `LEDGER_FILE`
from the environment only. Also verified absent from the publish tree:
the live ledger (`sovereign-ledger.json`), the Python bot, watchdog
files and logs, the redundancy store, test files, and this workspace's
recovery/extraction material.

## Path repair in the published copies

The recovered pages referenced the client scripts by absolute path
(`/backend/…`), which only resolves at a domain root. In the published
copies only, those references were mechanically rewritten to relative
paths (`../backend/…`, and `backend/…` in the root `index.html`) so the
floor works from any subpath, including a GitHub Pages project site.
No other content was altered, apart from the "Legal & Credits" footer
added to the Mini App Lobby (root `index.html` and
`lobbies/mini-app-lobby.html`).
