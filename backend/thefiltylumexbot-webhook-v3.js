/**
* The Sovereign Arcade -- @ThefiltylumexBot Webhook & Manager Brain Server
* Zero-dependency Node.js (18+) server connecting:
* - Telegram Bot Webhook (/telegram/webhook)
* - Sovereign Arcade Bus / Hub Event Endpoint (/arcade/event)
* - Shared Ledger & Memory JSON Persistence (sovereign-ledger.json)
* - Groq (openai/gpt-oss-20b) Conversational Manager + Gatekeeper
*
* Environment Variables:
* BOT_TOKEN        - Telegram Bot API token from @BotFather
* WEBHOOK_SECRET - Secret token for X-Telegram-Bot-Api-Secret-Token header
* GROQ_API_KEY     - Groq API key for openai/gpt-oss-20b
* LOBBY_URL        - Hosted HTTPS URL of the Mini App Lobby / Universal Wiring Hub
* OWNER_CHAT_ID - James's Telegram user/chat ID for creator submission approvals
* PORT             - Server port (default: 3000)
*/
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = Number(process.env.PORT || 3000);
const BOT_TOKEN = process.env.BOT_TOKEN || '';
const WEBHOOK_SECRET = process.env.WEBHOOK_SECRET || '';
const GROQ_API_KEY = process.env.GROQ_API_KEY || '';
const LOBBY_URL = process.env.LOBBY_URL || 'https://your-arcade-domain.example/lobby.html';
const OWNER_CHAT_ID = process.env.OWNER_CHAT_ID || '';
const BOT_USERNAME = 'ThefiltylumexBot';

const WELCOME_BONUS = 1000;
const DAILY_BONUS = 250;
const REFERRAL_BONUS = 250;

// ONE LEDGER (launch wiring, 2026-12-08): this server reads and writes the
// SAME ledger file as the live Python bot (~/workspace/telegram-bot/bot.py).
// The file's shape is the Python bot's shape — players keyed by id, each
// with balance + a scores list — and this server adapts to it, never the
// other way around. LEDGER_FILE env var can override the path.
const LEDGER_FILE = process.env.LEDGER_FILE
  || path.resolve(__dirname, '..', '..', 'telegram-bot', 'sovereign-ledger.json');

// Static floor: the recovered games/lobbies/hubs and the bus/gamepad files
// are served by this same process, under the same origin as /arcade/event.
const STATIC_ROOT = path.resolve(__dirname, '..');
const STATIC_MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.md': 'text/plain; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8'
};

// Rate-limit map to prevent Bot-to-Bot infinite loops
const rateLimitMap = new Map();

// ---------------------------------------------------------------------------
// Persistent Shared Ledger — the Python bot's shape, shared by both processes
//
// File shape (owned by bot.py; this server adapts to it):
//   {
//     "players": {
//        "<telegram id>": {
//           "name": str, "username": str (no @), "balance": int,
//           "welcomed": bool, "joined": iso, "last_bonus": iso|null,
//           "referred_by": id|null,
//           "scores": [ { "game": str, "score": number, "ts": iso } ]
//        }
//     },
//     "requests": [ ... ],   // written by bot.py; preserved untouched here
//     "events":   [ ... ]    // polls live here (bot.py); game events are
//                            // appended with their own "type" values, which
//                            // bot.py's poll matching (type === "poll")
//                            // never confuses with polls
//   }
// Any other top-level keys present in the file are preserved verbatim on
// every save: both processes load the whole document and write it back.
// Writes are atomic (tmp file + rename), mirroring bot.py's save_ledger.
// ---------------------------------------------------------------------------
function loadMemory() {
  try {
     const raw = fs.readFileSync(LEDGER_FILE, 'utf8');
     const parsed = JSON.parse(raw);
     if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        if (!parsed.players || typeof parsed.players !== 'object' || Array.isArray(parsed.players)) {
           parsed.players = {};
        }
        return parsed;
     }
  } catch (err) {
     // Missing or unreadable ledger: start from an empty book rather than
     // crashing the floor. (bot.py does the same.)
  }
  return { players: {} };
}

function saveMemory(mem) {
  const tmp = LEDGER_FILE + '.tmp-node';
  fs.writeFileSync(tmp, JSON.stringify(mem, null, 1), 'utf8');
  fs.renameSync(tmp, LEDGER_FILE);
}

// Append a non-poll entry to the shared events list (the audit trail for
// game-side movements: results, jackpots, disputes, referrals via the bus).
function appendEvent(mem, event) {
  if (!Array.isArray(mem.events)) mem.events = [];
  mem.events.push(Object.assign({ ts: new Date().toISOString() }, event));
  return event;
}

// Normalize the many player shapes the bus dialects send:
//   Telegram user object { id, first_name, last_name, username }
//   Canonical-bus object { id, name, username: "@name" }
//   A bare display-name string ("Player 1") — keyed "name:<name>" so the
//   record stays stable per name; a bare numeric string is a Telegram id.
function normalizePlayerInfo(info) {
  if (!info) return { id: 'local-player', name: 'Player 1', username: '' };
  if (typeof info === 'string') {
     if (/^\d+$/.test(info)) return { id: info, name: info, username: '' };
     return { id: 'name:' + info, name: info, username: '' };
  }
  const id = info.id != null && info.id !== ''
     ? String(info.id)
     : (info.name ? 'name:' + info.name : 'local-player');
  const name = info.name
     || [info.first_name, info.last_name].filter(Boolean).join(' ')
     || info.username
     || ('Player ' + id);
  const username = info.username ? String(info.username).replace(/^@/, '') : '';
  return { id, name, username };
}

// Mirror of bot.py's ensure_player + _player_record: a fresh record holds
// balance 0 and welcomed:false — the welcome chips are granted by /start
// (see grantWelcome), never silently at record creation, exactly as the
// live bot does it. Existing records keep every field bot.py put there.
function ensurePlayer(mem, user) {
  const info = normalizePlayerInfo(user);
  const pid = info.id;
  let player = mem.players[pid];
  let isNew = false;
  if (!player) {
     isNew = true;
     player = {
        name: info.name,
        username: info.username,
        balance: 0,
        welcomed: false,
        joined: new Date().toISOString(),
        last_bonus: null,
        referred_by: null,
        scores: []
     };
     mem.players[pid] = player;
  } else {
     if (info.name && info.name !== pid) player.name = info.name;
     if (info.username) player.username = info.username;
     if (!Array.isArray(player.scores)) player.scores = [];
     if (typeof player.balance !== 'number') player.balance = Number(player.balance) || 0;
  }
  return { pid, isNew, player };
}

// The /start grant, mirroring bot.py's _arcade_reply("start"): +1,000
// welcome chips once, and +250 to the inviter when a ref_ link brought a
// genuinely new player in. Returns a note string for the greeting.
function grantWelcome(mem, pid, referrerId) {
  const player = mem.players[pid];
  if (!player || player.welcomed) return '';
  player.balance += WELCOME_BONUS;
  player.welcomed = true;
  let note = '';
  const refId = referrerId != null && referrerId !== '' ? String(referrerId) : null;
  if (refId && refId !== pid && player.referred_by == null && mem.players[refId]) {
     player.referred_by = /^\d+$/.test(refId) ? Number(refId) : refId;
     mem.players[refId].balance += REFERRAL_BONUS;
     appendEvent(mem, {
        type: 'referral',
        player: refId,
        referred: pid,
        chips: REFERRAL_BONUS,
        balance_after: mem.players[refId].balance,
        source_brain: 'manager'
     });
     note = ` A friend brought you in — they just earned +${REFERRAL_BONUS} chips for it.`;
  }
  return note;
}

// ---------------------------------------------------------------------------
// Telegram Bot API & Groq Helpers
// ---------------------------------------------------------------------------
async function tgCall(method, body) {
  if (!BOT_TOKEN) return null;
  const res = await fetch(`https://api.telegram.org/bot${BOT_TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  return res.json().catch(() => null);
}

async function sendMessage(chatId, text, extra = {}) {
  return tgCall('sendMessage', {
    chat_id: chatId,
    text,
    parse_mode: 'Markdown',
    ...extra
  });
}

async function askGroqManager(userText, playerContext) {
  if (!GROQ_API_KEY) {
    return 'I am the Sovereign Arcade Manager. Use /play to open the arcade, /balance for your chips, or /help for house rules.';
  }
  const systemPrompt = [
    'You are the Runner and Manager of The Sovereign Arcade (@ThefiltylumexBot).',
    'You work for James, who owns the arcade. You are a partner, not a slave: plain-spoken, warm to fair players, firm on rules.',
    'House rules: 100% free-to-play house chips, zero paywalls; original or self-made AI games, music, and videos only (no stolen or copyrighted corporate rips).',
    'Gatekeeper rule: genuine players and creators get through; scammers, bots, and bad actors get nothing back. Judge by conduct.',
    `Current player context: ${JSON.stringify(playerContext)}`,
    'Keep replies concise, plain, and helpful.'
  ].join('\n');

  try {
    const res = await fetch('https://api.groq.com/openai/v1/chat/completions', {
      method: 'POST',
      headers: {
         'Content-Type': 'application/json',
         'Authorization': `Bearer ${GROQ_API_KEY}`
      },
      body: JSON.stringify({
         model: 'openai/gpt-oss-20b',
         messages: [
           { role: 'system', content: systemPrompt },
           { role: 'user', content: userText }
         ],
         max_tokens: 350,
         temperature: 0.6
      })
    });
    const data = await res.json();
    return data?.choices?.[0]?.message?.content?.trim() || 'Use /play to open the Sovereign Arcade.';
  } catch (err) {
    return 'Use /play to open the Sovereign Arcade or /help to view the rules.';
  }
}

// ---------------------------------------------------------------------------
// Command Handlers (/start, /play, /balance, /leaderboard, /bonus, /invite, /scores, /help, /submit)
// ---------------------------------------------------------------------------
async function handleCommand(msg, mem) {
  const chatId = msg.chat.id;
  const text = (msg.text || '').trim();
  const [rawCmd, ...args] = text.split(/\s+/);
  const cmd = rawCmd.split('@')[0].toLowerCase();
  const argText = args.join(' ');

  let referrerId = null;
  if (cmd === '/start' && argText.startsWith('ref_')) {
    referrerId = argText.slice(4);
  }

  const { pid, player } = ensurePlayer(mem, msg.from);
  const alreadyWelcomed = !!player.welcomed;
  const refNote = cmd === '/start' ? grantWelcome(mem, pid, referrerId) : '';
  saveMemory(mem);

  if (cmd === '/start') {
    const greeting = alreadyWelcomed
       ? `Welcome back, ${player.name}! Your current balance is *${player.balance.toLocaleString()}* chips.`
       : `Welcome to *The Sovereign Arcade*, ${player.name}! You've been credited *+${WELCOME_BONUS.toLocaleString()}* welcome chips.${refNote}`;
    return sendMessage(chatId, `${greeting}\n\nTap below to hit the floor, check the Creator Library, or connect a Bluetooth controller.`, {
       reply_markup: {
         inline_keyboard: [[{ text: '[arcade] Open Sovereign Arcade', web_app: { url: LOBBY_URL } }]]
       }
    });
  }

  if (cmd === '/play' || cmd === '/arcade') {
    return sendMessage(chatId, 'The floor is open. Launch the lobby for all cabinets, the Creator Library, and Controller Hub:', {
       reply_markup: {
         inline_keyboard: [[{ text: '[game] Launch Arcade Lobby', web_app: { url: LOBBY_URL } }]]
       }
    });
  }

  if (cmd === '/balance') {
    return sendMessage(
       chatId,
       `[chips] *${player.name}'s Ledger Balance*\nChips: *${player.balance.toLocaleString()}*`
    );
  }

  if (cmd === '/bonus') {
    const now = Date.now();
    const last = player.last_bonus ? Date.parse(player.last_bonus) : 0;
    const hoursSince = (now - last) / (1000 * 60 * 60);
    if (last && hoursSince < 24) {
       const hoursLeft = Math.ceil(24 - hoursSince);
       return sendMessage(chatId, `[wait] Daily bonus already claimed. Come back in *${hoursLeft}h* for your next +${DAILY_BONUS} chips.`);
    }
    player.last_bonus = new Date(now).toISOString();
    player.balance += DAILY_BONUS;
    saveMemory(mem);
    return sendMessage(chatId, `[gift] *+${DAILY_BONUS} chips* added! New balance: *${player.balance.toLocaleString()}*.`);
  }

  if (cmd === '/invite') {
    const link = `https://t.me/${BOT_USERNAME}?start=ref_${pid}`;
    return sendMessage(
       chatId,
       `[invite] *Invite a Friend (+${REFERRAL_BONUS} chips)*\nShare your link:\n\`${link}\`\n\nWhen they walk in, the ledger credits you automatically.`
    );
  }

  if (cmd === '/leaderboard') {
    // Same read bot.py's /leaderboard makes: every player's scores,
    // flattened and ranked.
    const rows = [];
    for (const [ownerId, p] of Object.entries(mem.players)) {
       for (const s of (p.scores || [])) {
          rows.push({ player: ownerId, name: p.name || ownerId, game: s.game, score: s.score });
       }
    }
    const top = rows.sort((a, b) => b.score - a.score).slice(0, 10);
    if (!top.length) {
       return sendMessage(chatId, '[trophy] No scores posted yet. Open /play and set the first record!');
    }
    const lines = top.map((s, idx) => `${idx + 1}. *${s.name}* -- ${s.game}: *${Number(s.score).toLocaleString()}*`);
    return sendMessage(chatId, `[trophy] *Sovereign Arcade Leaderboard*\n\n${lines.join('\n')}`);
  }

  if (cmd === '/scores') {
    const mine = (player.scores || [])
       .slice()
       .sort((a, b) => b.score - a.score)
       .slice(0, 10);
    if (!mine.length) {
       return sendMessage(chatId, '[scores] You have no recorded scores yet. Hit /play to get on the board!');
    }
    const lines = mine.map((s) => `* *${s.game}*: ${Number(s.score).toLocaleString()} (${(s.ts || '').slice(0, 10)})`);
    return sendMessage(chatId, `[scores] *${player.name}'s Top Scores*\n\n${lines.join('\n')}`);
  }

  if (cmd === '/submit') {
    if (!argText) {
       return sendMessage(
          chatId,
          '[submit] *Submit to The Sovereign Arcade*\n\nTo submit an original or self-made AI game, music track, or video:\n' +
          '1. Confirm it is 100% your own work (original or AI-made by you -- no corporate rips).\n' +
          '2. Reply with `/submit <Title> | <Hosted URL or description>` or attach your file directly here.\n' +
          '3. Wire games with `sovereign-arcade-bus.js` and `sovereign-gamepad.js` for ledger & controller support.'
       );
    }
    if (!Array.isArray(mem.submissions)) mem.submissions = [];
    const submission = {
       id: `SUB-${mem.submissions.length + 1}`,
       from_id: pid,
       from_name: player.name,
       from_username: player.username,
       payload: argText,
       status: 'pending_review',
       submitted_at: new Date().toISOString()
    };
    mem.submissions.push(submission);
    saveMemory(mem);

    if (OWNER_CHAT_ID) {
       await sendMessage(
          OWNER_CHAT_ID,
          `[inbox] *New Creator Submission (${submission.id})*\nFrom: ${player.name} (${player.username || pid})\nDetails: ${argText}`
       );
    }
    return sendMessage(chatId, `[ok] Received (${submission.id})! Your submission is queued for James's review.`);
  }

  if (cmd === '/help') {
    return sendMessage(
       chatId,
       '[arcade] *The Sovereign Arcade -- House Rules & Commands*\n\n' +
       '* *100% Free-to-Play:* House chips only, zero paywalls, settled from the shared ledger.\n' +
       '* *Original & AI-Only Creators:* Games, music, and videos must be made by you (no stolen or corporate-ripped content).\n\n' +
       '*Commands:*\n' +
       '/start -- Join & claim welcome chips\n' +
       '/play -- Open the Arcade Lobby & Creator Library\n' +
       '/balance -- Check your chip balance\n' +
       '/bonus -- Claim daily free chips\n' +
       '/leaderboard -- Top scores across all games\n' +
       '/scores -- Your personal bests\n' +
       '/invite -- Get your referral link\n' +
       '/submit -- Submit your own game, music, or video\n' +
       '/help -- Show this guide'
    );
  }

  return null;
}

// ---------------------------------------------------------------------------
// Two-Way Manager Brain Protocol Handler (/arcade/event)
// ---------------------------------------------------------------------------
function handleProtocolEvent(envelope) {
  const mem = loadMemory();
  const type = String(envelope.type || '').toUpperCase();
  const payload = envelope.payload || {};
  const now = new Date().toISOString();

  if (type === 'RESULT') {
    const { pid, player } = ensurePlayer(mem, payload.player);
    const wager = Number(payload.wager) || 0;
    const payout = Number(payload.payout) || 0;
    const net = payout - wager;
    // The ledger applies the net itself. A client-reported absolute
    // balance (balance_after / balance) is NEVER trusted: pages run
    // session-local stacks, and the shared record is the only truth.
    player.balance = Math.max(0, player.balance + net);
    const entry = appendEvent(mem, {
       type: 'game_result',
       player: pid,
       game: payload.game || 'Arcade',
       wager,
       payout,
       chips: net,
       balance_after: player.balance,
       detail: payload.detail || payload.note || `Play finished (wager ${wager}, payout ${payout})`,
       source_brain: envelope.from || 'game'
    });
    saveMemory(mem);
    return { ok: true, entry, balance: player.balance };
  }

  if (type === 'SCORE') {
    // Stored exactly the way bot.py's record_score() stores it — one
    // { game, score, ts } entry on the player's own card — so the bot's
    // /leaderboard and /scores read game results with no translation.
    const { pid, player } = ensurePlayer(mem, payload.player);
    const game = payload.game || 'Arcade';
    const score = Number(payload.score) || 0;
    const prevBest = player.scores
       .filter((s) => s.game === game)
       .reduce((m, s) => Math.max(m, Number(s.score) || 0), 0);
    const record = { game, score, ts: now };
    player.scores.push(record);
    saveMemory(mem);
    return { ok: true, record: Object.assign({ player: pid }, record), personal_best: score > prevBest };
  }

  if (type === 'JACKPOT') {
    const { pid, player } = ensurePlayer(mem, payload.player);
    const amount = Number(payload.amount != null ? payload.amount : payload.chips) || 0;
    player.balance += amount;
    const entry = appendEvent(mem, {
       type: 'jackpot',
       player: pid,
       game: payload.game || 'Slots',
       tier: payload.tier || 'Major',
       chips: amount,
       balance_after: player.balance,
       source_brain: envelope.from || 'slots'
    });
    saveMemory(mem);
    return { ok: true, entry, balance: player.balance };
  }

  if (type === 'BALANCE?') {
    const { pid, player } = ensurePlayer(mem, payload.player);
    saveMemory(mem);
    return {
       type: 'BALANCE',
       from: 'manager',
       timestamp: now,
       // Both key spellings: bus dialects on the floor read one or the other.
       payload: { player: pid, chips: player.balance, balance: player.balance }
    };
  }

  if (type === 'INVITE') {
    // A bus-side invite registration credits the inviter +250, the same
    // house number /start's ref_ door pays (bot.py). Written as an event.
    const { pid, player } = ensurePlayer(mem, payload.from_player || payload.player);
    player.balance += REFERRAL_BONUS;
    const entry = appendEvent(mem, {
       type: 'referral',
       player: pid,
       chips: REFERRAL_BONUS,
       balance_after: player.balance,
       detail: `Referral reward -- ${payload.link || 'friend joined'}`,
       source_brain: 'manager'
    });
    saveMemory(mem);
    return { ok: true, entry, balance: player.balance };
  }

  if (type === 'DISPUTE') {
    const { pid } = ensurePlayer(mem, payload.player);
    const entry = appendEvent(mem, {
       type: 'dispute',
       player: pid,
       game: payload.game || 'Arcade',
       claim: payload.claim || 'Result contested',
       chips: 0,
       source_brain: envelope.from || 'game'
    });
    saveMemory(mem);
    return {
       type: 'RULING',
       from: 'manager',
       timestamp: now,
       payload: {
         to: envelope.from || 'game',
         dispute: entry.ts,
         decision: 'Logged for ledger verification',
         why: 'Settled strictly from the shared ledger record.'
       }
    };
  }

  return { ok: true, ignored: true };
}

// ---------------------------------------------------------------------------
// HTTP Server (Webhook + Arcade Bus)
// ---------------------------------------------------------------------------
function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
       raw += chunk;
       if (raw.length > 1024 * 1024) reject(new Error('Payload too large'));
    });
    req.on('end', () => {
       try {
         resolve(raw ? JSON.parse(raw) : {});
       } catch (e) {
         reject(e);
       }
    });
    req.on('error', reject);
  });
}

// ---------------------------------------------------------------------------
// Static floor (added at launch wiring): serve the recovered arcade —
// games/, lobbies/, hubs/, backend/ (bus, gamepad, wiring) — from this
// same process so the whole floor shares one origin with /arcade/event.
// ---------------------------------------------------------------------------
function serveStatic(req, res, urlPath) {
  let rel = urlPath;
  if (rel === '/' || rel === '/lobby') rel = '/lobbies/mini-app-lobby.html';
  let decoded;
  try {
    decoded = decodeURIComponent(rel);
  } catch (e) {
    return false;
  }
  const ext = path.extname(decoded).toLowerCase();
  if (!STATIC_MIME[ext]) return false;
  let filePath = path.normalize(path.join(STATIC_ROOT, decoded));
  if (!filePath.startsWith(STATIC_ROOT + path.sep)) return false;
  if (!fs.existsSync(filePath)) {
    // The bus, gamepad, and wiring relay live in backend/, but pages
    // across the tree reference them relatively (their recovered
    // <script src="sovereign-arcade-bus.js"> tags resolve to e.g.
    // /games/sovereign-arcade-bus.js). Resolve those three by basename.
    const base = path.basename(decoded);
    if (base === 'sovereign-arcade-bus.js' || base === 'sovereign-gamepad.js' || base === 'sovereign-wiring.js') {
      filePath = path.join(__dirname, base);
    }
  }
  let stat;
  try {
    stat = fs.statSync(filePath);
  } catch (e) {
    return false;
  }
  if (!stat.isFile()) return false;
  res.writeHead(200, {
    'Content-Type': STATIC_MIME[ext],
    'Content-Length': stat.size,
    'Cache-Control': 'no-cache'
  });
  if (req.method === 'HEAD') {
    res.end();
    return true;
  }
  fs.createReadStream(filePath).pipe(res);
  return true;
}

const server = http.createServer(async (req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-Telegram-Bot-Api-Secret-Token');
  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    return res.end();
  }

  if (req.method === 'GET' && req.url === '/arcade/rooms') {
    const rooms = Array.from(coOpRooms.entries()).map(([code, r]) => ({
       room: code,
       players: r.size,
       max: 4
    }));
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ ok: true, rooms }));
  }

  if (req.method === 'GET' && req.url === '/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ ok: true, bot: BOT_USERNAME }));
  }

  if (req.method === 'POST' && req.url === '/arcade/event') {
    try {
      const envelope = await readJsonBody(req);
      const result = handleProtocolEvent(envelope);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      return res.end(JSON.stringify(result));
    } catch (err) {
      res.writeHead(400, { 'Content-Type': 'application/json' });
      return res.end(JSON.stringify({ ok: false, error: err.message }));
    }
  }

  if (req.method === 'POST' && req.url === '/telegram/webhook') {
    if (WEBHOOK_SECRET && req.headers['x-telegram-bot-api-secret-token'] !== WEBHOOK_SECRET) {
      res.writeHead(401);
      return res.end('Unauthorized');
    }

    try {
      const update = await readJsonBody(req);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ok: true }));

      const mem = loadMemory();

      // Inline Mode support: summon arcade from any chat
      if (update.inline_query) {
        await tgCall('answerInlineQuery', {
          inline_query_id: update.inline_query.id,
          results: [
            {
              type: 'article',
              id: 'sovereign-arcade-lobby',
              title: '[arcade] Open The Sovereign Arcade',
              description: 'Play 8-bit classics, casino tables, D&D, and check the Creator Library.',
               input_message_content: {
                  message_text: '[arcade] Jump into *The Sovereign Arcade* -- free-to-play games, Bluetooth controller support, and the Creator Library!',
                  parse_mode: 'Markdown'
               },
               reply_markup: {
                  inline_keyboard: [[{ text: '[game] Launch Arcade', url: `https://t.me/${BOT_USERNAME}?startapp=lobby` }]]
               }
             }
          ],
          cache_time: 10
        });
        return;
      }

      // Guard Mode: gate group join requests
      if (update.chat_join_request) {
        const reqInfo = update.chat_join_request;
        if (!reqInfo.from.is_bot) {
          ensurePlayer(mem, reqInfo.from);
          saveMemory(mem);
          await tgCall('approveChatJoinRequest', {
             chat_id: reqInfo.chat.id,
             user_id: reqInfo.from.id
          });
        }
        return;
      }

      const msg = update.message;
      if (!msg || !msg.from) return;

      // Anti-loop protection for Bot-to-Bot Communication Mode
      if (msg.from.is_bot) {
        const key = String(msg.from.id);
        const now = Date.now();
        if (now - (rateLimitMap.get(key) || 0) < 10000) return;
        rateLimitMap.set(key, now);
      }

      if (msg.text && msg.text.startsWith('/')) {
        await handleCommand(msg, mem);
        return;
      }

      // If creator sends a file/audio/video directly with caption, queue it for review
      if (msg.document || msg.audio || msg.video) {
         const { pid, player } = ensurePlayer(mem, msg.from);
         if (!Array.isArray(mem.submissions)) mem.submissions = [];
         const fileType = msg.document ? 'game/file' : msg.audio ? 'audio' : 'video';
         const sub = {
           id: `SUB-${mem.submissions.length + 1}`,
           from_id: pid,
           from_name: player.name,
           from_username: player.username,
           payload: `[${fileType}] ${msg.caption || 'No caption'}`,
           status: 'pending_review',
           submitted_at: new Date().toISOString()
         };
         mem.submissions.push(sub);
         saveMemory(mem);
         if (OWNER_CHAT_ID) {
           await sendMessage(OWNER_CHAT_ID, `[inbox] *New ${fileType} submission (${sub.id})* from ${player.name}: ${sub.payload}`);
         }
         await sendMessage(msg.chat.id, `[ok] Received your ${fileType} (${sub.id}) for review. Original or self-made AI work only!`);
         return;
      }

      // Conversational Groq fallback (DM or explicit mention)
      if (msg.text && (msg.chat.type === 'private' || msg.text.includes(`@${BOT_USERNAME}`))) {
         const { player } = ensurePlayer(mem, msg.from);
         saveMemory(mem);
         const reply = await askGroqManager(msg.text, {
           name: player.name,
           chips: player.balance
         });
         await sendMessage(msg.chat.id, reply);
      }
    } catch (err) {
      if (!res.headersSent) {
         res.writeHead(400);
         res.end('Bad Request');
      }
     }
     return;
   }

   if ((req.method === 'GET' || req.method === 'HEAD') && serveStatic(req, res, req.url.split('?')[0])) {
     return;
   }

   res.writeHead(404);
   res.end('Not Found');
});


// ---------------------------------------------------------------------------
// Zero-Dependency WebSocket 4-Player Co-Op Room Relay (/arcade/ws)
// ---------------------------------------------------------------------------
const coOpRooms = new Map(); // roomCode -> Map(slot -> { socket, player, name })
const roomWorldState = new Map(); // roomCode -> { seed: string, edits: Map('x,y' -> { x, y, block, by }) }

function wsEncodeFrame(text) {
   const payload = Buffer.from(text, 'utf8');
   const len = payload.length;
   let header;
   if (len < 126) {
     header = Buffer.alloc(2);
     header[0] = 0x81;
     header[1] = len;
   } else if (len < 65536) {
     header = Buffer.alloc(4);
     header[0] = 0x81;
     header[1] = 126;
     header.writeUInt16BE(len, 2);
   } else {
     header = Buffer.alloc(10);
     header[0] = 0x81;
     header[1] = 127;
     header.writeBigUInt64BE(BigInt(len), 2);
   }
   return Buffer.concat([header, payload]);
}

function wsSend(socket, obj) {
   if (!socket || socket.destroyed) return;
   try {
     socket.write(wsEncodeFrame(JSON.stringify(obj)));
   } catch (e) {}
}

function wsBroadcastRoom(roomCode, obj, excludeSlot = -1) {
  const room = coOpRooms.get(roomCode);
  if (!room) return;
  for (const [slot, client] of room.entries()) {
    if (slot !== excludeSlot) wsSend(client.socket, obj);
  }
}

server.on('upgrade', (req, socket) => {
  const urlObj = new URL(req.url, 'http://localhost');
  if (urlObj.pathname !== '/arcade/ws') {
    socket.destroy();
    return;
  }

  const key = req.headers['sec-websocket-key'];
  if (!key) {
    socket.destroy();
    return;
  }

  const accept = crypto
    .createHash('sha1')
    .update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11', 'binary')
    .digest('base64');

  socket.write([
    'HTTP/1.1 101 Switching Protocols',
    'Upgrade: websocket',
    'Connection: Upgrade',
    'Sec-WebSocket-Accept: ' + accept,
    '',
    ''
  ].join('\r\n'));

  const roomCode = (urlObj.searchParams.get('room') || 'PUBLIC').toUpperCase().replace(/[^A-Z0-9_-]/g, '').slice(0, 16) || 'PUBLIC';
  const playerName = (urlObj.searchParams.get('name') || 'Player').slice(0, 24);
  if (!coOpRooms.has(roomCode)) coOpRooms.set(roomCode, new Map());
  const room = coOpRooms.get(roomCode);

  let assignedSlot = -1;
  for (let s = 0; s < 4; s++) {
    if (!room.has(s)) {
      assignedSlot = s;
      break;
    }
  }
  if (assignedSlot === -1) {
    wsSend(socket, { type: 'ROOM_FULL', room: roomCode });
    socket.end();
    return;
  }

  if (!roomWorldState.has(roomCode)) {
    const reqSeed = urlObj.searchParams.get('seed') || roomCode;
    roomWorldState.set(roomCode, { seed: reqSeed, edits: new Map() });
  }
  const world = roomWorldState.get(roomCode);

  room.set(assignedSlot, { socket, name: playerName });
  const peers = Array.from(room.entries()).map(([slot, c]) => ({ slot, name: c.name }));
  wsSend(socket, { type: 'WELCOME', room: roomCode, slot: assignedSlot, peers, seed: world.seed });
  if (world.edits.size > 0) {
    wsSend(socket, {
      type: 'WORLD_SYNC',
      room: roomCode,
      seed: world.seed,
      edits: Array.from(world.edits.values())
    });
  }
  wsBroadcastRoom(roomCode, { type: 'PEER_JOIN', slot: assignedSlot, name: playerName, peers }, assignedSlot);

  let buffer = Buffer.alloc(0);
  socket.on('data', (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    while (buffer.length >= 2) {
      const byte0 = buffer[0];
      const byte1 = buffer[1];
      const opcode = byte0 & 0x0f;
      const masked = (byte1 & 0x80) !== 0;
      let payloadLen = byte1 & 0x7f;
      let offset = 2;
      if (payloadLen === 126) {
        if (buffer.length < 4) return;
        payloadLen = buffer.readUInt16BE(2);
        offset = 4;
      } else if (payloadLen === 127) {
        if (buffer.length < 10) return;
        payloadLen = Number(buffer.readBigUInt64BE(2));
        offset = 10;
      }
      const maskLen = masked ? 4 : 0;
      if (buffer.length < offset + maskLen + payloadLen) return;
      const maskKey = masked ? buffer.subarray(offset, offset + 4) : null;
      const payload = Buffer.from(buffer.subarray(offset + maskLen, offset + maskLen + payloadLen));
      if (masked && maskKey) {
        for (let i = 0; i < payload.length; i++) payload[i] ^= maskKey[i % 4];
      }
      buffer = buffer.subarray(offset + maskLen + payloadLen);

      if (opcode === 0x8) {
        socket.end();
        return;
      }
      if (opcode === 0x9) {
        // Pong
        const pong = Buffer.alloc(2);
        pong[0] = 0x8a;
        pong[1] = 0;
        socket.write(pong);
        continue;
      }
      if (opcode === 0x1) {
        try {
          const msg = JSON.parse(payload.toString('utf8'));
          msg.slot = assignedSlot;
          msg.room = roomCode;
          if (msg.type === 'BLOCK_EDIT' && Number.isFinite(msg.x) && Number.isFinite(msg.y)) {
            world.edits.set(`${msg.x},${msg.y}`, {
              x: msg.x,
              y: msg.y,
              block: msg.block,
              by: playerName
            });
          } else if (msg.type === 'WORLD_SEED' && msg.seed) {
            world.seed = String(msg.seed);
          }
          wsBroadcastRoom(roomCode, msg, assignedSlot);
         } catch (e) {}
       }
     }
  });

  const cleanup = () => {
     if (room.has(assignedSlot)) {
       room.delete(assignedSlot);
       const remaining = Array.from(room.entries()).map(([slot, c]) => ({ slot, name: c.name }));
       wsBroadcastRoom(roomCode, { type: 'PEER_LEAVE', slot: assignedSlot, peers: remaining });
       if (room.size === 0) {
         coOpRooms.delete(roomCode);
         roomWorldState.delete(roomCode);
       }
     }
  };
  socket.on('close', cleanup);
  socket.on('error', cleanup);
});

server.listen(PORT, () => {
  console.log(`Sovereign Arcade Manager (@${BOT_USERNAME}) listening on port ${PORT}`);
});
