# The Sovereign Fleet — code backup

The Telegram bot fleet that runs the Sovereign Arcade, backed up
2026-12-09. The games themselves live in `../games/`; the wired Node
arcade server lives in `../backend/` (already published there,
byte-identical to the live source). This tree holds the bots.

| Folder | Bot | Contents |
|---|---|---|
| `manager/` | @ThefiltylumexBot — the Manager | `bot.py`, `BRAIN.md`, `test_bot.py`, `watchdog.sh`, `WATCHDOG.md`, `README.md`, the two systemd units, and `ledger.example.json` (the shared ledger's shape with example values only) |
| `slots/` | @SovereignSlotsBot | `bot.py`, `BRAIN.md`, tests, README, systemd unit |
| `blackjack/` | @TheSovereignBlackjackBot | `bot.py`, `BRAIN.md`, tests, README, systemd unit |
| `poker/` | @TheSovereignPokerBot | `bot.py`, `BRAIN.md`, tests, README, systemd unit |
| `dnd/` | @TheSovereignDnDBot | `bot.py`, `BRAIN.md`, tests, README, systemd unit |
| `sandy/` | @TheSovereignSandyBot | `bot.py`, `BRAIN.md`, tests, README, systemd unit |
| `server/` | — | `test-rooms.js`, the wired server's room test — the one backend source file not previously published (`../backend/` holds the server itself) |

## What is NOT here, on purpose

- **No bot tokens or credentials.** Every bot reads its token from
  Muse's Secure Vault at runtime through its connector; no token
  exists in this code, and none was in the backed-up source. (Each
  bot's local `token.txt` hand-off file was excluded and never
  committed.)
- **No live ledger.** `sovereign-ledger.json` holds real player
  Telegram IDs and stays on the machine that runs the fleet. Only
  its shape is here, as `manager/ledger.example.json`.
- **No logs, flags, snapshots, or watchdog redundancy stores** —
  runtime state, not code.
- **No avatars** — bot profile pictures are a deferred cosmetic
  pass.

Every Python file passes `ast.parse`; every JavaScript file passes
`node --check` (verified at backup time).
