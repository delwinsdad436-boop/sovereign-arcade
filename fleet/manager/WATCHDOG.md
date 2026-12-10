# Sovereign Watchdog — how the Telegram services keep themselves up

Built 2026-12-08/09 on James's order: *"Build in checks, then they need
to check themselves against themselves. That way they stay awake — not
so often that it triggers alarms or cuts into usage, but enough so that
they don't go down."* Extended the same night with redundancies:
self-healing software, self-sufficient, still running within the system —
so James doesn't have to come back and fix it every time somebody
deletes something.

## The eight services

| Service | What it is | Self-healing |
|---|---|---|
| `telegram-bot` | The Python bot, @ThefiltylumexBot (DMs, arcade commands, the ledger) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-arcade` | The Node arcade server (port 3000: /health, /arcade/rooms, bus wiring) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-slots-bot` | The Sovereign Slots bot, @SovereignSlotsBot (the Slots Brain; added 2026-12-09) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-blackjack-bot` | The Sovereign Blackjack bot, @TheSovereignBlackjackBot (the Blackjack Brain; added 2026-12-09) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-poker-bot` | The Sovereign Poker bot, @TheSovereignPokerBot (the Poker Brain; added 2026-12-09) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-dnd-bot` | The Sovereign D&D bot, @TheSovereignDnDBot (the D&D Brain; added 2026-12-09) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-sandy-bot` | The Sovereign Sandy bot, @TheSovereignSandyBot (the Sandy house; added 2026-12-09) | systemd `Restart=always`, `RestartSec=5` |
| `sovereign-watchdog` | The checker itself (`watchdog.sh`) | systemd `Restart=always`, `RestartSec=10` |

Unit master copies live in the workspace (`telegram-bot.service` here,
`sovereign-arcade.service` in `~/workspace/sovereign-arcade/`,
`sovereign-slots-bot.service` in `~/workspace/sovereign-slots-bot/`,
`sovereign-blackjack-bot.service` in `~/workspace/sovereign-blackjack-bot/`,
`sovereign-poker-bot.service` in `~/workspace/sovereign-poker-bot/`,
`sovereign-dnd-bot.service` in `~/workspace/sovereign-dnd-bot/`,
`sovereign-sandy-bot.service` in `~/workspace/sovereign-sandy-bot/`,
`sovereign-watchdog.service` here) because **/etc does not survive VM
replacement** — the bot's unit vanished from /etc three times in one
night. The installed copies in /etc are just that: copies.

## The watchdog cycle — every 300 seconds

Localhost probes only. No external calls, no alarms, no usage burn.
Each cycle, in order:

1. **File guard.** The critical files (the .service masters, the
   watchdog unit + script, `bot.py`, `BRAIN.md`, and the arcade
   backend: webhook server, bus, gamepad, wiring relay — plus the
   Sovereign Slots bot's, the Sovereign Blackjack bot's, the
   Sovereign Poker bot's, the Sovereign D&D bot's, and the Sovereign
   Sandy bot's `bot.py`, `BRAIN.md`, unit masters, and their
   connector helpers `telegram_api.py` / `telegram_call.py`) are
   checked against the redundancy store (below). A file that is
   **missing** is restored from the store, and its service is
   restarted onto the restored copy. A `.js`/`.py` file that exists
   but **fails its syntax check** (`node --check` / `ast.parse`) is
   *flagged on the record only* — never auto-overwritten, because it
   may be a human mid-edit.
2. **Ledger guard** (below). The slots bot, the blackjack bot, the
   poker bot, the dnd bot, and the sandy bot read and write the
   **same** shared ledger as the manager — this one guard covers all
   six; there is no second ledger guard.
3. **Service heal.** A unit file missing from /etc is reinstalled from
   its workspace master (daemon-reload + enable). The manager bot,
   the slots bot, the blackjack bot, the poker bot, the dnd bot, and
   the sandy bot are started if inactive. The arcade server is
   started/restarted if `GET http://localhost:3000/health` does not
   answer `{"ok":true,...}`.
4. **Redundancy refresh.** For each critical file: if the live file
   differs from the stored copy **and the live file is valid**
   (`.js`/`.py`: syntax check passes; `.json`: parses; anything else:
   non-empty), the copy is refreshed **from** the live file. The live,
   valid state is the source of truth — backups follow it, never the
   reverse.

Every heal and failed heal is logged — one JSON line per incident — to
`~/workspace/telegram-bot/logs/watchdog.jsonl`
(`{ts, service, problem, action, result}`). Healthy checks and routine
refreshes are never logged. Silence in that file means everything is up.

## The redundancy store

`~/workspace/telegram-bot/redundancy/` holds plain copies of the
critical files, refreshed by rule 4 above, plus `ledger/` (below).
The slots bot's five files live in the `slots/` subdirectory of the
store, the blackjack bot's five files in the `blackjack/`
subdirectory, the poker bot's five files in the `poker/`
subdirectory, the dnd bot's five files in the `dnd/`
subdirectory, and the sandy bot's five files in the `sandy/`
subdirectory — their `bot.py` and `BRAIN.md` share basenames with the
manager's files and with each other's, so they must never share a
slot in the store. If a deletion takes a live file, the store is
what it comes back from.

## The ledger guard

The ledger (`sovereign-ledger.json`) is the record — it is guarded
hardest.

- Whenever the live ledger **parses** and has **changed** since the
  last snapshot, a snapshot is written to `redundancy/ledger/` as
  `ledger-YYYYMMDD-HHMMSS.json`. The newest **12** are kept.
- If the live ledger is **missing or does not parse**, the newest
  snapshot that parses is restored, the incident is logged loudly
  (`service:"ledger"`), and the bot service is restarted (it caches
  state, so it must come back up on the restored record).
- **A ledger that parses is never rolled back.** No exceptions.

Reconciliation, stated plainly: a restored ledger can miss entries
written after its snapshot was taken. Snapshots are at most one cycle
(~5 minutes) apart and are taken whenever the ledger changes, so the
exposure window is minutes of play — chips/scores written in that
window would need to be reconciled from the watchdog log timestamps
and the games' own reports. That is the accepted price of surviving a
deletion; the alternative is losing the whole record.

## The governing principle

Healing restores **our own files** to their **last known-good recorded
state**. It never writes new content, never invents, never changes the
record's meaning — and every heal is on the record in
`watchdog.jsonl`. The system is self-sufficient *inside* the system;
James stays at the top.

## The one honest limit

A full VM replacement wipes /etc — **including the watchdog's own
unit**. Nothing inside the VM can heal that. The restore path is the
workspace: the master unit copies, this note, and Pearl reinstalling
the eight units on wake (`cp` the masters to /etc/systemd/system/,
`systemctl daemon-reload`, `systemctl enable --now` each). Everything
else — a stopped service, a deleted unit, a deleted file, a lost
ledger — the system now heals itself.

## Proof (2026-12-09, all real)

- **Kill test A** — arcade service stopped by hand at 06:45:32 UTC;
  the watchdog's next cycle restarted it; /health OK; incident logged
  `health_failed → start → healed` (06:50:27Z).
- **Kill test B** — the bot's /etc unit deleted *and* the bot stopped
  (the exact wipe that kept happening); the next cycle reinstalled the
  unit and started the bot; fresh `bot_started` 06:56:00 UTC; incident
  logged `unit_file_missing+not_active → reinstall_unit+start → healed`.
- **Kill test C** — the live ledger moved aside and
  `backend/sovereign-wiring.js` deleted; the guard logic was triggered
  directly (`WATCHDOG_ONCE=1`, one real cycle of the same code) rather
  than waiting out the 5-minute tick, after two full natural-cycle
  proofs. The ledger was restored byte-identical to its snapshot
  (James's record intact — in this test the snapshot was current, so
  nothing at all was lost), the bot restarted onto it, `wiring.js`
  came back byte-identical (md5 verified), and both incidents are in
  `watchdog.jsonl`.
- **Slots extension (2026-12-09)** — the watchdog was extended to cover
  `sovereign-slots-bot`, and both new paths were kill-tested with the
  guard logic triggered directly (`WATCHDOG_ONCE=1`, one real cycle of
  the same code — stated plainly, as in test C): the slots bot's live
  `BRAIN.md` was deleted and restored **byte-identical** (md5
  `3e062b20…` before and after; incident logged
  `missing:…/sovereign-slots-bot/BRAIN.md → restored-from-redundancy →
  healed`, 16:33:42Z, service restarted onto the restored copy); then
  the service was stopped by hand and the next cycle started it
  (incident logged `sovereign-slots-bot · not_active → start →
  healed`, 16:34:32Z).
- **Blackjack extension (2026-12-09)** — the watchdog was extended to
  cover `sovereign-blackjack-bot` the same way, and kill-tested with
  the guard logic triggered directly (`WATCHDOG_ONCE=1`, one real
  cycle of the same code): the blackjack bot's live `BRAIN.md` was
  deleted and restored **byte-identical** (md5
  `ba2826309fce12e2e2d9bc5aa3ad1356` before and after; incident
  logged `missing:…/sovereign-blackjack-bot/BRAIN.md →
  restored-from-redundancy → healed`, 17:40:39Z, service restarted
  onto the restored copy and active).
- **Poker extension (2026-12-09)** — the watchdog was extended to
  cover `sovereign-poker-bot` the same way, and kill-tested with the
  guard logic triggered directly (`WATCHDOG_ONCE=1`, one real cycle
  of the same code): the poker bot's live `BRAIN.md` was deleted and
  restored **byte-identical** (md5
  `012ff12fb792dccda15ad8041574e0de` before and after; incident
  logged `missing:…/sovereign-poker-bot/BRAIN.md →
  restored-from-redundancy → healed`, 18:00:09Z, service restarted
  onto the restored copy and active).
- **D&D extension (2026-12-09)** — the watchdog was extended to
  cover `sovereign-dnd-bot` the same way, and kill-tested with the
  guard logic triggered directly (`WATCHDOG_ONCE=1`, one real cycle
  of the same code): the dnd bot's live `BRAIN.md` was deleted and
  restored **byte-identical** (md5
  `a9dee679f0809d62d9f3e83693218ff5` before and after; incident
  logged `missing:…/sovereign-dnd-bot/BRAIN.md →
  restored-from-redundancy → healed`, 18:16:48Z, service restarted
  onto the restored copy and active). The same build round found
  /etc wiped again (a VM replacement — every unit gone, every
  service inactive); the dnd and watchdog units were reinstalled by
  hand and the watchdog's own service heal then reinstalled and
  started the rest of the fleet, all seven services active.
- **Sandy extension (2026-12-09)** — the watchdog was extended to
  cover `sovereign-sandy-bot` the same way, and kill-tested with the
  guard logic triggered directly (`WATCHDOG_ONCE=1`, one real cycle
  of the same code): the sandy bot's live `BRAIN.md` was deleted and
  restored **byte-identical** (md5
  `84b46adf04cdfe4530f63768e120e127` before and after; incident
  logged `missing:…/sovereign-sandy-bot/BRAIN.md →
  restored-from-redundancy → healed`, 18:32:55Z, service restarted
  onto the restored copy and active).
