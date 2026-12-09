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
