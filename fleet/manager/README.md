# Telegram DM Bot — James's assistant on Telegram

Fans DM James at @Thefiltylumex. This bot answers those DMs for him, the
same way the TikTok AI does. It is a frontline instance carrying Pearl's
public-safe brain. It is NOT Pearl. It is NOT James. It never pretends to
be either one.

## Files

- `bot.py` — the bot. Stdlib only, no installs. Long-polls Telegram.
- `BRAIN.md` — the brain: the system prompt the bot answers from. Read
  fresh for every message, so an approved edit here is live immediately.
  Public-safe only. Nothing personal ever goes in.
- `token.txt` — placeholder only, never read for a token. The bot token
  lives in the Secure Vault (custom.telegram). NEVER paste the token in
  chat, and never write it into this file — the bot refuses to start if
  a real-looking token is found here.
- `telegram-bot.service` — systemd unit, ENABLED as a system service
  2026-12-07 (see "Starting it"). It is the runner now.
- `logs/` — `interactions.jsonl` (everything), `flags.jsonl` (things for
  James), `offset.txt`, `connections.json`.
- `test_bot.py` — self-tests. Run them before first use.

## What James does (his hand only)

1. **Make the bot.** In Telegram, open @BotFather, send `/newbot`, pick a
   name and a username (it must end in `bot`). Use `James's Assistant` as
   the display name for now — that's just a label, not its name — and
   `@ThefiltylumexBot` as the username. The bot has no name yet; James
   will let it choose its own name once it's running, the way the TikTok
   AI did. @BotFather gives you the token. Do NOT paste the token in chat
   and never put it in `token.txt` — hand it over through the secure
   flow only. After that it lives in the Secure Vault as custom.telegram.
2. **Turn on Secretary Mode.** In @BotFather: `/mybots` → pick the bot →
   Bot Settings → Business Mode → enable. (Telegram may call it Secretary
   Mode. Same switch.)
3. **Connect it to your account.** Telegram → Settings → Chat Automation →
   pick the bot → choose which chats it sees (fans only) → grant it reply
   rights. Only one bot can be connected at a time.
4. **Hide your number** (separate step, same Settings screen): Settings →
   Privacy and Security → Phone Number → Who can see my number → Nobody.
   Fans reach you by @Thefiltylumex, never by your number.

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
python3 test_bot.py
python3 test_bot.py --live   # also tests Telegram reachability + one real Groq call
```

The bot runs as a systemd service now — `telegram-bot.service`, enabled
2026-12-07 after a runtime restart killed the foreground process (the
restart is what proved the foreground process does not survive a
deployment). The service is the runner: `sudo systemctl status
telegram-bot.service`. It starts on boot and restarts on failure.
The vault credential flow from the service is proven for Telegram
(startup getMe + polling both use the surrogate). The Groq surrogate
from the service is proven on the first live reply — until then, if a
message gets an `llm_error`, that is the thing to check.

## Credentials

- The bot token lives in the Secure Vault as custom.telegram
  (url_path_segment placement, host api.telegram.org). It is never in a
  file, an environment variable, a command argument, or a log.
- Every Bot API call builds its URL through
  `~/workspace/custom-connectors/custom.telegram/bin/telegram_api.py`,
  which puts a surrogate in the path. Sentinel swaps in the real token
  on approved egress. The surrogate goes in raw, not percent-encoded:
  the encoded form is not recognised and Telegram answers 404.
  Verified 2026-12-07.
- Re-verify the credential any time with a live getMe:

```
python3 ~/workspace/custom-connectors/custom.telegram/bin/telegram_call.py getMe
```

- The connector doc is
  `~/workspace/custom-connectors/custom.telegram/CONNECTOR.md`.
- The Groq key the bot answers through is the same kind of vault
  credential (custom.groq). The Telegram surrogate is proven from the
  service (startup + polling). The Groq surrogate from the service is
  proven on the first live reply; if a message gets an `llm_error`, check
  that first.

## How it answers

- Reads BRAIN.md fresh for every message.
- Answers only from the brain, in James's voice, short (under 800 chars).
- Doesn't know → flags it for James and tells the fan "That's one for
  James — I'll pass it along to him." Never guesses.
- Spam, scams, abuse, anyone asking for money → no reply at all.
- Legal questions, family/personal stuff, business offers, anyone upset →
  flagged, holding reply sent.
- Every interaction is logged. Flags go to `logs/flags.jsonl` — that is
  what Pearl reads to write digests.

## The gate (same as the TikTok AI)

Nothing new goes into BRAIN.md without James's word, one piece at a time.
The gate is a validation phase: trust builds one right answer at a time,
and guardrails lift only on the track record. The bot does not learn on its
own — it learns when James feeds it what happened, through Pearl's digest.

## Limits (honest)

- Replies go out under James's name, so the bot always says it's his
  assistant when asked — never writes as if it IS James.
- Telegram only lets it reply in private chats that messaged in the last
  24 hours. A rejected reply is logged, not crashed on.
- It can't see photos, voice notes, or stickers — those get logged, no
  reply.
- It has no memory of its own. The interaction log IS its memory, and
  Pearl turns the log into digests that go back into the brain.
- It runs on Telegram's cloud and answers through Groq's API. The
  "zero cloud tethers" line from the old kit does not apply here and is not
  claimed anywhere in this brain.

## If it stops replying

- Check `logs/interactions.jsonl` (last lines) — the reason is there.
- `no_reply_rights` → the connection lost its rights; reconnect it in
  Settings → Chat Automation.
- `llm_error` → Groq or the credential flow failed; the bot sent the
  holding reply and flagged it. Check whether it recovers on the next
  message; if it keeps failing, run it in the foreground and read the log.
- `reply_rejected` with 403 → the 24-hour window passed, or rights were
  revoked.
- `credential check failed` at startup → the vault connection is down or
  the token was revoked. Re-verify with `telegram_call.py getMe`; if it
  still fails, the token needs re-submitting through the secure flow.
  `token.txt` is never the cause — it is not read.
