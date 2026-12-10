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

---

# FIX LOG — 2026-12-09 (later): The Directory rebuilt, a home door on every
# page, the three houses built, and a full-floor audit

James used the Multi-Room Directory on his phone and it failed him: room
cards whose only way in was a `t.me/...?startapp=...` link in a code box
with HOP INTO ROOM / COPYLINK buttons, a "Sovereign Card Room — Hold'em"
poker room (poker was never built as a cabinet), and a "1984 Synth Cabinet"
slots room (not one of the 32 games). He then found, one at a time: no way
back home from inside the pages, and the floor missing Sandy and the
Protocol app entirely. This entry covers all four repairs; the full-floor
audit is in `AUDIT-2026-12-09.md`.

## 1. The Directory audit (lobbies/multi-room-directory-campaign-configurator.html)

Every card, room, and door on the page, and what it did before the rebuild:

| # | Card / element | Before | Verdict |
|---|---|---|---|
| 1 | "1950s Chrome & Brass Classic" slots room | startapp copy-link card + embedded demo spin well | Invented as a cabinet — the real slots cabinets are Sovereign Slots & Royal 777. Replaced |
| 2 | "1984 Synth Cabinet" slots room | startapp copy-link card + demo well | Invented — not one of the 32 games. Removed |
| 3 | "Grand Sovereign 5×4 Video Slots" room | startapp copy-link card + demo well | Invented as named — real cabinet is Sovereign Slots. Replaced |
| 4 | "Blackjack Pit — Main Felt" | startapp copy-link card + embedded blackjack demo | Real game (House Blackjack) behind a copy-link and a duplicate demo. Now a direct link |
| 5 | "Sovereign Card Room — Hold'em" poker room | startapp copy-link card + hand-evaluation demo | Poker was never built. Removed, with its brain profile, ledger sample, and filter entries |
| 6 | "Wholesome Hangout & Homestead" | startapp copy-link card + pet/homestead demo actions | Real page (The Sovereign Hearth). Now a direct link |
| 7–11 | Five D&D campaign worlds (Skyshard Salvagers default + Medieval, Starship, Urban Noir, Weird West) | startapp copy-link cards + dice/milestone demo buttons | The Configurator's real substance. Kept as campaign tables, honestly framed: play runs through @ThefiltylumexBot in Telegram group threads; the card's action is a plain bot anchor |
| 12 | Live Room Console (aside) | startapp code box, COPYLINK + doorway buttons, embedded demo playtest wells for every room type | Whole copy-link machine removed; replaced by a door panel: what the selected door is, whether it plays here or on Telegram, and one real button through it |
| 13 | KPI "Watch Ad (+250)" AdsGram trailer sim | Simulated ad with progress bar crediting chips | AdsGram is researched, not adopted (R-002). Removed with its timer code |
| 14 | Campaign Configurator | Working tool; its generated Supergroup Topics text printed a startapp "Direct Doorway" line | Kept working; output now prints the plain bot door + /dnd setup instruction |
| 15 | Five Peer Brains & Shared Ledger | Working panel; carried a Poker Brain profile/tab and a poker ledger sample | Poker profile/tab/sample removed; samples now labeled as this page's sample receipts, live ledger credited to the Manager at the bot |
| 16 | Room Access filter (Public / Guard Mode) | Filter whose only effect was changing the startapp suffix | Removed with the link machine |
| 17 | "Register Table in Arcade Directory" (configurator) | Added a custom D&D room card, then "hopped inside" | Kept; the custom card is a D&D table card like the others; status copy corrected |

Rebuilt navigation, same standard as the fixed lobbies: every room that is
a real published page is now a direct tap link (Sovereign Slots, Royal 777,
House Blackjack → `../games/…`; The Sovereign Hearth → `../hubs/sovereign-hearth.html`);
D&D tables carry one ordinary anchor to https://t.me/ThefiltylumexBot.
Page-wide: zero `startapp` strings, zero COPYLINK / HOP buttons, zero
"hop" language. Kept intact: shell, styling, wing nav, KPI telemetry,
standing tiers, daily bonus, the full Configurator logic, the brains &
ledger panels, and the bus/gamepad/wiring script tags. Inline script
passes `node --check`. A later audit pass also corrected three places
where the page credited House Blackjack with "Hi-Lo & Bust Out side bets"
— the real cabinet plays straight 3:2 with no side bets.

## 2. The global home door

James: "close fucking everything and pray you restart at home screen."
Every published page now carries a small fixed **⌂ Lobby** button
(top-left, semi-transparent, solid on hover/tap, high z-index, pointer
events on the button only) linking to the root `index.html`: all 32 games,
all 4 hubs, all 3 lobbies, and the 3 new doors below — 42 pages. The root
index is home and needs none. Collision check: no page on the floor has
fixed/absolute controls near the top-left corner (all game HUDs are
in-flow bars), so the door sits top-left everywhere with zero exceptions.
Inline scripts re-checked with `node --check` after the sweep.

## 3. The three houses

- **Focus Protocol** — `apps/focus-protocol.html`: the real app, file
  `FOCUS_PROTOCOL_APP-0.4.0.html` (v0.4.0, the version on James's phone),
  published unmodified except the home door. Known defect noted, not
  edited: its internal i18n footer string still reads "v0.3.0" (the
  visible footer shows no version). The app runs on the site as-is.
- **Sandy** — `houses/sandy.html`: a room in the floor's idiom built from
  the verified record (11,000+ channels, 84 languages, every country a
  shelf, everybody watches everything, conduct is the measure, no in-app
  messaging, belongs to nobody). The way in is stated plainly: Sandy is an
  Android app James hands out himself; requests go through
  @ThefiltylumexBot. No download URL — a record search for the Internet
  Archive Sandy listing returned only truncated fragments, no exact
  verifiable URL, so none is linked.
- **Math Quest** — `houses/math-quest.html`: the school room. Facts from
  the rebuild record (seven question engines, adaptive leveling,
  step-by-step tutor, 18-language picker, fully offline Android app built
  for James's kids). Honest framing: it is an Android app; the way in is
  through James / the bot. No fake playable tile, no download link.
- **Wired in:** a separate **"The Wider House"** section on the root
  index and both lobbies, three tiles labeled as houses (not cabinets):
  Focus Protocol (Open), Sandy (Enter), Math Quest (Enter).

## 4. Full-floor audit

Every page on the site (43) audited claim by claim — links resolved,
every button traced to a working handler, copy checked against reality.
Failures found and fixed or removed are tabled in `AUDIT-2026-12-09.md`:
the Manager Brain Hub's invented 18-title lineup (rebuilt as the real
33), three games' startapp invite systems (now room codes), one dead
button in Star Dive (corrupted handler), five games loading the bus /
gamepad scripts from 404 paths, the lobbies' startapp invite paying +250
for copying a link, and the Creator Library's unlabeled sample shelf.
Everything mirrored into the source tree `~/workspace/sovereign-arcade/`
(apps/ and houses/ folders created there; source script-path style
preserved).

## Audit addendum (same cycle)

The live read of the rebuilt floor caught one more false claim the
first sweep's word-list missed: the lobbies' Sovereign Slots tile
("five reels, four jackpot tiers, free spins and a full paytable"),
the Directory's Slots Brain profile (progressive tiers, Free Spins,
Stick & Win, Bonus Wheel), and the Manager Hub's lineup description
all credited Sovereign Slots with features the real cabinet does not
have. The machine's own page is exact: 3×3 verified reels, 32-stop
reel strips, selectable paylines, a full paytable, SHA-256
deterministic RNG, seeded 10-spin friend matches, and a jackpot that
is a line win at 60×+. Every claim now matches the machine, including
both sample spin receipts. Verified true on the same pass: House
Blackjack really does split and double (its lobby tile stands), and
the Weapon Duel cabinet really does have ring-outs.

## Live verification (2026-12-09, after republishing)

- All 43 pages fetched live: HTTP 200, titles matching; the ⌂ Lobby
  home door is present in the served HTML of all 42 non-root pages;
  the root index loads with its chooser working.
- Live Directory HTML: zero `startapp`, zero `COPYLINK`, zero
  `HOP INTO ROOM`, zero poker/Hold'em, zero Synth Cabinet, zero
  AdsGram; its doors are the four real pages (Sovereign Slots, Royal
  777, House Blackjack, Sovereign Hearth) plus the plain bot anchor.
- Changed pages spot-checked live: Star Dive's repaired Clear Ledger
  handler, Multiplayer Golf's `../backend/` script paths, the co-op
  games' Room Code invites, the Manager Hub's real lineup, the Mini
  App Lobby's Wider House tiles, and the Focus Protocol page serving
  the full app. Full table in `AUDIT-2026-12-09.md`.
- One last residue found by the live grep and fixed in the same
  cycle: the Manager Hub's lineup-filter highlight still matched the
  removed "Freedoom"/"NES" labels (the Cabinets filter never lit);
  the match text and the dead NES_DUPE branch are corrected.

## Sandy house ask-door repointed to the Sandy bot (2026-12-09)

The Sandy house page (`houses/sandy.html`) was built before the
dedicated Sandy house bot existed, and its "The way in" ask-door still
pointed at the manager bot. The Sandy bot (@TheSovereignSandyBot) now
exists and takes /get asks, flagging James — verified live. Changed,
in both the publish tree and the mirrored source tree:

- Button link: `https://t.me/ThefiltylumexBot` →
  `https://t.me/TheSovereignSandyBot`; button text now reads
  "Ask for Sandy — @TheSovereignSandyBot".
- The sentence above it now reads "open the Sandy bot and ask;
  James gets every request." (was "open the house bot and ask") —
  the house bot is the Sandy bot now.

Nothing else on the page changed. Republished via the GitHub snapshot
sync and verified live: the served page links to TheSovereignSandyBot
and no `t.me/ThefiltylumexBot` link remains on it.

## Sandy plays inside Telegram — the web player (2026-12-09)

James's ruling: Sandy is an HTML app in essence — it should not need
more than a page, and the page belongs in the bot's house, not behind
a study. Built and shipped the same day:

- **New: `houses/sandy-player.html`** — ONE self-contained file
  (1,796,467 bytes). It embeds Sandy's full channel catalog — the
  exact feed the Android app itself loads
  (`iptv-org.github.io/iptv/index.country.m3u`, per CatalogStore.java),
  fetched fresh 2026-12-09: **13,051 channels**, each as
  [name, group, stream URL], grouped by the catalog's own
  group-titles, searchable by name. hls.js 1.5.13 is embedded in the
  page (Apache-2.0; attribution added to NOTICE.md), with a
  native-HLS fallback. Standard floor furniture: the ⌂ Lobby home
  door and a link back to the house page.
- **No pre-filtering.** The full catalog ships in the file. Playback
  honesty happens in the player at tap time, the way the app itself
  works — a verdict labels, it never removes: an http-only stream
  gets a plain "isn't secure (http) — it plays in the Android app";
  a server that won't answer a web page gets a plain "won't answer
  a web page — it plays in the Android app"; the viewer picks
  another channel. Nothing is listed as playing that hasn't played.
- **`houses/sandy.html`** gained a plain door — "Watch Sandy in your
  browser" — to the player. The ask-door is untouched (it points to
  @TheSovereignSandyBot).
- **The Sandy bot's menu button** now opens the player page instead
  of the house page (set via the Bot API and read back), and the
  Sandy brain (BRAIN.md) states the new way-in factually: the player
  is a way to watch, never a way to get the app — no download link
  exists; James hands the app out himself; /get is unchanged.

## Sandy player — controls, fullscreen, and a front door for the app (2026-12-09)

James tested the player inside Telegram and liked the setup. Two
defects, both his words: "my controls aren't there and I can't expand
it to full screen," and the only way toward the app was "one little
bitty hyperlink" at the bottom of the page. Both fixed in
`houses/sandy-player.html` (both trees, byte-identical):

- **Playback controls + a Fullscreen button.** The `controls`
  attribute was already on the video element in the markup, but
  Telegram's webview was not surfacing them for James — so the page's
  script now also asserts `video.controls = true` on load and on
  every play. A visible **Fullscreen** button sits under the player:
  one tap expands the Telegram WebApp when it is present, requests
  fullscreen on the player box (standard `requestFullscreen`, webkit
  fallback), and falls back to the video's own
  `webkitEnterFullscreen()` on iOS-style webviews. All three playback
  paths — hls.js, native HLS, and mp4 — run through the one shared
  video element, so the controls and the button cover all of them.
- **Get the Sandy App — at the top.** A big brass button, impossible
  to miss, now sits under the header, above the player and the
  catalog: **Get the Sandy App** → `https://t.me/TheSovereignSandyBot`.
  The door is obvious now; what is behind it is unchanged — the ask
  runs through the Sandy bot and James hands the app out himself.
  There is still no public download link, by his standing rule. The
  small house-page link at the bottom stays as it was.

The Sandy bot's menu button does not change — it already opens this
page.

## Sandy player — fullscreen rebuilt as an honest cascade (2026-12-09)

James re-tested the player in Telegram on Android: playback works
great, but the Fullscreen button from the previous fix did nothing
when tapped — its routes (WebApp `expand()`, then fullscreen on the
player container) fail silently in Telegram's Android webview. The
handler in `houses/sandy-player.html` (both trees, byte-identical)
is rebuilt as a cascade that never fails silently:

- **Toggle first.** If anything is already fullscreen — Telegram's
  own fullscreen state, or the document's — the same tap exits
  instead of re-entering.
- **Route 1: Telegram's own mini-app fullscreen** —
  `Telegram.WebApp.requestFullscreen()` (Bot API 8.0), when present.
- **Route 2: the video element itself** — `video.requestFullscreen()`.
- **Route 3: the player container** — `requestFullscreen()`, with
  the webkit-prefixed variant.
- **Route 4: the video's iOS fullscreen** — `webkitEnterFullscreen()`.
- **If every route is unavailable or errors**, the player says so on
  its face instead of sitting dead: "This view can't go fullscreen
  itself — tap the ⛶ icon on the video's own controls." Promise
  rejections are caught at every step and fall through to the next
  route.

Playback code is untouched — the defect was only ever the button.

## Sandy player — the download button now downloads (2026-12-09)

The last Sandy defect from James's retest: "you cannot get to the
download." The app itself is now on the shelf — the GitHub release
"Sandy 0.24.4" carries Sandy-0.24.4-INSTALL.apk (19,425,502 bytes,
verified as the real current build: package com.talacore.talatv,
versionName 0.24.4, versionCode 42) — and this push points the player
at it:

- **Get the Sandy App → the download itself.** The big button on
  `houses/sandy-player.html` no longer links to the Sandy bot. It
  links straight at the release asset
  (releases/download/sandy-v0.24.4/Sandy-0.24.4-INSTALL.apk, verified
  answering at exactly 19,425,502 bytes before the repoint), opened
  via `Telegram.WebApp.openLink` when Telegram is present so the tap
  leaves the webview and the download actually starts, with the plain
  href (target _blank) as fallback. Its note now reads: "Downloads
  the Sandy Android app — the full catalog, no browser limits." The
  old "no public download link" wording is gone from the player.
- **The house page agrees.** `houses/sandy.html`'s way-in no longer
  says there is no download: the real app is on the player's button,
  any other download offered elsewhere isn't us, and the bot's
  ask-door stays for reaching James — now beside a plain door to the
  player.
- **The Sandy bot's brain agrees.** BRAIN.md's door rule now states
  the two ways in (download from the player, or ask James through the
  bot); /get still records and flags every ask exactly as before.

Fullscreen and playback code are untouched — they were never the
defect.

## Sandy player — fullscreen, final fix: the bridge script and a fallback that cannot be dead (2026-12-09)

James's hands-on retest after the cascade build: the download button
works; the Fullscreen button still did nothing at all in Telegram's
Android webview — and neither did the video's own ⛶ control. Rotating
the phone also showed the picture zoomed and cropped instead of
letterboxed.

- **Root cause, found by reading the page:** the Telegram bridge
  script (`telegram.org/js/telegram-web-app.js`) was never loaded.
  The page contained no external script at all, so `window.Telegram`
  was undefined, the cascade's `tg` was always null, and its Route 1
  (Telegram's own `requestFullscreen`, Bot API 8.0) never existed.
  The remaining routes lean on the standard Fullscreen API, which
  Telegram's Android webview does not grant to pages — requests
  reject or the methods are absent, `webkitEnterFullscreen` is an
  iOS-only API, and the native ⛶ drives the same blocked API. Every
  route failed; the button was dead by construction.
- **The bridge is in.** The page now loads the official Telegram
  bridge script in `<head>` and calls `Telegram.WebApp.ready()` and
  `Telegram.WebApp.expand()` on load, both guarded — if the script
  fails to load, `window.Telegram` is simply absent and nothing else
  on the page changes. Route 1 of the cascade now actually exists.
- **A fallback that cannot be dead.** The cascade still tries, in
  order: Telegram `requestFullscreen()` → the video element → the
  player container → iOS `webkitEnterFullscreen`, every rejection
  caught. But now, if no true-fullscreen state has engaged half a
  second after a tap (or Telegram reports `fullscreenFailed`, or no
  route exists at all), the same tap lands in **theater mode**: the
  player becomes `position: fixed; inset: 0` over a black background,
  the video letterboxed with `object-fit: contain`, an ✕ button in
  the corner and the Fullscreen button itself (now reading "Exit
  fullscreen") both exit. Pure CSS — it works in any webview, so the
  button always visibly does something. Entering true fullscreen also
  tries `screen.orientation.lock('landscape')`, guarded and
  rejection-proof. Toggle behavior is coherent from every state.
- **Rotation cropping fixed.** The viewport meta gains
  `viewport-fit=cover`, and the video carries `object-fit: contain`
  in its base rule, in true-fullscreen rules, and in theater mode —
  the frame letterboxes, never zooms or crops.

The download button, playback, the catalog, and search are untouched
(diff-verified against the previously published build: changed lines
are confined to the head, the player CSS, the Telegram init, and the
fullscreen handler).

## Sandy player — fullscreen round 3: rotation is the ask, Telegram draws over everything (2026-12-09)

James's verdict on round 2, in his hands: the theater fallback works —
Fullscreen fills the screen and the ✕ exits it, exactly as designed.
Two gaps remained, in his words: rotating the phone *without* pressing
Fullscreen gave him "even less screen," and his definition of full
screen, now stated plainly, is that the picture must **draw over the
whole screen — everything else gone**.

- **Rotation engages fullscreen.** Turning the phone to landscape
  while a channel is playing now runs the same fullscreen cascade
  (Telegram route first, theater as the floor); turning back to
  portrait exits what rotation engaged. Guards: nothing engages when
  nothing is playing, and a manual exit while sideways is respected —
  rotation will not re-engage until the orientation changes again.
  Driven by `matchMedia('(orientation: landscape)')` with resize and
  `orientationchange` backups, all funneled through one
  orientation-change handler.
- **The Telegram route now fills its area.** The bridge's
  `fullscreenChanged` event is handled: while Telegram fullscreen is
  on (the mini app drawn over Telegram's own header — the last chrome
  theater mode cannot remove), a `tg-fs` class makes the player fill
  the whole area, the picture letterboxed with `object-fit: contain`,
  and the button label follows the state. `fullscreenFailed` still
  drops straight to theater mode.
- **Landscape in the page no longer shrinks.** A landscape media
  query (phone-height viewports) sizes the in-page picture by the
  viewport height instead of leaving it a sliver under the page
  furniture. The true-fullscreen and theater rules are more specific
  and still win in those states.

The engage/exit logic was restructured into shared `requestFs()` /
`exitFs()` functions used by the button, the ✕, and the rotation
watcher; theater-mode mechanics are unchanged and remain the
guaranteed floor. The download button, playback, the catalog, and
search are untouched (diff-verified against the previously published
build: changed lines are confined to the player CSS and the
fullscreen handler).

## Sandy player — fullscreen round 4: Netflix fill, not the shoebox (2026-12-09)

James's definition, stated plainly and governing from here on: when he
says full screen he means **like Netflix or Amazon — the picture tapered
across the whole screen**, not "full screen where you can see the full
shoebox." His round-3 screenshot showed the theater fallback working
(fills the window, Exit fullscreen present) but the picture sat
letterboxed in the middle of it — black bars on every side, the whole
frame visible like a shoebox. That letterbox is now gone in every
fullscreen state.

- **Fullscreen states fill, edge to edge.** In theater mode, Telegram
  `tg-fs`, and the `:fullscreen` / `:-webkit-full-screen` rules, the
  video now runs `object-fit: cover` (was `contain`) and is sized to
  the full viewport — `position: absolute; inset: 0; width: 100%;
  height: 100%` inside the fullscreen player box — so no black bars
  remain on any side. The picture's edges crop slightly to do it; that
  cropping is the Netflix behavior James named, and it is wanted.
- **The furniture overlays the picture.** The "Now playing" line and
  the Fullscreen/Exit row stay on screen above the filled picture
  (positioned, z-index above the video; the containers bottom-anchor
  them with flex), and the theater ✕ keeps its corner. Exit, toggle,
  and rotation behavior are exactly as round 3 left them.
- **In the page, nothing changed.** The in-page player keeps
  `object-fit: contain`, exactly as before. The download button,
  playback, the catalog, and search are untouched (diff-verified
  against the round-3 build: changed lines are confined to the
  fullscreen-state CSS and its comments).

## Sandy player — fullscreen round 5: the furniture gets out of the way (2026-12-09)

James's words, governing: "The only thing that has to go now is all the
shit that's in the way — all the letters and everything else. I just
need the show to play." His round-4 screenshot proved the fill works —
the picture runs edge-to-edge — but our furniture still sat on top of
it: the Lobby door, the "Now playing" line, the Exit button, the
theater ✕. His reference is the whole Netflix experience: during
playback, nothing of the app's sits on the picture.

- **Playing in fullscreen = only the show.** While any fullscreen
  state (theater, Telegram `tg-fs`, `:fullscreen`) is active AND the
  video is playing, a `body.fs-playing` class fades every overlay of
  ours off the picture — the fixed ⌂ Lobby door (a page-level element
  outside the player box, included explicitly), `#nowplaying`, the
  Fullscreen/Exit row, and the theater ✕ — with a ~300 ms fade,
  `visibility: hidden`, and `pointer-events: none` while hidden.
- **Tap reveals, briefly.** A tap/click on the picture brings the
  furniture back for ~3 seconds, then it fades again while playback
  continues. The first tap after hiding is swallowed in the capture
  phase: it only reveals, it cannot also toggle play/pause. Taps while
  the furniture is up pass through untouched and just restart the
  fade clock. While PAUSED the furniture stays visible (Netflix
  behavior); resuming play starts the fade again. Every exit path is
  unchanged (Exit button or ✕ when revealed, rotate back to portrait,
  system back).
- **In the page, nothing changed.** The auto-hide can only engage
  while a fullscreen state is active and the video is playing; the
  in-page player, the download button, the catalog, and search are
  untouched (diff-verified against the round-4 build: changed lines
  are confined to the round-5 CSS block, the fullscreen handler hooks,
  and the auto-hide block; all inline scripts pass `node --check`).

## Sandy player — fullscreen round 6: the top strip, diagnosed (2026-12-09)

James's verdict on round 5, governing: "you got the bottom side, but
the top side is still showing everything, all the Android shit, the
Close button's still there." And the refinement: the tap-to-reveal
itself works and he praised it — "when I hit the button, the pause
button stuff came up, great job on all that." The ask: the top must
behave identically to the bottom — faded while playing, back on tap.

**Diagnosis, from his own screenshot.** In the 16:57 screenshot every
element of OURS is already hidden — including our theater ✕ (a 40 px
brass-ringed circle, glyph only, at the picture's top-RIGHT) and our
⌂ Lobby door (top-left). What survives in that shot is a text
"✕ Close" at top-left plus ⌄ / ⋮ at top-right, all sitting in the
strip the client reserves above the page: the Android status bar and
Telegram's own WebApp header controls. Those pixels are the client's
frame, not the page's — no web page can paint over them, and no CSS
in this file can hide them. Theater mode (`position: fixed; inset: 0`)
fills the page's viewport, and the viewport starts below that strip;
only Telegram's own fullscreen draws the WebApp over it.

**A real defect in our hide logic, found and fixed anyway.** Round
5's `refreshFsUi()` restarted the ~3 s reveal clock on EVERY call
while the furniture was revealed — and `refreshFsUi()` is called by
playback events ('playing' fires after every HLS stall recovery) and
by fullscreen/Telegram events. On a stalling live stream, event noise
alone could keep the furniture alive indefinitely, no tap involved.
Now only entering fullscreen and deliberate taps run the clock, so
once faded the furniture — top ✕ included — STAYS faded, top and
bottom alike, by construction (all four elements already share one
CSS rule and now one honest clock).

**The Telegram route, audited and repaired.** (a) The route is now
gated on `Telegram.WebApp.isVersionAtLeast('8.0')` — mini-app
fullscreen is a Bot API 8.0 feature, and asking an older client
anyway only invites a refusal. (b) A rotation is not a user gesture:
the rotation watcher's request can be refused, so the first tap on
the picture — a genuine gesture — now also asks for Telegram
fullscreen whenever a fullscreen state is up but Telegram's is not.
The Fullscreen button already asked from its tap. (c) A
`fullscreenFailed` refusal now also clears any `tg-fs` styling
before dropping to theater, so a refusal cannot corrupt state;
theater remains the guaranteed floor.

**The honest ceiling.** Whether Telegram grants fullscreen is the
client's decision (Bot API 8.0 support in James's Telegram build).
If it refuses, everything of ours still fades and stays faded — but
the Android status bar and Telegram's header controls (its ✕ Close,
⌄, ⋮) remain visible in the client's own strip, because they are
not the page's to hide. That is the ceiling of any web page inside
Telegram, stated plainly, not dressed up.

- **Untouched:** the download button, the catalog, search, playback,
  the bottom-side hide behavior, and the in-page state (verified:
  reverting this round's five edited blocks reproduces the round-5
  published blob exactly; all inline scripts pass `node --check`).


## The fleet itself is now in the repo — `fleet/` code backup (2026-12-09)

James's ask: set all of this up on GitHub so it holds like Telegram
does. The six bots' code now lives in this repo under `fleet/` —
the Manager (@ThefiltylumexBot) and the Slots, Blackjack, Poker,
D&D, and Sandy brains: each bot's `bot.py`, `BRAIN.md`, tests,
README, and systemd unit, plus the Manager's watchdog
(`watchdog.sh`, `WATCHDOG.md`, its unit) and `fleet/README.md`
mapping the tree. The wired Node server was already published at
`backend/` (byte-identical to the live source); its one unpublished
source file, `test-rooms.js`, joins it under `fleet/server/`.

**Excluded, by rule, and never committed:** every bot's `token.txt`
hand-off file (tokens live in the Secure Vault; each bot reads its
token from there at runtime — a pre-push scan of every candidate
file found no token-shaped or key-shaped string in any file pushed);
the live `sovereign-ledger.json` and its backup (real player
Telegram IDs — only its shape is published, as
`fleet/manager/ledger.example.json`, with placeholder values);
all logs, flags, watchdog snapshots and redundancy stores; and the
bot avatar images (cosmetics are a deferred pass).

Verified at backup time: every Python file passes `ast.parse`,
every JavaScript file passes `node --check`, `watchdog.sh` passes
`bash -n`, and the example ledger parses as JSON.


## Aetherbound: Wild Circuit — Build 003 joins the floor (2026-12-09)

A new cabinet: `games/aetherbound.html` — James's original creature
game (explore the Mosslight Verge, meet wild spirits in the tall
grass, battle / bind / tonic / retreat, team of three, saves in the
browser). Build 003 is an **art rebuild only** of Build 002, made to
James's look standard (rich, polished, GBC-grade-or-better; no flat
Atari-style visuals):

- **Creatures:** all six spirits (Emberling, Brookit, Mossprout,
  Voltfin, Duskowl, Craglet) redrawn as rich detailed pixel art,
  background-keyed and composited over the battle scene; they also
  appear in the starter picker and the team panel.
- **Battle scene:** a lush Mosslight Verge backdrop (pond, canopy,
  god rays) with ground shadows under both creatures and
  gradient info boxes.
- **Map:** the same 15×10 grid, now rendered from pre-rendered
  textured tiles — shaded grass with per-cell variation, layered
  tall grass, strata cliff with a mossy rim, pebbled path, flower
  tiles — in the backdrop's palette.
- **Hero & items:** the 8 walk sprites re-shaded with gradients
  (same silhouettes); bind capsule and tonic redrawn with
  gradients and a glass highlight; panels and buttons restyled
  with gradients in the game's navy/teal identity.

**Untouched, by design:** every game rule — the six creatures and
their stats, the map, encounter / battle / bind / tonic / retreat
math, and the `aetherbound_build002` save key, so Build 002 saves
carry straight over. One presentation repair: Build 002's starter
picker pointed its images at asset keys that don't exist; Build 003
points them at the real creature art.

**Verified:** the file is one self-contained HTML page (1,137,697
bytes) with zero external URLs; its inline script passes
`node --check`; a scripted run of the actual game code (DOM-stub
harness, no headless browser available on this machine) passed
17/17 checks — starter overlay renders with creature art, map
draws from the pre-rendered tiles, movement, a forced tall-grass
encounter, a battle fought to victory, the outcome persisted, and
a Build 002-format save restoring with its team intact.

## 2026-12-10 — Aetherbound Build 004: the jumpy walk, fixed

James played Build 003 and his verdict was "Jesus pearl this jumpy
piece of s***". He was right: there was no render loop, `move()`
teleported the hero a whole tile instantly and drew once, the walk
frame came off the wall clock, the sprite sat half a tile off
alignment, and the controls were click-only.

Build 004 rebuilds movement feel only:

- **Real walking:** a `requestAnimationFrame` loop interpolates the
  hero between tiles at a constant **200 ms per tile** — no
  teleporting, no snapping, no pause at tile boundaries.
- **Distance-tied animation:** walk frames flip mid-step based on
  pixels traveled; a stable idle frame when stopped. Sprite aligned
  to its tile, feet planted, positions snapped to whole canvas
  pixels against shimmer.
- **Hold-to-walk:** on-screen buttons (pointer down/up/cancel/leave)
  and held arrows/WASD, with a one-step input queue so turns at tile
  boundaries feel responsive. Arrow-key scrolling, touch scrolling,
  and double-tap zoom on the controls are prevented.
- **Rules kept:** bumping a cliff turns you to face it and stays put;
  the 20% tall-grass encounter rolls exactly once, on arrival; no
  movement during battle or under an overlay; saving happens on
  arrival, never per frame; the log panel is fixed-height so walking
  cannot shift the page.

**Untouched:** art, map, creatures and stats, battle / bind / tonic /
retreat math, and the `aetherbound_build002` save key and format —
`st.x`/`st.y` remain the tile coordinates of record, so Build
002/003 saves carry straight over.

**Verified:** inline script passes `node --check`; a fake-clock
harness driving the real game code (no headless browser on this
machine) passed 19/19 — tap sampled every 25 ms moved
228→232→236→240→244→248→252→256 (4 px per sample, exact arrival at
200 ms), 800 ms held crossed 4 tiles with every 16 ms frame moving
and none jumping, queued turn, wall bump without jitter, exactly one
encounter roll on grass arrival, battle fought to victory, overlay
pause, and an old-format save restoring aligned.
