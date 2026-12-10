#!/usr/bin/env python3
"""Sovereign Sandy bot — the Sandy house of the Sovereign Arcade.

What this is
------------
The sixth bot of James's fleet and the first of its houses. It keeps
the door of Sandy, James's live TV app. The brains are peers —
Manager, Slots, Blackjack, Poker, D&D, and the houses — different
titles, no rank, no opposition. This bot is not the manager, not
Pearl, and not James. It answers visitors on Telegram with the brain
in BRAIN.md (via Groq) and answers the house commands by code against
the ONE shared ledger.

Sandy
-----
A free, legal live-TV Android app (package com.talacore.talatv,
version 0.24.4): 11,000+ live channels from every country, 84
languages, everybody gets to watch everything. Its rules are locked:
a scan verdict labels and never removes; if it isn't available it
isn't listed; no in-app messaging, accounts, or chat. The known
frontier is FINDABILITY — search today matches the display name, the
raw name, and the group, not country, language, or alias; the
findability pass is the work in progress, and this bot says so
honestly and never claims it is done.

The door rule
-------------
Sandy IS downloadable — from the Sandy web player, whose "Get the
Sandy App" button downloads the real app from our own release shelf
(GitHub release sandy-v0.24.4). There is no store listing and no
price (it is free). That button is the ONLY download this bot ever
names; it never points anyone at a third-party download, and it
never invents a link. When someone asks how to get Sandy — by /get,
or in their own words — the ask is recorded on the record (the
shared ledger's requests, the same shape the manager's /request
writes) and flagged for James through the flags log, the same door
every flag in the fleet uses, and the reply is the door rule,
warmly and plainly: the download lives on the player's button, and
the ask is with James too.

The manager flags Sandy asks only through its model + flags log; it
has no code-level detection. This bot adds one: a small keyword-intent
matcher (SANDY_ASK_PATTERNS / is_sandy_ask) that recognises a plain
ask for the app in open conversation and routes it to the same ask
door as /get — recorded, flagged, answered by code. An ask for the
app never depends on a model's mood.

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
custom.telegram-sovereign-sandy (url_path_segment placement). It is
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
# bot (custom.telegram-sovereign-sandy), never from a file.
sys.path.insert(
    0,
    os.path.join(
        os.path.expanduser("~"),
        "workspace/custom-connectors/custom.telegram-sovereign-sandy/bin",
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

BOT_USERNAME = "TheSovereignSandyBot"
MANAGER_USERNAME = "ThefiltylumexBot"
LOBBY_URL = "https://delwinsdad436-boop.github.io/sovereign-arcade/"
HOUSE_URL = ("https://delwinsdad436-boop.github.io/sovereign-arcade/"
             "houses/sandy.html")
PLAYER_URL = ("https://delwinsdad436-boop.github.io/sovereign-arcade/"
              "houses/sandy-player.html")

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
    event.setdefault("bot", "sovereign-sandy")
    try:
        with open(INTERACTIONS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARN: could not write interaction log: {exc}", file=sys.stderr)


def log_flag(event):
    event = dict(event)
    event["ts"] = utc_now()
    event.setdefault("bot", "sovereign-sandy")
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
            "the Secure Vault now (custom.telegram-sovereign-sandy), "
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
SANDY_COMMANDS = {"start", "play", "get", "balance", "bonus", "help"}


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
        "source_brain": "sandy",
    }
    ledger.setdefault("events", []).append(entry)
    return entry


# --------------------------------------------------------------------------
# commands — answered by code against the ledger, never by the model
# --------------------------------------------------------------------------

def parse_command(text):
    """'/bonus@TheSovereignSandyBot x' -> ('bonus', 'x', 'TheSovereignSandyBot').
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
# the ask door — one of Sandy's two ways in (the other is the web
# player's own "Get the Sandy App" download button). There is no
# store listing and no price. An ask is recorded on
# the record (the shared ledger's requests, the manager's /request
# shape) and flagged for James through the flags log — the same door
# every flag in the fleet uses.
#
# The manager flags Sandy asks only through its model and its flags
# log; it has no code-level detection for them. This bot adds a small
# keyword-intent matcher for plain-language asks, so an ask for the
# app is recognised, recorded, and answered by code — never left to a
# model's mood. The patterns are kept narrow on purpose: they fire on
# a plain get/download ask aimed at Sandy or the app, and on nothing
# else (a question ABOUT Sandy is conversation, not an ask).
# --------------------------------------------------------------------------

SANDY_ASK_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"how (do|can|could) i get sandy",
        r"where (can|do|could) i (get|download) sandy",
        r"(download|install|get) (the )?sandy( app)?\b",
        r"sandy (app )?(download|apk)",
        r"(send|give) me sandy",
        r"i (want|need) sandy",
        r"can i (get|have) sandy",
        r"how (do|can|could) i get the app",
        r"download (the )?app\b",
    )
]


def is_sandy_ask(text):
    """True when a plain-language message plainly asks how to get
    Sandy. Commands are not asks here — /get is the command door, and
    it is recognised separately."""
    if not text:
        return False
    t = text.strip()
    if t.startswith("/"):
        return False
    return any(rx.search(t) for rx in SANDY_ASK_PATTERNS)


def sandy_ask_kind(text):
    """'get_command' for /get (with no foreign @suffix), 'keyword_intent'
    for a plain-language ask, else None."""
    parsed = parse_command(text)
    if parsed is not None:
        cmd, _arg, target = parsed
        if target and target.lower() != BOT_USERNAME.lower():
            return None
        return "get_command" if cmd == "get" else None
    if is_sandy_ask(text):
        return "keyword_intent"
    return None


def record_sandy_request(ledger, user_id, text, name=None, username=None):
    """Write one Sandy ask on the record — the same shape the manager's
    record_request() writes, tagged kind 'sandy-get'. Returns the
    request record."""
    player, _ = ensure_player(ledger, user_id, name, username)
    requests = ledger.setdefault("requests", [])
    record = {
        "id": f"REQ-{len(requests) + 1}",
        "player_id": user_id,
        "name": player.get("name") or name or "Player",
        "username": player.get("username") or username or "",
        "text": text,
        "kind": "sandy-get",
        "ts": utc_now(),
    }
    requests.append(record)
    return record


def sandy_get_reply(record):
    """The door rule, warmly and plainly. The one real download is
    the web player's own "Get the Sandy App" button — naming any
    other link is the one thing this house never does."""
    return (
        f"Consider it asked, {record['name']}. Sandy is a download "
        f"now — free, no store listing, no price. The one real "
        f"download is the \"Get the Sandy App\" button on the Sandy "
        f"web player: {PLAYER_URL} Your ask is on the record "
        f"({record['id']}) and flagged for James too, so he knows "
        f"you came by."
    )


def _sandy_reply(cmd, arg, ledger, user_id, name, username):
    players = ledger.setdefault("players", {})
    key = str(user_id)

    if cmd == "start":
        player, _ = ensure_player(ledger, user_id, name, username)
        if player.get("welcomed"):
            return (f"Welcome back, {player['name']}. Your stack: "
                    f"{player['balance']:,} house chips. "
                    f"/play opens the Sandy house.")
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
                f"I keep the Sandy house — the door of James's live TV "
                f"app. You're on the books: {WELCOME_CHIPS:,} house "
                f"chips on the counter to start, and the stack is one "
                f"stack across the whole arcade. House chips are free, "
                f"always. /play opens the house page; /get points you "
                f"at the app itself — the download lives on the web "
                f"player's \"Get the Sandy App\" button."
                f"{ref_note}")

    if cmd == "play":
        player = players.get(key)
        if player:
            tail = (f"Your stack: {player['balance']:,} chips — "
                    f"it rides with you.")
        else:
            tail = ("New here? /start and the house puts "
                    f"{WELCOME_CHIPS:,} chips on the counter for you.")
        return ("SANDY — THE HOUSE PAGE\n"
                f"{HOUSE_URL}\n"
                "Sandy is James's live TV app: 11,000+ free-and-legal "
                "channels from every country on Earth, in 84 "
                "languages — everybody gets to watch everything, and "
                "people find their people first, then discover "
                "outward. The page tells the whole story. The app "
                f"itself is a download — the Sandy web player carries "
                f"it: {PLAYER_URL} — its \"Get the Sandy App\" button "
                f"is the one real download, and /get points you there "
                f"too. {tail}")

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

    if cmd == "help":
        return (
            "THE SANDY HOUSE — WHAT THIS HOUSE IS\n"
            "- Sandy is James's live TV app (Android, version "
            "0.24.4): 11,000+ live channels from every country, in "
            "84 languages, from sources that give them away free and "
            "legal. A guide, a recording timer, a player for your "
            "own videos, and a book reader, in one place.\n"
            "- Everybody gets to watch everything — no shelf is "
            "closed to anyone, and conduct is the measure, always. "
            "Sandy has no messaging, no accounts, no chat inside it; "
            "people connect in their own messages.\n"
            "- Honest frontier: finding a channel by country or "
            "language is the work in progress — search today matches "
            "names and groups. The channels are there; the "
            "findability pass isn't done yet, and this house says "
            "so.\n"
            "- Sandy is downloadable from the web player — its "
            "\"Get the Sandy App\" button is the one real download "
            "(our own release shelf; no store listing, no price). "
            "/get points you there, and the ask reaches James.\n"
            "\n"
            "THE HOUSE RULES\n"
            "- Everything here is original — made by James, or made "
            "for this arcade. Nothing lifted, nothing borrowed. "
            "(R-001)\n"
            "- House chips are 100% free to play. No real money, no "
            "Stars, no ads, no pay-to-win — ever. Sandy is free the "
            "same way: no price, ever. (R-002)\n"
            "- The ledger is the truth. If it isn't in the ledger, "
            "it didn't happen.\n"
            "- Same rules for everybody. No favourites, no rigged "
            "games.\n"
            "\n"
            "SANDY HOUSE COMMANDS\n"
            "/start — join the arcade (1,000 welcome chips)\n"
            "/play — the house page, and what Sandy is\n"
            "/get — get Sandy: the player's download button, and the ask reaches James\n"
            "/balance — your chip stack\n"
            "/bonus — +250 daily chips, once a day\n"
            "/help — this\n"
            "\n"
            f"The full floor — leaderboard, your scores, invites, "
            f"requests — lives with the manager: @{MANAGER_USERNAME}."
        )

    return None


def handle_sandy_command(text, user_id, name, username):
    """Reply text if `text` is one of this house's ledger commands,
    else None. /get is NOT answered here — it goes through the ask
    door in handle_message, which also writes the flag. A command
    carrying another bot's @suffix is not ours. Loads and saves the
    shared ledger around the reply."""
    parsed = parse_command(text)
    if parsed is None:
        return None
    cmd, arg, target = parsed
    if target and target.lower() != BOT_USERNAME.lower():
        return None
    if cmd not in SANDY_COMMANDS or cmd == "get" or user_id is None:
        return None
    ledger = load_ledger()
    reply = _sandy_reply(cmd, arg, ledger, user_id, name, username)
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

    # The ask door: /get, or a plain-language ask for the app, is
    # recorded on the record and flagged for James, by code — the
    # same flag door (the flags log) every flag in the fleet uses.
    ask_kind = sandy_ask_kind(text)
    if ask_kind is not None and sender_id is not None:
        ledger = load_ledger()
        record = record_sandy_request(ledger, sender_id, text, name,
                                       username)
        save_ledger(ledger)
        reply = sandy_get_reply(record)
        log_flag(dict(base, reason="wants Sandy — get request",
                      source=ask_kind, request_id=record["id"],
                      fan_text=text, reply_sent=True))
        try:
            send_direct(chat_id, reply)
            _answered()
            log_event(dict(base, event="sandy_get_request",
                           kind=ask_kind, request_id=record["id"],
                           reply=reply, text=text))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: {sanitize(exc.description)}",
                           text=text))
        return

    # House commands are answered by the ledger, not the model.
    cmd_reply = handle_sandy_command(text, sender_id, name, username)
    if cmd_reply is not None:
        try:
            send_direct(chat_id, cmd_reply)
            _answered()
            log_event(dict(base, event="sandy_command", reply=cmd_reply,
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
    print(f"Sovereign Sandy bot started as @{me.get('username')}. "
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
    print("Sovereign Sandy bot stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
