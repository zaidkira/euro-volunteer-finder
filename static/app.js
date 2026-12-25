const state = {
  source: "all",
  q: "",
  country: "all",
  category: "all",
  eligibility: "all",
  sort: "hidden_gem",
  min_score: 0,
  saved_only: false,
};

const els = {
  syncBtn: document.getElementById("syncBtn"),
  exportBtn: document.getElementById("exportBtn"),
  lastSyncBadge: document.getElementById("lastSyncBadge"),
  statTotal: document.getElementById("statTotal"),
  statGems: document.getElementById("statGems"),
  statEligible: document.getElementById("statEligible"),
  statSaved: document.getElementById("statSaved"),
  statApplied: document.getElementById("statApplied"),
  searchInput: document.getElementById("searchInput"),
  countrySelect: document.getElementById("countrySelect"),
  categorySelect: document.getElementById("categorySelect"),
  eligibilitySelect: document.getElementById("eligibilitySelect"),
  sortSelect: document.getElementById("sortSelect"),
  minScoreRange: document.getElementById("minScoreRange"),
  minScoreLabel: document.getElementById("minScoreLabel"),
  savedOnlyCheck: document.getElementById("savedOnlyCheck"),
  resultsCount: document.getElementById("resultsCount"),
  cardsContainer: document.getElementById("cardsContainer"),
  toast: document.getElementById("toast"),
};

let toastTimer = null;
function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.hidden = true;
  }, 3200);
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function buildQueryParams() {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(state)) {
    p.set(k, String(v));
  }
  return p.toString();
}

function updateSelectOptions(selectEl, items, defaultLabel) {
  const current = selectEl.value;
  selectEl.innerHTML = `<option value="all">${defaultLabel}</option>` +
    items.map((x) => `<option value="${escapeHtml(x)}">${escapeHtml(x)}</option>`).join("");
  if (items.includes(current)) {
    selectEl.value = current;
  } else {
    selectEl.value = "all";
  }
}

function renderStats(stats) {
  els.statTotal.textContent = stats.total;
  els.statGems.textContent = stats.hidden_gems;
  els.statEligible.textContent = stats.eligible;
  els.statSaved.textContent = stats.saved;
  els.statApplied.textContent = stats.applied;
  if (stats.last_sync) {
    els.lastSyncBadge.textContent = `Auto-sync every 6h · Last: ${stats.last_sync.synced_at}`;
  } else {
    els.lastSyncBadge.textContent = "Auto-sync starting…";
  }
  updateSelectOptions(els.countrySelect, stats.countries || [], "All Countries");
  updateSelectOptions(els.categorySelect, stats.categories || [], "All Categories");
}

function scoreClass(score) {
  if (score >= 70) return "score-high";
  if (score >= 50) return "score-mid";
  return "score-low";
}

function eligibilityPill(status) {
  if (status === "eligible") return `<span class="pill pill-green">✓ EU/EEA Eligible</span>`;
  if (status === "restricted") return `<span class="pill pill-rose">Check Country List</span>`;
  return `<span class="pill pill-amber">Verify Countries</span>`;
}

function sourcePill(source, label) {
  if (source === "esc_orgs") return `<span class="pill pill-accent">${escapeHtml(label)}</span>`;
  if (source === "salto_otlas") return `<span class="pill pill-amber">${escapeHtml(label)}</span>`;
  return `<span class="pill pill-muted">${escapeHtml(label)}</span>`;
}

function renderCards(items) {
  els.resultsCount.textContent = `Showing ${items.length} opportunit${items.length === 1 ? "y" : "ies"}`;
  if (!items.length) {
    els.cardsContainer.innerHTML = `
      <div class="empty-state">
        <h3>No opportunities match your filters</h3>
        <p>Try lowering the minimum Hidden Gem score, clearing the search box, or clicking <strong>Sync Live Now</strong>.</p>
      </div>`;
    return;
  }

  els.cardsContainer.innerHTML = items.map((item) => {
    const loc = [item.city, item.country].filter(Boolean).join(", ") || "Europe";
    const reasons = (item.score_reasons || "").split(" | ").filter(Boolean).slice(0, 3).join(" · ");
    const savedClass = item.is_saved ? "saved" : "";
    const savedLabel = item.is_saved ? "★ Saved" : "☆ Save";

    return `
      <article class="card" data-id="${item.id}">
        <div class="card-top">
          <div class="card-badges">
            ${sourcePill(item.source, item.source_label)}
            <span class="pill pill-green">Fully Funded</span>
            ${eligibilityPill(item.eligibility_status)}
          </div>
          <div class="score-badge ${scoreClass(item.hidden_gem_score)}" title="Hidden Gem Score">
            ${item.hidden_gem_score}
            <span>Gem</span>
          </div>
        </div>

        <h2 class="card-title">
          <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
        </h2>

        <div class="meta-grid">
          <div class="meta-item">📍 <strong>${escapeHtml(loc)}</strong></div>
          <div class="meta-item">🏷 <strong>${escapeHtml(item.category)}</strong></div>
          <div class="meta-item">📅 ${escapeHtml(item.dates || "Check call")}</div>
          <div class="meta-item">⏳ <strong>${escapeHtml(item.deadline || "Rolling")}</strong></div>
        </div>

        <p class="card-desc">${escapeHtml(item.description)}</p>

        ${reasons ? `<div class="reasons-box"><strong>Why it's a hidden gem:</strong> ${escapeHtml(reasons)}</div>` : ""}

        <div class="card-footer">
          <div class="footer-left">
            <button class="btn btn-secondary btn-sm save-btn ${savedClass}" data-action="save" type="button">${savedLabel}</button>
            <select class="status-select" data-action="status" aria-label="Application status">
              <option value="none" ${item.application_status === "none" ? "selected" : ""}>Not applied</option>
              <option value="interested" ${item.application_status === "interested" ? "selected" : ""}>Interested</option>
              <option value="applied" ${item.application_status === "applied" ? "selected" : ""}>Applied</option>
              <option value="accepted" ${item.application_status === "accepted" ? "selected" : ""}>Accepted</option>
            </select>
            <button class="btn btn-secondary btn-sm" data-action="toggle-notes" type="button">Notes</button>
          </div>
          <a class="btn btn-primary btn-sm" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">Apply / View →</a>
        </div>

        <div class="notes-panel" hidden>
          <textarea class="notes-textarea" rows="2" placeholder="Write follow-up notes, contact email, or motivation ideas…">${escapeHtml(item.notes || "")}</textarea>
          <button class="btn btn-secondary btn-sm" data-action="save-notes" type="button">Save Notes</button>
        </div>
      </article>
    `;
  }).join("");
}

async function loadStats() {
  const res = await fetch("/api/stats");
  const stats = await res.json();
  renderStats(stats);
}

async function loadOpportunities() {
  const res = await fetch(`/api/opportunities?${buildQueryParams()}`);
  const data = await res.json();
  renderCards(data.items || []);
}

async function patchOpportunity(id, payload) {
  const res = await fetch(`/api/opportunities/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (data.ok) {
    renderStats(data.stats);
  }
  return data;
}

els.cardsContainer.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const card = btn.closest(".card");
  const id = Number(card.dataset.id);
  const action = btn.dataset.action;

  if (action === "save") {
    const nextSaved = !btn.classList.contains("saved");
    const data = await patchOpportunity(id, { is_saved: nextSaved });
    if (data.ok) {
      btn.classList.toggle("saved", nextSaved);
      btn.textContent = nextSaved ? "★ Saved" : "☆ Save";
      showToast(nextSaved ? "Saved to favorites" : "Removed from favorites");
      if (state.saved_only) loadOpportunities();
    }
  } else if (action === "toggle-notes") {
    const panel = card.querySelector(".notes-panel");
    panel.hidden = !panel.hidden;
  } else if (action === "save-notes") {
    const text = card.querySelector(".notes-textarea").value;
    const data = await patchOpportunity(id, { notes: text });
    if (data.ok) showToast("Notes saved");
  }
});

els.cardsContainer.addEventListener("change", async (e) => {
  const sel = e.target.closest("select[data-action='status']");
  if (!sel) return;
  const card = sel.closest(".card");
  const id = Number(card.dataset.id);
  const data = await patchOpportunity(id, { application_status: sel.value });
  if (data.ok) showToast(`Status updated to: ${sel.value}`);
});

document.querySelectorAll(".source-tabs .tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".source-tabs .tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.source = tab.dataset.source;
    loadOpportunities();
  });
});

let searchDebounce = null;
els.searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(() => {
    state.q = els.searchInput.value.trim();
    loadOpportunities();
  }, 220);
});

els.countrySelect.addEventListener("change", () => {
  state.country = els.countrySelect.value;
  loadOpportunities();
});
els.categorySelect.addEventListener("change", () => {
  state.category = els.categorySelect.value;
  loadOpportunities();
});
els.eligibilitySelect.addEventListener("change", () => {
  state.eligibility = els.eligibilitySelect.value;
  loadOpportunities();
});
els.sortSelect.addEventListener("change", () => {
  state.sort = els.sortSelect.value;
  loadOpportunities();
});
els.minScoreRange.addEventListener("input", () => {
  els.minScoreLabel.textContent = els.minScoreRange.value;
  state.min_score = Number(els.minScoreRange.value);
  loadOpportunities();
});
els.savedOnlyCheck.addEventListener("change", () => {
  state.saved_only = els.savedOnlyCheck.checked;
  loadOpportunities();
});

els.exportBtn.addEventListener("click", () => {
  window.location.href = `/api/export.csv?${buildQueryParams()}`;
});

els.syncBtn.addEventListener("click", async () => {
  els.syncBtn.disabled = true;
  const orig = els.syncBtn.innerHTML;
  els.syncBtn.innerHTML = "⟳ Syncing live portals…";
  try {
    const res = await fetch("/api/sync", { method: "POST" });
    const data = await res.json();
    if (data.ok) {
      renderStats(data.stats);
      await loadOpportunities();
      showToast(`Synced ${data.sync.total_unique} listings (${data.sync.new_added} new)!`);
    } else {
      showToast(`Sync failed: ${data.error}`);
    }
  } catch (err) {
    showToast(`Sync error: ${err.message}`);
  } finally {
    els.syncBtn.disabled = false;
    els.syncBtn.innerHTML = orig;
  }
});

(async function init() {
  await loadStats();
  await loadOpportunities();
})();
