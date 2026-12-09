# The Sovereign Arcade

A free, original HTML5 game floor — 32 games, lobbies, and hubs —
built by **James Cochrum** for the Telegram bot
**[@ThefiltylumexBot](https://t.me/ThefiltylumexBot)**.

Open the lobby: **`index.html`** (the Mini App Lobby) — or browse
`games/` for the standalone cabinets, `lobbies/` for the other floors,
and `hubs/` for the manager, creator, controller, and hearth hubs.

## The house rules

- **R-001 — Original / self-made only.** Every game here was made for
  this arcade. Nothing lifted, nothing borrowed, nothing scraped.
- **R-002 — 100% free-to-play house chips.** Chips are play money with
  no cash value. No real-money play, no entry fees, no ads, no
  pay-to-win, no gambling — ever.
- **Fairness and the record.** Same rules for every player; scores and
  rulings are written down, never invented.

Full terms: [`LICENSE`](LICENSE) · House rules and disclaimers:
[`LEGAL.md`](LEGAL.md) · Third-party credits: [`NOTICE.md`](NOTICE.md)
· Pre-publication legal audit: [`LEGAL-AUDIT.md`](LEGAL-AUDIT.md)

## What's in the floor

- **Casino floor** — Sovereign Slots, Royal 777, House Blackjack
  (play money only, always).
- **Fighters & multiplayer** — 1v1 and tag-team fighters, a weapon
  duel, co-op beat-'em-up and run-and-gun, a kart racer, an arena
  shooter, multiplayer golf, a platform party fighter.
- **Solo cabinets** — Paper BlockCraft (solo and multiplayer), the
  retro FPS *AGM Sector: Breach*, platformers, RPGs, and classic
  arcade cabinets — all original, all procedural: no downloaded art,
  no downloaded sounds; every sound is synthesized in the browser.
- **The D&D wing** — the Multi-Room Directory & Campaign Configurator
  and the Sovereign Hearth, running on SRD 5.1 / SRD 5.2.1 (CC-BY-4.0)
  with original campaign worlds. See `LEGAL.md`.

## Playing it here vs. playing it live

This repository is the **static floor**: every page plays standalone
in a browser, keeping its own local state — that fallback is by
design.

The **live floor** adds the shared house ledger: one chip balance
across every game, leaderboards, requests and polls, and the
multiplayer rooms. That runs on the house server (source in
`backend/thefiltylumexbot-webhook-v3.js`, published for reference)
behind @ThefiltylumexBot on Telegram. GitHub Pages serves static
files only, so the shared ledger and rooms are **not** part of this
hosted copy — when the server has a public home, the same pages wire
straight into it.

## Layout

```
index.html      the Mini App Lobby (front door)
games/          32 standalone game cabinets
lobbies/        the lobby editions + the Multi-Room Directory & Campaign Configurator
hubs/           Manager Brain Hub, Creator Library, Controller Hub, Sovereign Hearth
backend/        client bus / gamepad / wiring scripts + the server source (reference)
LICENSE  NOTICE.md  LEGAL.md  LEGAL-AUDIT.md
```

## Credits

Built by James Cochrum and Pearl. Third-party material is credited in
[`NOTICE.md`](NOTICE.md) — including the SRD 5.1 / 5.2.1 (CC-BY-4.0),
Lucide (ISC), Chart.js (MIT), Google Fonts (OFL 1.1), and the
Freedoom Project attribution (BSD 3-Clause, inspiration only).
