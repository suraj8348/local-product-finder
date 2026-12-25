// Local Product Finder frontend (plain JS)

const state = {
  requests: [],
  shops: [],
  selectedRequestId: null,
  sortBy: "price",
};

const qs = (sel) => document.querySelector(sel);

function esc(val) {
  return String(val ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function toast(msg, kind = "ok") {
  const el = qs("#toast");
  el.textContent = msg;
  el.className = `toast ${kind}`;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 3800);
}

async function callApi(url, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const res = await fetch(url, { ...options, headers });
  let data = null;
  try { data = await res.json(); } catch (_) { data = null; }
  return { ok: res.ok, status: res.status, data };
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${name}`));
}

async function loadAll() {
  const [sumRes, reqRes, shopRes, respRes, unmetRes] = await Promise.all([
    callApi("/api/analytics/summary"),
    callApi("/api/requests"),
    callApi("/api/shops"),
    callApi("/api/analytics/response-times"),
    callApi("/api/analytics/unmet-demand"),
  ]);

  if (sumRes.ok) {
    qs("#statRequests").textContent = sumRes.data.total_requests;
    qs("#statShops").textContent = sumRes.data.total_shops;
    qs("#statAvgResp").textContent = `${sumRes.data.avg_response_minutes}m`;
    qs("#statFresh").textContent = sumRes.data.fresh_in_stock_offers;
    qs("#statUnmet").textContent = sumRes.data.unmet_product_groups;
  }
  if (reqRes.ok) {
    state.requests = reqRes.data;
    if (!state.requests.some((r) => r.id === state.selectedRequestId)) {
      const best = [...state.requests].sort((a, b) => b.in_stock_count - a.in_stock_count)[0];
      state.selectedRequestId = best ? best.id : null;
    }
  }
  if (shopRes.ok) state.shops = shopRes.data;

  renderRequests(state.requests);
  renderShopControls();
  if (respRes.ok) renderResponseChart(respRes.data);
  if (unmetRes.ok) renderUnmetChart(unmetRes.data);
  if (state.selectedRequestId) await loadRequestDetail(state.selectedRequestId);
}

function renderRequests(rows) {
  const box = qs("#requestsList");
  if (!rows.length) {
    box.innerHTML = `<div class="empty">No matching product requests.</div>`;
    return;
  }

  box.innerHTML = rows.map((r) => {
    const active = r.id === state.selectedRequestId ? "active" : "";
    const isUnmet = r.in_stock_count === 0;
    const statusBadge = isUnmet
      ? `<span class="badge badge-unmet">No stock offers</span>`
      : `<span class="badge badge-answered">${r.in_stock_count} in stock &middot; from &#8377;${r.lowest_price}</span>`;
    const freshBadge = r.best_freshness
      ? `<span class="badge badge-${r.best_freshness.toLowerCase()}">${r.best_freshness}</span>`
      : "";
    return `
      <div class="req-card ${active} ${isUnmet ? "unmet" : ""}" data-id="${r.id}">
        ${r.photo_url ? `<img class="req-thumb" src="${esc(r.photo_url)}" alt="" />` : ""}
        <div class="req-body">
          <div class="req-title">${esc(r.product_name)}</div>
          <div class="req-meta">${esc(r.category)} &middot; ${esc(r.area_name)} &middot; ${r.nearby_shops_count} shops in ${r.radius_km} km</div>
          <div class="req-tags">${statusBadge}${freshBadge}</div>
        </div>
      </div>
    `;
  }).join("");

  box.querySelectorAll(".req-card").forEach((card) => {
    card.addEventListener("click", async () => {
      state.selectedRequestId = Number(card.dataset.id);
      renderRequests(rows);
      await loadRequestDetail(state.selectedRequestId);
    });
  });
}

async function loadRequestDetail(reqId) {
  const pane = qs("#detailPane");
  const res = await callApi(`/api/requests/${reqId}?sort_by=${state.sortBy}`);
  if (!res.ok) {
    pane.innerHTML = `<div class="empty">Could not load request details.</div>`;
    return;
  }
  const r = res.data;

  const mapSvg = buildNearbyMap(r);
  const offersHtml = r.offers.length
    ? r.offers.map((o) => `
        <div class="offer-card">
          <div class="offer-top">
            <div>
              <strong>${esc(o.shop_name)}</strong>
              ${o.in_stock
                ? `<span class="badge badge-${o.freshness.toLowerCase()}">${o.freshness} &middot; confirmed ${esc(o.confirmed_human)}</span>`
                : `<span class="badge badge-out">Out of Stock</span>`}
            </div>
            <div class="price-tag">${o.in_stock ? `&#8377;${o.price.toLocaleString()}` : "—"}</div>
          </div>
          <div class="offer-meta">
            <span>${o.distance_km} km away</span>
            <span>Replied in ${o.response_minutes}m</span>
            ${o.in_stock ? `<span>Qty: ${o.stock_quantity}</span>` : ""}
            <span>${esc(o.shop_address)}</span>
          </div>
          ${o.note ? `<div class="muted" style="margin-bottom:7px;">${esc(o.note)}</div>` : ""}
          ${o.in_stock ? `
            <button class="btn btn-success btn-sm btn-confirm-stock" data-offer="${o.id}" type="button">
              Confirm Still In Stock (Demo Key)
            </button>
          ` : ""}
        </div>
      `).join("")
    : `<div class="empty">No store offers yet for this request. Switch to <strong>Shop Portal</strong> to reply!</div>`;

  pane.innerHTML = `
    <div class="detail-head">
      <div>
        <h3 style="margin:0;">#${r.id} ${esc(r.product_name)}</h3>
        <p class="muted">${esc(r.category)}${r.brand ? " · " + esc(r.brand) : ""} · Asked by ${esc(r.shopper_name)} in ${esc(r.area_name)}</p>
        ${r.notes ? `<p style="margin:6px 0 0;font-size:0.83rem;">${esc(r.notes)}</p>` : ""}
      </div>
      ${r.photo_url ? `<img class="detail-photo" src="${esc(r.photo_url)}" alt="${esc(r.product_name)}" />` : ""}
    </div>
    <div class="sort-row">
      <span>Sort offers:</span>
      <select id="sortOffersSelect">
        <option value="price" ${state.sortBy === "price" ? "selected" : ""}>Lowest Price</option>
        <option value="distance" ${state.sortBy === "distance" ? "selected" : ""}>Nearest Store</option>
        <option value="freshness" ${state.sortBy === "freshness" ? "selected" : ""}>Most Recently Confirmed</option>
      </select>
    </div>
    ${offersHtml}
    ${mapSvg}
  `;

  qs("#sortOffersSelect").addEventListener("change", async (e) => {
    state.sortBy = e.target.value;
    await loadRequestDetail(reqId);
  });

  pane.querySelectorAll(".btn-confirm-stock").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const cf = await callApi(`/api/offers/${btn.dataset.offer}/confirm-stock`, {
        method: "POST",
        headers: { "X-Shop-Key": "demo-shop-key" },
      });
      if (cf.ok) {
        toast(`Stock re-confirmed for ${cf.data.shop_name} (FRESH)!`);
        await loadAll();
      } else {
        toast(`${cf.status}: ${cf.data?.detail || "Could not confirm"}`, "err");
      }
    });
  });
}

function buildNearbyMap(req) {
  const shops = req.nearby_shops || [];
  const pts = [{ lat: req.latitude, lng: req.longitude }].concat(
    shops.map((s) => ({ lat: s.latitude, lng: s.longitude }))
  );
  const minLat = Math.min(...pts.map((p) => p.lat));
  const maxLat = Math.max(...pts.map((p) => p.lat));
  const minLng = Math.min(...pts.map((p) => p.lng));
  const maxLng = Math.max(...pts.map((p) => p.lng));
  const latSpan = Math.max(0.005, maxLat - minLat);
  const lngSpan = Math.max(0.005, maxLng - minLng);

  const W = 560, H = 195, pad = 34;
  const proj = (lat, lng) => ({
    x: pad + ((lng - minLng) / lngSpan) * (W - pad * 2),
    y: H - pad - ((lat - minLat) / latSpan) * (H - pad * 2),
  });

  const me = proj(req.latitude, req.longitude);
  const shopEls = shops.map((s) => {
    const p = proj(s.latitude, s.longitude);
    const hasOffer = req.offers.some((o) => o.shop_id === s.id && o.in_stock);
    const color = hasOffer ? "#16a34a" : "#64748b";
    return `
      <line x1="${me.x.toFixed(1)}" y1="${me.y.toFixed(1)}" x2="${p.x.toFixed(1)}" y2="${p.y.toFixed(1)}"
            stroke="${hasOffer ? "#86efac" : "#cbd5e1"}" stroke-width="1.5" stroke-dasharray="4,3" />
      <g transform="translate(${p.x.toFixed(1)}, ${p.y.toFixed(1)})">
        <circle r="6" fill="${color}" stroke="#fff" stroke-width="1.8" />
        <text y="-10" text-anchor="middle" font-size="9.5" font-weight="600" fill="#1e293b">${esc(s.name.split(" ")[0])} (${s.distance_km}km)</text>
      </g>
    `;
  }).join("");

  return `
    <svg class="mini-map" viewBox="0 0 ${W} ${H}" aria-label="Nearby shops map">
      ${shopEls}
      <g transform="translate(${me.x.toFixed(1)}, ${me.y.toFixed(1)})">
        <circle r="8" fill="#4f46e5" stroke="#fff" stroke-width="2" />
        <text y="19" text-anchor="middle" font-size="10" font-weight="700" fill="#3730a3">Shopper</text>
      </g>
    </svg>
  `;
}

function renderShopControls() {
  qs("#offerShopSelect").innerHTML = state.shops
    .map((s) => `<option value="${s.id}">${esc(s.name)} (${esc(s.category)})</option>`)
    .join("");
  qs("#offerRequestSelect").innerHTML = state.requests
    .map((r) => `<option value="${r.id}">#${r.id} ${esc(r.product_name)} (${esc(r.area_name)})</option>`)
    .join("");
  qs("#shopsList").innerHTML = state.shops
    .map((s) => `
      <div class="shop-item">
        <strong>${esc(s.name)}</strong> &middot; <span class="muted">${esc(s.category)}</span><br/>
        <span class="muted">${esc(s.address)} &middot; ${esc(s.phone)}</span>
      </div>
    `).join("");
}

function renderResponseChart(rows) {
  const el = qs("#responseChart");
  const active = rows.filter((r) => r.avg_response_minutes !== null);
  if (!active.length) {
    el.innerHTML = `<div class="empty">No shop responses recorded yet.</div>`;
    return;
  }
  const maxVal = Math.max(...active.map((r) => r.avg_response_minutes), 10);
  el.innerHTML = active.map((r) => `
    <div class="bar-row">
      <div class="bar-label">
        <strong>${esc(r.shop_name)}</strong>
        <span>${r.avg_response_minutes} min avg (${r.total_offers} offers, ${r.fresh_confirmation_pct}% fresh)</span>
      </div>
      <div class="bar-track">
        <div class="bar-fill" style="width:${Math.max(8, (r.avg_response_minutes / maxVal) * 100)}%"></div>
      </div>
    </div>
  `).join("");
}

function renderUnmetChart(rows) {
  const el = qs("#unmetChart");
  if (!rows.length) {
    el.innerHTML = `<div class="empty">Every requested product currently has local stock!</div>`;
    return;
  }
  const maxCount = Math.max(...rows.map((r) => r.request_count), 1);
  el.innerHTML = rows.map((r) => `
    <div class="bar-row">
      <div class="bar-label">
        <strong>${esc(r.product_name)}</strong>
        <span>${r.request_count} request(s) across ${r.area_spread} area(s)</span>
      </div>
      <div class="bar-track">
        <div class="bar-fill amber" style="width:${Math.max(12, (r.request_count / maxCount) * 100)}%"></div>
      </div>
    </div>
  `).join("");
}

function wireEvents() {
  qs("#btnRefresh").addEventListener("click", loadAll);
  qs("#btnResetDemo").addEventListener("click", async () => {
    const res = await callApi("/api/demo/reset", { method: "POST" });
    if (res.ok) {
      toast("Demo data reloaded.");
      await loadAll();
    } else {
      toast("Reset disabled or failed.", "err");
    }
  });

  document.querySelectorAll(".tab").forEach((t) => {
    t.addEventListener("click", () => switchTab(t.dataset.tab));
  });

  // Clickable top summary cards
  qs("#cardRequests").addEventListener("click", () => {
    qs("#chkUnmetOnly").checked = false;
    switchTab("explore");
    renderRequests(state.requests);
  });
  qs("#cardShops").addEventListener("click", () => switchTab("shop"));
  qs("#cardAvgResp").addEventListener("click", () => switchTab("analytics"));
  qs("#cardFresh").addEventListener("click", () => {
    state.sortBy = "freshness";
    switchTab("explore");
    if (state.selectedRequestId) loadRequestDetail(state.selectedRequestId);
  });
  qs("#cardUnmet").addEventListener("click", () => {
    switchTab("analytics");
    qs("#unmetChart").scrollIntoView({ behavior: "smooth", block: "center" });
  });

  qs("#btnApplyFilter").addEventListener("click", async () => {
    const params = new URLSearchParams();
    if (qs("#searchInput").value.trim()) params.set("q", qs("#searchInput").value.trim());
    if (qs("#chkUnmetOnly").checked) params.set("unmet_only", "true");
    const res = await callApi(`/api/requests?${params.toString()}`);
    if (res.ok) renderRequests(res.data);
  });

  qs("#presetArea").addEventListener("change", (e) => {
    if (!e.target.value) return;
    const [area, lat, lng] = e.target.value.split("|");
    qs("#areaName").value = area;
    qs("#reqLat").value = lat;
    qs("#reqLng").value = lng;
  });

  qs("#requestForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const photoFile = qs("#reqPhoto").files[0] || null;
    fd.delete("photo");
    const payload = Object.fromEntries(fd.entries());
    payload.latitude = Number(payload.latitude);
    payload.longitude = Number(payload.longitude);
    payload.radius_km = Number(payload.radius_km);

    const res = await callApi("/api/requests", { method: "POST", body: JSON.stringify(payload) });
    if (res.ok) {
      let photoWarning = "";
      if (photoFile) {
        const up = new FormData();
        up.append("photo", photoFile);
        const upRes = await fetch(`/api/requests/${res.data.id}/photo`, { method: "POST", body: up });
        if (!upRes.ok) {
          photoWarning = " (photo skipped — use JPG/PNG/WEBP under 5 MB)";
        }
      }
      e.target.reset();
      state.selectedRequestId = res.data.id;
      toast(
        `Request #${res.data.id} sent to ${res.data.nearby_shops_count} nearby store(s)!${photoWarning}`,
        photoWarning ? "err" : "ok"
      );
      switchTab("explore");
      await loadAll();
    } else {
      toast(`${res.status}: ${res.data?.detail || "Could not create request"}`, "err");
    }
  });

  qs("#offerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const reqId = Number(qs("#offerRequestSelect").value);
    const key = qs("#offerShopKey").value.trim();
    const res = await callApi(`/api/requests/${reqId}/offers`, {
      method: "POST",
      headers: { "X-Shop-Key": key },
      body: JSON.stringify({
        shop_id: Number(qs("#offerShopSelect").value),
        price: Number(qs("#offerPrice").value),
        stock_quantity: Number(qs("#offerQty").value),
        in_stock: qs("#offerInStock").checked,
        note: qs("#offerNote").value.trim(),
      }),
    });
    if (res.ok) {
      state.selectedRequestId = reqId;
      toast(`Offer saved for ${res.data.shop_name} (replied in ${res.data.response_minutes}m).`);
      switchTab("explore");
      await loadAll();
    } else {
      toast(`${res.status}: ${res.data?.detail || "Could not post offer"}`, "err");
    }
  });
}

function handleHash() {
  const tab = window.location.hash.replace(/^#/, "");
  if (["explore", "request", "shop", "analytics"].includes(tab)) {
    switchTab(tab);
  }
}

wireEvents();
loadAll().then(handleHash);
