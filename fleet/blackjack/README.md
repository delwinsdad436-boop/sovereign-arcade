# Sovereign Blackjack Bot — the Blackjack Brain

The third bot of James's fleet, and the second of its four game brains.
It speaks for the blackjack table of the Sovereign Arcade: one cabinet,
**House Blackjack**. The five brains are peers — Manager, Slots,
Blackjack, Poker, D&D — different titles, no rank, no opposition. This
bot is not the manager, not Pearl, and not James.

## Files

- `bot.py` — the bot. Stdlib only, no installs. Long-polls Telegram.
- `BRAIN.md` — the brain: the system prompt the bot answers from,
  including the cabinet's real shoe, dealer rule, paytable, and
  split/double rules, read from the cabinet's own code. Read fresh for
  every message, so an approved edit here is live immediately.
  Public-safe only.
- `token.txt` — placeholder only, never read for a token. The bot token
  lives in the Secure Vault (custom.telegram-sovereign-blackjack).
  NEVER paste the token in chat, and never write it into this file —
  the bot refuses to start if a real-looking token is found here.
- `sovereign-blackjack-bot.service` — systemd unit (see "Starting it").
- `logs/` — `interactions.jsonl` (everything), `flags.jsonl` (things
  for James), `offset.txt`.
- `test_blackjack_bot.py` — self-tests. Run them before first use.

## The one ledger

There is exactly one chip ledger for the whole arcade:
`~/workspace/telegram-bot/sovereign-ledger.json` — the manager bot's
file, in the manager's shape. This bot writes to it through the same
doors the cabinets and the wired server use:

- **RESULT** — a settled hand moves the balance by (payout − wager)
  only, clamped at zero, and appends a `game_result` event stamped
  `source_brain: "blackjack"`. A client-reported absolute balance is
  never trusted.
- **SCORE** — appends `{game, score, ts}` to the player's card, the
  exact record the manager's `record_score()` writes.

Nothing here keeps a second ledger, and nothing here invents a balance.
The cabinet's in-table +1,000 refill (REFILL_AMOUNT) is table-internal
money inside the cabinet — it never reaches this ledger, and this bot
never describes it as a ledger credit.

## What it answers

By code, from the ledger (never by the model): `/start` (+1,000 welcome
chips, once; referral credit works the same as at the manager),
`/play` (the one cabinet, with its link), `/balance`, `/bonus` (+250
once per 24 hours), `/help` (blackjack-table rules + the pointer to
the manager for the full command set — leaderboard, scores, invites,
requests, polls live with @ThefiltylumexBot).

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
  a command carrying `@TheSovereignBlackjackBot`, a reply to one of
  its messages, or a mention. Commands carrying another bot's
  @username are never answered.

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
python3 test_blackjack_bot.py
python3 test_blackjack_bot.py --live   # also tests Telegram reachability + one real Groq call
```

As a service: `sovereign-blackjack-bot.service` mirrors the manager
bot's unit (Restart=always, same egress EnvironmentFile,
HOME=/home/hatch). `sudo systemctl status sovereign-blackjack-bot.service`.

## Credentials

- The bot token lives in the Secure Vault as
  custom.telegram-sovereign-blackjack (url_path_segment placement,
  host api.telegram.org). It is never in a file, an environment
  variable, a command argument, or a log.
- Every Bot API call builds its URL through
  `~/workspace/custom-connectors/custom.telegram-sovereign-blackjack/bin/telegram_api.py`,
  which puts a surrogate in the path. Sentinel swaps in the real token
  on approved egress. The surrogate goes in raw, not percent-encoded:
  the encoded form is not recognised and Telegram answers 404.
- Re-verify the credential any time with a live getMe:

```
python3 ~/workspace/custom-connectors/custom.telegram-sovereign-blackjack/bin/telegram_call.py getMe
```

- The connector doc is
  `~/workspace/custom-connectors/custom.telegram-sovereign-blackjack/CONNECTOR.md`.
- The Groq key the bot answers through is the same vault credential the
  manager bot uses (custom.groq).

## What James does (his hand only, in BotFather)

Creating the bot is done (2026-12-09). Note: the bot's display
first_name reads "SovereignBlackjackBot" (one word, as entered in
BotFather); changing it to "Sovereign Blackjack" is a /setname in
BotFather — James's hand, whenever he wants it. This program sets no
webhook and changes no BotFather setting.

## The gate (same as the rest of the fleet)

Nothing new goes into BRAIN.md without James's word, one piece at a
time. The bot does not learn on its own — it learns when James feeds it
what happened, through Pearl's digest of the interaction log.

## Limits (honest)

- It speaks for the blackjack table only. The other floors have their
  own brains; the manager is the front desk for the whole arcade.
- It has no Business Mode connection and no Secretary Mode — those are
  the manager bot's. It answers chats that message the bot itself.
- It can't see photos, voice notes, or stickers — those get logged, no
  reply.
- It has no memory of its own. The interaction log IS its memory, and
  Pearl turns the log into digests that go back into the brain.
- The fleet watchdog covers this bot's files (bot.py, BRAIN.md, unit
  master, connector helpers) from the `blackjack/` subdirectory of the
  redundancy store, and heals its service. See
  `~/workspace/telegram-bot/WATCHDOG.md`.
