# FIX LOG — 2026-12-09: The front door now shows the real floor

## What was wrong

The published root `index.html` (the Mini App Lobby the Telegram "Arcade"
button opens) contained **zero links into `games/`**. Its Casino, D&D and
Arcade wings were one embedded demo app: a toy slots/blackjack/video-poker
simulator, a demo character-sheet/dice/DM tavern, and two toy cabinets
("Grid Runner" snake and "Star-Core Catch"). The 32 real games sat in
`games/` on the same site, unreachable from the front door.
`lobbies/lobby-full-multiplayer-fighter-edition.html` had the same defect
(names of real game kinds in copy, no links to any game file).

## What changed (publish `index.html` + `lobbies/mini-app-lobby.html`)

- **Casino wing** is now a directory of the 3 real casino cabinets, each a
  working link: Sovereign Slots, Royal 777, House Blackjack.
- **D&D wing** is now two real doors: The Sovereign Hearth
  (`hubs/sovereign-hearth.html`) and the Multi-Room Directory & Campaign
  Configurator (`lobbies/multi-room-directory-campaign-configurator.html`),
  with a note that table play runs through @ThefiltylumexBot in group threads.
- **Arcade wing** is now the full directory of the remaining 29 games,
  grouped **Multiplayer & Fighting** (11) and **Solo Cabinets** (18), every
  tile a working relative link into `games/`, plus a "More Doors in the
  House" row: Creator Library, Controller Hub & Remapper, Live Manager
  Brain Hub. With the Casino wing, all **32 games** are listed exactly once.
- **Removed from the shelf** (James's rule: the shelf lists his real
  cabinets only): Grid Runner (Snake), Star-Core Catch, the embedded slots /
  blackjack / **video poker** simulators (video poker was never a real
  cabinet), the demo character sheet / dice roller / AI-DM tavern demo, and
  all of their JavaScript (~31K chars per file), including the demo keyboard
  hook. The lobby wing cards no longer advertise the demos ("Neon Reels, 21
  & Video Poker" → "Sovereign Slots, Royal 777 & Blackjack"; "Grid Runner &
  Star-Core Dodge" → "All 32 Cabinets, One Floor").
- **Kept intact:** Telegram Mini App shell, wing navigation, chip HUD,
  leaderboard, gatekeeper panel, Manager Brain / ledger / ethos rail,
  bus + gamepad + wiring script tags, and the Legal & Credits footer.
- One repair in kept code: the lobby's `/roll` bot-command tester called the
  removed demo `rollDice()`; it now rolls a d20 inline and reports it in the
  bot feed, noting the official dice record lives with the bot.

## Mirror

The identical catalog fix was applied to the source tree
(`~/workspace/sovereign-arcade/lobbies/mini-app-lobby.html`, with `../`
link prefixes) so the next publish does not regress; noted in the source
tree's `WIRING-LOG.md`.

## Verification

- Every edited file's inline script passes `node --check`.
- Each lobby file links all 32 `games/*.html` files exactly once, all 4 hub
  files, and the Multi-Room Directory; zero references to removed demo
  functions remain.
- Live-site verification (every game URL fetched, status + title checked)
  is recorded in the fix report that accompanies this log.

---

# 2026-12-09 (later): All lobbies live at once — the Full lobby built up, and a lobby chooser

James's ruling: if each lobby build is a problem, build each one up and keep
them ALL live at the same time — the player just chooses which lobby to walk
into.

## What was wrong

`lobbies/lobby-full-multiplayer-fighter-edition.html` had the same defect as
the old front door, worse: its Solo wing catalogued 14 invented cabinets
(a "Sovereign Fortune" 5-reel slot, a blackjack table, a **poker** table —
poker was never a real cabinet — a D&D tavern demo, and one generic canvas
toy wearing five different names) and launched them into embedded demo
stages; its Multiplayer wing named the 11 real multiplayer cabinets but
"loaded" them into an arena simulator canvas instead of opening them.
Zero links to any real game file.

## What changed (publish `lobbies/lobby-full-multiplayer-fighter-edition.html`)

- **Solo wing** is now a static directory with working search/genre filter:
  the Casino Floor (Sovereign Slots, Royal 777, House Blackjack), the D&D
  Rooms (Sovereign Hearth + Multi-Room Directory doors, with the note that
  table play runs through @ThefiltylumexBot), and all 18 Solo Cabinets —
  every tile a working relative link into `../games/`.
- **Multiplayer wing** is now a static directory of the 11 real multiplayer
  cabinets (category filter kept: Fighters 5 / Co-Op & Party 4 / World &
  Sport 2), plus a "Rooms Live Inside the Cabinets" panel explaining that
  each cabinet runs its own `/arcade/ws` rooms, and a "More Doors in the
  House" row (Creator Library, Controller Hub & Remapper, Live Manager
  Brain Hub).
- **Removed from the shelf:** the embedded 5-reel slot, blackjack and poker
  simulators, the D&D character-sheet/dice/DM demo, the generic canvas toy
  cabinet, the arena fighter simulator, and all of their JavaScript
  (~600 lines), including the demo keyboard hook. The gamepad diagnostics
  no longer poke the removed canvas; sample leaderboard entries now name
  real cabinets only.
- **Kept intact:** the 5-wing shell and styling, HUD, header actions,
  Creator Library / Controller Hub / Manager Brain wings (each now also
  carries a door strip to its standalone hub page), the bus wiring and
  the `sovereign-wiring.js` script tag.
- **Choose Your Lobby:** a chooser row now sits near the top of all three
  lobby doors — the root Directory (`index.html`), the Mini App Lobby
  (`lobbies/mini-app-lobby.html`) and the Full Multiplayer & Fighter
  Edition — each marking its own door "You Are Here" and linking the
  other two, plus the Multi-Room Directory & D&D door.

## Mirror

The identical build-up and chooser were applied to the source tree
(`~/workspace/sovereign-arcade/lobbies/lobby-full-multiplayer-fighter-edition.html`
and `mini-app-lobby.html`; the source Full lobby keeps its absolute
`/backend/sovereign-wiring.js` script path, the only difference).

## Verification

- Every edited file's inline script passes `node --check`.
- The Full lobby links all 32 `games/*.html` files exactly once, all 4 hub
  files, the Multi-Room Directory (twice: D&D group + chooser) and the
  root Directory (chooser); zero references to removed demo functions or
  demo element ids remain.
- Live-site verification (chooser links followed from the live Directory;
  every link on the live Full lobby fetched, status + title checked) is
  recorded in the fix report that accompanies this log.
