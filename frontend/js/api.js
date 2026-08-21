/* Noddle API client — thin wrapper around fetch() with auth header injection */

const API_BASE = ""; // same-origin (FastAPI serves the frontend too)

const NoddleAPI = {
  token: localStorage.getItem("noddle_token") || null,

  setToken(t) {
    this.token = t;
    if (t) localStorage.setItem("noddle_token", t);
    else localStorage.removeItem("noddle_token");
  },

  async _request(method, path, body) {
    const headers = { "Content-Type": "application/json" };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;
    const res = await fetch(API_BASE + path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch (e) { /* no body */ }
    if (!res.ok) {
      const msg = (data && data.detail) ? data.detail : `Request failed (${res.status})`;
      const err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return data;
  },

  login(pin) { return this._request("POST", "/api/auth/login", { pin }); },

  dailyStocks() { return this._request("GET", "/api/stocks/daily"); },
  leaderboard() { return this._request("GET", "/api/stocks/leaderboard"); },
  stockDetail(symbol) { return this._request("GET", `/api/stocks/${symbol}`); },
  swipe(symbol, action) { return this._request("POST", "/api/stocks/swipe", { symbol, action }); },
  watchlist() { return this._request("GET", "/api/stocks/watchlist/mine"); },

  fnoIndices() { return this._request("GET", "/api/fno/indices"); },
  fnoChain(symbol) { return this._request("GET", `/api/fno/chain/${symbol}`); },

  portfolio() { return this._request("GET", "/api/portfolio"); },
  placeOrder(order) { return this._request("POST", "/api/orders", order); },
  orderHistory() { return this._request("GET", "/api/orders"); },

  account() { return this._request("GET", "/api/account"); },
  submitKyc(payload) { return this._request("POST", "/api/account/kyc", payload); },
  linkBank(payload) { return this._request("POST", "/api/account/bank", payload); },
  deposit(amount) { return this._request("POST", "/api/account/deposit", { amount }); },
  withdraw(amount) { return this._request("POST", "/api/account/withdraw", { amount }); },
};
