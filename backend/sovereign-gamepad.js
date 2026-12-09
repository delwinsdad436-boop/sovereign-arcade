/**
* Sovereign Arcade -- Universal Gamepad & Bluetooth Controller Bridge
* Drop-in zero-dependency script for all HTML5 games in The Sovereign Arcade.
*
* Features:
* - Supports any OS-paired Bluetooth or USB controller via the HTML5 Gamepad API
* - Idle-polls at ~8Hz until a controller connects, then switches to requestAnimationFrame
* - Re-reads navigator.getGamepads() every frame (never caches stale snapshots)
* - Handles Chromium axis/button sanitization & applies deadzone filtering for Bluetooth jitter/drift
* - Branches on capability (pad.mapping === 'standard' vs unmapped '' third-party pads)
* - Translates controller inputs into KeyboardEvent (keydown/keyup) dispatches for Arrow keys, Space, Z, X, C, Enter, Escape
* - Reads custom button/axis mappings from localStorage ('sovereign_gamepad_map') for unmapped controllers
* - Optional compact connection status pill (auto-hides after 3s)
*/
(function (global) {
  'use strict';

  var STORAGE_KEY = 'sovereign_gamepad_map';
  var DEFAULT_DEADZONE = 0.22;
  var IDLE_POLL_MS = 125; // ~8Hz idle check when no pad is connected

  // Default action -> KeyboardEvent descriptor
  var ACTIONS = {
     UP:     { key: 'ArrowUp',    code: 'ArrowUp',    keyCode: 38 },
     DOWN:   { key: 'ArrowDown', code: 'ArrowDown', keyCode: 40 },
     LEFT:   { key: 'ArrowLeft', code: 'ArrowLeft', keyCode: 37 },
     RIGHT: { key: 'ArrowRight', code: 'ArrowRight', keyCode: 39 },
     FIRE:   { key: ' ',          code: 'Space',      keyCode: 32 },
     ACTION1:{ key: 'z',          code: 'KeyZ',       keyCode: 90 },
     ACTION2:{ key: 'x',          code: 'KeyX',       keyCode: 88 },
     ACTION3:{ key: 'c',          code: 'KeyC',       keyCode: 67 },
     START: { key: 'Enter',       code: 'Enter',      keyCode: 13 },
     BACK:   { key: 'Escape',     code: 'Escape',     keyCode: 27 }
  };

  // Standard W3C Gamepad mapping (buttons 0..16, axes 0..3)
  var STANDARD_BUTTON_MAP = {
     0: 'FIRE',      // Bottom face button (A / Cross / B on Nintendo)
     1: 'ACTION2', // Right face button (B / Circle / A on Nintendo)
     2: 'ACTION1', // Left face button (X / Square)
     3: 'ACTION3', // Top face button (Y / Triangle)
     4: 'ACTION2', // L1 / LB
     5: 'FIRE',       // R1 / RB
     6: 'ACTION2', // L2 / LT
     7: 'FIRE',       // R2 / RT
     8: 'BACK',       // Select / View / Share
     9: 'START',      // Start / Menu / Options
     12: 'UP',        // D-Pad Up
     13: 'DOWN',      // D-Pad Down
     14: 'LEFT',      // D-Pad Left
     15: 'RIGHT'      // D-Pad Right
  };

  var state = {
     supported: typeof navigator !== 'undefined' && typeof navigator.getGamepads === 'function',
     activePads: {},
     pressedActions: {},
     deadzone: DEFAULT_DEADZONE,
     rafId: null,
     idleTimer: null,
     running: false,
     customMap: null,
     toastEl: null,
     toastTimer: null
  };

  function loadCustomMap() {
     try {
       var raw = global.localStorage && global.localStorage.getItem(STORAGE_KEY);
       state.customMap = raw ? JSON.parse(raw) : null;
     } catch (e) {
       state.customMap = null;
     }
  }

  function showToast(msg) {
     if (typeof document === 'undefined' || !document.body) return;
     if (!state.toastEl) {
       var el = document.createElement('div');
       el.id = 'sovereign-gamepad-toast';
       el.style.cssText = [
         'position:fixed', 'bottom:14px', 'left:50%', 'transform:translateX(-50%)',
        'background:rgba(15,18,28,0.92)', 'color:#e6f4ff', 'border:1px solid rgba(0,229,255,0.45)',
        'border-radius:999px', 'padding:6px 14px', 'font:600 12px/1.3 system-ui,sans-serif',
        'z-index:99999', 'pointer-events:none', 'transition:opacity 0.25s ease',
        'box-shadow:0 4px 16px rgba(0,0,0,0.45)', 'opacity:0'
      ].join(';');
      document.body.appendChild(el);
      state.toastEl = el;
    }
    state.toastEl.textContent = msg;
    state.toastEl.style.opacity = '1';
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(function () {
      if (state.toastEl) state.toastEl.style.opacity = '0';
    }, 3000);
  }

  function emitKey(type, actionName) {
    var desc = ACTIONS[actionName];
    if (!desc || typeof document === 'undefined') return;

    var evt;
    try {
      evt = new KeyboardEvent(type, {
        key: desc.key,
        code: desc.code,
        keyCode: desc.keyCode,
        which: desc.keyCode,
        bubbles: true,
        cancelable: true
      });
    } catch (e) {
      return;
    }

    var target = document.activeElement && document.activeElement !== document.body
      ? document.activeElement
      : window;
    target.dispatchEvent(evt);
    if (target !== window) window.dispatchEvent(evt);
  }

  function readButtonPressed(btn) {
    if (!btn) return false;
    return Boolean(btn.pressed || btn.value > 0.5);
  }

  function evaluatePad(pad, nextActions) {
    var isStandard = pad.mapping === 'standard';
    var buttonMap = (state.customMap && state.customMap.buttons) || STANDARD_BUTTON_MAP;

    // 1. Buttons (standard or custom-remapped)
    for (var i = 0; i < pad.buttons.length; i++) {
      if (readButtonPressed(pad.buttons[i])) {
        var action = buttonMap[i];
        if (!action && !isStandard) {
          // Safe fallback for unmapped third-party pads: button 0 = FIRE, 1 = ACTION2, 9 = START
          if (i === 0) action = 'FIRE';
          else if (i === 1) action = 'ACTION2';
          else if (i === 2) action = 'ACTION1';
          else if (i === 3) action = 'ACTION3';
          else if (i === 8) action = 'BACK';
          else if (i === 9) action = 'START';
        }
        if (action) nextActions[action] = true;
      }
    }

    // 2. Left Analog Stick (axes 0 & 1) with deadzone filtering
    var dz = (state.customMap && typeof state.customMap.deadzone === 'number')
      ? state.customMap.deadzone
      : state.deadzone;

    if (pad.axes && pad.axes.length >= 2) {
      var ax = pad.axes[0] || 0;
      var ay = pad.axes[1] || 0;
      if (ax < -dz) nextActions.LEFT = true;
      else if (ax > dz) nextActions.RIGHT = true;
      if (ay < -dz) nextActions.UP = true;
      else if (ay > dz) nextActions.DOWN = true;
    }

    // 3. Some unmapped Android/budget controllers put D-Pad on axes 6 & 7 or axis 9 (hat switch)
    if (!isStandard && pad.axes && pad.axes.length >= 8) {
      var hx = pad.axes[6] || 0;
          var hy = pad.axes[7] || 0;
          if (hx < -0.5) nextActions.LEFT = true;
          else if (hx > 0.5) nextActions.RIGHT = true;
          if (hy < -0.5) nextActions.UP = true;
          else if (hy > 0.5) nextActions.DOWN = true;
      }
  }

  function syncKeyboardState(nextActions) {
    var actionNames = Object.keys(ACTIONS);
    for (var i = 0; i < actionNames.length; i++) {
      var name = actionNames[i];
      var wasPressed = Boolean(state.pressedActions[name]);
      var isPressed = Boolean(nextActions[name]);

          if (isPressed && !wasPressed) {
            emitKey('keydown', name);
          } else if (!isPressed && wasPressed) {
            emitKey('keyup', name);
          }
          state.pressedActions[name] = isPressed;
      }
  }

  function hasAnyConnectedPad() {
    if (!state.supported) return false;
    var pads = navigator.getGamepads();
    for (var i = 0; i < pads.length; i++) {
      if (pads[i] && pads[i].connected) return true;
    }
    return false;
  }

  function activeLoop() {
    if (!state.running) return;

      var pads = navigator.getGamepads();
      var anyConnected = false;
      var nextActions = {};

      for (var i = 0; i < pads.length; i++) {
        var pad = pads[i];
        if (!pad || !pad.connected) continue;
        anyConnected = true;
        evaluatePad(pad, nextActions);
    }

    syncKeyboardState(nextActions);

    if (anyConnected) {
      state.rafId = global.requestAnimationFrame(activeLoop);
    } else {
      state.rafId = null;
      scheduleIdlePoll();
    }
  }

  function scheduleIdlePoll() {
    if (!state.running || state.idleTimer) return;
    state.idleTimer = setTimeout(function () {
      state.idleTimer = null;
      if (!state.running) return;
      if (hasAnyConnectedPad()) {
        activeLoop();
      } else {
        scheduleIdlePoll();
      }
    }, IDLE_POLL_MS);
  }

  function start() {
    if (!state.supported || state.running) return;
    state.running = true;
    loadCustomMap();

    global.addEventListener('gamepadconnected', function (e) {
      var pad = e.gamepad;
      state.activePads[pad.index] = pad.id;
      var modeLabel = pad.mapping === 'standard' ? 'Standard' : 'Unmapped';
      showToast('Controller Connected (' + modeLabel + ')');
      if (!state.rafId) {
        if (state.idleTimer) { clearTimeout(state.idleTimer); state.idleTimer = null; }
        activeLoop();
      }
    });

    global.addEventListener('gamepaddisconnected', function (e) {
      delete state.activePads[e.gamepad.index];
      showToast('Controller Disconnected');
        syncKeyboardState({});
     });

     if (hasAnyConnectedPad()) {
        activeLoop();
     } else {
        scheduleIdlePoll();
     }
  }

  // Expose minimal API for optional tuning or remapper integration
  global.SovereignGamepad = {
     start: start,
     setDeadzone: function (dz) {
        if (typeof dz === 'number' && dz >= 0.05 && dz < 0.9) state.deadzone = dz;
     },
     reloadMapping: loadCustomMap,
     isSupported: function () { return state.supported; }
  };

  if (typeof document !== 'undefined') {
     if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
     } else {
        start();
     }
  }
})(typeof window !== 'undefined' ? window : this);
