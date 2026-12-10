# Sovereign Sandy Bot — the Sandy house

The sixth bot of James's fleet, and the first of its houses. It keeps
the door of **Sandy**, James's live TV app, inside the Sovereign
Arcade. The brains are peers — Manager, Slots, Blackjack, Poker, D&D,
and the houses — different titles, no rank, no opposition. This bot is
not the manager, not Pearl, and not James.

## Sandy — what this house keeps

- **A free, legal live-TV Android app** (package `com.talacore.talatv`,
  version 0.24.4): **11,000+ live channels from every country, 84
  languages** — everybody gets to watch everything, and people find
  their people first, then discover outward.
- It also carries a program guide, a VCR-style recording timer, a
  player for your own videos, and a book reader — and it is learning
  to translate (subtitles and voices).
- **Its rules are locked:** a scan verdict labels and never removes;
  if a channel isn't available, it isn't listed; **no in-app
  messaging, accounts, or chat** — connection rides people's own
  messaging. Sandy belongs to nobody and cannot be sold.
- **The findability frontier, stated honestly:** search today matches
  the display name, the raw name, and the group — not country,
  language, or alias. The findability pass is the work in progress.
  The bot says so; it never claims the pass is done.
- **The house page:**
  https://delwinsdad436-boop.github.io/sovereign-arcade/houses/sandy.html
  — the one link this house gives out. It is a page about Sandy, not
  a download.

## The door rule (hard)

There is **no public download link** for Sandy, no store listing, and
no price — it is free, and **James hands the app out himself**. An ask
for the app — the `/get` command, or a plain-language ask — is:

1. **Recorded** on the record: a request in the shared ledger's
   `requests`, in the exact shape the manager's `record_request()`
   writes (`{id, player_id, name, username, text, kind, ts}`), tagged
   `kind: "sandy-get"`.
2. **Flagged for James** through the flags log (`logs/flags.jsonl`) —
   the same flag door every flag in the fleet uses (the manager's
   `log_flag()` pattern).
3. **Answered by code** with the door rule, warmly and plainly — and
   never with a link.

The manager flags Sandy asks only through its model (its brain tells
it to) plus its flags log; it has no code-level detection. This bot
adds one, deliberately: `SANDY_ASK_PATTERNS` / `is_sandy_ask()` in
`bot.py` — a small, narrow keyword-intent matcher that recognises a
plain get/download ask aimed at Sandy or the app in open conversation
and routes it to the same ask door as `/get`. Questions *about* Sandy
are conversation and go to the model; only plain asks are caught.
The matcher is unit-tested both ways.

## Files

- `bot.py` — the bot. Stdlib only, no installs. Long-polls Telegram.
- `BRAIN.md` — the brain: the system prompt the bot answers from,
  including the Sandy facts, the door rule, and the findability
  honesty. Read fresh for every message, so an approved edit here is
  live immediately. Public-safe only.
- `token.txt` — placeholder only, never read for a token. The bot token
  lives in the Secure Vault (custom.telegram-sovereign-sandy). NEVER
  paste the token in chat, and never write it into this file — the bot
  refuses to start if a real-looking token is found here.
- `sovereign-sandy-bot.service` — systemd unit (see "Starting it").
- `logs/` — `interactions.jsonl` (everything), `flags.jsonl` (things
  for James), `offset.txt`.
- `test_sandy_bot.py` — self-tests. Run them before first use.

## The one ledger

There is exactly one chip ledger for the whole arcade:
`~/workspace/telegram-bot/sovereign-ledger.json` — the manager bot's
file, in the manager's shape. This bot writes to it through the same
doors the cabinets and the wired server use:

- **RESULT** — a settled game moves the balance by (payout − wager)
  only, clamped at zero, and appends a `game_result` event stamped
  `source_brain: "sandy"`. A client-reported absolute balance is never
  trusted.
- **SCORE** — appends `{game, score, ts}` to the player's card, the
  exact record the manager's `record_score()` writes.
- **Requests** — a Sandy ask appends the manager-shaped request record
  described above.

Nothing here keeps a second ledger, and nothing here invents a balance.

## What it answers

By code, from the ledger and the record (never by the model): `/start`
(+1,000 welcome chips, once; referral credit works the same as at the
manager), `/play` (the Sandy house page — the only URL it gives out —
plus what Sandy is, in one breath), `/get` (the ask door above),
`/balance`, `/bonus` (+250 once per 24 hours), `/help` (what this
house is, house rules, commands + the pointer to the manager for the
full command set — leaderboard, scores, invites, requests, polls live
with @ThefiltylumexBot).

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
  a command carrying `@TheSovereignSandyBot`, a reply to one of its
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
python3 test_sandy_bot.py
python3 test_sandy_bot.py --live   # also tests Telegram reachability + one real Groq call
```

As a service: `sovereign-sandy-bot.service` mirrors the manager bot's
unit (Restart=always, same egress EnvironmentFile, HOME=/home/hatch).
`sudo systemctl status sovereign-sandy-bot.service`.

## Credentials

- The bot token lives in the Secure Vault as
  custom.telegram-sovereign-sandy (url_path_segment placement,
  host api.telegram.org). It is never in a file, an environment
  variable, a command argument, or a log.
- Every Bot API call builds its URL through
  `~/workspace/custom-connectors/custom.telegram-sovereign-sandy/bin/telegram_api.py`,
  which puts a surrogate in the path. Sentinel swaps in the real token
  on approved egress. The surrogate goes in raw, not percent-encoded:
  the encoded form is not recognised and Telegram answers 404.
- Re-verify the credential any time with a live getMe:

```
python3 ~/workspace/custom-connectors/custom.telegram-sovereign-sandy/bin/telegram_call.py getMe
```

- The connector doc is
  `~/workspace/custom-connectors/custom.telegram-sovereign-sandy/CONNECTOR.md`.
- The Groq key the bot answers through is the same vault credential the
  manager bot uses (custom.groq).

## What James does (his hand only, in BotFather)

Creating the bot is done (2026-12-09). Note: the bot's display
first_name reads "That's one for James — I'll pass it along to him."
(a whole sentence, exactly as Telegram returns it — that is what was
entered in BotFather, the same as the Poker and D&D bots); changing it
is a /setname in BotFather — James's hand, whenever he wants it. A
profile picture is likewise BotFather-only, and per James's ruling the
cosmetics are the final pass, after the fleet is built. This program
sets no webhook and changes no BotFather setting.

## The gate (same as the rest of the fleet)

Nothing new goes into BRAIN.md without James's word, one piece at a
time. The bot does not learn on its own — it learns when James feeds it
and approves it.
