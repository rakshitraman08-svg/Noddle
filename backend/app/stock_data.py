"""
Stock data engine for Noddle.

Live path: pulls real NSE quotes via yfinance (free, no API key).
Fallback path: if yfinance is unreachable / rate-limited (common on free
hosts, and inside sandboxed build environments with restricted egress),
we generate deterministic, realistic-looking mock data seeded by the
calendar date + symbol so the "top performers" ordering still changes
every day and numbers stay internally consistent (chart matches price
matches % change) instead of the app breaking.

This dual-path design is deliberate: a broker-style demo app should
never show a blank screen because a third-party feed hiccuped.
"""
import hashlib
import math
import random
import time
from datetime import date, datetime, timedelta
from functools import lru_cache

try:
    import yfinance as yf
    YF_AVAILABLE = True
except Exception:
    YF_AVAILABLE = False

# Curated NSE large/mid-cap universe (Yahoo Finance NSE suffix: .NS)
EQUITY_UNIVERSE = [
    "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN", "ITC", "LT",
    "KOTAKBANK", "AXISBANK", "BAJFINANCE", "BHARTIARTL", "HINDUNILVR", "MARUTI",
    "SUNPHARMA", "TITAN", "WIPRO", "ADANIENT", "ADANIPORTS", "ASIANPAINT",
    "TATAMOTORS", "TATASTEEL", "ULTRACEMCO", "NESTLEIND", "POWERGRID", "NTPC",
    "ONGC", "COALINDIA", "JSWSTEEL", "HCLTECH", "TECHM", "DRREDDY", "DIVISLAB",
    "BAJAJFINSV", "HDFCLIFE", "SBILIFE", "GRASIM", "BRITANNIA", "EICHERMOT",
    "HEROMOTOCO", "CIPLA", "APOLLOHOSP", "INDUSINDBK", "M&M", "BPCL",
]

FNO_INDEX_UNIVERSE = ["NIFTY", "BANKNIFTY", "FINNIFTY"]

# Base "anchor" prices used only for mock generation (roughly realistic, Aug 2026 era)
_BASE_PRICES = {
    "RELIANCE": 3080, "TCS": 4150, "INFY": 1890, "HDFCBANK": 1720, "ICICIBANK": 1260,
    "SBIN": 840, "ITC": 470, "LT": 3650, "KOTAKBANK": 1810, "AXISBANK": 1180,
    "BAJFINANCE": 7200, "BHARTIARTL": 1620, "HINDUNILVR": 2450, "MARUTI": 12800,
    "SUNPHARMA": 1780, "TITAN": 3400, "WIPRO": 560, "ADANIENT": 2950, "ADANIPORTS": 1480,
    "ASIANPAINT": 2820, "TATAMOTORS": 980, "TATASTEEL": 168, "ULTRACEMCO": 11200,
    "NESTLEIND": 2380, "POWERGRID": 330, "NTPC": 400, "ONGC": 275, "COALINDIA": 480,
    "JSWSTEEL": 950, "HCLTECH": 1750, "TECHM": 1650, "DRREDDY": 1280, "DIVISLAB": 5900,
    "BAJAJFINSV": 1720, "HDFCLIFE": 690, "SBILIFE": 1580, "GRASIM": 2650, "BRITANNIA": 5600,
    "EICHERMOT": 4900, "HEROMOTOCO": 5100, "CIPLA": 1520, "APOLLOHOSP": 7200,
    "INDUSINDBK": 1010, "M&M": 3050, "BPCL": 340,
    "NIFTY": 25200, "BANKNIFTY": 54800, "FINNIFTY": 24600,
}

_cache = {"date": None, "quotes": {}, "history": {}}


def _seeded_rng(symbol: str, day: date, salt: str = "") -> random.Random:
    """Deterministic RNG per symbol+day so numbers are stable within a day
    but change day to day — this is what makes "today's top performers"
    rotate daily without a real feed."""
    key = f"{symbol}-{day.isoformat()}-{salt}"
    seed = int(hashlib.sha256(key.encode()).hexdigest(), 16) % (2 ** 32)
    return random.Random(seed)


def _mock_quote(symbol: str, day: date) -> dict:
    rng = _seeded_rng(symbol, day)
    base = _BASE_PRICES.get(symbol, 1000)
    # Deterministic daily drift so price is continuous-ish day to day
    days_from_epoch = (day - date(2026, 1, 1)).days
    drift_rng = random.Random(int(hashlib.sha256(f"{symbol}-drift".encode()).hexdigest(), 16) % (2 ** 32))
    trend = math.sin(days_from_epoch / 9.0 + drift_rng.random() * 6.28) * 0.02
    pct_change = round(rng.uniform(-3.5, 3.5) + trend * 100, 2)
    prev_close = base * (1 + drift_rng.uniform(-0.05, 0.05))
    ltp = round(prev_close * (1 + pct_change / 100), 2)
    day_low = round(min(ltp, prev_close) * (1 - rng.uniform(0.001, 0.015)), 2)
    day_high = round(max(ltp, prev_close) * (1 + rng.uniform(0.001, 0.015)), 2)
    volume = rng.randint(200_000, 15_000_000)
    return {
        "symbol": symbol,
        "name": symbol.title(),
        "ltp": ltp,
        "prev_close": round(prev_close, 2),
        "change": round(ltp - prev_close, 2),
        "pct_change": pct_change,
        "day_low": day_low,
        "day_high": day_high,
        "volume": volume,
        "source": "simulated",
    }


def _mock_history(symbol: str, day: date, points: int = 30) -> list:
    rng = _seeded_rng(symbol, day, salt="history")
    base = _BASE_PRICES.get(symbol, 1000)
    price = base * (1 + rng.uniform(-0.1, 0.1))
    series = []
    d = day - timedelta(days=points)
    for i in range(points):
        d = d + timedelta(days=1)
        price = max(1, price * (1 + rng.uniform(-0.025, 0.025)))
        series.append({"date": d.isoformat(), "close": round(price, 2)})
    return series


def _fetch_live_quotes(symbols: list) -> dict:
    """Try a real batch fetch from Yahoo Finance. Returns {} on any failure."""
    if not YF_AVAILABLE:
        return {}
    try:
        tickers = " ".join(f"{s}.NS" for s in symbols)
        data = yf.Tickers(tickers)
        out = {}
        for s in symbols:
            t = data.tickers.get(f"{s}.NS")
            if t is None:
                continue
            info = t.fast_info
            ltp = float(info.get("last_price") or 0)
            prev_close = float(info.get("previous_close") or 0)
            if not ltp or not prev_close:
                continue
            change = ltp - prev_close
            pct = (change / prev_close) * 100 if prev_close else 0
            out[s] = {
                "symbol": s,
                "name": s.title(),
                "ltp": round(ltp, 2),
                "prev_close": round(prev_close, 2),
                "change": round(change, 2),
                "pct_change": round(pct, 2),
                "day_low": round(float(info.get("day_low") or ltp), 2),
                "day_high": round(float(info.get("day_high") or ltp), 2),
                "volume": int(info.get("last_volume") or 0),
                "source": "live",
            }
        return out
    except Exception:
        return {}


def get_daily_quotes(force_refresh: bool = False) -> list:
    """Returns today's quotes for the whole equity universe, sorted with
    top performers first. Cached per calendar day (and refreshed on first
    call each day / each process start)."""
    today = date.today()
    if _cache["date"] == today and not force_refresh and _cache["quotes"]:
        quotes = _cache["quotes"]
    else:
        live = _fetch_live_quotes(EQUITY_UNIVERSE)
        quotes = {}
        for s in EQUITY_UNIVERSE:
            quotes[s] = live.get(s) or _mock_quote(s, today)
        _cache["date"] = today
        _cache["quotes"] = quotes
        _cache["history"] = {}
    ordered = sorted(quotes.values(), key=lambda q: q["pct_change"], reverse=True)
    return ordered


def get_quote(symbol: str) -> dict:
    quotes = get_daily_quotes()
    for q in quotes:
        if q["symbol"] == symbol:
            return q
    # Unknown symbol requested directly — still answer gracefully
    return _mock_quote(symbol, date.today())


def get_history(symbol: str, points: int = 30) -> list:
    today = date.today()
    cache_key = f"{symbol}-{points}"
    if _cache["date"] == today and cache_key in _cache["history"]:
        return _cache["history"][cache_key]

    hist = []
    if YF_AVAILABLE:
        try:
            t = yf.Ticker(f"{symbol}.NS")
            h = t.history(period=f"{points}d")
            if not h.empty:
                for idx, row in h.iterrows():
                    hist.append({"date": idx.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 2)})
        except Exception:
            hist = []
    if not hist:
        hist = _mock_history(symbol, today, points)

    _cache.setdefault("history", {})[cache_key] = hist
    return hist


def get_fno_chain(index_symbol: str) -> dict:
    """Mock option chain. Real NSE option-chain data has no public,
    ToS-compliant free API — NSE's own endpoint blocks server-side/bot
    traffic and yfinance doesn't cover Indian index derivatives, so this
    is clearly-labelled simulated data generated around the live/mock
    index spot price."""
    today = date.today()
    spot_quote = get_quote(index_symbol) if index_symbol in _BASE_PRICES else _mock_quote(index_symbol, today)
    spot = spot_quote["ltp"]
    step = 100 if index_symbol == "NIFTY" else 200 if index_symbol == "FINNIFTY" else 500
    atm = round(spot / step) * step
    rng = _seeded_rng(index_symbol, today, salt="chain")
    strikes = []
    for i in range(-6, 7):
        strike = atm + i * step
        moneyness = abs(strike - spot) / spot
        ce_ltp = max(0.5, round((spot - strike) if strike < spot else 0, 2) + round(rng.uniform(20, 220) * (1 - moneyness * 4), 2))
        pe_ltp = max(0.5, round((strike - spot) if strike > spot else 0, 2) + round(rng.uniform(20, 220) * (1 - moneyness * 4), 2))
        strikes.append({
            "strike": strike,
            "ce_ltp": round(max(ce_ltp, 0.5), 2),
            "ce_oi": rng.randint(50_000, 4_000_000),
            "ce_iv": round(rng.uniform(11, 28), 2),
            "pe_ltp": round(max(pe_ltp, 0.5), 2),
            "pe_oi": rng.randint(50_000, 4_000_000),
            "pe_iv": round(rng.uniform(11, 28), 2),
        })
    return {
        "symbol": index_symbol,
        "spot": spot,
        "pct_change": spot_quote["pct_change"],
        "atm_strike": atm,
        "expiry": _next_thursday().isoformat(),
        "strikes": strikes,
        "source": "simulated",
    }


def _next_thursday() -> date:
    d = date.today()
    days_ahead = (3 - d.weekday()) % 7  # Thursday = 3
    days_ahead = days_ahead or 7
    return d + timedelta(days=days_ahead)
