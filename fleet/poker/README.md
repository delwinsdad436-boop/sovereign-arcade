# Sovereign Poker Bot — the Poker Brain

The fourth bot of James's fleet, and the third of its four game brains.
It keeps the poker table of the Sovereign Arcade. The five brains are
peers — Manager, Slots, Blackjack, Poker, D&D — different titles, no
rank, no opposition. This bot is not the manager, not Pearl, and not
James.

## The honest seat — read this first

**There is no poker cabinet.** Poker was designed in the notebooks and
never built; the 2026-12-09 floor audit removed a fake Hold'em room and
an invented "Hold'em Ring Table 2" listing for claiming otherwise. This
bot therefore:

- never claims a playable poker game exists, and never links to one;
- answers `/play` honestly — the table is designed, the cabinet is on
  the build list — and offers the live casino floor (Sovereign Slots,
  Royal 777, House Blackjack) with real links;
- knows Texas Hold'em (rules and hand rankings, general knowledge) and
  the notebook design, which BRAIN.md frames as DESIGN, never as
  features;
- carries the fleet's RESULT / SCORE reporting doors in their exact
  shapes, stamped `source_brain: "poker"` — **dormant**, because no
  poker game exists to report yet.

## Files

- `bot.py` — the bot. Stdlib only, no installs. Long-polls Telegram.
- `BRAIN.md` — the brain: the system prompt the bot answers from,
  including the honesty law above, the design record stated as design,
  and Hold'em rules and hand rankings as general knowledge. Read fresh
  for every message, so an approved edit here is live immediately.
  Public-safe only.
- `token.txt` — placeholder only, never read for a token. The bot token
  lives in the Secure Vault (custom.telegram-sovereign-poker). NEVER
  paste the token in chat, and never write it into this file — the bot
  refuses to start if a real-looking token is found here.
- `sovereign-poker-bot.service` — systemd unit (see "Starting it").
- `logs/` — `interactions.jsonl` (everything), `flags.jsonl` (things
  for James), `offset.txt`.
- `test_poker_bot.py` — self-tests. Run them before first use.

## The one ledger

There is exactly one chip ledger for the whole arcade:
`~/workspace/telegram-bot/sovereign-ledger.json` — the manager bot's
file, in the manager's shape. This bot writes to it through the same
doors the cabinets and the wired server use:

- **RESULT** — a settled game moves the balance by (payout − wager)
  only, clamped at zero, and appends a `game_result` event stamped
  `source_brain: "poker"`. A client-reported absolute balance is never
  trusted. (Dormant for poker: no game exists to settle.)
- **SCORE** — appends `{game, score, ts}` to the player's card, the
  exact record the manager's `record_score()` writes. (Also dormant.)

Nothing here keeps a second ledger, and nothing here invents a balance.

## What it answers

By code, from the ledger (never by the model): `/start` (+1,000 welcome
chips, once; referral credit works the same as at the manager),
`/play` (the poker table's honest status + the live casino floor),
`/balance`, `/bonus` (+250 once per 24 hours), `/help` (house rules,
the table's status, commands + the pointer to the manager for the full
command set — leaderboard, scores, invites, requests, polls live with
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
  a command carrying `@TheSovereignPokerBot`, a reply to one of its
  messages, or a mention. Commands carrying another bot's @username are
  never answered.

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
python3 test_poker_bot.py
python3 test_poker_bot.py --live   # also tests Telegram reachability + one real Groq call
```

As a service: `sovereign-poker-bot.service` mirrors the manager bot's
unit (Restart=always, same egress EnvironmentFile, HOME=/home/hatch).
`sudo systemctl status sovereign-poker-bot.service`.

## Credentials

- The bot token lives in the Secure Vault as
  custom.telegram-sovereign-poker (url_path_segment placement,
  host api.telegram.org). It is never in a file, an environment
  variable, a command argument, or a log.
- Every Bot API call builds its URL through
  `~/workspace/custom-connectors/custom.telegram-sovereign-poker/bin/telegram_api.py`,
  which puts a surrogate in the path. Sentinel swaps in the real token
  on approved egress. The surrogate goes in raw, not percent-encoded:
  the encoded form is not recognised and Telegram answers 404.
- Re-verify the credential any time with a live getMe:

```
python3 ~/workspace/custom-connectors/custom.telegram-sovereign-poker/bin/telegram_call.py getMe
```

- The connector doc is
  `~/workspace/custom-connectors/custom.telegram-sovereign-poker/CONNECTOR.md`.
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
