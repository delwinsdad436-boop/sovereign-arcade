# The Sovereign Arcade -- Node.js Server (`@ThefiltylumexBot`)

Zero-dependency Node.js (18+) backend for **The Sovereign Arcade**, powering:

- **Telegram Bot Webhook** (`POST /telegram/webhook`) -- Handles `/arcade`, `/games`, `/balance`, `/daily`, `/submit`, `/help`, and Groq (`openai/gpt-oss-20b`) Manager Brain replies.
- **Shared Ledger & Memory** (`POST /arcade/event`) -- Persists player balances, scores, rules, and submissions in `sovereign-ledger.json`.
- **Multiplayer Room Relay** (`WS /arcade/ws`) -- Real-time room sync (up to 4 players per room) for all multiplayer and fighting cabinets, with active room listing at `GET /arcade/rooms`.
- **Health Check** (`GET /health`) -- Ready check for cloud platforms like Railway.

---

## Quick Deploy (Railway / Node 18+ Host)

1. **Place these files in the same repository/folder:**
    - `thefiltylumexbot-webhook-v3.js`
    - `package.json`
    - `README.md`

2. **Set Environment Variables on your host:**

| Variable | Required | Description |
| --- | --- | --- |
| `BOT_TOKEN` | Yes | Bot token from `@BotFather` |
| `GROQ_API_KEY` | Yes | Groq API key for `@ThefiltylumexBot` |
| `LOBBY_URL` | Yes | Hosted HTTPS URL of your Mini App Lobby (e.g., `https://your-host.example/lobby.html`) |
| `OWNER_CHAT_ID` | Recommended | Your Telegram user/chat ID for creator `/submit` approvals |
| `WEBHOOK_SECRET` | Recommended | Secret token sent in `X-Telegram-Bot-Api-Secret-Token` |
| `PORT` | Optional | Listening port (defaults to `3000`; cloud hosts set this automatically) |

3. **Start command:**
    Platforms like Railway auto-detect `package.json` and run:
    ```bash
    npm start
    ```
    (which executes `node thefiltylumexbot-webhook-v3.js`).

---

## Connect Telegram (`@BotFather`) & Webhook

1. In **`@BotFather`**:
    - Run `/setdomain` and set your HTTPS Mini App domain.
    - Enable **Inline Mode** in Bot Settings if you want group-chat game sharing.
    - Run `/setcommands` to register `/arcade`, `/games`, `/balance`, `/daily`, `/submit`, and `/help`.

2. Register your Telegram webhook (replace `<BOT_TOKEN>`, `<YOUR_HOST>`, and `<WEBHOOK_SECRET>`):
    ```bash
    curl -X POST "https://api.telegram.org/bot<BOT_TOKEN>/setWebhook" \
      -H "Content-Type: application/json" \
      -d '{"url":"https://<YOUR_HOST>/telegram/webhook","secret_token":"<WEBHOOK_SECRET>"}'
    ```

3. Connect your hosted Mini App Lobby to the server:
    ```js
    SovereignBus.setBotWebhook('https://<YOUR_HOST>/arcade/event');
    ```

---

## Smoke Test

1. Visit `https://<YOUR_HOST>/health` -- confirm it returns `200 OK`.
2. Visit `https://<YOUR_HOST>/arcade/rooms` -- confirm it returns `{"ok":true,"rooms":[]}`.
3. Send `/arcade` to `@ThefiltylumexBot` in Telegram and launch the Mini App Lobby.
