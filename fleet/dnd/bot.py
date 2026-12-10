#!/usr/bin/env python3
"""Sovereign D&D bot — the D&D Brain of the Sovereign Arcade.

What this is
------------
The fifth bot of James's fleet and the fourth of its four game brains.
It keeps the D&D table. The five brains are peers — Manager, Slots,
Blackjack, Poker, D&D — different titles, no rank, no opposition. This
bot is not the manager, not Pearl, and not James. It answers players on
Telegram with the brain in BRAIN.md (via Groq) and answers the arcade
commands by code against the ONE shared ledger.

The table
---------
D&D runs natively here: themed rooms, each an isolated group thread
with its own world, state, and log, over one shared wallet and ledger.
Every campaign opens with a session zero; the instant default is
Skyshard Salvagers (sky islands and airships, 5e-lite SRD, levels 1-3,
theatre of mind, 4 players by default, async-friendly). The campaign
ledger — world state, character sheets, dice records, session logs —
is kept on the record. The brain also helps players build their OWN
campaigns. The web doors are the Sovereign Hearth and the Multi-Room
Directory & Campaign Configurator pages. There is NO standalone D&D
video game, and this bot never implies one.

Legal — hard law
----------------
Table content is SRD 5.1 (2014) and SRD 5.2.1 (2024/5.5e) only, both
CC-BY-4.0. Never official campaign books, settings, or
product-identity material. All campaign content is original. Open5e
and dnd5eapi are the legal data sources of record.

Native wins (spec §8, locked): no third-party dice bots, no Google
Sheets. The dice roller is built into this bot (/roll), and records
live in the brain and the shared ledger.

The ledger
----------
There is exactly one ledger: ~/workspace/telegram-bot/sovereign-ledger.json
— the manager bot's file, in the manager's shape. This bot reads and
writes that file through the same doors the cabinets and the wired
server use: a RESULT moves a balance by (payout - wager) only, and a
SCORE lands as {game, score, ts} on the player's card. A client-reported
absolute balance is never trusted. This bot never keeps a second ledger.

Token
-----
The Telegram bot token lives in the Secure Vault, registered connection
custom.telegram-sovereign-dnd (url_path_segment placement). It is
NEVER in a file, in an environment variable, or in a log. Every Bot API
call builds its URL through the connector helper (telegram_api.api_url),
which puts a surrogate in the path; Sentinel swaps in the real token on
approved egress. token.txt ships with a placeholder and is never read
for a token; if it ever holds a real-looking token the bot refuses to
start.

Anti-loop rules (fleet-wide, spec §14 — hard, not optional)
-----------------------------------------------------------
- Never answer its own echo: a message from this bot's own id is
  dropped before anything else runs.
- Never answer a bot twice in a row in a chat: once this bot has
  answered a bot in a chat, it will not answer another bot message
  there until it has answered a human.
- Bot-to-bot cooldown: 10,000 ms per bot id (the webhook v3 constant)
  between this bot's replies to the same bot.
- Route by name and command: in groups this bot speaks only when it is
  addressed — a command carrying its @username, a reply to one of its
  own messages, or a mention of its @username.

LLM backend
-----------
Groq (openai/gpt-oss-20b, free tier), through the same Secure Vault
surrogate mechanism as the manager bot (custom.groq). The system prompt
is BRAIN.md, re-read fresh for every message.

Logs
----
logs/interactions.jsonl — every event, one JSON object per line.
logs/flags.jsonl        — flagged items only (things for James).
logs/offset.txt         — last processed Telegram update id.

Stdlib only. No pip installs. Run: python3 bot.py
"""
from __future__ import annotations

import json
import os
import random
import re
import signal
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

# The Telegram credential comes from the vault-backed connector for THIS
# bot (custom.telegram-sovereign-dnd), never from a file.
sys.path.insert(
    0,
    os.path.join(
        os.path.expanduser("~"),
        "workspace/custom-connectors/custom.telegram-sovereign-dnd/bin",
    ),
)
from telegram_api import api_url as _telegram_api_url

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BRAIN_PATH = os.path.join(BASE_DIR, "BRAIN.md")
TOKEN_PATH = os.path.join(BASE_DIR, "token.txt")
LOG_DIR = os.path.join(BASE_DIR, "logs")
INTERACTIONS_LOG = os.path.join(LOG_DIR, "interactions.jsonl")
FLAGS_LOG = os.path.join(LOG_DIR, "flags.jsonl")
OFFSET_PATH = os.path.join(LOG_DIR, "offset.txt")
# The ONE shared ledger — the manager bot's file, in the manager's shape.
LEDGER_PATH = os.path.join(
    os.path.expanduser("~"), "workspace/telegram-bot/sovereign-ledger.json"
)

TOKEN_PLACEHOLDER = "PASTE_YOUR_BOT_TOKEN_HERE"
GROQ_API = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_MAX_TOKENS = 512  # reasoning model: 256 starves it with a big system prompt
REPLY_MAX_CHARS = 800
POLL_TIMEOUT = 30
HOLDING_REPLY = "That's one for James — I'll pass it along to him."
ALLOWED_UPDATES = ["message"]

# James's Telegram user id. A message from this id is James himself.
OWNER_ID = 8959187782

BOT_USERNAME = "TheSovereignDnDBot"
MANAGER_USERNAME = "ThefiltylumexBot"
LOBBY_URL = "https://delwinsdad436-boop.github.io/sovereign-arcade/"
HEARTH_URL = ("https://delwinsdad436-boop.github.io/sovereign-arcade/"
              "hubs/sovereign-hearth.html")
DIRECTORY_URL = ("https://delwinsdad436-boop.github.io/sovereign-arcade/"
                 "lobbies/multi-room-directory-campaign-configurator.html")

# Anti-loop: webhook v3's bot-to-bot cooldown, 10,000 ms per bot id.
BOT_COOLDOWN = timedelta(milliseconds=10000)

# --- backstop heuristics (the model is the primary judge; these catch
# what it misses). Kept narrow on purpose: a wrong flag is cheap, a
# wrong skip hides a player. Same patterns as the manager bot. ---
SKIP_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"send (me )?money",
        r"double your (bitcoin|crypto|money)",
        r"crypto giveaway",
        r"click (the )?link to claim",
        r"you (have|'ve) won",
        r"claim your prize",
        r"western union",
    )
]
FLAG_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"\blawyer\b",
        r"\battorney\b",
        r"\bcourt\b",
        r"lawsuit",
        r"child support",
        r"\bcustody\b",
        r"can i (talk|speak) to james",
        r"let me talk to james",
        r"is james (there|available|around)",
        r"what'?s your address",
        r"your phone number",
        r"where do you live",
    )
]

STOP = False


def _signal_handler(signum, frame):
    global STOP
    STOP = True


# --------------------------------------------------------------------------
# small utilities
# --------------------------------------------------------------------------

def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sanitize(text):
    """Redact anything that looks like a bot token before it can be logged."""
    if not isinstance(text, str):
        text = str(text)
    text = re.sub(r"bot\d+:[A-Za-z0-9_-]{20,}", "bot<REDACTED>", text)
    text = re.sub(r"\d{6,}:[A-Za-z0-9_-]{20,}", "<TOKEN_REDACTED>", text)
    return text


def log_event(event):
    event = dict(event)
    event["ts"] = utc_now()
    event.setdefault("bot", "sovereign-dnd")
    try:
        with open(INTERACTIONS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARN: could not write interaction log: {exc}", file=sys.stderr)


def log_flag(event):
    event = dict(event)
    event["ts"] = utc_now()
    event.setdefault("bot", "sovereign-dnd")
    try:
        with open(FLAGS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARN: could not write flags log: {exc}", file=sys.stderr)


def truncate(text, limit=REPLY_MAX_CHARS):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return (cut or text[:limit]).rstrip() + "…"


# --------------------------------------------------------------------------
# token + brain
# --------------------------------------------------------------------------

def check_token_file():
    """token.txt must stay a placeholder. A real-looking token in it is
    refused: the token lives in the Secure Vault now, never in a file."""
    try:
        with open(TOKEN_PATH, encoding="utf-8") as f:
            content = f.read().strip()
    except OSError:
        return None
    if not content or content == TOKEN_PLACEHOLDER:
        return None
    if ":" in content and len(content) >= 30:
        return (
            "token.txt holds a real-looking bot token. The token lives in "
            "the Secure Vault now (custom.telegram-sovereign-dnd), "
            "never in a file. Remove it from token.txt and restart."
        )
    return None


def tg_url(method):
    """Build a Bot API URL through the vault-backed connector."""
    try:
        return _telegram_api_url(method)
    except Exception as exc:
        raise TelegramError(0, f"Telegram credential unavailable: {sanitize(exc)}")


def load_brain(cache):
    """Read BRAIN.md fresh; fall back to the cached copy on read error."""
    try:
        with open(BRAIN_PATH, encoding="utf-8") as f:
            text = f.read()
        if len(text) < 500:
            raise ValueError("BRAIN.md too short to be a brain")
        cache["text"] = text
        return text
    except Exception as exc:
        if cache.get("text"):
            print(f"WARN: BRAIN.md re-read failed ({exc}); using cached copy",
                  file=sys.stderr)
            return cache["text"]
        raise


# --------------------------------------------------------------------------
# Telegram API (stdlib urllib; proxy comes from the environment)
# --------------------------------------------------------------------------

class TelegramError(Exception):
    def __init__(self, code, description):
        super().__init__(f"Telegram {code}: {description}")
        self.code = code
        self.description = description


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def tg_request(method, params=None, timeout=60):
    """POST a Bot API method. The URL carries the vault surrogate, never
    the real token. Never logs the URL."""
    url = tg_url(method)
    data = json.dumps(params or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "curl/8.5.0")
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")
            out = json.loads(body)
            raise TelegramError(
                out.get("error_code", exc.code),
                out.get("description", f"HTTP {exc.code}"),
            )
        except (ValueError, UnicodeDecodeError):
            raise TelegramError(exc.code, f"HTTP {exc.code}")
    except urllib.error.URLError as exc:
        raise TelegramError(0, f"network error: {sanitize(exc.reason)}")
    if not out.get("ok"):
        raise TelegramError(
            out.get("error_code", 0), out.get("description", "unknown error")
        )
    return out.get("result")


# --------------------------------------------------------------------------
# Groq (same Secure Vault surrogate flow as the manager bot)
# --------------------------------------------------------------------------

class GroqError(Exception):
    def __init__(self, status, message):
        super().__init__(f"Groq {status}: {message}")
        self.status = status
        self.message = message


def groq_chat(system_prompt, user_text):
    """One chat completion. Returns (content, usage dict)."""
    try:
        sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
        from dynamic_credentials import add_surrogate_to_request
    except Exception as exc:
        raise GroqError(0, f"credential helper unavailable: {sanitize(exc)}")
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
        "max_tokens": GROQ_MAX_TOKENS,
        "temperature": 0.3,
    }
    req = urllib.request.Request(
        GROQ_API + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "curl/8.5.0")
    try:
        add_surrogate_to_request(req, "custom.groq", allowed_hosts=["api.groq.com"])
    except Exception as exc:
        raise GroqError(0, f"credential surrogate failed: {sanitize(exc)}")
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(req, timeout=60) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            detail = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            detail = f"HTTP {exc.code}"
        raise GroqError(exc.code, sanitize(detail))
    except urllib.error.URLError as exc:
        raise GroqError(0, f"network error: {sanitize(exc.reason)}")
    choice = (out.get("choices") or [{}])[0]
    content = (choice.get("message") or {}).get("content") or ""
    if content.strip():
        return content, out.get("usage") or {}
    # Reasoning models can spend the whole token budget thinking and come
    # back empty. One retry with a doubled budget before giving up.
    payload["max_tokens"] = GROQ_MAX_TOKENS * 2
    req = urllib.request.Request(
        GROQ_API + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "curl/8.5.0")
    try:
        add_surrogate_to_request(req, "custom.groq", allowed_hosts=["api.groq.com"])
    except Exception as exc:
        raise GroqError(0, f"credential surrogate failed: {sanitize(exc)}")
    try:
        with opener.open(req, timeout=60) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            detail = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            detail = f"HTTP {exc.code}"
        raise GroqError(exc.code, sanitize(detail))
    except urllib.error.URLError as exc:
        raise GroqError(0, f"network error: {sanitize(exc.reason)}")
    choice = (out.get("choices") or [{}])[0]
    content = (choice.get("message") or {}).get("content") or ""
    return content, out.get("usage") or {}


# --------------------------------------------------------------------------
# reply parsing + heuristics
# --------------------------------------------------------------------------

def parse_model_reply(text):
    """Split a model reply into (action, flag_reason, reply_text).

    action: 'reply' | 'flag' | 'skip'
    """
    if text is None:
        return ("flag", "empty reply from model", HOLDING_REPLY)
    t = text.strip()
    if not t:
        return ("flag", "empty reply from model", HOLDING_REPLY)
    if t.upper() == "SKIP":
        return ("skip", "spam/scam/abuse/money", "")
    lines = t.splitlines()
    if lines and lines[0].upper().startswith("FLAG:"):
        reason = lines[0][5:].strip() or "flagged by model"
        body = "\n".join(lines[1:]).strip() or HOLDING_REPLY
        return ("flag", reason, body)
    return ("reply", "", t)


def heuristic(text):
    """Backstop only — the model is the primary judge."""
    for rx in SKIP_PATTERNS:
        if rx.search(text):
            return ("skip", f"heuristic: {rx.pattern}")
    for rx in FLAG_PATTERNS:
        if rx.search(text):
            return ("flag", f"heuristic: {rx.pattern}")
    return ("reply", "")


# --------------------------------------------------------------------------
# persistent state (poll offset)
# --------------------------------------------------------------------------

def load_offset():
    try:
        with open(OFFSET_PATH, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_offset(offset):
    try:
        with open(OFFSET_PATH, "w", encoding="utf-8") as f:
            f.write(str(offset))
    except OSError as exc:
        print(f"WARN: could not save offset: {exc}", file=sys.stderr)


# --------------------------------------------------------------------------
# The shared ledger — the manager's file, the manager's shape, the same
# doors the cabinets and the wired server use. One balance per player
# across the whole arcade. House chips are play money (R-002).
# --------------------------------------------------------------------------

WELCOME_CHIPS = 1000
DAILY_BONUS_CHIPS = 250
REFERRAL_CHIPS = 250
BONUS_INTERVAL = timedelta(hours=24)
DND_COMMANDS = {"start", "play", "balance", "bonus", "roll", "help"}


def load_ledger():
    try:
        with open(LEDGER_PATH, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("players"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"players": {}}


def save_ledger(data):
    try:
        tmp = LEDGER_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, sort_keys=True)
        os.replace(tmp, LEDGER_PATH)
    except OSError as exc:
        print(f"WARN: could not save shared ledger: {exc}", file=sys.stderr)


def _player_record(name, username):
    return {
        "name": name or "Player",
        "username": username or "",
        "balance": 0,
        "welcomed": False,
        "joined": utc_now(),
        "last_bonus": None,
        "referred_by": None,
        "scores": [],
    }


def ensure_player(ledger, user_id, name=None, username=None):
    """Return (player, created). Creates the record if missing."""
    players = ledger.setdefault("players", {})
    player = players.get(str(user_id))
    if player is None:
        player = _player_record(name, username)
        players[str(user_id)] = player
        return player, True
    if name:
        player["name"] = name
    if username:
        player["username"] = username
    return player, False


def record_score(ledger, user_id, game, score, name=None, username=None):
    """The SCORE door: one {game, score, ts} entry on the player's card —
    the exact record the manager's record_score() writes."""
    player, _ = ensure_player(ledger, user_id, name, username)
    player.setdefault("scores", []).append(
        {"game": str(game), "score": score, "ts": utc_now()})
    return player


def record_result(ledger, user_id, game, wager, payout, detail=None,
                  name=None, username=None):
    """The RESULT door: a settled hand. The ledger moves the balance by
    (payout - wager) only, clamped at zero, and appends a game_result
    event — the exact shape the wired server writes. A reported absolute
    balance is never an input here, so it can never be trusted by
    accident."""
    player, _ = ensure_player(ledger, user_id, name, username)
    wager = int(wager) if wager is not None else 0
    payout = int(payout) if payout is not None else 0
    net = payout - wager
    player["balance"] = max(0, player.get("balance", 0) + net)
    entry = {
        "ts": utc_now(),
        "type": "game_result",
        "player": user_id,
        "game": game,
        "wager": wager,
        "payout": payout,
        "chips": net,
        "balance_after": player["balance"],
        "detail": detail or f"Hand settled (wager {wager}, payout {payout})",
        "source_brain": "dnd",
    }
    ledger.setdefault("events", []).append(entry)
    return entry


# --------------------------------------------------------------------------
# commands — answered by code against the ledger, never by the model
# --------------------------------------------------------------------------

def parse_command(text):
    """'/bonus@TheSovereignDnDBot x' -> ('bonus', 'x', 'TheSovereignDnDBot').
    The third element is the @suffix target, '' when there is none.
    None if the text is not a command at all."""
    if not text:
        return None
    t = text.strip()
    if not t.startswith("/"):
        return None
    parts = t.split()
    head = parts[0][1:]
    target = ""
    if "@" in head:
        head, target = head.split("@", 1)
    head = head.lower()
    if not head:
        return None
    arg = " ".join(parts[1:]) if len(parts) > 1 else ""
    return head, arg, target


# --------------------------------------------------------------------------
# the dice roller — native to this brain (spec §8: no third-party dice
# bots). Every roll answered in a chat is on the record by being in the
# chat; nothing is rolled in secret.
# --------------------------------------------------------------------------

ROLL_MAX_DICE = 20
ROLL_MAX_SIDES = 1000
ROLL_MAX_MODIFIER = 10000
_ROLL_RE = re.compile(
    r"^\s*(\d*)\s*d\s*(\d+)\s*(?:([+-])\s*(\d+))?\s*$", re.I)


def parse_roll(spec):
    """Parse '2d6+3', 'd20', '1d8-1' -> (count, sides, modifier).
    Returns None when the spec is not a dice expression at all, and
    raises ValueError with a plain reason when it parses but breaks a
    cap."""
    if not spec:
        return None
    m = _ROLL_RE.match(spec.strip())
    if m is None:
        return None
    count = int(m.group(1)) if m.group(1) else 1
    sides = int(m.group(2))
    modifier = int(m.group(4)) if m.group(4) else 0
    if m.group(3) == "-":
        modifier = -modifier
    if count < 1:
        raise ValueError("a roll needs at least 1 die")
    if count > ROLL_MAX_DICE:
        raise ValueError(f"the table cap is {ROLL_MAX_DICE} dice at once")
    if sides < 2:
        raise ValueError("a die needs at least 2 sides")
    if sides > ROLL_MAX_SIDES:
        raise ValueError(f"the table cap is {ROLL_MAX_SIDES} sides")
    if abs(modifier) > ROLL_MAX_MODIFIER:
        raise ValueError(
            f"the table cap is a ±{ROLL_MAX_MODIFIER} modifier")
    return count, sides, modifier


def roll_dice(spec, rng=None):
    """Roll a dice expression and return the reply text: the individual
    rolls, the modifier, and the total. Returns a usage or cap message
    for anything that is not a rollable spec."""
    if rng is None:
        rng = random
    try:
        parsed = parse_roll(spec)
    except ValueError as exc:
        return f"No roll — {exc}. Try /roll 2d6+3 or /roll d20."
    if parsed is None:
        return ("Roll like this: /roll 2d6+3, /roll d20, /roll 1d8-1. "
                f"Up to {ROLL_MAX_DICE} dice, up to {ROLL_MAX_SIDES} "
                "sides, one modifier.")
    count, sides, modifier = parsed
    rolls = [rng.randint(1, sides) for _ in range(count)]
    total = sum(rolls) + modifier
    label = f"{count}d{sides}"
    if modifier > 0:
        label += f"+{modifier}"
    elif modifier < 0:
        label += f"{modifier}"
    mod_text = ""
    if modifier > 0:
        mod_text = f" + {modifier}"
    elif modifier < 0:
        mod_text = f" - {abs(modifier)}"
    return (f"🎲 {label}: [{', '.join(str(r) for r in rolls)}]"
            f"{mod_text} = {total}")


def _dnd_reply(cmd, arg, ledger, user_id, name, username):
    players = ledger.setdefault("players", {})
    key = str(user_id)

    if cmd == "start":
        player, _ = ensure_player(ledger, user_id, name, username)
        if player.get("welcomed"):
            return (f"Welcome back, {player['name']}. Your stack: "
                    f"{player['balance']:,} house chips. "
                    f"/play opens the wing.")
        player["balance"] += WELCOME_CHIPS
        player["welcomed"] = True
        ref_note = ""
        ref_id = None
        if arg.startswith("ref_"):
            try:
                ref_id = int(arg[4:])
            except ValueError:
                ref_id = None
        if (ref_id is not None and ref_id != user_id
                and player.get("referred_by") is None):
            player["referred_by"] = ref_id
            inviter, _ = ensure_player(ledger, ref_id)
            inviter["balance"] += REFERRAL_CHIPS
            ref_note = (" A friend brought you in — they just earned "
                        f"+{REFERRAL_CHIPS} chips for it.")
        return (f"Welcome to the Sovereign Arcade, {player['name']}. "
                f"I'm the D&D Brain — I keep the table and the campaign "
                f"ledger. You're on the books: {WELCOME_CHIPS:,} house "
                f"chips on the counter to start, and the stack is one "
                f"stack across the whole arcade. House chips are free, "
                f"always. /play opens the wing — the Hearth, the "
                f"Directory, and how a table starts in a group thread "
                f"with me."
                f"{ref_note}")

    if cmd == "play":
        player = players.get(key)
        if player:
            tail = (f"Your stack: {player['balance']:,} chips — "
                    f"it rides with you.")
        else:
            tail = ("New here? /start and the house puts "
                    f"{WELCOME_CHIPS:,} chips on the counter for you.")
        return ("THE D&D WING\n"
                f"- The Sovereign Hearth — the wing's home: {HEARTH_URL}\n"
                f"- The Multi-Room Directory & Campaign Configurator — "
                f"every room, and Session Zero for new campaigns: "
                f"{DIRECTORY_URL}\n"
                "The tables themselves play in group threads here on "
                "Telegram, with me keeping the world, the sheets, and "
                "the dice. Add me to a group, open with a session zero "
                "— or take the one-tap default, Skyshard Salvagers, "
                "and board the airship. There is no standalone D&D "
                f"video game; the table is the game. {tail}")

    if cmd == "balance":
        player = players.get(key)
        if not player:
            return ("You're not on the books yet. /start and the house "
                    f"puts {WELCOME_CHIPS:,} house chips on the counter "
                    "for you.")
        return (f"{player['name']}, your stack: "
                f"{player['balance']:,} house chips.")

    if cmd == "bonus":
        player = players.get(key)
        if not player:
            return ("You're not on the books yet. /start first — the "
                    f"house puts {WELCOME_CHIPS:,} chips on the counter, "
                    "then /bonus is yours once a day.")
        now = datetime.now(timezone.utc)
        last = player.get("last_bonus")
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
            except ValueError:
                last_dt = None
            if last_dt is not None:
                remaining = (last_dt + BONUS_INTERVAL) - now
                if remaining.total_seconds() > 0:
                    total = int(remaining.total_seconds())
                    hours, rem = divmod(total, 3600)
                    minutes = rem // 60
                    return (f"Already claimed, {player['name']} — the "
                            f"daily +{DAILY_BONUS_CHIPS} lands again in "
                            f"{hours}h {minutes:02d}m. Your stack stands "
                            f"at {player['balance']:,} chips.")
        player["balance"] += DAILY_BONUS_CHIPS
        player["last_bonus"] = now.isoformat()
        return (f"+{DAILY_BONUS_CHIPS} daily chips, {player['name']} — "
                f"new stack: {player['balance']:,} house chips. "
                f"Free, like everything here.")

    if cmd == "roll":
        return roll_dice(arg)

    if cmd == "help":
        return (
            "THE D&D WING — WHAT THIS BRAIN DOES\n"
            "- I run D&D tables natively on Telegram: themed rooms, "
            "each an isolated group thread with its own world, state, "
            "and log — over the one shared wallet and ledger.\n"
            "- Every campaign opens with a session zero: the party, "
            "the world, the tone, the table's boundaries — agreed and "
            "written down before the first roll. The instant default "
            "is Skyshard Salvagers: sky islands and airships, 5e-lite "
            "SRD, levels 1-3, theatre of mind, four players, "
            "async-friendly.\n"
            "- The campaign ledger keeps world state, character "
            "sheets, dice records, and session logs on the record. "
            "And I help players build their OWN campaigns, not just "
            "play.\n"
            "- Rules at the table are SRD 5.1 and SRD 5.2.1 only "
            "(CC-BY-4.0), and every campaign here is original. There "
            "is no standalone D&D video game — the table is the game.\n"
            "\n"
            "THE HOUSE RULES\n"
            "- Everything here is original — made by James, or made for "
            "this arcade. Nothing lifted, nothing borrowed. (R-001)\n"
            "- House chips are 100% free to play. No real money, no "
            "Stars, no ads, no pay-to-win — ever. (R-002)\n"
            "- The ledger is the truth. If it isn't in the ledger, it "
            "didn't happen.\n"
            "- Same rules for everybody. No favourites, no rigged "
            "games.\n"
            "\n"
            "D&D WING COMMANDS\n"
            "/start — join the arcade (1,000 welcome chips)\n"
            "/play — the wing's doors: the Hearth and the Directory\n"
            "/roll — roll dice: /roll 2d6+3, /roll d20 (in a group, "
            "the roll is on the record)\n"
            "/balance — your chip stack\n"
            "/bonus — +250 daily chips, once a day\n"
            "/help — this\n"
            "\n"
            f"The full floor — leaderboard, your scores, invites, "
            f"requests — lives with the manager: @{MANAGER_USERNAME}."
        )

    return None


def handle_dnd_command(text, user_id, name, username):
    """Reply text if `text` is one of this floor's commands, else None.
    A command carrying another bot's @suffix is not ours. Loads and
    saves the shared ledger around the reply."""
    parsed = parse_command(text)
    if parsed is None:
        return None
    cmd, arg, target = parsed
    if target and target.lower() != BOT_USERNAME.lower():
        return None
    if cmd not in DND_COMMANDS or user_id is None:
        return None
    ledger = load_ledger()
    reply = _dnd_reply(cmd, arg, ledger, user_id, name, username)
    if reply is not None:
        save_ledger(ledger)
    return reply


# --------------------------------------------------------------------------
# anti-loop — the fleet rules, enforced before anything answers
# --------------------------------------------------------------------------

def new_anti_loop_state():
    """chat_last_bot: chat_id -> the bot id we last answered in that chat
    (cleared when we answer a human). bot_last_reply: bot id -> datetime
    of our last reply to that bot, in any chat."""
    return {"chat_last_bot": {}, "bot_last_reply": {}}


def anti_loop_block(state, chat_id, sender_id, sender_is_bot, now=None):
    """None when we may answer; a reason string when a fleet rule says
    stay silent. Humans are never blocked by these rules."""
    if not sender_is_bot:
        return None
    if state["chat_last_bot"].get(chat_id) is not None:
        return "bot_twice_in_a_row"
    last = state["bot_last_reply"].get(sender_id)
    if last is not None:
        if now is None:
            now = datetime.now(timezone.utc)
        if now - last < BOT_COOLDOWN:
            return "bot_cooldown"
    return None


def anti_loop_note(state, chat_id, sender_id, sender_is_bot, now=None):
    """Record a reply we just sent, so the rules above can see it."""
    if sender_is_bot:
        state["chat_last_bot"][chat_id] = sender_id
        state["bot_last_reply"][sender_id] = (
            now or datetime.now(timezone.utc))
    else:
        state["chat_last_bot"].pop(chat_id, None)


# --------------------------------------------------------------------------
# update handling
# --------------------------------------------------------------------------

def fan_label(msg):
    frm = msg.get("from") or {}
    name = frm.get("first_name") or frm.get("username") or "Player"
    username = frm.get("username") or ""
    return name, username


def send_direct(chat_id, text):
    return tg_request("sendMessage", {"chat_id": chat_id, "text": text})


def is_own_message(msg, ctx):
    """Our own echo: the sender is this bot. Checked by id, and by
    username as a backstop for before the id is known."""
    frm = msg.get("from") or {}
    bot_id = ctx.get("bot_id")
    if bot_id is not None and frm.get("id") == bot_id:
        return True
    uname = (frm.get("username") or "").lower()
    return bool(uname) and uname == BOT_USERNAME.lower() and bool(frm.get("is_bot"))


def addressed_to_us(msg, text, ctx):
    """Route by name and command. Private chats: everything is for us.
    Groups: only a command carrying our @username, a reply to one of our
    messages, or a mention of our @username. A command carrying another
    bot's @suffix is never for us, anywhere."""
    parsed = parse_command(text)
    if parsed and parsed[2] and parsed[2].lower() != BOT_USERNAME.lower():
        return False
    chat_type = (msg.get("chat") or {}).get("type")
    if chat_type == "private":
        return True
    if parsed and parsed[2] and parsed[2].lower() == BOT_USERNAME.lower():
        return True
    reply = msg.get("reply_to_message") or {}
    bot_id = ctx.get("bot_id")
    if bot_id is not None and (reply.get("from") or {}).get("id") == bot_id:
        return True
    if text and f"@{BOT_USERNAME}".lower() in text.lower():
        return True
    return False


def handle_message(update, ctx):
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type")
    text = msg.get("text")
    frm = msg.get("from") or {}
    sender_id = frm.get("id")
    sender_is_bot = bool(frm.get("is_bot"))
    name, username = fan_label(msg)
    base = {
        "event": "message",
        "chat_id": chat_id,
        "fan": username or name,
        "owner": sender_id == OWNER_ID,
    }

    # Rule zero: never answer our own echo.
    if is_own_message(msg, ctx):
        log_event(dict(base, event="own_echo_ignored", text=text))
        return
    if not text:
        log_event(dict(base, event="non_text_message",
                       kind=msg.get("photo") and "photo"
                       or msg.get("sticker") and "sticker"
                       or msg.get("voice") and "voice"
                       or "other"))
        return

    # Route by name and command: in groups we speak when spoken to.
    if not addressed_to_us(msg, text, ctx):
        log_event(dict(base, event="ignored_unaddressed",
                       chat_type=chat_type, text=text))
        return

    # The fleet anti-loop rules, before any answering machinery.
    block = anti_loop_block(ctx["anti_loop"], chat_id, sender_id,
                            sender_is_bot)
    if block is not None:
        log_event(dict(base, event="anti_loop_block", reason=block,
                       text=text))
        return

    def _answered():
        anti_loop_note(ctx["anti_loop"], chat_id, sender_id, sender_is_bot)

    # Heuristic backstop before the model.
    h_action, h_reason = heuristic(text)
    if h_action == "skip":
        log_event(dict(base, event="skipped", reason=h_reason, text=text))
        log_flag(dict(base, reason=h_reason, source="heuristic",
                      fan_text=text, reply_sent=False))
        return

    # Arcade commands are answered by the ledger, not the model.
    cmd_reply = handle_dnd_command(text, sender_id, name, username)
    if cmd_reply is not None:
        try:
            send_direct(chat_id, cmd_reply)
            _answered()
            log_event(dict(base, event="dnd_command", reply=cmd_reply,
                           text=text))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: {sanitize(exc.description)}",
                           text=text))
        return

    brain = load_brain(ctx["brain_cache"])
    who = "James (owner)" if sender_id == OWNER_ID else name
    user_text = f"[{who}] {text}"
    try:
        model_text, usage = groq_chat(brain, user_text)
    except GroqError as exc:
        log_event(dict(base, event="llm_error",
                       error=sanitize(exc), text=text))
        log_flag(dict(base, reason=f"LLM failed: {sanitize(exc)}",
                      source="llm_error", fan_text=text, reply_sent=True))
        try:
            send_direct(chat_id, HOLDING_REPLY)
            _answered()
            log_event(dict(base, event="reply_sent", action="flag",
                           flag_reason="llm_error", reply=HOLDING_REPLY,
                           text=text))
        except TelegramError as terr:
            log_event(dict(base, event="reply_rejected",
                           error=f"{terr.code}: {sanitize(terr.description)}",
                           text=text))
        return

    action, reason, body = parse_model_reply(model_text)
    if h_action == "flag" and action != "flag":
        # Heuristic catches what the model missed; when the model already
        # flagged, its richer reason stands.
        action, reason, body = "flag", h_reason, HOLDING_REPLY
    if action == "skip":
        log_event(dict(base, event="skipped", reason=reason, text=text,
                       model=GROQ_MODEL, usage=usage))
        log_flag(dict(base, reason=reason, source="model",
                      fan_text=text, reply_sent=False))
        return

    body = truncate(body)
    try:
        send_direct(chat_id, body)
        _answered()
        log_event(dict(base, event="reply_sent", action=action,
                       flag_reason=reason or None, reply=body,
                       model=GROQ_MODEL, usage=usage, text=text))
        if action == "flag":
            log_flag(dict(base, reason=reason, source="model",
                          fan_text=text, reply_sent=True))
    except TelegramError as exc:
        if exc.code == 429:
            # Respect the wait once, then try again; a failed retry is
            # logged and the message stays in the log for James.
            log_event(dict(base, event="rate_limited",
                           error=sanitize(exc.description), text=text))
            time.sleep(5)
            try:
                send_direct(chat_id, body)
                _answered()
                log_event(dict(base, event="reply_sent", action=action,
                               flag_reason=reason or None, reply=body,
                               model=GROQ_MODEL, usage=usage, text=text,
                               retried=True))
                if action == "flag":
                    log_flag(dict(base, reason=reason, source="model",
                                  fan_text=text, reply_sent=True))
                return
            except TelegramError as exc2:
                log_event(dict(base, event="reply_rejected",
                               error=f"{exc2.code}: "
                                     f"{sanitize(exc2.description)}",
                               text=text))
                return
        log_event(dict(base, event="reply_rejected",
                       error=f"{exc.code}: {sanitize(exc.description)}",
                       text=text))
        if action == "flag":
            log_flag(dict(base, reason=reason, source="model",
                          fan_text=text, reply_sent=False,
                          note="reply rejected by Telegram"))


def handle_update(update, ctx):
    if "message" in update:
        handle_message(update, ctx)
        return
    if "edited_message" in update:
        msg = update["edited_message"]
        name, username = fan_label(msg)
        log_event({"event": "message_edited",
                   "chat_id": (msg.get("chat") or {}).get("id"),
                   "fan": username or name,
                   "text": msg.get("text")})
        return
    log_event({"event": "ignored_update",
               "keys": sorted(update.keys())})


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def check_config():
    """Validate the vault credential (live getMe) + brain + log dir.
    No polling. Exit code 0/2."""
    os.makedirs(LOG_DIR, exist_ok=True)
    err = check_token_file()
    if err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    try:
        me = tg_request("getMe")
    except TelegramError as exc:
        print(f"ERROR: Telegram credential check failed: {exc.code}: "
              f"{sanitize(exc.description)}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: Telegram credential check failed: {sanitize(exc)}",
              file=sys.stderr)
        return 2
    try:
        brain = load_brain({})
    except Exception as exc:
        print(f"ERROR: cannot load BRAIN.md: {exc}", file=sys.stderr)
        return 2
    print(f"OK: bot @{me.get('username')} (id {me.get('id')}), "
          f"BRAIN.md loaded ({len(brain)} chars), logs in {LOG_DIR}")
    return 0


def main():
    global STOP
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)
    if len(sys.argv) > 1 and sys.argv[1] == "--check-config":
        return check_config()

    os.makedirs(LOG_DIR, exist_ok=True)
    err = check_token_file()
    if err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    try:
        load_brain({"text": ""})
    except Exception as exc:
        print(f"ERROR: cannot load BRAIN.md: {exc}", file=sys.stderr)
        return 2
    try:
        me = tg_request("getMe")
    except TelegramError as exc:
        print(f"ERROR: cannot reach Telegram as the bot (getMe): "
              f"{exc.code}: {sanitize(exc.description)}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: cannot reach Telegram as the bot (getMe): "
              f"{sanitize(exc)}", file=sys.stderr)
        return 2

    ctx = {
        "brain_cache": {"text": ""},
        "bot_id": me.get("id"),
        "anti_loop": new_anti_loop_state(),
    }
    load_brain(ctx["brain_cache"])
    offset = load_offset()
    log_event({"event": "bot_started", "model": GROQ_MODEL,
               "bot_username": me.get("username"), "bot_id": me.get("id"),
               "offset": offset})
    print(f"Sovereign D&D bot started as @{me.get('username')}. "
          f"Polling for messages (offset {offset}). Logs in {LOG_DIR}",
          flush=True)

    backoff = 5
    while not STOP:
        try:
            updates = tg_request(
                "getUpdates",
                {"offset": offset, "timeout": POLL_TIMEOUT,
                 "allowed_updates": ALLOWED_UPDATES},
                timeout=POLL_TIMEOUT + 15,
            )
        except TelegramError as exc:
            log_event({"event": "poll_error",
                       "error": f"{exc.code}: {sanitize(exc.description)}"})
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
            continue
        except Exception as exc:  # never let the poll loop die
            log_event({"event": "poll_error",
                       "error": sanitize(exc)[:300]})
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
            continue
        backoff = 5
        for update in updates or []:
            try:
                handle_update(update, ctx)
            except Exception as exc:  # a poison update must not kill the bot
                log_event({"event": "handler_error",
                           "update_id": update.get("update_id"),
                           "error": sanitize(exc)[:300]})
            offset = update.get("update_id", offset) + 1
            save_offset(offset)
            if STOP:
                break

    log_event({"event": "bot_stopped", "offset": offset})
    print("Sovereign D&D bot stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
