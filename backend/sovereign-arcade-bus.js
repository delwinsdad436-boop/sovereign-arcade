/**
* Sovereign Arcade -- Universal Brain Bus & Shared Ledger Bridge (Pearl Protocol)
* Drop-in zero-dependency script that wires together:
* - All Sovereign Arcade HTML5 games (built here or by any other AI)
* - The Mini App Lobby, Creator Library, and Controller Hub
* - The Sovereign Arcade Manager Brain (@ThefiltylumexBot)
*
* Protocol Message Shapes (two-way, peer-to-peer):
* - RESULT      { game, player, wager, payout, balance_after, detail }
* - SCORE       { game, player, score, personal_best }
* - JACKPOT { game, tier, player, amount }
* - DISPUTE { game, player, claim, record_attached }
* - RULING      { to, dispute, decision, why }
* - BALANCE? { player } -> BALANCE { player, chips }
* - ANNOUNCE { text, audience }
* - INVITE      { from_player, link }
*/
(function (global) {
  'use strict';

  var STORAGE_KEY = 'sovereign_arcade_memory_v1';
  var CHANNEL_NAME = 'sovereign-arcade-bus';
  var WELCOME_BONUS = 1000;

  var listeners = [];
  var channel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel(CHANNEL_NAME) : null;
  var botWebhookUrl = null;
  var currentGameId = null;

  function nowIso() {
    return new Date().toISOString();
  }

  function defaultMemory() {
    return {
      players: {},
      scores: [],
      games: {},
      money: {},
      rules: [
        {
          rule: 'R-001',
          scope: 'house',
            text: 'Original or self-made AI content only in the Creator Library. No copyrighted corporate rips.',
            set_by: 'James',
            set_when: nowIso(),
            supersedes: null,
            dispute_precedents: []
          },
          {
            rule: 'R-002',
            scope: 'house',
            text: 'Free-to-play house chips. Every wager, payout, and dispute is settled strictly from the shared ledger.',
            set_by: 'James',
            set_when: nowIso(),
            supersedes: null,
            dispute_precedents: []
          }
       ],
       events: [],
       ledger: [],
       creator_library: []
    };
  }

  function loadMemory() {
    try {
       var raw = global.localStorage && global.localStorage.getItem(STORAGE_KEY);
       if (!raw) return defaultMemory();
       var parsed = JSON.parse(raw);
       var base = defaultMemory();
       return {
          players: parsed.players || base.players,
          scores: Array.isArray(parsed.scores) ? parsed.scores : base.scores,
          games: parsed.games || base.games,
          money: parsed.money || base.money,
          rules: Array.isArray(parsed.rules) && parsed.rules.length ? parsed.rules : base.rules,
          events: Array.isArray(parsed.events) ? parsed.events : base.events,
          ledger: Array.isArray(parsed.ledger) ? parsed.ledger : base.ledger,
          creator_library: Array.isArray(parsed.creator_library) ? parsed.creator_library : base.creator_library
       };
    } catch (e) {
       return defaultMemory();
    }
  }

  function saveMemory(mem) {
    try {
       if (global.localStorage) {
         global.localStorage.setItem(STORAGE_KEY, JSON.stringify(mem));
       }
    } catch (e) {
       // Ignore storage quota errors in restricted WebViews
    }
  }

  function detectTelegramPlayer() {
    try {
       var tg = global.Telegram && global.Telegram.WebApp;
       if (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) {
         var u = tg.initDataUnsafe.user;
         return {
           id: String(u.id),
           name: [u.first_name, u.last_name].filter(Boolean).join(' ') || u.username || ('Player ' + u.id),
           username: u.username ? '@' + u.username : ''
         };
       }
    } catch (e) {}
    return {
       id: 'local-player',
       name: 'Player 1',
       username: '@local'
    };
  }

  function ensurePlayer(mem, playerInfo) {
    var p = typeof playerInfo === 'string'
       ? { id: playerInfo, name: playerInfo, username: '' }
       : (playerInfo || detectTelegramPlayer());

    var pid = String(p.id || p.name || 'local-player');
    var ts = nowIso();

    if (!mem.players[pid]) {
       mem.players[pid] = {
         id: pid,
         name: p.name || pid,
         username: p.username || '',
          first_seen: ts,
          last_seen: ts,
          brought_by: null,
          brought_in: [],
          favorite_game: currentGameId || null,
          notes: ''
        };
        mem.money[pid] = {
           player: pid,
           chip_balance: WELCOME_BONUS,
           stars_in: 0,
           payments_in: 0,
           bonuses: WELCOME_BONUS,
           lifetime_won: 0,
           lifetime_wagered: 0
        };
        mem.ledger.push({
           entry: '#' + String(mem.ledger.length + 1).padStart(4, '0'),
           player: pid,
           game: '--',
           what: 'Welcome bonus on joining',
           chips: WELCOME_BONUS,
           balance_after: WELCOME_BONUS,
           timestamp: ts,
           source_brain: 'manager'
        });
      } else {
        mem.players[pid].last_seen = ts;
        if (p.name) mem.players[pid].name = p.name;
        if (p.username) mem.players[pid].username = p.username;
        if (!mem.money[pid]) {
           mem.money[pid] = {
             player: pid,
             chip_balance: WELCOME_BONUS,
             stars_in: 0,
             payments_in: 0,
             bonuses: WELCOME_BONUS,
             lifetime_won: 0,
             lifetime_wagered: 0
           };
        }
      }
      return pid;
  }

   function applyProtocolMessage(envelope) {
     var mem = loadMemory();
     var type = envelope.type;
     var payload = envelope.payload || {};
     var ts = nowIso();
     var response = null;

     if (type === 'RESULT') {
       var pid = ensurePlayer(mem, payload.player);
       var wager = Number(payload.wager) || 0;
       var payout = Number(payload.payout) || 0;
       var net = payout - wager;
       var wallet = mem.money[pid];
       var nextBal = typeof payload.balance_after === 'number'
         ? payload.balance_after
         : Math.max(0, wallet.chip_balance + net);

       wallet.chip_balance = nextBal;
       wallet.lifetime_wagered += wager;
       if (payout > 0) wallet.lifetime_won += payout;

       mem.ledger.push({
         entry: '#' + String(mem.ledger.length + 1).padStart(4, '0'),
         player: pid,
         game: payload.game || currentGameId || 'Arcade',
         what: payload.detail || ('Play finished (wager ' + wager + ', payout ' + payout + ')'),
         chips: net,
         balance_after: nextBal,
         timestamp: ts,
         source_brain: envelope.from || 'game'
       });

       if (payload.game) {
         if (!mem.games[payload.game]) {
           mem.games[payload.game] = {
              game: payload.game,
              brain: envelope.from || payload.game,
              status: 'live',
              version: '1.0',
              players_today: 0,
              all_time_plays: 0,
              standard: 'Sovereign'
           };
         }
      mem.games[payload.game].all_time_plays += 1;
    }
    saveMemory(mem);
  } else if (type === 'SCORE') {
    var spid = ensurePlayer(mem, payload.player);
    var gameName = payload.game || currentGameId || 'Arcade';
    var scoreVal = Number(payload.score) || 0;
    var prevBest = 0;
    for (var i = 0; i < mem.scores.length; i++) {
      if (mem.scores[i].player === spid && mem.scores[i].game === gameName) {
        if (mem.scores[i].score > prevBest) prevBest = mem.scores[i].score;
      }
    }
    var isBest = typeof payload.personal_best === 'boolean'
      ? payload.personal_best
      : scoreVal > prevBest;

    mem.scores.push({
      player: spid,
      game: gameName,
      score: scoreVal,
      when: ts,
      session: payload.session || ts.slice(0, 10),
      rank_then: null,
      personal_best: isBest
    });
    saveMemory(mem);
  } else if (type === 'JACKPOT') {
    var jpid = ensurePlayer(mem, payload.player);
    var jAmt = Number(payload.amount) || 0;
    mem.money[jpid].chip_balance += jAmt;
    mem.money[jpid].lifetime_won += jAmt;
    mem.ledger.push({
      entry: '#' + String(mem.ledger.length + 1).padStart(4, '0'),
      player: jpid,
      game: payload.game || 'Slots',
      what: (payload.tier || 'Major') + ' jackpot meter dropped',
      chips: jAmt,
      balance_after: mem.money[jpid].chip_balance,
      timestamp: ts,
      source_brain: envelope.from || 'slots'
    });
    saveMemory(mem);
  } else if (type === 'BALANCE?') {
    var bpid = ensurePlayer(mem, payload.player);
      saveMemory(mem);
      response = {
         type: 'BALANCE',
         from: 'manager',
         timestamp: ts,
         payload: {
           player: bpid,
           chips: mem.money[bpid].chip_balance
         }
      };
    } else if (type === 'INVITE') {
      var ipid = ensurePlayer(mem, payload.from_player);
      var bonus = 250;
      mem.money[ipid].chip_balance += bonus;
      mem.money[ipid].bonuses += bonus;
      mem.ledger.push({
         entry: '#' + String(mem.ledger.length + 1).padStart(4, '0'),
         player: ipid,
         game: '--',
         what: 'Referral reward -- ' + (payload.link || 'friend joined'),
         chips: bonus,
         balance_after: mem.money[ipid].chip_balance,
         timestamp: ts,
         source_brain: 'manager'
      });
      saveMemory(mem);
    } else if (type === 'DISPUTE') {
      var dpid = ensurePlayer(mem, payload.player);
      mem.ledger.push({
         entry: '#' + String(mem.ledger.length + 1).padStart(4, '0'),
         player: dpid,
         game: payload.game || 'Arcade',
         what: 'DISPUTE filed: ' + (payload.claim || 'Result contested'),
         chips: 0,
         balance_after: mem.money[dpid].chip_balance,
         timestamp: ts,
         source_brain: envelope.from || 'game'
      });
      saveMemory(mem);
    } else if (type === 'RULING') {
      mem.rules.push({
         rule: 'RUL-' + (mem.rules.length + 1),
         scope: 'dispute',
         text: (payload.decision || 'Settled') + ' -- ' + (payload.why || 'From ledger record'),
        set_by: 'Manager Brain',
        set_when: ts,
        supersedes: null,
        dispute_precedents: [payload.dispute || '']
      });
      saveMemory(mem);
    }

    return response;
  }

  function notifyListeners(envelope) {
    for (var i = 0; i < listeners.length; i++) {
      try {
        listeners[i](envelope);
      } catch (e) {}
    }
  }

  function dispatchExternalTransports(envelope) {
    if (channel) {
      try { channel.postMessage(envelope); } catch (e) {}
    }
    try {
      if (global.parent && global.parent !== global) {
        global.parent.postMessage({ __sovereignBus: true, envelope: envelope }, '*');
      }
    } catch (e) {}
    if (botWebhookUrl && typeof fetch === 'function') {
      try {
        fetch(botWebhookUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(envelope)
        }).catch(function () {});
      } catch (e) {}
    }
  }

  function send(type, payload, options) {
    var opts = options || {};
    var envelope = {
      type: type,
      from: opts.from || currentGameId || 'arcade-client',
       timestamp: nowIso(),
       payload: payload || {}
    };

    var response = applyProtocolMessage(envelope);
    notifyListeners(envelope);
    dispatchExternalTransports(envelope);

    if (response) {
       notifyListeners(response);
       dispatchExternalTransports(response);
    }
    return response || envelope;
  }

  // Listen on BroadcastChannel (cross-tab)
  if (channel) {
    channel.onmessage = function (ev) {
       if (ev && ev.data && ev.data.type) {
         notifyListeners(ev.data);
       }
    };
  }

  // Listen on window.postMessage (iframes & external/other-AI games)
  global.addEventListener('message', function (ev) {
    var data = ev && ev.data;
    if (!data || typeof data !== 'object') return;

    if (data.__sovereignBus && data.envelope) {
       applyProtocolMessage(data.envelope);
       notifyListeners(data.envelope);
       return;
    }

    // Universal adapter for games built by other AIs using generic postMessage shapes
    var genericType = (data.type || data.event || data.action || '').toString().toUpperCase();
    if (genericType === 'SCORE' || genericType === 'GAME_OVER' || genericType === 'HIGH_SCORE') {
       if (typeof data.score === 'number') {
         send('SCORE', {
           game: data.game || currentGameId || 'External Game',
           player: data.player || detectTelegramPlayer(),
           score: data.score
         }, { from: data.game || 'external-ai' });
       }
    } else if (genericType === 'RESULT' || genericType === 'GAME_RESULT' || genericType === 'BET_RESULT') {
       send('RESULT', {
         game: data.game || currentGameId || 'External Game',
         player: data.player || detectTelegramPlayer(),
         wager: Number(data.wager) || 0,
         payout: Number(data.payout) || 0,
         detail: data.detail || 'External AI game result'
       }, { from: data.game || 'external-ai' });
    }
  });

  // Public API
  var SovereignBus = {
    init: function (gameId, options) {
       currentGameId = gameId || currentGameId || 'Arcade';
       if (options && options.botWebhookUrl) {
         botWebhookUrl = options.botWebhookUrl;
       }
       var mem = loadMemory();
       ensurePlayer(mem, detectTelegramPlayer());
       saveMemory(mem);
       return SovereignBus;
    },
    setBotWebhook: function (url) {
       botWebhookUrl = url;
    },
    getPlayer: function () {
       return detectTelegramPlayer();
    },
    getBalance: function (playerId) {
       var mem = loadMemory();
       var pid = ensurePlayer(mem, playerId || detectTelegramPlayer());
       saveMemory(mem);
       return mem.money[pid] ? mem.money[pid].chip_balance : WELCOME_BONUS;
    },
    getMemory: function () {
       return loadMemory();
    },
    getLedger: function () {
       return loadMemory().ledger;
    },
    getLeaderboard: function (gameFilter) {
       var mem = loadMemory();
       var list = mem.scores.slice();
       if (gameFilter) {
         list = list.filter(function (s) { return s.game === gameFilter; });
       }
       list.sort(function (a, b) { return b.score - a.score; });
       return list;
    },
    send: send,
    reportResult: function (game, wager, payout, detail) {
       return send('RESULT', {
         game: game || currentGameId,
         player: detectTelegramPlayer(),
         wager: wager,
         payout: payout,
         detail: detail
       });
    },
    reportScore: function (game, score) {
       return send('SCORE', {
         game: game || currentGameId,
         player: detectTelegramPlayer(),
         score: score
       });
    },
    reportJackpot: function (game, tier, amount) {
       return send('JACKPOT', {
         game: game || currentGameId,
         tier: tier,
         player: detectTelegramPlayer(),
         amount: amount
       });
    },
    fileDispute: function (game, claim, recordAttached) {
       return send('DISPUTE', {
         game: game || currentGameId,
         player: detectTelegramPlayer(),
         claim: claim,
         record_attached: recordAttached || {}
       });
    },
    announce: function (text, audience) {
       return send('ANNOUNCE', { text: text, audience: audience || 'all' });
    },
     registerInvite: function (fromPlayer, link) {
        return send('INVITE', { from_player: fromPlayer, link: link });
     },
     onMessage: function (fn) {
        if (typeof fn === 'function') listeners.push(fn);
        return function () {
           listeners = listeners.filter(function (f) { return f !== fn; });
        };
     }
  };

  global.SovereignBus = SovereignBus;
})(typeof window !== 'undefined' ? window : globalThis);
