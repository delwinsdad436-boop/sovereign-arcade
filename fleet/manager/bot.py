#!/usr/bin/env python3
"""Telegram Chat Automation bot — James's DM assistant (@Thefiltylumex).

What this is
------------
James's fans DM him on Telegram. Telegram's Chat Automation lets a bot
connected to his account answer those private DMs on his behalf. This
program is that bot. It long-polls Telegram for business updates, answers
fans with the brain in BRAIN.md (via Groq), and logs everything so Pearl
can write digests from the log.

What this is NOT
----------------
It is not Pearl. It is not James. It is a frontline instance carrying
Pearl's public-safe brain, like the TikTok AI. It never pretends to be
James, never claims to be Pearl, never answers from anything except
BRAIN.md, and never touches personal information (no health, legal,
family, money, address, or phone).

Token
-----
The Telegram bot token lives in the Secure Vault, registered connection
custom.telegram (url_path_segment placement). It is NEVER in a file, in
an environment variable, or in a log. Every Bot API call builds its URL
through the connector helper (telegram_api.api_url), which puts a
surrogate in the path; Sentinel swaps in the real token on approved
egress. token.txt ships with a placeholder and is never read for a
token; if it ever holds a real-looking token the bot refuses to start.

LLM backend
------------
Groq (openai/gpt-oss-20b, free tier), through the same Secure Vault
surrogate mechanism as the verified Groq helper. The system prompt is
BRAIN.md, re-read fresh for every message so James's approved brain is
always what the bot knows.

Logs (the digest loop runs on these)
------------------------------------
logs/interactions.jsonl — every event, one JSON object per line.
logs/flags.jsonl        — flagged items only (things for James).
logs/offset.txt         — last processed Telegram update id (resume point).
logs/connections.json   — business-connection rights (can_reply).

The Sovereign Arcade command layer (/start, /play, /balance, /bonus,
/invite, /leaderboard, /scores, /help, /request) is answered by code,
not the model, against sovereign-ledger.json — the shared chip ledger.
House chips are play money: 100% free, no real money anywhere in the
arcade. /request writes a player's ask into the ledger and flags it for
James; /poll (James only) posts a native Telegram poll in the chat and
records it in the ledger's events, votes included — every poll answer
lands against its poll in the ledger, one current vote per player,
with changes and retractions marked rather than erased. Everything
transparent: there are no private books.

Stdlib only. No pip installs. Run: python3 bot.py
"""

from __future__ import annotations

import json
import os
import re
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

# The Telegram credential comes from the vault-backed connector, never
# from a file. telegram_api lives beside the connector doc.
sys.path.insert(
    0,
    os.path.join(
        os.path.expanduser("~"), "workspace/custom-connectors/custom.telegram/bin"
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
CONNECTIONS_PATH = os.path.join(LOG_DIR, "connections.json")
LEDGER_PATH = os.path.join(BASE_DIR, "sovereign-ledger.json")

TOKEN_PLACEHOLDER = "PASTE_YOUR_BOT_TOKEN_HERE"
GROQ_API = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_MAX_TOKENS = 512  # reasoning model: 256 starves it with a big system prompt
REPLY_MAX_CHARS = 800
POLL_TIMEOUT = 30
HOLDING_REPLY = "That's one for James — I'll pass it along to him."
ALLOWED_UPDATES = [
    "business_connection",
    "business_message",
    "edited_business_message",
    "deleted_business_messages",
    "message",
    "poll_answer",
]

# James's Telegram user id (from the live business_connection). A direct
# message from this id is James himself talking to his own bot.
OWNER_ID = 8959187782

# --- backstop heuristics (the model is the primary judge; these catch
# what it misses). Kept narrow on purpose: a wrong flag is cheap, a
# wrong skip hides a fan. ---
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
    try:
        with open(INTERACTIONS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARN: could not write interaction log: {exc}", file=sys.stderr)


def log_flag(event):
    event = dict(event)
    event["ts"] = utc_now()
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
            "the Secure Vault now (custom.telegram), never in a file. "
            "Remove it from token.txt and restart."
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
# Groq (same Secure Vault surrogate flow as the verified groq helper)
# --------------------------------------------------------------------------

class GroqError(Exception):
    def __init__(self, status, message):
        super().__init__(f"Groq {status}: {message}")
        self.status = status
        self.message = message


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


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
# persistent state (offset + business-connection rights)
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


def load_connections():
    try:
        with open(CONNECTIONS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_connections(state):
    try:
        tmp = CONNECTIONS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, sort_keys=True)
        os.replace(tmp, CONNECTIONS_PATH)
    except OSError as exc:
        print(f"WARN: could not save connections: {exc}", file=sys.stderr)


# --------------------------------------------------------------------------
# Sovereign Arcade — command layer + shared chip ledger
#
# The arcade commands are answered by code against the ledger, never by
# the model: a balance is a fact, and facts come from the record. House
# chips are play money — 100% free to play (house rule R-002), so no
# real money ever moves here. Games will report scores through
# record_score() when they are wired in; until then the ledger already
# tracks players, chips, bonuses, and referrals for real.
# --------------------------------------------------------------------------

BOT_USERNAME = "ThefiltylumexBot"
WELCOME_CHIPS = 1000
DAILY_BONUS_CHIPS = 250
REFERRAL_CHIPS = 250
BONUS_INTERVAL = timedelta(hours=24)
ARCADE_COMMANDS = {
    "start", "play", "arcade", "balance", "bonus",
    "invite", "leaderboard", "scores", "help", "request",
}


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
        print(f"WARN: could not save arcade ledger: {exc}", file=sys.stderr)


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
    """The door games report through: one score on a player's card."""
    player, _ = ensure_player(ledger, user_id, name, username)
    player.setdefault("scores", []).append(
        {"game": str(game), "score": score, "ts": utc_now()})
    return player


def command_rest(text):
    """Everything after the command head: '/request a racing game' ->
    'a racing game'. '' when the command stands alone."""
    if not text:
        return ""
    parts = text.strip().split(None, 1)
    return parts[1].strip() if len(parts) > 1 else ""


# --- the request channel -------------------------------------------------
# /request is the ask door: a player asks for a game, suggests a feature,
# or proposes a poll, and the ask lands in the ledger and is flagged for
# James. James's standing promise for the channel: "if someone wants
# something and we can, it's minutes."

_REQUEST_POLL_WORDS = ("poll", "vote", "voting", "ballot")
_REQUEST_GAME_WORDS = (
    "game", "slots", "slot machine", "blackjack", "poker", "d&d", "dnd",
    "dungeon", "racing", "race", "fighter", "fighting", "shooter",
    "puzzle", "maze", "chess", "tetris", "blockcraft", "minecraft",
    "terraria", "platformer", "rpg", "casino", "dice",
)


def classify_request(text):
    """A simple kind tag for a request: 'poll-idea' when the ask is for
    a vote, 'game' when it names a game or a game's territory, 'other'
    when there is nothing readable to tag, else 'input' (the default —
    features, fixes, and everything else a player brings)."""
    t = (text or "").lower()
    if not any(ch.isalpha() for ch in t):
        return "other"
    if any(w in t for w in _REQUEST_POLL_WORDS):
        return "poll-idea"
    if any(w in t for w in _REQUEST_GAME_WORDS):
        return "game"
    return "input"


def record_request(ledger, user_id, text, name=None, username=None):
    """Write one request on the record. Returns the request record."""
    player, _ = ensure_player(ledger, user_id, name, username)
    requests = ledger.setdefault("requests", [])
    record = {
        "id": f"REQ-{len(requests) + 1}",
        "player_id": user_id,
        "name": player.get("name") or name or "Player",
        "username": player.get("username") or username or "",
        "text": text,
        "kind": classify_request(text),
        "ts": utc_now(),
    }
    requests.append(record)
    return record


def _request_reply(rest, ledger, user_id, name, username):
    """(reply, record) for /request. record is None when the command
    carried no text — then the reply is the how-to, and nothing is
    written down."""
    if not rest:
        return (
            "One line is all it takes:\n"
            "- Ask for a game: /request a racing game with night tracks\n"
            "- Suggest a feature: /request bigger buttons on the slots\n"
            "- Propose a poll: /request poll — which game opens first?\n"
            "Every request lands in the ledger and is flagged for James.",
            None,
        )
    record = record_request(ledger, user_id, rest, name, username)
    reply = (
        f"On the record, {record['name']} — request {record['id']} "
        f"({record['kind']}) is written in the ledger and flagged for "
        f"James. His rule, in his words: \"if someone wants something "
        f"and we can, it's minutes.\" If it's doable, it moves fast."
    )
    return reply, record


def parse_command(text):
    """'/bonus@ThefiltylumexBot x' -> ('bonus', 'x'). None if the text
    is not a command at all."""
    if not text:
        return None
    t = text.strip()
    if not t.startswith("/"):
        return None
    parts = t.split()
    head = parts[0][1:].split("@")[0].lower()
    if not head:
        return None
    arg = parts[1] if len(parts) > 1 else ""
    return head, arg


def _arcade_reply(cmd, arg, ledger, user_id, name, username):
    players = ledger.setdefault("players", {})
    key = str(user_id)

    if cmd == "start":
        player, _ = ensure_player(ledger, user_id, name, username)
        if player.get("welcomed"):
            return (f"Welcome back, {player['name']}. Your stack: "
                    f"{player['balance']:,} house chips. "
                    f"/play when you're ready.")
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
                f"You're on the books — {WELCOME_CHIPS:,} house chips on "
                f"the counter to start. House chips are free, always."
                f"{ref_note} /play steps onto the floor; /help has the "
                f"house rules.")

    if cmd in ("play", "arcade"):
        player = players.get(key)
        if player:
            tail = (f"Your stack: {player['balance']:,} chips — "
                    f"it rides with you.")
        else:
            tail = ("New here? /start and the house puts "
                    f"{WELCOME_CHIPS:,} chips on the counter for you.")
        return ("The Sovereign Arcade floor is open. The games are built "
                "and being wired into this bot — the ledger is live right "
                "now, so your chips, bonuses, and scores are already on "
                f"the record. {tail}")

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

    if cmd == "invite":
        player, _ = ensure_player(ledger, user_id, name, username)
        link = f"https://t.me/{BOT_USERNAME}?start=ref_{user_id}"
        return (f"Your door into the arcade, {player['name']}:\n{link}\n"
                f"Every new player who walks in through your link puts "
                f"+{REFERRAL_CHIPS} chips on your stack. Bring your "
                f"people.")

    if cmd == "leaderboard":
        rows = []
        for p in players.values():
            for s in p.get("scores", []):
                rows.append((s.get("score", 0), p.get("name", "Player"),
                             s.get("game", "")))
        if not rows:
            return ("No scores on the board yet. When the games start "
                    "reporting, every score lands here — the ledger is "
                    "the truth.")
        rows.sort(key=lambda r: r[0], reverse=True)
        lines = ["Sovereign Arcade — Top Scores"]
        for i, (score, pname, game) in enumerate(rows[:10], 1):
            lines.append(f"{i}. {pname} — {score:,} ({game})")
        return "\n".join(lines)

    if cmd == "scores":
        player = players.get(key)
        if not player or not player.get("scores"):
            return ("Nothing on your card yet. Your scores land here the "
                    "moment the games start reporting to the ledger.")
        lines = [f"Your scores, {player['name']}:"]
        for s in list(reversed(player["scores"]))[:10]:
            lines.append(f"- {s.get('game', '')} — {s.get('score', 0):,}")
        return "\n".join(lines)

    if cmd == "help":
        return (
            "THE SOVEREIGN ARCADE — HOUSE RULES\n"
            "- Everything here is original — made by James, or made for "
            "this arcade. Nothing lifted, nothing borrowed. (R-001)\n"
            "- House chips are 100% free to play. No real money, no "
            "Stars, no ads, no pay-to-win — ever. (R-002)\n"
            "- The ledger is the truth. If it isn't in the ledger, it "
            "didn't happen.\n"
            "- Same rules for everybody. No favourites, no rigged "
            "games.\n"
            "\n"
            "COMMANDS\n"
            "/start — join the arcade (1,000 welcome chips)\n"
            "/play — step onto the floor (or /arcade)\n"
            "/balance — your chip stack\n"
            "/bonus — +250 daily chips, once a day\n"
            "/invite — your referral link (+250 per new player you "
            "bring in)\n"
            "/leaderboard — the top 10 scores\n"
            "/scores — your scores\n"
            "/request — ask for a game, suggest a feature, propose a "
            "poll (written down, flagged for James)\n"
            "/help — this"
        )

    return None


def handle_arcade_command(text, user_id, name, username):
    """Reply text if `text` is a known arcade command, else None.
    Loads and saves the ledger around the reply. A recorded /request is
    also flagged for James through the flags log — the same door every
    other flag uses, so he sees requests without watching the bot."""
    parsed = parse_command(text)
    if parsed is None:
        return None
    cmd, arg = parsed
    if cmd not in ARCADE_COMMANDS or user_id is None:
        return None
    ledger = load_ledger()
    if cmd == "request":
        reply, record = _request_reply(
            command_rest(text), ledger, user_id, name, username)
        save_ledger(ledger)
        if record is not None:
            log_flag({
                "reason": f"player request ({record['kind']})",
                "source": "request",
                "fan": record["username"] or record["name"],
                "fan_text": record["text"],
                "request_id": record["id"],
                "reply_sent": True,
            })
        return reply
    reply = _arcade_reply(cmd, arg, ledger, user_id, name, username)
    if reply is not None:
        save_ledger(ledger)
    return reply


# --------------------------------------------------------------------------
# /poll — the owner puts a question to the floor
#
# James alone runs polls: next-game votes, D&D session-zero genre and
# table votes. A poll is not a reply — it is a native Telegram poll
# posted in the current chat — so it is handled here, with the chat in
# hand, instead of through the reply-text command layer. Every poll is
# recorded in the ledger's events. Non-owners get a polite refusal and
# a pointer at /request.
# --------------------------------------------------------------------------

POLL_MIN_OPTIONS = 2
POLL_MAX_OPTIONS = 6
POLL_USAGE = (
    "Put it like this:\n"
    "/poll Which game opens first? | Slots | Blackjack | Poker\n"
    "A question, then 2 to 6 options split by | — the floor votes "
    "right here in the chat."
)
POLL_REFUSAL = (
    "Polls are James's call — he puts the questions to the floor. "
    "Want a vote on something? /request it: every request is written "
    "down and flagged for him."
)


def parse_poll_spec(rest):
    """'Question? | A | B' -> (question, [options]); None when the
    shape is wrong (no question, or not 2–6 non-empty options, or a
    piece over Telegram's length limits)."""
    if not rest:
        return None
    parts = [p.strip() for p in rest.split("|")]
    question = parts[0]
    options = [p for p in parts[1:] if p]
    if not question or not (POLL_MIN_OPTIONS <= len(options)
                            <= POLL_MAX_OPTIONS):
        return None
    if len(question) > 300 or any(len(o) > 100 for o in options):
        return None
    return question, options


def handle_poll_command(text, user_id, name, username, chat_id,
                        bcid=None):
    """Handle /poll in whichever chat it arrived in. Returns True when
    `text` was a /poll command — poll posted, refusal sent, or usage
    sent — and False when it was not a /poll command at all."""
    parsed = parse_command(text)
    if parsed is None or parsed[0] != "poll":
        return False

    def _send(msg):
        if bcid:
            return send_reply(bcid, chat_id, msg)
        return send_direct(chat_id, msg)

    base = {"chat_id": chat_id, "fan": username or name, "text": text}
    if user_id != OWNER_ID:
        try:
            _send(POLL_REFUSAL)
            log_event(dict(base, event="poll_refused", reply=POLL_REFUSAL))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: "
                                 f"{sanitize(exc.description)}"))
        return True

    spec = parse_poll_spec(command_rest(text))
    if spec is None:
        try:
            _send(POLL_USAGE)
            log_event(dict(base, event="poll_usage", reply=POLL_USAGE))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: "
                                 f"{sanitize(exc.description)}"))
        return True

    question, options = spec
    params = {"chat_id": chat_id, "question": question,
              "options": options, "is_anonymous": False}
    if bcid:
        params["business_connection_id"] = bcid
    try:
        sent = tg_request("sendPoll", params)
    except TelegramError as exc:
        log_event(dict(base, event="reply_rejected",
                       error=f"{exc.code}: {sanitize(exc.description)}"))
        return True
    poll_id = ((sent or {}).get("poll") or {}).get("id")
    ledger = load_ledger()
    ledger.setdefault("events", []).append({
        "type": "poll",
        "poll_id": poll_id,
        "question": question,
        "options": options,
        "chat_id": chat_id,
        "by": user_id,
        "ts": utc_now(),
        "votes": [],
    })
    save_ledger(ledger)
    log_event(dict(base, event="poll_created", question=question,
                   options=options, poll_id=poll_id))
    return True


# --------------------------------------------------------------------------
# poll votes — the record includes how the floor voted
#
# James's ruling: "everything transparent." A poll's votes are part of
# the record like everything else, so each poll_answer lands in the
# ledger against the poll it belongs to, matched by poll id. The shape
# is deliberately simple and honest: a poll event carries a `votes`
# list; each entry is one player's vote with a status — "current",
# "superseded" (they changed it), or "retracted" (they took it back).
# A change never overwrites: the old entry stays, marked, and the new
# vote is appended. One current vote per player per poll, and the full
# history is always readable. There are no private books.
# --------------------------------------------------------------------------

def record_poll_vote(ledger, poll_id, user, option_ids):
    """Write one poll_answer into the ledger. Returns 'recorded',
    'changed', 'retracted', or 'unknown_poll' (no poll event carries
    that id — the caller logs it and nothing is written)."""
    if poll_id is None:
        return "unknown_poll"
    poll = None
    for event in ledger.get("events", []):
        if (event.get("type") == "poll"
                and event.get("poll_id") is not None
                and str(event.get("poll_id")) == str(poll_id)):
            poll = event
            break
    if poll is None:
        return "unknown_poll"
    user = user or {}
    user_id = user.get("id")
    options = poll.get("options") or []
    votes = poll.setdefault("votes", [])
    current = None
    for entry in votes:
        if (entry.get("user_id") == user_id
                and entry.get("status") == "current"):
            current = entry
            break
    if not option_ids:
        # Telegram sends an empty option list when a vote is retracted.
        if current is not None:
            current["status"] = "retracted"
            current["retracted_ts"] = utc_now()
        return "retracted"
    if current is not None:
        current["status"] = "superseded"
        current["superseded_ts"] = utc_now()
    votes.append({
        "user_id": user_id,
        "name": user.get("first_name") or user.get("username") or "Player",
        "username": user.get("username") or "",
        "option_ids": list(option_ids),
        "options": [options[i] for i in option_ids
                    if isinstance(i, int) and 0 <= i < len(options)],
        "ts": utc_now(),
        "status": "current",
    })
    return "changed" if current is not None else "recorded"


def handle_poll_answer(update):
    """A vote on one of James's polls. Lands in the ledger against its
    poll; an answer for a poll the ledger doesn't know is logged, never
    fatal."""
    answer = update.get("poll_answer") or {}
    poll_id = answer.get("poll_id")
    user = answer.get("user") or {}
    option_ids = answer.get("option_ids") or []
    ledger = load_ledger()
    outcome = record_poll_vote(ledger, poll_id, user, option_ids)
    if outcome != "unknown_poll":
        save_ledger(ledger)
    log_event({
        "event": "poll_answer",
        "poll_id": poll_id,
        "fan": user.get("username") or user.get("first_name"),
        "option_ids": list(option_ids),
        "outcome": outcome,
    })


# --------------------------------------------------------------------------
# update handling
# --------------------------------------------------------------------------

def fan_label(msg):
    frm = msg.get("from") or {}
    name = frm.get("first_name") or frm.get("username") or "Fan"
    username = frm.get("username") or ""
    return name, username


def send_reply(bcid, chat_id, text):
    return tg_request(
        "sendMessage",
        {"business_connection_id": bcid, "chat_id": chat_id, "text": text},
    )


def send_direct(chat_id, text):
    """Reply in a direct chat with the bot itself (no business
    connection). Replies go out as the bot, not as James."""
    return tg_request("sendMessage", {"chat_id": chat_id, "text": text})


def handle_business_message(update, ctx):
    msg = update.get("business_message") or {}
    bcid = msg.get("business_connection_id") or ""
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type")
    text = msg.get("text")
    name, username = fan_label(msg)
    base = {
        "event": "business_message",
        "bcid": bcid,
        "chat_id": chat_id,
        "fan": username or name,
    }
    if chat_type != "private":
        log_event(dict(base, event="ignored_non_private", chat_type=chat_type))
        return
    if not text:
        log_event(dict(base, event="non_text_message",
                       kind=msg.get("photo") and "photo"
                       or msg.get("sticker") and "sticker"
                       or msg.get("voice") and "voice"
                       or "other"))
        return
    conn = ctx["connections"].get(bcid)
    if not conn or not conn.get("can_reply"):
        log_event(dict(base, event="no_reply_rights", text=text))
        log_flag(dict(base, reason="no reply rights for this connection",
                      source="rights", fan_text=text, reply_sent=False))
        return

    # Heuristic backstop before the model.
    h_action, h_reason = heuristic(text)
    if h_action == "skip":
        log_event(dict(base, event="skipped", reason=h_reason, text=text))
        log_flag(dict(base, reason=h_reason, source="heuristic",
                      fan_text=text, reply_sent=False))
        return

    # /poll is the owner's alone and posts a native poll, not a reply.
    if handle_poll_command(text, (msg.get("from") or {}).get("id"),
                           name, username, chat_id, bcid=bcid):
        return

    # Arcade commands are answered by the ledger, not the model.
    cmd_reply = handle_arcade_command(
        text, (msg.get("from") or {}).get("id"), name, username)
    if cmd_reply is not None:
        try:
            send_reply(bcid, chat_id, cmd_reply)
            log_event(dict(base, event="arcade_command", reply=cmd_reply,
                           text=text))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: {sanitize(exc.description)}",
                           text=text))
        return

    brain = load_brain(ctx["brain_cache"])
    user_text = f"[{name}] {text}"
    try:
        model_text, usage = groq_chat(brain, user_text)
    except GroqError as exc:
        log_event(dict(base, event="llm_error",
                       error=sanitize(exc), text=text))
        log_flag(dict(base, reason=f"LLM failed: {sanitize(exc)}",
                      source="llm_error", fan_text=text, reply_sent=True))
        try:
            send_reply(bcid, chat_id, HOLDING_REPLY)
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
        send_reply(bcid, chat_id, body)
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
                send_reply(bcid, chat_id, body)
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
                               error=f"{exc2.code}: {sanitize(exc2.description)}",
                               text=text))
                return
        log_event(dict(base, event="reply_rejected",
                       error=f"{exc.code}: {sanitize(exc.description)}",
                       text=text))
        if action == "flag":
            log_flag(dict(base, reason=reason, source="model",
                          fan_text=text, reply_sent=False,
                          note="reply rejected by Telegram"))


def handle_direct_message(update, ctx):
    """A message sent straight to @ThefiltylumexBot (not a business DM).
    Same brain, same FLAG/SKIP rules, same logging. Lets James talk to
    his own bot — and lets a fan reach the bot by its name. Replies go
    out as the bot itself, not as James."""
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type")
    text = msg.get("text")
    sender_id = (msg.get("from") or {}).get("id")
    is_owner = sender_id == OWNER_ID
    name, username = fan_label(msg)
    base = {
        "event": "direct_message",
        "chat_id": chat_id,
        "fan": username or name,
        "owner": is_owner,
    }
    if chat_type != "private":
        log_event(dict(base, event="ignored_non_private", chat_type=chat_type))
        return
    if not text:
        log_event(dict(base, event="non_text_message",
                       kind=msg.get("photo") and "photo"
                       or msg.get("sticker") and "sticker"
                       or msg.get("voice") and "voice"
                       or "other"))
        return

    # Heuristic backstop before the model.
    h_action, h_reason = heuristic(text)
    if h_action == "skip":
        log_event(dict(base, event="skipped", reason=h_reason, text=text))
        log_flag(dict(base, reason=h_reason, source="heuristic",
                      fan_text=text, reply_sent=False))
        return

    # /poll is the owner's alone and posts a native poll, not a reply.
    if handle_poll_command(text, sender_id, name, username, chat_id):
        return

    # Arcade commands are answered by the ledger, not the model.
    cmd_reply = handle_arcade_command(text, sender_id, name, username)
    if cmd_reply is not None:
        try:
            send_direct(chat_id, cmd_reply)
            log_event(dict(base, event="arcade_command", reply=cmd_reply,
                           text=text))
        except TelegramError as exc:
            log_event(dict(base, event="reply_rejected",
                           error=f"{exc.code}: {sanitize(exc.description)}",
                           text=text))
        return

    brain = load_brain(ctx["brain_cache"])
    who = "James (owner)" if is_owner else name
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
                               error=f"{exc2.code}: {sanitize(exc2.description)}",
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
    if "business_connection" in update:
        conn = update["business_connection"]
        bcid = conn.get("id") or ""
        ctx["connections"][bcid] = {
            "can_reply": bool(conn.get("can_reply")),
            "is_enabled": bool(conn.get("is_enabled", True)),
            "user_id": (conn.get("user") or {}).get("id"),
        }
        save_connections(ctx["connections"])
        log_event({"event": "business_connection", "bcid": bcid,
                   "can_reply": conn.get("can_reply"),
                   "is_enabled": conn.get("is_enabled", True)})
        return
    if "business_message" in update:
        handle_business_message(update, ctx)
        return
    if "message" in update:
        handle_direct_message(update, ctx)
        return
    if "poll_answer" in update:
        handle_poll_answer(update)
        return
    if "edited_business_message" in update:
        msg = update["edited_business_message"]
        name, username = fan_label(msg)
        log_event({"event": "message_edited",
                   "bcid": msg.get("business_connection_id") or "",
                   "chat_id": (msg.get("chat") or {}).get("id"),
                   "fan": username or name,
                   "text": msg.get("text")})
        return
    if "deleted_business_messages" in update:
        d = update["deleted_business_messages"]
        log_event({"event": "messages_deleted",
                   "bcid": d.get("business_connection_id") or "",
                   "chat_id": d.get("chat", {}).get("id"),
                   "message_ids": d.get("message_ids")})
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
        "connections": load_connections(),
        "brain_cache": {"text": ""},
    }
    load_brain(ctx["brain_cache"])
    offset = load_offset()
    log_event({"event": "bot_started", "model": GROQ_MODEL,
               "bot_username": me.get("username"), "bot_id": me.get("id"),
               "connections_known": len(ctx["connections"]),
               "offset": offset})
    print(f"Telegram DM bot started as @{me.get('username')}. Polling for "
          f"business updates (offset {offset}). Logs in {LOG_DIR}",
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
    print("Telegram DM bot stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
