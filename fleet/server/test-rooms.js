/**
* The Sovereign Arcade — WebSocket Multiplayer Room Smoke Test
* Zero-dependency Node.js (22+) test suite for /arcade/ws, /arcade/rooms, and /health.
*
* Usage:
* ARCADE_URL=http://localhost:3000 node test-rooms.js
* ARCADE_URL=https://your-host.example node test-rooms.js
*/
'use strict';

const assert = require('assert');

const BASE_URL = process.env.ARCADE_URL || 'http://localhost:3000';
const WS_BASE = BASE_URL.replace(/^http/, 'ws');

function connectWS(url) {
return new Promise((resolve, reject) => {
   const ws = new WebSocket(url);
   const queue = [];
   const waiters = [];

   ws.addEventListener('open', () => {
    resolve({
      send(obj) {
        ws.send(JSON.stringify(obj));
      },
      nextMessage(timeoutMs = 3000) {
        if (queue.length > 0) return Promise.resolve(queue.shift());
        return new Promise((res, rej) => {
          const timer = setTimeout(() => {
            const idx = waiters.indexOf(wrappedResolve);
            if (idx !== -1) waiters.splice(idx, 1);
            rej(new Error(`Timed out waiting for WS message (${timeoutMs}ms)`));
          }, timeoutMs);
          const wrappedResolve = (val) => {
            clearTimeout(timer);
            res(val);
          };
          waiters.push(wrappedResolve);
        });
      },
      async waitFor(predicate, timeoutMs = 3000) {
        const deadline = Date.now() + timeoutMs;
        while (Date.now() < deadline) {
          const remaining = Math.max(50, deadline - Date.now());
          const msg = await this.nextMessage(remaining);
          if (predicate(msg)) return msg;
        }
        throw new Error('Timed out waiting for matching WS message');
      },
      close() {
        try {
          ws.close();
        } catch (e) {}
      }
    });
   });

   ws.addEventListener('message', (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (waiters.length > 0) {
        waiters.shift()(msg);
      } else {
        queue.push(msg);
      }
    } catch (e) {}
   });

  ws.addEventListener('error', (err) => reject(err));
});
}

async function runTests() {
const openClients = [];
const track = (c) => {
  openClients.push(c);
  return c;
};

try {
  // 1. Health & initial /arcade/rooms
  const healthRes = await fetch(`${BASE_URL}/health`);
  assert.strictEqual(healthRes.status, 200, '/health should return 200');
  const roomsRes = await fetch(`${BASE_URL}/arcade/rooms`);
  const roomsJson = await roomsRes.json();
  assert.strictEqual(roomsJson.ok, true);
  console.log('PASS /health & initial /arcade/rooms');

  // 2. 1v1 Fighter (FIGHT1)
  const f1 = track(await connectWS(`${WS_BASE}/arcade/ws?room=FIGHT1&name=James`));
  const w1 = await f1.nextMessage();
  assert.strictEqual(w1.type, 'WELCOME');
  assert.strictEqual(w1.slot, 0);

  const f2 = track(await connectWS(`${WS_BASE}/arcade/ws?room=FIGHT1&name=Rival`));
  const w2 = await f2.nextMessage();
  assert.strictEqual(w2.type, 'WELCOME');
  assert.strictEqual(w2.slot, 1);

  const peerJoin = await f1.waitFor((m) => m.type === 'PEER_JOIN');
  assert.strictEqual(peerJoin.slot, 1);

  f1.send({ type: 'INPUT', move: 'SPECIAL_1' });
  const relayedMove = await f2.waitFor((m) => m.type === 'INPUT');
  assert.strictEqual(relayedMove.move, 'SPECIAL_1');
  assert.strictEqual(relayedMove.slot, 0);
  console.log('PASS FIGHT1 (1v1 Fighter slots + INPUT relay)');

  // 3. 4-Player Beat 'Em Up (BRAWL4) cap + ROOM_FULL + PEER_LEAVE
  const bClients = [];
  for (let i = 0; i < 4; i++) {
    const c = track(await connectWS(`${WS_BASE}/arcade/ws?room=BRAWL4&name=P${i + 1}`));
    const w = await c.nextMessage();
    assert.strictEqual(w.slot, i);
    bClients.push(c);
  }
  const b5 = track(await connectWS(`${WS_BASE}/arcade/ws?room=BRAWL4&name=Overflow`));
  const fullMsg = await b5.nextMessage();
  assert.strictEqual(fullMsg.type, 'ROOM_FULL');

  bClients[2].close();
  const leaveMsg = await bClients[0].waitFor((m) => m.type === 'PEER_LEAVE');
  assert.strictEqual(leaveMsg.slot, 2);
  assert.strictEqual(leaveMsg.peers.length, 3);
  console.log('PASS BRAWL4 (4P slot cap, ROOM_FULL, PEER_LEAVE)');

  // 4. Run & Gun / Kart / Arena Sync (CONTRA)
  const c1 = track(await connectWS(`${WS_BASE}/arcade/ws?room=CONTRA&name=Host`));
  await c1.nextMessage();
  const c2 = track(await connectWS(`${WS_BASE}/arcade/ws?room=CONTRA&name=Wingman`));
  await c2.nextMessage();
  c1.send({ kind: 'WORLD_SYNC', world: { stage: 1, wave: 2 } });
  const syncMsg = await c2.waitFor((m) => m.kind === 'WORLD_SYNC');
  assert.strictEqual(syncMsg.world.stage, 1);
  assert.strictEqual(syncMsg.slot, 0);
  console.log('PASS CONTRA (WORLD_SYNC relay)');

  // 5. Multiplayer Golf (GOLF99)
  const g1 = track(await connectWS(`${WS_BASE}/arcade/ws?room=GOLF99&name=P1`));
  await g1.nextMessage();
  const g2 = track(await connectWS(`${WS_BASE}/arcade/ws?room=GOLF99&name=P2`));
  await g2.nextMessage();
  g2.send({ type: 'STROKE', hole: 1, power: 0.8 });
  const strokeMsg = await g1.waitFor((m) => m.type === 'STROKE');
  assert.strictEqual(strokeMsg.slot, 1);
   assert.strictEqual(strokeMsg.hole, 1);
   console.log('PASS GOLF99 (STROKE relay)');

   // 6. Paper BlockCraft Multiplayer (CRAFT1) seed + late-join catch-up
   const m1 = track(await connectWS(`${WS_BASE}/arcade/ws?room=CRAFT1&name=James&seed=SEED-88`));
   const mw1 = await m1.nextMessage();
   assert.strictEqual(mw1.seed, 'SEED-88');
   m1.send({ type: 'BLOCK_EDIT', x: 12, y: 30, block: 'stone' });
   await new Promise((r) => setTimeout(r, 50));

   const m2 = track(await connectWS(`${WS_BASE}/arcade/ws?room=CRAFT1&name=Builder2`));
   const mw2 = await m2.nextMessage();
   assert.strictEqual(mw2.seed, 'SEED-88');
   const catchup = await m2.waitFor((m) => m.type === 'WORLD_SYNC');
   assert.strictEqual(catchup.edits[0].block, 'stone');
   console.log('PASS CRAFT1 (shared seed + late-join WORLD_SYNC)');

   // 7. Active rooms check + cleanup
   const activeRes = await fetch(`${BASE_URL}/arcade/rooms`);
   const activeJson = await activeRes.json();
   assert.strictEqual(activeJson.ok, true);
   assert.strictEqual(activeJson.rooms.length, 5);

   for (const c of openClients) c.close();
   await new Promise((r) => setTimeout(r, 150));

   const clearedRes = await fetch(`${BASE_URL}/arcade/rooms`);
   const clearedJson = await clearedRes.json();
   assert.strictEqual(clearedJson.rooms.length, 0, 'rooms should clear after disconnect');
   console.log('PASS /arcade/rooms active listing & auto-cleanup');

   console.log('\nAll 7 WebSocket multiplayer room checks passed.');
} finally {
   for (const c of openClients) c.close();
}
}

runTests().catch((err) => {
console.error('FAIL:', err);
process.exit(1);
});
