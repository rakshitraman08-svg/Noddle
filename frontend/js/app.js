/* Noddle app logic */

const state = {
  deck: [],
  currentIndex: 0,
  activeTab: "swipe",
  account: null,
  fnoActiveIndex: "NIFTY",
};

/* ---------------- TOAST ---------------- */
let toastTimer = null;
function toast(msg, type = "") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "toast show " + type;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = "toast " + type; }, 2600);
}

/* ---------------- LOCK SCREEN ---------------- */
let pinBuffer = "";
const pinDotsEl = document.getElementById("pin-dots");
const pinErrorEl = document.getElementById("pin-error");

function renderPinDots() {
  const dots = pinDotsEl.querySelectorAll(".dot");
  dots.forEach((d, i) => d.classList.toggle("filled", i < pinBuffer.length));
}

async function submitPin() {
  try {
    const res = await NoddleAPI.login(pinBuffer);
    NoddleAPI.setToken(res.token);
    unlockApp();
  } catch (e) {
    pinErrorEl.textContent = e.message || "Incorrect PIN";
    pinDotsEl.classList.add("shake");
    setTimeout(() => pinDotsEl.classList.remove("shake"), 400);
    setTimeout(() => { pinBuffer = ""; renderPinDots(); pinErrorEl.textContent = ""; }, 500);
  }
}

document.getElementById("keypad").addEventListener("click", (e) => {
  const btn = e.target.closest(".key");
  if (!btn) return;
  const key = btn.dataset.key;
  if (key === "clear") { pinBuffer = ""; }
  else if (key === "back") { pinBuffer = pinBuffer.slice(0, -1); }
  else if (pinBuffer.length < 4) { pinBuffer += key; }
  renderPinDots();
  if (pinBuffer.length === 4) setTimeout(submitPin, 120);
});

function unlockApp() {
  document.getElementById("lock-screen").classList.remove("active");
  document.getElementById("app-shell").classList.add("active");
  bootApp();
}

function lockApp() {
  NoddleAPI.setToken(null);
  pinBuffer = "";
  renderPinDots();
  document.getElementById("app-shell").classList.remove("active");
  document.getElementById("lock-screen").classList.add("active");
}

/* ---------------- TAB NAV ---------------- */
document.querySelectorAll(".nav-btn").forEach(btn => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
  document.getElementById(`tab-${tab}`).classList.add("active");
  if (tab === "fno") loadFno();
  if (tab === "portfolio") loadPortfolio();
  if (tab === "account") loadAccount();
}

/* ---------------- BOOT ---------------- */
async function bootApp() {
  await refreshWalletPill();
  await loadSwipeDeck();
  loadNiftyPill();
}

async function refreshWalletPill() {
  try {
    const acc = await NoddleAPI.account();
    state.account = acc;
    document.getElementById("wallet-amt").textContent = formatMoney(acc.wallet_balance, true);
  } catch (e) { /* ignore */ }
}

async function loadNiftyPill() {
  try {
    const idx = await NoddleAPI.fnoIndices();
    const nifty = idx.indices.find(i => i.symbol === "NIFTY");
    if (nifty) {
      const el = document.getElementById("nifty-pct");
      el.textContent = `${nifty.pct_change >= 0 ? "+" : ""}${nifty.pct_change}%`;
      el.style.color = nifty.pct_change >= 0 ? "var(--green)" : "var(--red)";
    }
  } catch (e) { /* ignore */ }
}

/* ---------------- SWIPE DECK ---------------- */
async function loadSwipeDeck() {
  const stack = document.getElementById("card-stack");
  const emptyEl = document.getElementById("empty-deck");
  const sub = document.getElementById("swipe-sub");
  stack.innerHTML = "";
  try {
    const data = await NoddleAPI.dailyStocks();
    state.deck = data.stocks;
    sub.textContent = `${data.count} stocks · ranked by today's performance`;
    if (!state.deck.length) {
      emptyEl.style.display = "block";
      return;
    }
    emptyEl.style.display = "none";
    renderStack();
  } catch (e) {
    sub.textContent = "Couldn't load market data — try again";
    toast(e.message, "error");
  }
}

function renderStack() {
  const stack = document.getElementById("card-stack");
  stack.innerHTML = "";
  // Render up to 3 cards, topmost = last child (highest z-index visually via CSS stacking order)
  const visible = state.deck.slice(0, 3).reverse();
  visible.forEach((stock, i) => {
    const depthFromTop = visible.length - 1 - i; // 0 = top card
    const card = buildCard(stock, depthFromTop);
    stack.appendChild(card);
  });
}

function buildCard(stock, depth) {
  const card = document.createElement("div");
  card.className = "stock-card";
  card.dataset.symbol = stock.symbol;
  const up = stock.pct_change >= 0;
  const scale = 1 - depth * 0.04;
  const translateY = depth * 12;
  card.style.transform = `translateY(${translateY}px) scale(${scale})`;
  card.style.zIndex = 10 - depth;
  card.style.opacity = depth > 1 ? 0.5 : 1;

  card.innerHTML = `
    <div class="swipe-stamp like">LIKE</div>
    <div class="swipe-stamp skip">SKIP</div>
    <div class="card-top">
      <div>
        <div class="card-symbol">${stock.symbol}</div>
        <div class="card-name">${stock.name} · NSE</div>
      </div>
      <div class="card-badge ${up ? "up" : "down"}">${up ? "▲ Gaining" : "▼ Losing"}</div>
    </div>
    <div class="card-mid">
      <div class="card-price">₹${formatMoney(stock.ltp)}</div>
      <div class="card-change ${up ? "up" : "down"}">${up ? "+" : ""}${stock.change} (${up ? "+" : ""}${stock.pct_change}%) today</div>
    </div>
    <svg class="card-spark" viewBox="0 0 300 70" preserveAspectRatio="none"></svg>
    <div class="card-stats">
      <div>Day Low<b>₹${formatMoney(stock.day_low)}</b></div>
      <div>Day High<b>₹${formatMoney(stock.day_high)}</b></div>
      <div>Volume<b>${formatVolume(stock.volume)}</b></div>
    </div>
  `;

  if (depth === 0) {
    attachSwipeHandlers(card, stock);
    // lightweight sparkline using the day's low/high/ltp for a quick visual (detail modal has full history)
    drawMiniSpark(card.querySelector(".card-spark"), stock);
  }

  return card;
}

function drawMiniSpark(svg, stock) {
  const rng = mulberry32(hashCode(stock.symbol + new Date().toDateString()));
  const pts = [];
  let v = stock.prev_close;
  for (let i = 0; i < 20; i++) {
    v += (rng() - 0.5) * (stock.day_high - stock.day_low) * 0.3;
    v = Math.max(stock.day_low, Math.min(stock.day_high, v));
    pts.push(v);
  }
  pts.push(stock.ltp);
  const min = Math.min(...pts), max = Math.max(...pts);
  const range = (max - min) || 1;
  const w = 300, h = 70, pad = 6;
  const coords = pts.map((p, i) => {
    const x = (i / (pts.length - 1)) * w;
    const y = h - pad - ((p - min) / range) * (h - pad * 2);
    return `${x},${y}`;
  }).join(" ");
  const up = stock.pct_change >= 0;
  const color = up ? "#16d97a" : "#ff3b4e";
  svg.innerHTML = `<polyline points="${coords}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`;
}

function attachSwipeHandlers(card, stock) {
  let startX = 0, startY = 0, curX = 0, curY = 0, dragging = false;

  const likeStamp = card.querySelector(".swipe-stamp.like");
  const skipStamp = card.querySelector(".swipe-stamp.skip");

  function onDown(x, y) {
    dragging = true;
    startX = x; startY = y;
    card.style.transition = "none";
  }
  function onMove(x, y) {
    if (!dragging) return;
    curX = x - startX;
    curY = y - startY;
    const rot = curX * 0.06;
    card.style.transform = `translate(${curX}px, ${curY}px) rotate(${rot}deg)`;
    const opacity = Math.min(Math.abs(curX) / 100, 1);
    if (curX > 0) { likeStamp.style.opacity = opacity; skipStamp.style.opacity = 0; }
    else { skipStamp.style.opacity = opacity; likeStamp.style.opacity = 0; }
  }
  function onUp() {
    if (!dragging) return;
    dragging = false;
    card.style.transition = "transform .25s ease";
    if (curX > 110) { commitSwipe(card, stock, "LIKE"); }
    else if (curX < -110) { commitSwipe(card, stock, "SKIP"); }
    else {
      card.style.transform = "translateY(0px) scale(1)";
      likeStamp.style.opacity = 0; skipStamp.style.opacity = 0;
    }
    curX = 0; curY = 0;
  }

  card.addEventListener("mousedown", (e) => onDown(e.clientX, e.clientY));
  window.addEventListener("mousemove", (e) => onMove(e.clientX, e.clientY));
  window.addEventListener("mouseup", onUp);
  card.addEventListener("touchstart", (e) => onDown(e.touches[0].clientX, e.touches[0].clientY), { passive: true });
  card.addEventListener("touchmove", (e) => onMove(e.touches[0].clientX, e.touches[0].clientY), { passive: true });
  card.addEventListener("touchend", onUp);

  card.addEventListener("click", (e) => {
    if (Math.abs(curX) < 5) openStockModal(stock.symbol);
  });
}

function commitSwipe(card, stock, action) {
  const flyX = action === "LIKE" ? 500 : -500;
  card.style.transform = `translate(${flyX}px, -40px) rotate(${flyX * 0.08}deg)`;
  card.style.opacity = "0";
  NoddleAPI.swipe(stock.symbol, action).catch(() => {});
  if (action === "LIKE") toast(`Added ${stock.symbol} to your watchlist ♥`, "success");
  setTimeout(() => {
    state.deck.shift();
    if (!state.deck.length) {
      document.getElementById("empty-deck").style.display = "block";
      document.getElementById("card-stack").innerHTML = "";
    } else {
      renderStack();
    }
  }, 220);
}

document.getElementById("btn-like").addEventListener("click", () => {
  const top = document.querySelector(".stock-card");
  if (!top) return;
  const stock = state.deck.find(s => s.symbol === top.dataset.symbol);
  if (stock) commitSwipe(top, stock, "LIKE");
});
document.getElementById("btn-skip").addEventListener("click", () => {
  const top = document.querySelector(".stock-card");
  if (!top) return;
  const stock = state.deck.find(s => s.symbol === top.dataset.symbol);
  if (stock) commitSwipe(top, stock, "SKIP");
});
document.getElementById("btn-info").addEventListener("click", () => {
  const top = document.querySelector(".stock-card");
  if (top) openStockModal(top.dataset.symbol);
});
document.getElementById("reload-deck").addEventListener("click", loadSwipeDeck);

/* ---------------- STOCK DETAIL MODAL ---------------- */
async function openStockModal(symbol) {
  const modal = document.getElementById("stock-modal");
  const body = document.getElementById("modal-body");
  body.innerHTML = `<p class="muted" style="padding:30px 0;text-align:center;">Loading ${symbol}…</p>`;
  modal.classList.add("active");
  try {
    const data = await NoddleAPI.stockDetail(symbol);
    const q = data.quote;
    const up = q.pct_change >= 0;
    body.innerHTML = `
      <div class="modal-title-row">
        <div>
          <h2>${q.symbol}</h2>
          <p class="muted">${q.name} · NSE Equity</p>
        </div>
        <div class="card-badge ${up ? "up" : "down"}">${up ? "▲" : "▼"} ${q.source === "live" ? "LIVE" : ""}</div>
      </div>
      <div class="modal-price">₹${formatMoney(q.ltp)}</div>
      <div class="modal-change ${up ? "up" : "down"}">${up ? "+" : ""}${q.change} (${up ? "+" : ""}${q.pct_change}%)</div>
      <svg class="card-spark" viewBox="0 0 300 90" style="height:110px" preserveAspectRatio="none" id="modal-chart"></svg>
      <div class="modal-stats-grid">
        <div class="mstat"><span>Previous Close</span><b>₹${formatMoney(q.prev_close)}</b></div>
        <div class="mstat"><span>Day Range</span><b>₹${formatMoney(q.day_low)} – ₹${formatMoney(q.day_high)}</b></div>
        <div class="mstat"><span>Volume</span><b>${formatVolume(q.volume)}</b></div>
        <div class="mstat"><span>Data Source</span><b>${q.source === "live" ? "Live feed" : "Simulated"}</b></div>
      </div>
      <div class="modal-actions">
        <button class="btn-outline" id="modal-close-btn">Close</button>
        <button class="btn-solid" id="modal-trade-btn">Trade</button>
      </div>
    `;
    drawHistoryChart(document.getElementById("modal-chart"), data.history, up);
    document.getElementById("modal-close-btn").addEventListener("click", () => modal.classList.remove("active"));
    document.getElementById("modal-trade-btn").addEventListener("click", () => {
      modal.classList.remove("active");
      openTradeModal(q);
    });
  } catch (e) {
    body.innerHTML = `<p class="muted" style="padding:30px 0;text-align:center;">${e.message}</p>`;
  }
}

function drawHistoryChart(svg, history, up) {
  if (!history || !history.length) return;
  const closes = history.map(h => h.close);
  const min = Math.min(...closes), max = Math.max(...closes);
  const range = (max - min) || 1;
  const w = 300, h = 90, pad = 8;
  const coords = closes.map((c, i) => {
    const x = (i / (closes.length - 1)) * w;
    const y = h - pad - ((c - min) / range) * (h - pad * 2);
    return `${x},${y}`;
  }).join(" ");
  const color = up ? "#16d97a" : "#ff3b4e";
  svg.innerHTML = `
    <polyline points="${coords}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
  `;
}

document.querySelectorAll(".modal-overlay").forEach(overlay => {
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) overlay.classList.remove("active");
  });
});

/* ---------------- TRADE MODAL ---------------- */
function openTradeModal(quote, segment = "equity") {
  const modal = document.getElementById("trade-modal");
  const body = document.getElementById("trade-body");
  let side = "BUY";
  let qty = 1;

  function render() {
    const total = qty * quote.ltp;
    const canAfford = state.account && total <= state.account.wallet_balance;
    body.innerHTML = `
      <div class="modal-title-row"><h2>${quote.symbol}</h2><span class="muted">₹${formatMoney(quote.ltp)}</span></div>
      <div class="trade-toggle">
        <button class="tbtn ${side === "BUY" ? "active BUY" : ""}" data-side="BUY">BUY</button>
        <button class="tbtn ${side === "SELL" ? "active SELL" : ""}" data-side="SELL">SELL</button>
      </div>
      <div class="field">
        <label>Quantity</label>
        <input type="number" id="qty-input" min="1" step="1" value="${qty}" />
      </div>
      <div class="trade-summary">
        <div class="trade-summary-row"><span>Price</span><b>₹${formatMoney(quote.ltp)}</b></div>
        <div class="trade-summary-row"><span>Quantity</span><b>${qty}</b></div>
        <div class="trade-summary-row"><span>Total ${side === "BUY" ? "cost" : "credit"}</span><b>₹${formatMoney(total)}</b></div>
        <div class="trade-summary-row"><span>Available balance</span><b>₹${state.account ? formatMoney(state.account.wallet_balance) : "--"}</b></div>
      </div>
      ${!canAfford && side === "BUY" ? '<p class="pin-error" style="text-align:left;">Insufficient balance for this order</p>' : ""}
      <div class="modal-actions">
        <button class="btn-outline" id="trade-cancel">Cancel</button>
        <button class="btn-solid" id="trade-confirm">${side} ${quote.symbol}</button>
      </div>
    `;
    body.querySelectorAll(".tbtn").forEach(b => b.addEventListener("click", () => { side = b.dataset.side; render(); }));
    document.getElementById("qty-input").addEventListener("input", (e) => {
      qty = Math.max(1, parseInt(e.target.value) || 1);
      render();
    });
    document.getElementById("trade-cancel").addEventListener("click", () => modal.classList.remove("active"));
    document.getElementById("trade-confirm").addEventListener("click", async () => {
      try {
        const res = await NoddleAPI.placeOrder({ symbol: quote.symbol, segment, side, quantity: qty });
        toast(`${side} order executed at ₹${formatMoney(res.executed_price)}`, "success");
        modal.classList.remove("active");
        await refreshWalletPill();
        if (state.activeTab === "portfolio") loadPortfolio();
      } catch (e) {
        toast(e.message, "error");
      }
    });
  }

  render();
  modal.classList.add("active");
}

/* ---------------- F&O TAB ---------------- */
async function loadFno() {
  try {
    const idxData = await NoddleAPI.fnoIndices();
    const row = document.getElementById("fno-index-row");
    row.innerHTML = idxData.indices.map(i => `
      <div class="index-chip ${i.symbol === state.fnoActiveIndex ? "active" : ""}" data-symbol="${i.symbol}">
        <div class="sym">${i.symbol}</div>
        <div class="val" style="color:${i.pct_change >= 0 ? "var(--green)" : "var(--red)"}">
          ${formatMoney(i.ltp)} (${i.pct_change >= 0 ? "+" : ""}${i.pct_change}%)
        </div>
      </div>
    `).join("");
    row.querySelectorAll(".index-chip").forEach(chip => {
      chip.addEventListener("click", () => { state.fnoActiveIndex = chip.dataset.symbol; loadFno(); });
    });
    await loadFnoChain(state.fnoActiveIndex);
  } catch (e) {
    toast(e.message, "error");
  }
}

async function loadFnoChain(symbol) {
  const listEl = document.getElementById("fno-chain-list");
  listEl.innerHTML = `<p class="muted" style="padding:16px;text-align:center;">Loading chain…</p>`;
  try {
    const chain = await NoddleAPI.fnoChain(symbol);
    listEl.innerHTML = `
      <p class="muted" style="padding:8px 14px 0;">Spot ₹${formatMoney(chain.spot)} · Expiry ${chain.expiry} · Simulated chain</p>
    ` + chain.strikes.map(s => `
      <div class="chain-row ${s.strike === chain.atm_strike ? "atm" : ""}" data-strike="${s.strike}" data-ce="${s.ce_ltp}" data-pe="${s.pe_ltp}" data-symbol="${symbol}">
        <span class="ce">₹${s.ce_ltp}</span>
        <span class="strike">${s.strike}</span>
        <span class="pe">₹${s.pe_ltp}</span>
      </div>
    `).join("");
    listEl.querySelectorAll(".chain-row").forEach(row => {
      row.addEventListener("click", () => {
        const fakeQuote = {
          symbol: `${row.dataset.symbol} ${row.dataset.strike} CE`,
          ltp: parseFloat(row.dataset.ce),
        };
        openTradeModal(fakeQuote, "fno");
      });
    });
  } catch (e) {
    listEl.innerHTML = `<p class="muted" style="padding:16px;text-align:center;">${e.message}</p>`;
  }
}

/* ---------------- PORTFOLIO TAB ---------------- */
async function loadPortfolio() {
  const summaryEl = document.getElementById("portfolio-summary");
  const holdingsEl = document.getElementById("holdings-list");
  const ordersEl = document.getElementById("orders-list");
  try {
    const data = await NoddleAPI.portfolio();
    const s = data.summary;
    const up = s.pnl >= 0;
    summaryEl.innerHTML = `
      <div class="ps-row"><span>Invested</span><b>₹${formatMoney(s.invested)}</b></div>
      <div class="ps-row"><span>Current Value</span><b>₹${formatMoney(s.current_value)}</b></div>
      <div class="ps-pnl ${up ? "up" : "down"}">${up ? "+" : ""}₹${formatMoney(Math.abs(s.pnl))} (${up ? "+" : ""}${s.pnl_pct}%)</div>
      <div class="ps-row"><span>Available Balance</span><b>₹${formatMoney(s.wallet_balance)}</b></div>
    `;
    holdingsEl.innerHTML = data.holdings.length ? data.holdings.map(h => {
      const hup = h.pnl >= 0;
      return `
        <div class="holding-row" data-symbol="${h.symbol}">
          <div class="hr-left"><b>${h.symbol}</b><span>${h.quantity} qty · avg ₹${formatMoney(h.avg_price)}</span></div>
          <div class="hr-right"><b>₹${formatMoney(h.current_value)}</b><span class="${hup ? "up" : "down"}">${hup ? "+" : ""}₹${formatMoney(Math.abs(h.pnl))} (${h.pnl_pct}%)</span></div>
        </div>
      `;
    }).join("") : `<div class="empty-note">No holdings yet — swipe right or trade from F&amp;O to get started.</div>`;

    holdingsEl.querySelectorAll(".holding-row").forEach(row => {
      row.addEventListener("click", () => openStockModal(row.dataset.symbol));
    });

    const orders = await NoddleAPI.orderHistory();
    ordersEl.innerHTML = orders.orders.length ? orders.orders.slice(0, 20).map(o => `
      <div class="order-row">
        <div class="hr-left">
          <b><span class="side-badge ${o.side}">${o.side}</span>${o.symbol}</b>
          <span>${new Date(o.created_at).toLocaleString()}</span>
        </div>
        <div class="hr-right"><b>₹${formatMoney(o.price)}</b><span class="muted">${o.quantity} qty</span></div>
      </div>
    `).join("") : `<div class="empty-note">No orders placed yet.</div>`;
  } catch (e) {
    toast(e.message, "error");
  }
}

/* ---------------- ACCOUNT TAB ---------------- */
async function loadAccount() {
  try {
    const acc = await NoddleAPI.account();
    state.account = acc;
    document.getElementById("acc-name").textContent = acc.full_name;
    document.getElementById("acc-balance").textContent = `₹${formatMoney(acc.wallet_balance)}`;

    const badge = document.getElementById("acc-kyc-badge");
    badge.textContent = `KYC: ${acc.kyc_status.replace("_", " ")}`;
    badge.className = "kyc-badge " + (acc.kyc_status === "verified" ? "verified" : acc.kyc_status === "pending" ? "pending" : "");

    renderKycSection(acc);
    renderBankSection(acc);
  } catch (e) {
    toast(e.message, "error");
  }
}

function renderKycSection(acc) {
  const wrap = document.getElementById("kyc-form-wrap");
  if (acc.kyc_status === "verified") {
    wrap.innerHTML = `
      <div class="kyc-status-row">✅ Verified · PAN ${acc.pan_number}</div>
      <p class="muted" style="margin-top:8px;">Simulated verification for this demo build — see README for wiring a real KRA/Digilocker provider.</p>
    `;
    return;
  }
  wrap.innerHTML = `
    <div class="field"><label>Full legal name</label><input id="kyc-name" placeholder="As per PAN" /></div>
    <div class="field"><label>PAN number</label><input id="kyc-pan" placeholder="ABCDE1234F" maxlength="10" style="text-transform:uppercase;" /></div>
    <div class="field"><label>Aadhaar — last 4 digits</label><input id="kyc-aadhaar" placeholder="1234" maxlength="4" /></div>
    <div class="field"><label>Date of birth</label><input id="kyc-dob" type="date" /></div>
    <button class="btn-solid full" id="kyc-submit">Verify KYC</button>
    <p class="muted" style="margin-top:8px;">Simulated instant verification for this demo build.</p>
  `;
  document.getElementById("kyc-submit").addEventListener("click", async () => {
    try {
      await NoddleAPI.submitKyc({
        full_name: document.getElementById("kyc-name").value,
        pan_number: document.getElementById("kyc-pan").value,
        aadhaar_last4: document.getElementById("kyc-aadhaar").value,
        dob: document.getElementById("kyc-dob").value,
      });
      toast("KYC verified ✅", "success");
      loadAccount();
    } catch (e) {
      toast(e.message, "error");
    }
  });
}

function renderBankSection(acc) {
  const wrap = document.getElementById("bank-form-wrap");
  if (acc.bank_verified) {
    wrap.innerHTML = `
      <div class="kyc-status-row">✅ ${acc.bank_name} · A/C ${acc.bank_account_number} · IFSC ${acc.bank_ifsc}</div>
    `;
    return;
  }
  wrap.innerHTML = `
    <div class="field"><label>Bank name</label><input id="bank-name" placeholder="e.g. HDFC Bank" /></div>
    <div class="field"><label>Account number</label><input id="bank-acc" placeholder="Account number" /></div>
    <div class="field"><label>IFSC code</label><input id="bank-ifsc" placeholder="HDFC0001234" style="text-transform:uppercase;" /></div>
    <button class="btn-solid full" id="bank-submit">Link Bank Account</button>
  `;
  document.getElementById("bank-submit").addEventListener("click", async () => {
    try {
      await NoddleAPI.linkBank({
        bank_name: document.getElementById("bank-name").value,
        bank_account_number: document.getElementById("bank-acc").value,
        bank_ifsc: document.getElementById("bank-ifsc").value,
      });
      toast("Bank account linked ✅", "success");
      loadAccount();
    } catch (e) {
      toast(e.message, "error");
    }
  });
}

document.getElementById("btn-add-funds").addEventListener("click", () => fundsPrompt("deposit"));
document.getElementById("btn-withdraw").addEventListener("click", () => fundsPrompt("withdraw"));
document.getElementById("wallet-pill").addEventListener("click", () => switchTab("account"));

function fundsPrompt(kind) {
  const modal = document.getElementById("trade-modal");
  const body = document.getElementById("trade-body");
  body.innerHTML = `
    <div class="modal-title-row"><h2>${kind === "deposit" ? "Add Funds" : "Withdraw Funds"}</h2></div>
    <div class="field"><label>Amount (₹)</label><input type="number" id="funds-amt" min="1" placeholder="10000" /></div>
    <div class="modal-actions">
      <button class="btn-outline" id="funds-cancel">Cancel</button>
      <button class="btn-solid" id="funds-confirm">${kind === "deposit" ? "Add" : "Withdraw"}</button>
    </div>
  `;
  modal.classList.add("active");
  document.getElementById("funds-cancel").addEventListener("click", () => modal.classList.remove("active"));
  document.getElementById("funds-confirm").addEventListener("click", async () => {
    const amt = parseFloat(document.getElementById("funds-amt").value);
    if (!amt || amt <= 0) { toast("Enter a valid amount", "error"); return; }
    try {
      const fn = kind === "deposit" ? NoddleAPI.deposit(amt) : NoddleAPI.withdraw(amt);
      await fn;
      toast(kind === "deposit" ? "Funds added ✅" : "Withdrawal successful ✅", "success");
      modal.classList.remove("active");
      refreshWalletPill();
      loadAccount();
    } catch (e) {
      toast(e.message, "error");
    }
  });
}

document.getElementById("btn-logout").addEventListener("click", lockApp);

/* ---------------- HELPERS ---------------- */
function formatMoney(v, compact = false) {
  if (v === undefined || v === null) return "--";
  if (compact && Math.abs(v) >= 100000) return (v / 100000).toFixed(1) + "L";
  return Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 });
}
function formatVolume(v) {
  if (v >= 10000000) return (v / 10000000).toFixed(1) + "Cr";
  if (v >= 100000) return (v / 100000).toFixed(1) + "L";
  if (v >= 1000) return (v / 1000).toFixed(1) + "K";
  return v;
}
function hashCode(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) { hash = (hash << 5) - hash + str.charCodeAt(i); hash |= 0; }
  return hash;
}
function mulberry32(seed) {
  let a = seed;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* ---------------- AUTO-LOGIN IF TOKEN VALID ---------------- */
(async function init() {
  if (NoddleAPI.token) {
    try {
      await NoddleAPI.account();
      unlockApp();
      return;
    } catch (e) {
      NoddleAPI.setToken(null);
    }
  }
  renderPinDots();
})();
