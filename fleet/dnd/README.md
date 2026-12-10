# Sovereign D&D Bot — the D&D Brain

The fifth bot of James's fleet, and the fourth of its four game brains.
It keeps the D&D table of the Sovereign Arcade. The five brains are
peers — Manager, Slots, Blackjack, Poker, D&D — different titles, no
rank, no opposition. This bot is not the manager, not Pearl, and not
James.

## The table — what this brain runs

- **Themed rooms**: each campaign is an isolated Telegram group thread
  with its own world, state, and log — over the one shared wallet and
  ledger.
- **Session zero first**: party, world, tone, and the table's
  boundaries, agreed and written down before the first roll.
- **Default campaign: Skyshard Salvagers** — sky islands and airships,
  5e-lite SRD, levels 1–3, theatre of mind, four players by default,
  async-friendly.
- **The campaign ledger**: world state, character sheets, dice
  records, session logs — kept on the record.
- **Campaign help**: the wing helps players build their OWN campaigns.
- **Web doors**: the Sovereign Hearth
  (https://delwinsdad436-boop.github.io/sovereign-arcade/hubs/sovereign-hearth.html)
  and the Multi-Room Directory & Campaign Configurator
  (https://delwinsdad436-boop.github.io/sovereign-arcade/lobbies/multi-room-directory-campaign-configurator.html).
  There is **no standalone D&D video game**, and the bot never implies
  one — the table is the game.

## The legal law (hard)

Table content is **SRD 5.1 (2014) and SRD 5.2.1 (2024/5.5e) only**,
both CC-BY-4.0. Never official campaign books, settings, or
product-identity material. All campaign content is original. Open5e
and dnd5eapi are the legal data sources of record. Native wins
(spec §8, locked): **no third-party dice bots, no Google Sheets** —
the dice roller is built into this bot (`/roll`), and records live in
the brain and the shared ledger.

## Files

- `bot.py` — the bot. Stdlib only, no installs. Long-polls Telegram.
- `BRAIN.md` — the brain: the system prompt the bot answers from,
  including the table design, the legal law, and the honesty law.
  Read fresh for every message, so an approved edit here is live
  immediately. Public-safe only.
- `token.txt` — placeholder only, never read for a token. The bot token
  lives in the Secure Vault (custom.telegram-sovereign-dnd). NEVER
  paste the token in chat, and never write it into this file — the bot
  refuses to start if a real-looking token is found here.
- `sovereign-dnd-bot.service` — systemd unit (see "Starting it").
- `logs/` — `interactions.jsonl` (everything), `flags.jsonl` (things
  for James), `offset.txt`.
- `test_dnd_bot.py` — self-tests. Run them before first use.

## The one ledger

There is exactly one chip ledger for the whole arcade:
`~/workspace/telegram-bot/sovereign-ledger.json` — the manager bot's
file, in the manager's shape. This bot writes to it through the same
doors the cabinets and the wired server use:

- **RESULT** — a settled game moves the balance by (payout − wager)
  only, clamped at zero, and appends a `game_result` event stamped
  `source_brain: "dnd"`. A client-reported absolute balance is never
  trusted.
- **SCORE** — appends `{game, score, ts}` to the player's card, the
  exact record the manager's `record_score()` writes.

Nothing here keeps a second ledger, and nothing here invents a balance.

## What it answers

By code, from the ledger and the roller (never by the model): `/start`
(+1,000 welcome chips, once; referral credit works the same as at the
manager), `/play` (the wing's doors — the Hearth and the Directory —
plus how table play runs in group threads with this bot), `/balance`,
`/bonus` (+250 once per 24 hours), `/roll` (the native dice roller:
`NdM` with an optional ±K modifier, e.g. `/roll 2d6+3`, `/roll d20`;
caps of 20 dice and 1000 sides; the reply shows the individual rolls,
the modifier, and the total — in a group chat the roll is on the
record by being in the chat), `/help` (what this brain does, house
rules, commands + the pointer to the manager for the full command
set — leaderboard, scores, invites, requests, polls live with
@ThefiltylumexBot).

Open conversation goes through Groq with BRAIN.md as the system prompt,
under the same gatekeeper rules as the manager: genuine people get
through and are flagged for James; spam, scams, and abuse get no reply.

## Anti-loop rules (fleet-wide, hard)

- Never answer its own echo — a message from this bot's own id is
  dropped first.
- Never answer a bot twice in a row in a chat — after answering a bot,
  it stays silent to bots in that chat until it has answered a human.
- Bot-to-bot cooldown of 10,000 ms per bot id (the webhook v3
  constant).
- Route by name and command: in groups it speaks only when addressed —
  a command carrying `@TheSovereignDnDBot`, a reply to one of its
  messages, or a mention. Commands carrying another bot's @username are
  never answered. Group Privacy stays as Telegram has it — a deliberate
  state, unchanged by this program.

## Starting it

Foreground (simplest, and the way to prove the credential flow works):

```
python3 bot.py
```

Check-only (no polling — proves the vault credential with a live getMe,
plus brain + logs):

```
python3 bot.py --check-config
```

Self-tests (no token needed):

```
python3 test_dnd_bot.py
python3 test_dnd_bot.py --live   # also tests Telegram reachability + one real Groq call
```

As a service: `sovereign-dnd-bot.service` mirrors the manager bot's
unit (Restart=always, same egress EnvironmentFile, HOME=/home/hatch).
`sudo systemctl status sovereign-dnd-bot.service`.

## Credentials

- The bot token lives in the Secure Vault as
  custom.telegram-sovereign-dnd (url_path_segment placement,
  host api.telegram.org). It is never in a file, an environment
  variable, a command argument, or a log.
- Every Bot API call builds its URL through
  `~/workspace/custom-connectors/custom.telegram-sovereign-dnd/bin/telegram_api.py`,
  which puts a surrogate in the path. Sentinel swaps in the real token
  on approved egress. The surrogate goes in raw, not percent-encoded:
  the encoded form is not recognised and Telegram answers 404.
- Re-verify the credential any time with a live getMe:

```
python3 ~/workspace/custom-connectors/custom.telegram-sovereign-dnd/bin/telegram_call.py getMe
```

- The connector doc is
  `~/workspace/custom-connectors/custom.telegram-sovereign-dnd/CONNECTOR.md`.
- The Groq key the bot answers through is the same vault credential the
  manager bot uses (custom.groq).

## What James does (his hand only, in BotFather)

Creating the bot is done (2026-12-09). Note: the bot's display
first_name reads "That's one for James — I'll pass it along to him."
(a whole sentence, exactly as Telegram returns it — that is what was
entered in BotFather); changing it is a /setname in BotFather —
James's hand, whenever he wants it. A profile picture is likewise
BotFather-only, and per James's ruling the cosmetics are the final
pass, after the fleet is built. This program sets no webhook and
changes no BotFather setting.

## The gate (same as the rest of the fleet)

Nothing new goes into BRAIN.md without James's word, one piece at a
time. The bot does not learn on its own — it learns when James feeds it
and approves it.
