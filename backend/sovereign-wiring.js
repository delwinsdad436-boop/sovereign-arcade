/**
 * Sovereign Arcade — Wiring Relay (launch wiring, 2026-12-08)
 *
 * The one egress from the floor to the record. Every cabinet, lobby, and
 * hub on the floor speaks SovereignBus: the canonical bus and every
 * embedded bus dialect broadcast their protocol envelopes on a
 * BroadcastChannel ('sovereign-arcade-bus', or 'sovereign-arcade' in the
 * older dialect). This relay listens on both channels and forwards the
 * record-bearing envelopes — RESULT, SCORE, JACKPOT, DISPUTE, INVITE —
 * to POST /arcade/event on the same origin, where the Manager writes
 * them into the ONE shared ledger (sovereign-ledger.json, the same file
 * the Telegram bot reads).
 *
 * Design notes:
 * - Single egress: the canonical bus's own fetch (botWebhookUrl) is
 *   deliberately NOT used on wired pages, so no event is ever written
 *   twice. The bus emits; the relay carries; the ledger records.
 * - Self-contained fallback stays intact: if this relay or the server
 *   is absent, every page keeps working on its local bus exactly as it
 *   did standalone — the fetch simply fails silently.
 * - BALANCE? is answered: the relay asks the Manager and speaks the
 *   BALANCE reply back onto the bus in both dialect shapes (top-level
 *   `balance` and `payload.chips`), so cabinets can sync to the record.
 * - Duplicates are suppressed: an identical envelope re-seen within
 *   1,000 ms (some dialects emit on two transports) is forwarded once.
 */
(function (global) {
  'use strict';

  var EVENT_URL = '/arcade/event';
  var FORWARD = { RESULT: 1, SCORE: 1, JACKPOT: 1, DISPUTE: 1, INVITE: 1 };
  var CHANNELS = ['sovereign-arcade-bus', 'sovereign-arcade'];
  var channels = [];
  var seen = {}; // dedupe fingerprints -> timestamps

  function nowMs() { return Date.now(); }

  function fingerprint(packet) {
    try {
      return packet.type + '|' + (packet.game || packet.source || '') + '|' + JSON.stringify(packet.payload || {});
    } catch (e) {
      return null;
    }
  }

  function alreadySeen(packet) {
    var fp = fingerprint(packet);
    if (!fp) return false;
    var t = nowMs();
    if (seen[fp] && t - seen[fp] < 1000) return true;
    seen[fp] = t;
    // keep the map small
    var keys = Object.keys(seen);
    if (keys.length > 200) {
      for (var i = 0; i < keys.length; i++) {
        if (t - seen[keys[i]] >= 1000) delete seen[keys[i]];
      }
    }
    return false;
  }

  function postToServer(envelope) {
    if (typeof fetch !== 'function') return Promise.resolve(null);
    return fetch(EVENT_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(envelope)
    }).then(function (r) { return r.json().catch(function () { return null; }); })
      .catch(function () { return null; });
  }

  function speakBalance(resp) {
    if (!resp || !resp.payload) return;
    var msg = {
      type: 'BALANCE',
      source: 'sovereign-wiring',
      from: 'manager',
      balance: resp.payload.chips,
      payload: resp.payload,
      timestamp: new Date().toISOString()
    };
    for (var i = 0; i < channels.length; i++) {
      try { channels[i].postMessage(msg); } catch (e) {}
    }
  }

  function forward(packet) {
    if (!packet || typeof packet !== 'object') return;
    if (packet.source === 'sovereign-wiring') return; // never relay ourselves
    var type = String(packet.type || '').toUpperCase();
    if (type === 'BALANCE?') {
      postToServer({
        type: 'BALANCE?',
        from: packet.from || packet.game || 'arcade-client',
        timestamp: new Date().toISOString(),
        payload: packet.payload || {}
      }).then(speakBalance);
      return;
    }
    if (!FORWARD[type]) return;
    if (alreadySeen(packet)) return;
    var payload = packet.payload || {};
    // Embedded dialects carry the game name and player at packet level
    // (e.g. {type, game, player, ts, ...payload}); the Manager expects
    // them inside the payload. Lift them without overwriting.
    if (payload.game == null || payload.player == null) {
      var copy = {};
      for (var k in payload) copy[k] = payload[k];
      if (copy.game == null && (packet.game || packet.source)) {
        copy.game = packet.game || packet.source;
      }
      if (copy.player == null && packet.player != null) {
        copy.player = packet.player;
      }
      payload = copy;
    }
    postToServer({
      type: type,
      from: packet.from || packet.game || 'arcade-client',
      timestamp: new Date().toISOString(),
      payload: payload
    });
  }

  if (typeof BroadcastChannel !== 'undefined') {
    for (var i = 0; i < CHANNELS.length; i++) {
      try {
        var ch = new BroadcastChannel(CHANNELS[i]);
        ch.onmessage = function (ev) { forward(ev && ev.data); };
        channels.push(ch);
      } catch (e) {}
    }
  }

  global.SovereignWiring = {
    eventUrl: EVENT_URL,
    forward: forward
  };
})(typeof window !== 'undefined' ? window : globalThis);
