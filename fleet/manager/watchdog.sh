#!/bin/bash
# sovereign-watchdog — self-check + self-heal for James's Telegram services.
#
# Every 300 seconds it checks the system against itself and heals what it
# can, quietly (localhost probes only — no alarms, no usage burn):
#   1. FILE GUARD — a critical live file that goes MISSING is restored
#      from the redundancy store; a .js/.py file that fails its syntax
#      check is flagged on the record but never auto-overwritten (could
#      be a human mid-edit).
#   2. LEDGER GUARD — the shared ledger is snapshotted (rotating, newest
#      12) whenever it changes and parses; if it goes missing or stops
#      parsing, the newest good snapshot is restored and the bot is
#      restarted. A ledger that parses is NEVER rolled back.
#   3. SERVICE HEAL — a systemd unit file missing from /etc is
#      reinstalled from its workspace master copy; the manager bot and
#      the slots bot are started if inactive; the arcade server is
#      started/restarted if its local /health probe does not answer
#      {"ok":true,...}.
#   4. REDUNDANCY REFRESH — for each critical file, if the live file
#      differs from the stored copy AND the live file is valid, the copy
#      is refreshed FROM the live file. The live, valid state is the
#      source of truth — backups follow it, never the reverse.
# Heals and failures are logged, one JSON line per incident, to
# logs/watchdog.jsonl. Healthy checks and routine refreshes are never
# logged.
#
# MASTER COPIES LIVE IN THE WORKSPACE because /etc does not survive VM
# replacement — the unit files have vanished from /etc/systemd/system/
# repeatedly. The masters are:
#   /home/hatch/workspace/telegram-bot/telegram-bot.service
#   /home/hatch/workspace/sovereign-arcade/sovereign-arcade.service
#   /home/hatch/workspace/sovereign-slots-bot/sovereign-slots-bot.service
#   /home/hatch/workspace/sovereign-blackjack-bot/sovereign-blackjack-bot.service
#   /home/hatch/workspace/sovereign-poker-bot/sovereign-poker-bot.service
#   /home/hatch/workspace/sovereign-dnd-bot/sovereign-dnd-bot.service
#   /home/hatch/workspace/sovereign-sandy-bot/sovereign-sandy-bot.service
# and this watchdog reinstalls all seven units from those copies
# whenever they go missing. The redundancy store is:
#   /home/hatch/workspace/telegram-bot/redundancy/
# The Sovereign Slots bot (@SovereignSlotsBot, added 2026-12-09) keeps
# its copies in the slots/ subdirectory of the store — its bot.py and
# BRAIN.md share basenames with the manager's, so they must never share
# a slot in the store. It reads and writes the SAME shared ledger, so
# the one ledger guard above covers it; there is no second ledger.
# The Sovereign Blackjack bot (@TheSovereignBlackjackBot, added
# 2026-12-09) follows the same rule: its copies live in the blackjack/
# subdirectory, its service is healed the same way, and the same one
# ledger guard covers it too.
# The Sovereign Poker bot (@TheSovereignPokerBot, added 2026-12-09)
# follows the same rule again: its copies live in the poker/
# subdirectory, its service is healed the same way, and the same one
# ledger guard covers it too.
# The Sovereign D&D bot (@TheSovereignDnDBot, added 2026-12-09)
# follows the same rule again: its copies live in the dnd/
# subdirectory, its service is healed the same way, and the same one
# ledger guard covers it too.
# The Sovereign Sandy bot (@TheSovereignSandyBot, added 2026-12-09)
# follows the same rule again: its copies live in the sandy/
# subdirectory, its service is healed the same way, and the same one
# ledger guard covers it too.
# (A full VM replacement also wipes this watchdog's own unit; WATCHDOG.md
# in this folder is the restore note.)
#
# WATCHDOG_ONCE=1 runs a single cycle and exits (used for direct tests
# of the guard logic).

set -u

BOT_UNIT=telegram-bot.service
ARCADE_UNIT=sovereign-arcade.service
SLOTS_UNIT=sovereign-slots-bot.service
BLACKJACK_UNIT=sovereign-blackjack-bot.service
POKER_UNIT=sovereign-poker-bot.service
DND_UNIT=sovereign-dnd-bot.service
SANDY_UNIT=sovereign-sandy-bot.service
BOT_MASTER=/home/hatch/workspace/telegram-bot/telegram-bot.service
ARCADE_MASTER=/home/hatch/workspace/sovereign-arcade/sovereign-arcade.service
SLOTS_MASTER=/home/hatch/workspace/sovereign-slots-bot/sovereign-slots-bot.service
BLACKJACK_MASTER=/home/hatch/workspace/sovereign-blackjack-bot/sovereign-blackjack-bot.service
POKER_MASTER=/home/hatch/workspace/sovereign-poker-bot/sovereign-poker-bot.service
DND_MASTER=/home/hatch/workspace/sovereign-dnd-bot/sovereign-dnd-bot.service
SANDY_MASTER=/home/hatch/workspace/sovereign-sandy-bot/sovereign-sandy-bot.service
ETC_DIR=/etc/systemd/system
LOG=/home/hatch/workspace/telegram-bot/logs/watchdog.jsonl
HEALTH_URL=http://localhost:3000/health
INTERVAL=300
REDUNDANCY=/home/hatch/workspace/telegram-bot/redundancy
SLOTS_REDUNDANCY=$REDUNDANCY/slots
BLACKJACK_REDUNDANCY=$REDUNDANCY/blackjack
POKER_REDUNDANCY=$REDUNDANCY/poker
DND_REDUNDANCY=$REDUNDANCY/dnd
SANDY_REDUNDANCY=$REDUNDANCY/sandy
LEDGER=/home/hatch/workspace/telegram-bot/sovereign-ledger.json
LEDGER_BACKUPS=$REDUNDANCY/ledger

CRITICAL_FILES="
/home/hatch/workspace/telegram-bot/telegram-bot.service
/home/hatch/workspace/sovereign-arcade/sovereign-arcade.service
/home/hatch/workspace/telegram-bot/sovereign-watchdog.service
/home/hatch/workspace/telegram-bot/watchdog.sh
/home/hatch/workspace/telegram-bot/bot.py
/home/hatch/workspace/telegram-bot/BRAIN.md
/home/hatch/workspace/sovereign-arcade/backend/thefiltylumexbot-webhook-v3.js
/home/hatch/workspace/sovereign-arcade/backend/sovereign-arcade-bus.js
/home/hatch/workspace/sovereign-arcade/backend/sovereign-gamepad.js
/home/hatch/workspace/sovereign-arcade/backend/sovereign-wiring.js
"

SLOTS_CRITICAL_FILES="
/home/hatch/workspace/sovereign-slots-bot/bot.py
/home/hatch/workspace/sovereign-slots-bot/BRAIN.md
/home/hatch/workspace/sovereign-slots-bot/sovereign-slots-bot.service
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-slots/bin/telegram_api.py
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-slots/bin/telegram_call.py
"

BLACKJACK_CRITICAL_FILES="
/home/hatch/workspace/sovereign-blackjack-bot/bot.py
/home/hatch/workspace/sovereign-blackjack-bot/BRAIN.md
/home/hatch/workspace/sovereign-blackjack-bot/sovereign-blackjack-bot.service
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-blackjack/bin/telegram_api.py
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-blackjack/bin/telegram_call.py
"

POKER_CRITICAL_FILES="
/home/hatch/workspace/sovereign-poker-bot/bot.py
/home/hatch/workspace/sovereign-poker-bot/BRAIN.md
/home/hatch/workspace/sovereign-poker-bot/sovereign-poker-bot.service
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-poker/bin/telegram_api.py
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-poker/bin/telegram_call.py
"

DND_CRITICAL_FILES="
/home/hatch/workspace/sovereign-dnd-bot/bot.py
/home/hatch/workspace/sovereign-dnd-bot/BRAIN.md
/home/hatch/workspace/sovereign-dnd-bot/sovereign-dnd-bot.service
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-dnd/bin/telegram_api.py
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-dnd/bin/telegram_call.py
"

SANDY_CRITICAL_FILES="
/home/hatch/workspace/sovereign-sandy-bot/bot.py
/home/hatch/workspace/sovereign-sandy-bot/BRAIN.md
/home/hatch/workspace/sovereign-sandy-bot/sovereign-sandy-bot.service
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-sandy/bin/telegram_api.py
/home/hatch/workspace/custom-connectors/custom.telegram-sovereign-sandy/bin/telegram_call.py
"

declare -A FLAGGED=()

log_incident() {
    local service="$1" problem="$2" action="$3" result="$4"
    local ts
    ts=$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null) || ts=unknown
    printf '{"ts":"%s","service":"%s","problem":"%s","action":"%s","result":"%s"}\n' \
        "$ts" "$service" "$problem" "$action" "$result" >> "$LOG" 2>/dev/null || true
}

is_active() {
    [ "$(systemctl is-active "$1" 2>/dev/null)" = "active" ]
}

health_ok() {
    local body
    body=$(curl -s -m 5 "$HEALTH_URL" 2>/dev/null) || return 1
    case "$body" in
        *'"ok":true'*) return 0 ;;
        *) return 1 ;;
    esac
}

json_parses() {
    python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$1" >/dev/null 2>&1
}

py_parses() {
    # Parse-only check (ast) — no bytecode written, no side effects.
    python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$1" >/dev/null 2>&1
}

syntax_ok() {
    # $1 = path. Syntax check by kind: .js via node --check, .py via
    # ast.parse; any other kind has no syntax check and passes.
    local f="$1"
    case "$f" in
        *.js) node --check "$f" >/dev/null 2>&1 ;;
        *.py) py_parses "$f" ;;
        *) return 0 ;;
    esac
}

valid_file() {
    # $1 = path. Validity by kind: .js/.py must pass their syntax check,
    # .json must parse, anything else must simply be non-empty.
    local f="$1"
    [ -s "$f" ] || return 1
    case "$f" in
        *.js|*.py) syntax_ok "$f" ;;
        *.json) json_parses "$f" ;;
        *) return 0 ;;
    esac
}

reinstall_unit() {
    # $1 = master path, $2 = unit name
    cp "$1" "$ETC_DIR/$2" 2>/dev/null || true
    systemctl daemon-reload >/dev/null 2>&1 || true
    systemctl enable "$2" >/dev/null 2>&1 || true
}

guard_one() {
    # $1 = live path, $2 = redundancy store dir for this file.
    local live="$1" store="$2"
    local base copy sum
    base=$(basename "$live")
    copy="$store/$base"
    if [ ! -f "$live" ]; then
        if [ -f "$copy" ]; then
            cp "$copy" "$live" 2>/dev/null || true
            if [ -f "$live" ]; then
                log_incident "files" "missing:$live" "restored-from-redundancy" "healed"
                # A restored main file: restart its service via the
                # normal heal path so it runs the restored copy.
                case "$live" in
                    */telegram-bot/bot.py|*/telegram-bot/BRAIN.md)
                        systemctl restart telegram-bot >/dev/null 2>&1 || true ;;
                    */sovereign-arcade/backend/*.js)
                        systemctl restart sovereign-arcade >/dev/null 2>&1 || true ;;
                    */sovereign-slots-bot/bot.py|*/sovereign-slots-bot/BRAIN.md|*/custom.telegram-sovereign-slots/bin/*.py)
                        systemctl restart sovereign-slots-bot >/dev/null 2>&1 || true ;;
                    */sovereign-blackjack-bot/bot.py|*/sovereign-blackjack-bot/BRAIN.md|*/custom.telegram-sovereign-blackjack/bin/*.py)
                        systemctl restart sovereign-blackjack-bot >/dev/null 2>&1 || true ;;
                    */sovereign-poker-bot/bot.py|*/sovereign-poker-bot/BRAIN.md|*/custom.telegram-sovereign-poker/bin/*.py)
                        systemctl restart sovereign-poker-bot >/dev/null 2>&1 || true ;;
                    */sovereign-dnd-bot/bot.py|*/sovereign-dnd-bot/BRAIN.md|*/custom.telegram-sovereign-dnd/bin/*.py)
                        systemctl restart sovereign-dnd-bot >/dev/null 2>&1 || true ;;
                    */sovereign-sandy-bot/bot.py|*/sovereign-sandy-bot/BRAIN.md|*/custom.telegram-sovereign-sandy/bin/*.py)
                        systemctl restart sovereign-sandy-bot >/dev/null 2>&1 || true ;;
                    # watchdog.sh itself: no self-restart — systemd
                    # Restart=always covers process death, and the
                    # restored script takes effect on next start.
                esac
            else
                log_incident "files" "missing:$live" "restored-from-redundancy" "failed"
            fi
        else
            log_incident "files" "missing:$live" "none-no-redundancy-copy" "still_down"
        fi
    elif { [ "${live##*.}" = "js" ] || [ "${live##*.}" = "py" ]; } && ! syntax_ok "$live"; then
        # Present but syntactically broken: flag it, never overwrite —
        # it may be a human mid-edit. Flag each distinct broken state
        # once, not every cycle.
        sum=$(md5sum "$live" 2>/dev/null | cut -d' ' -f1) || sum=""
        if [ "${FLAGGED[$live]:-}" != "$sum" ]; then
            FLAGGED[$live]="$sum"
            log_incident "files" "invalid:$live" "none-flagged" "flagged"
        fi
    fi
    return 0
}

file_guard() {
    local live
    mkdir -p "$REDUNDANCY" "$SLOTS_REDUNDANCY" "$BLACKJACK_REDUNDANCY" "$POKER_REDUNDANCY" "$DND_REDUNDANCY" "$SANDY_REDUNDANCY" 2>/dev/null || true
    for live in $CRITICAL_FILES; do
        guard_one "$live" "$REDUNDANCY"
    done
    for live in $SLOTS_CRITICAL_FILES; do
        guard_one "$live" "$SLOTS_REDUNDANCY"
    done
    for live in $BLACKJACK_CRITICAL_FILES; do
        guard_one "$live" "$BLACKJACK_REDUNDANCY"
    done
    for live in $POKER_CRITICAL_FILES; do
        guard_one "$live" "$POKER_REDUNDANCY"
    done
    for live in $DND_CRITICAL_FILES; do
        guard_one "$live" "$DND_REDUNDANCY"
    done
    for live in $SANDY_CRITICAL_FILES; do
        guard_one "$live" "$SANDY_REDUNDANCY"
    done
    return 0
}

ledger_guard() {
    local newest stamp dest candidate restored=""
    mkdir -p "$LEDGER_BACKUPS" 2>/dev/null || true
    if [ -f "$LEDGER" ] && json_parses "$LEDGER"; then
        # Valid ledger: snapshot it if it changed since the last snapshot.
        newest=$(ls -1t "$LEDGER_BACKUPS"/ledger-*.json 2>/dev/null | head -1)
        if [ -z "$newest" ] || ! cmp -s "$LEDGER" "$newest"; then
            stamp=$(date +%Y%m%d-%H%M%S)
            dest="$LEDGER_BACKUPS/ledger-$stamp.json"
            cp "$LEDGER" "$dest" 2>/dev/null || true
            # Keep the newest 12 snapshots.
            ls -1t "$LEDGER_BACKUPS"/ledger-*.json 2>/dev/null | tail -n +13 | \
                while read -r old; do rm -f "$old" 2>/dev/null || true; done
        fi
    else
        # Missing or unparseable: restore the newest snapshot that parses.
        for candidate in $(ls -1t "$LEDGER_BACKUPS"/ledger-*.json 2>/dev/null); do
            if json_parses "$candidate"; then
                cp "$candidate" "$LEDGER" 2>/dev/null || true
                restored=$(basename "$candidate")
                break
            fi
        done
        if [ -n "$restored" ]; then
            # The bot caches state — restart it onto the restored record.
            systemctl restart telegram-bot >/dev/null 2>&1 || true
            sleep 3
            if is_active telegram-bot; then
                log_incident "ledger" "missing-or-corrupt" "restored:$restored" "healed"
            else
                log_incident "ledger" "missing-or-corrupt" "restored:$restored" "still_down"
            fi
        else
            log_incident "ledger" "missing-or-corrupt" "none-no-good-backup" "still_down"
        fi
    fi
    return 0
}

check_bot() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$BOT_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$BOT_MASTER" "$BOT_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active telegram-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start telegram-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active telegram-bot; then
            log_incident "telegram-bot" "$problem" "$action" "healed"
        else
            log_incident "telegram-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

check_arcade() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$ARCADE_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$ARCADE_MASTER" "$ARCADE_UNIT"
        action="reinstall_unit"
    fi
    if ! health_ok; then
        if [ -n "$problem" ]; then problem="${problem}+health_failed"; else problem="health_failed"; fi
        if is_active sovereign-arcade; then
            systemctl restart sovereign-arcade >/dev/null 2>&1 || true
            if [ -n "$action" ]; then action="${action}+restart"; else action="restart"; fi
        else
            systemctl start sovereign-arcade >/dev/null 2>&1 || true
            if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
        fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if health_ok; then
            log_incident "sovereign-arcade" "$problem" "$action" "healed"
        else
            log_incident "sovereign-arcade" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

refresh_one() {
    # $1 = live path, $2 = redundancy store dir for this file.
    local live="$1" store="$2"
    local base copy
    base=$(basename "$live")
    copy="$store/$base"
    [ -f "$live" ] || return 0
    if [ ! -f "$copy" ] || ! cmp -s "$live" "$copy"; then
        # Live state is the source of truth — but only a VALID live
        # file may refresh its backup.
        if valid_file "$live"; then
            cp "$live" "$copy" 2>/dev/null || true
        fi
    fi
    return 0
}

refresh_redundancy() {
    local live
    mkdir -p "$REDUNDANCY" "$SLOTS_REDUNDANCY" "$BLACKJACK_REDUNDANCY" "$POKER_REDUNDANCY" "$DND_REDUNDANCY" "$SANDY_REDUNDANCY" 2>/dev/null || true
    for live in $CRITICAL_FILES; do
        refresh_one "$live" "$REDUNDANCY"
    done
    for live in $SLOTS_CRITICAL_FILES; do
        refresh_one "$live" "$SLOTS_REDUNDANCY"
    done
    for live in $BLACKJACK_CRITICAL_FILES; do
        refresh_one "$live" "$BLACKJACK_REDUNDANCY"
    done
    for live in $POKER_CRITICAL_FILES; do
        refresh_one "$live" "$POKER_REDUNDANCY"
    done
    for live in $DND_CRITICAL_FILES; do
        refresh_one "$live" "$DND_REDUNDANCY"
    done
    for live in $SANDY_CRITICAL_FILES; do
        refresh_one "$live" "$SANDY_REDUNDANCY"
    done
    return 0
}

check_slots() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$SLOTS_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$SLOTS_MASTER" "$SLOTS_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active sovereign-slots-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start sovereign-slots-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active sovereign-slots-bot; then
            log_incident "sovereign-slots-bot" "$problem" "$action" "healed"
        else
            log_incident "sovereign-slots-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

check_blackjack() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$BLACKJACK_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$BLACKJACK_MASTER" "$BLACKJACK_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active sovereign-blackjack-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start sovereign-blackjack-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active sovereign-blackjack-bot; then
            log_incident "sovereign-blackjack-bot" "$problem" "$action" "healed"
        else
            log_incident "sovereign-blackjack-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

check_poker() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$POKER_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$POKER_MASTER" "$POKER_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active sovereign-poker-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start sovereign-poker-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active sovereign-poker-bot; then
            log_incident "sovereign-poker-bot" "$problem" "$action" "healed"
        else
            log_incident "sovereign-poker-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

check_dnd() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$DND_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$DND_MASTER" "$DND_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active sovereign-dnd-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start sovereign-dnd-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active sovereign-dnd-bot; then
            log_incident "sovereign-dnd-bot" "$problem" "$action" "healed"
        else
            log_incident "sovereign-dnd-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

check_sandy() {
    local problem="" action=""
    if [ ! -f "$ETC_DIR/$SANDY_UNIT" ]; then
        problem="unit_file_missing"
        reinstall_unit "$SANDY_MASTER" "$SANDY_UNIT"
        action="reinstall_unit"
    fi
    if ! is_active sovereign-sandy-bot; then
        if [ -n "$problem" ]; then problem="${problem}+not_active"; else problem="not_active"; fi
        systemctl start sovereign-sandy-bot >/dev/null 2>&1 || true
        if [ -n "$action" ]; then action="${action}+start"; else action="start"; fi
    fi
    if [ -n "$problem" ]; then
        sleep 3
        if is_active sovereign-sandy-bot; then
            log_incident "sovereign-sandy-bot" "$problem" "$action" "healed"
        else
            log_incident "sovereign-sandy-bot" "$problem" "$action" "still_down"
        fi
    fi
    return 0
}

while true; do
    file_guard || true
    ledger_guard || true
    check_bot || true
    check_arcade || true
    check_slots || true
    check_blackjack || true
    check_poker || true
    check_dnd || true
    check_sandy || true
    refresh_redundancy || true
    if [ "${WATCHDOG_ONCE:-0}" = "1" ]; then exit 0; fi
    sleep "$INTERVAL" || true
done
