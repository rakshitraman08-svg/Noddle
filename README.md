# noddle 🔴⚫ — swipe. trade. win.

A Tinder-style trading app concept: swipe through the day's top-performing
NSE stocks, like ones you want to watch, and trade equities & index F&O
from a Groww/Zerodha-style portfolio and account section. Red-and-black
theme, green for gainers, red for losers, numeric PIN lock screen.

**Stack:** Python (FastAPI) backend, vanilla HTML/CSS/JS frontend (no
build step), SQLite by default. One process serves both the API and the
UI, so deployment is a single service.

---

## ⚠️ Read this before you deploy for real money

This is a **fully working demo/prototype**, not a licensed brokerage.
A few things are simulated on purpose, and swapping them for the real
thing is a legal/compliance step, not just a coding one:

| Feature | This build | What real production needs |
|---|---|---|
| **KYC** | Format-validates PAN/Aadhaar-last-4 and instantly marks "verified" | A SEBI-registered KRA / Digilocker / CKYC integration (e.g. Digio, Signzy, Karza) under a business agreement |
| **Bank linking** | Instantly marks account "verified" | A penny-drop / account-verification API (Setu, Decentro, Cashfree) via a payment aggregator |
| **Deposits/withdrawals** | Directly credits/debits an in-app "wallet" number | A real payment gateway (UPI/net-banking) and a registered pool/nodal account |
| **Trade execution** | Instantly fills orders against simulated/live price data, no real money moves | A stockbroker license from SEBI, membership with NSE/BSE, and integration with an exchange order-management system |
| **F&O option chain** | Simulated — NSE doesn't offer a public, ToS-compliant free option-chain API | A licensed market-data vendor (NSE data feed, or a broker API like Kite Connect / Groww API once you're a registered client) |
| **Equity prices** | Real NSE quotes via `yfinance` when reachable, otherwise a deterministic simulated feed so the app never breaks | Same `yfinance` path works in most environments — it just wasn't reachable during automated testing in the sandbox this was built in (its egress network was restricted) |

Every mock is clearly commented in the code (search for `NOTE:` in
`backend/app/routers/account.py` and `backend/app/stock_data.py`) so you
know exactly what to swap out. Running this as-is is safe — it never
touches real money or real personal documents.

---

## Features

- **PIN lock screen** — 4-digit numeric keypad, default demo PIN **`0000`**
- **Swipe deck** — today's stocks ranked by % gain, swipe right to
  watchlist, left to skip, tap for a detail sheet with a price chart
- **F&O tab** — NIFTY / BANKNIFTY / FINNIFTY spot price + simulated
  option chain, tap any strike to trade it
- **Portfolio tab** — holdings with live P&L, invested vs current value,
  full order history
- **Account tab** — profile, KYC form, bank-linking form, wallet
  balance, add/withdraw funds
- Green = gaining, red = losing, throughout the whole app
- Works fully on mobile (this is a mobile-first layout)

---

## Run it locally

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000** — that's it, one server serves the API
(`/api/*`) and the UI. The demo user (`trader1`, PIN `0000`) is seeded
automatically on first run, with ₹2,50,000 of mock funds.

To change the PIN, edit `DEFAULT_PIN` in `backend/app/seed.py` before
first run (or update the row directly in `noddle.db` — the PIN is
stored as a salted PBKDF2 hash, never in plaintext).

---

## Deploy

### Option A — Docker (any host: Render, Railway, Fly.io, a VPS, etc.)

```bash
docker build -t noddle .
docker run -p 8000:8000 -e NODDLE_SECRET_KEY=$(python3 -c "import secrets;print(secrets.token_hex(32))") noddle
```

Mount a volume at `/app/backend/noddle.db` if you want the database to
survive container restarts.

### Option B — Render / Railway "native Python" deploy

- Build command: `pip install -r backend/requirements.txt`
- Start command: `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
- Set the `NODDLE_SECRET_KEY` environment variable to a random string
  (see `.env.example`)

### Option C — Any VPS

```bash
git clone <your-repo>
cd noddle/backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
NODDLE_SECRET_KEY=$(python3 -c "import secrets;print(secrets.token_hex(32))") \
  uvicorn main:app --host 0.0.0.0 --port 8000
# put this behind nginx + a systemd service + HTTPS for anything public-facing
```

**Before any public deployment:**
1. Set `NODDLE_SECRET_KEY` to a real random value (never use the default).
2. Put it behind HTTPS (Render/Railway/Fly all do this for you automatically).
3. Consider adding login rate-limiting — a 4-digit PIN only has 10,000
   combinations, so the real protection needs to be "lock out after N
   failed attempts," which isn't implemented in this demo build.
4. Swap SQLite for Postgres if you expect concurrent users
   (set `NODDLE_DATABASE_URL`, no code changes needed).

---

## Project structure

```
noddle/
├── Dockerfile
├── .env.example
├── backend/
│   ├── main.py                 # FastAPI app, mounts frontend + API routes
│   ├── requirements.txt
│   └── app/
│       ├── database.py         # SQLAlchemy engine/session
│       ├── models.py           # User, Holding, Order, Swipe
│       ├── schemas.py          # Pydantic request/response models
│       ├── auth.py             # PIN hashing + JWT session tokens
│       ├── stock_data.py       # yfinance live feed + deterministic mock fallback
│       ├── seed.py             # creates the demo user (PIN 0801) on boot
│       └── routers/
│           ├── auth.py         # POST /api/auth/login
│           ├── stocks.py       # swipe deck, quotes, history, watchlist
│           ├── fno.py          # index quotes + simulated option chain
│           ├── portfolio.py    # holdings, P&L, order placement/history
│           └── account.py      # profile, KYC, bank linking, deposit/withdraw
└── frontend/
    ├── index.html
    ├── css/style.css           # red/black theme, swipe-card styling
    └── js/
        ├── api.js              # fetch wrapper
        └── app.js              # lock screen, swipe physics, tabs, modals
```

## API reference

Interactive docs are auto-generated at **`/docs`** once the server is
running (FastAPI's Swagger UI) — every endpoint, request/response shape,
and a "try it out" button, for free.

## Known limitations (things you can debug/extend)

- Single hardcoded demo user — there's no sign-up flow, since KYC/broker
  onboarding for real users needs the licensed integrations described
  above first.
- No login rate-limiting/lockout on the PIN screen.
- `yfinance` calls can be rate-limited on some hosts; the app already
  falls back to simulated (but internally consistent and daily-rotating)
  data when that happens, so the UI stays fully functional either way.
- F&O is index options only (no stock options, no futures order book).
- No real-time push updates (prices refresh on tab load/pull, not via
  WebSocket) — would be a natural next addition.
