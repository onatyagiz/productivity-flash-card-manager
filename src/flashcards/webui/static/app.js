/* Flashcards control panel — talks to /api/* on the same origin. */
(() => {
  "use strict";

  const state = {
    configPath: "",
    saved: null,
    dirty: false,
    busy: false,
    logFilter: "",
    reviewFilter: "",
    reviewCards: [],
    reviewSelectedId: null,
    reviewOldFront: "",
    reviewDrafts: null,
    approvedDecks: [],
    pollTimer: null,
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => [...document.querySelectorAll(sel)];

  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    let data = {};
    const text = await res.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { error: text };
      }
    }
    if (!res.ok) {
      const err = new Error(data.error || res.statusText || `HTTP ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function formConfig() {
    return {
      source_file: $("#src").value.trim(),
      anki_connect_url: $("#url").value.trim(),
      taxonomy_file: $("#tax").value.trim(),
      unknown_deck: $("#unk").value,
      unknown_category: $("#unkcat").value,
      logging: {
        level: $("#lvl").value,
        file: $("#lf").value.trim(),
      },
      llm: {
        keys_file: $("#llmkeys").value.trim(),
      },
    };
  }

  function fillForm(cfg) {
    $("#src").value = cfg.source_file || "";
    $("#url").value = cfg.anki_connect_url || "";
    $("#tax").value = cfg.taxonomy_file || "";
    $("#unk").value = cfg.unknown_deck || "error";
    $("#unkcat").value = cfg.unknown_category || "error";
    $("#lvl").value = (cfg.logging && cfg.logging.level) || "INFO";
    $("#lf").value = (cfg.logging && cfg.logging.file) || "";
    $("#llmkeys").value = (cfg.llm && cfg.llm.keys_file) || "";
    $("#runbar-path").textContent = cfg.source_file || "(no source file)";
    state.dirty = false;
    updateSaveButton();
  }

  function updateSaveButton() {
    const btn = $("#btn-save");
    if (state.dirty) {
      btn.disabled = false;
      btn.textContent = "Save";
    } else {
      btn.disabled = true;
      btn.textContent = "Saved";
    }
  }

  function markDirty() {
    state.dirty = true;
    updateSaveButton();
  }

  function showBanner(kind, title, detail) {
    const el = $("#status-banner");
    el.hidden = false;
    el.className = "banner" + (kind ? ` banner--${kind}` : "");
    $("#status-title").textContent = title;
    $("#status-detail").textContent = detail || "";
  }

  function setBusy(busy) {
    state.busy = busy;
    $$("[data-run]").forEach((btn) => {
      btn.disabled = busy;
    });
    document.body.classList.toggle("is-running", busy);
  }

  function switchTab(name) {
    $$(".tab").forEach((tab) => {
      const on = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(on));
      const panel = document.getElementById(tab.dataset.tab);
      if (panel) panel.hidden = !on;
    });
    if (name === "review") refreshReview();
  }

  async function loadConfig() {
    const data = await api("GET", "/api/config");
    state.configPath = data.path;
    state.saved = data.config;
    $("#config-path-label").textContent = `Config: ${data.path}`;
    fillForm(data.config);
    fillReviewModels(data.config.llm || {});
    await refreshLlmKeys();
    await refreshDecks();
    await refreshCategories();
    await refreshMigrate();
    await refreshReview();
    await refreshLogs();
  }

  async function saveConfig() {
    const body = formConfig();
    const data = await api("PUT", "/api/config", body);
    state.saved = data.config;
    fillForm(data.config);
    showBanner("ok", "Config saved", data.path);
  }

  async function refreshDecks() {
    const data = await api("GET", "/api/decks");
    const decks = data.decks || [];
    const proposed = data.proposed || [];
    state.approvedDecks = decks;
    $("#decks-count").textContent = String(decks.length);
    $("#decks-tab-count").textContent = String(decks.length + proposed.length);
    const list = $("#deck-list");
    list.innerHTML = "";
    if (!decks.length) {
      list.innerHTML = '<li class="field__hint">No approved decks yet.</li>';
    }
    for (const name of decks) {
      const li = document.createElement("li");
      li.className = "deck-item";
      li.innerHTML =
        `<span class="deck-item__name"></span>` +
        `<button class="btn btn--sm btn--danger" type="button">Remove</button>`;
      li.querySelector(".deck-item__name").textContent = name;
      li.querySelector("button").addEventListener("click", () => removeDeck(name));
      list.appendChild(li);
    }
    renderProposed(proposed);
  }

  function renderProposed(proposed) {
    const card = $("#proposed-card");
    const list = $("#proposed-list");
    $("#proposed-count").textContent = String(proposed.length);
    card.hidden = !proposed.length;
    list.innerHTML = "";
    for (const p of proposed) {
      const li = document.createElement("li");
      li.className = "deck-item";
      li.innerHTML =
        `<span class="deck-item__name"></span>` +
        `<span class="badge"></span>` +
        `<button class="btn btn--sm btn--primary" type="button">Promote</button>` +
        `<button class="btn btn--sm btn--danger" type="button">Reject</button>`;
      li.querySelector(".deck-item__name").textContent =
        `${p.name} — proposed by ${p.by} on ${p.added}`;
      li.querySelector(".badge").textContent = `${p.held} card(s) held`;
      const [promoteBtn, rejectBtn] = li.querySelectorAll("button");
      promoteBtn.addEventListener("click", async () => {
        try {
          await api("POST", "/api/decks", { name: p.name });
          await refreshDecks();
          showBanner("ok", "Deck promoted", `${p.name} — held cards sync on the next run`);
        } catch (e) {
          showBanner("err", "Could not promote deck", e.message);
        }
      });
      rejectBtn.addEventListener("click", async () => {
        if (!confirm(`Reject proposed deck "${p.name}"? Cards using it stay held until you rename their Deck line.`)) return;
        try {
          await api("DELETE", `/api/decks/proposed/${encodeURIComponent(p.name)}`);
          await refreshDecks();
          showBanner("ok", "Deck rejected", p.name);
        } catch (e) {
          showBanner("err", "Could not reject deck", e.message);
        }
      });
      list.appendChild(li);
    }
  }

  async function refreshCategories() {
    const data = await api("GET", "/api/categories");
    const categories = data.categories || [];
    $("#categories-count").textContent = String(categories.length);
    const list = $("#category-list");
    list.innerHTML = "";
    if (!categories.length) {
      list.innerHTML = '<li class="field__hint">No categories yet.</li>';
      return;
    }
    for (const name of categories) {
      const li = document.createElement("li");
      li.className = "deck-item";
      li.innerHTML =
        `<span class="deck-item__name"></span>` +
        `<button class="btn btn--sm btn--danger" type="button">Remove</button>`;
      li.querySelector(".deck-item__name").textContent = name;
      li.querySelector("button").addEventListener("click", async () => {
        if (!confirm(`Remove category "${name}"?`)) return;
        try {
          await api("DELETE", `/api/categories/${encodeURIComponent(name)}`);
          await refreshCategories();
          showBanner("ok", "Category removed", name);
        } catch (e) {
          showBanner("err", "Could not remove category", e.message);
        }
      });
      list.appendChild(li);
    }
  }

  async function addDeck(name) {
    await api("POST", "/api/decks", { name });
    $("#deck-new").value = "";
    await refreshDecks();
    showBanner("ok", "Deck added", name);
  }

  async function removeDeck(name) {
    if (!confirm(`Remove deck "${name}" from the approved decks?`)) return;
    await api("DELETE", `/api/decks/${encodeURIComponent(name)}`);
    await refreshDecks();
    showBanner("ok", "Deck removed", name);
  }

  async function suggestDecks() {
    const box = $("#suggest-box");
    try {
      const data = await api("GET", "/api/decks/suggest");
      const suggestions = data.suggestions || [];
      box.hidden = false;
      if (!suggestions.length) {
        box.innerHTML = '<p class="field__hint">No unknown decks in pending cards.</p>';
        return;
      }
      box.innerHTML = "<p class=\"field__hint\">Used by pending cards but not in the taxonomy:</p>";
      const ul = document.createElement("ul");
      ul.className = "deck-list";
      for (const s of suggestions) {
        const li = document.createElement("li");
        li.className = "deck-item";
        const hint = s.near_match ? ` (looks like ${s.near_match})` : "";
        li.innerHTML =
          `<span class="deck-item__name"></span>` +
          `<span class="badge"></span>` +
          `<button class="btn btn--sm btn--primary" type="button">Add</button>`;
        li.querySelector(".deck-item__name").textContent = s.name + hint;
        li.querySelector(".badge").textContent = `${s.count} card(s)`;
        li.querySelector("button").addEventListener("click", async () => {
          await addDeck(s.name);
          await suggestDecks();
        });
        ul.appendChild(li);
      }
      box.appendChild(ul);
    } catch (e) {
      box.hidden = false;
      box.innerHTML = `<p class="field__hint">${escapeHtml(e.message)}</p>`;
    }
  }

  async function refreshMigrate() {
    const form = $("#mig-form");
    const down = $("#mig-anki-down");
    try {
      const data = await api("GET", "/api/migrate/decks");
      fillSelect($("#mig-from"), data.from || []);
      fillSelect($("#mig-to"), data.to || []);
      form.hidden = false;
      down.hidden = true;
    } catch (e) {
      // Anki unreachable: a dead form helps nobody — offer Start Anki instead.
      form.hidden = true;
      down.hidden = false;
      $("#mig-anki-down-msg").textContent = e.message;
    }
    migSyncButtons();
  }

  function fillSelect(sel, names) {
    const prev = sel.value;
    sel.innerHTML = "";
    for (const name of names) {
      const opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      sel.appendChild(opt);
    }
    if (names.includes(prev)) sel.value = prev;
  }

  function migSyncButtons() {
    const from = $("#mig-from").value;
    const to = $("#mig-to").value;
    $("#btn-mig-preview").disabled = !from || !to || from === to;
    // Any change invalidates a previous preview.
    $("#mig-plan").hidden = true;
  }

  async function migratePreview() {
    const body = { from: $("#mig-from").value, to: $("#mig-to").value };
    try {
      const plan = await api("POST", "/api/migrate/plan", body);
      const queues = Object.entries(plan.queue_counts || {})
        .map(([label, n]) => `${n} ${label}`)
        .join(", ");
      $("#mig-summary").textContent =
        `${plan.moves} Anki card(s) will move` +
        (queues ? ` (${queues})` : "") +
        `; ${plan.rewrites} Deck: line(s) will be rewritten` +
        (plan.pending ? ` (${plan.pending} pending)` : "") + ".";
      const warnings = [];
      if (plan.md_only) warnings.push(`${plan.md_only} imported card(s) have no Anki match`);
      if (plan.anki_only) warnings.push(`${plan.anki_only} Anki card(s) have no Markdown block`);
      if (plan.excluded_filtered) warnings.push(`${plan.excluded_filtered} card(s) skipped (parked in a filtered deck)`);
      $("#mig-warnings").textContent =
        warnings.length ? `⚠ ${warnings.join("; ")} — details in Logs.` : "";
      $("#btn-mig-apply").textContent = `Move ${plan.moves} card(s)`;
      $("#mig-plan").hidden = false;
    } catch (e) {
      $("#mig-plan").hidden = true;
      showBanner("err", "Preview failed", e.message);
    }
  }

  async function migrateApply() {
    const body = { from: $("#mig-from").value, to: $("#mig-to").value };
    const btn = $("#btn-mig-apply");
    btn.disabled = true;
    try {
      const data = await api("POST", "/api/migrate/apply", body);
      $("#mig-plan").hidden = true;
      showBanner("ok", "Cards moved",
        `${data.moved} card(s) → ${body.to}; ${data.rewritten} Deck: line(s) rewritten.`);
      await refreshDecks();
      await refreshMigrate();
      await refreshLogs();
    } catch (e) {
      showBanner("err", "Migration failed", e.message);
    } finally {
      btn.disabled = false;
    }
  }

  const CLASSIFY_FLAGS = { 1: "Split", 2: "Prereq", 3: "Rewrite" };

  function isUnclassified(card) {
    return card.flag !== 1 && card.flag !== 2 && card.flag !== 3;
  }

  async function refreshReview() {
    const form = $("#review-form");
    const down = $("#review-anki-down");
    try {
      const data = await api("GET", "/api/review/flags");
      state.reviewCards = data.cards || [];
      form.hidden = false;
      down.hidden = true;
      const count = data.count || 0;
      $("#review-count").textContent = String(count);
      $("#review-tab-count").textContent = String(count);
      updateReviewFilterLabels();
      renderReviewList();
    } catch (e) {
      form.hidden = true;
      down.hidden = false;
      $("#review-anki-down-msg").textContent = e.message;
      $("#review-tab-count").textContent = "0";
      $("#review-count").textContent = "0";
      state.reviewCards = [];
      state.reviewSelectedId = null;
      $("#review-editor").hidden = true;
      updateReviewFilterLabels();
      syncClassifyButtons();
    }
  }

  function updateReviewFilterLabels() {
    const counts = { all: state.reviewCards.length, 1: 0, 2: 0, 3: 0, unclass: 0 };
    for (const card of state.reviewCards) {
      if (card.flag === 1 || card.flag === 2 || card.flag === 3) {
        counts[card.flag] += 1;
      } else {
        counts.unclass += 1;
      }
    }
    const labels = { "": "All", 1: "Split", 2: "Prereq", 3: "Rewrite", unclass: "Unclass." };
    $$("#review-filters [data-review-filter]").forEach((btn) => {
      const key = btn.dataset.reviewFilter;
      const n = key === "" ? counts.all : key === "unclass" ? counts.unclass : counts[Number(key)];
      btn.textContent = `${labels[key] || key} ${n}`;
    });
  }

  function visibleReviewCards() {
    const filter = state.reviewFilter;
    if (!filter) return state.reviewCards;
    if (filter === "unclass") return state.reviewCards.filter(isUnclassified);
    return state.reviewCards.filter((c) => String(c.flag) === filter);
  }

  function renderReviewList() {
    const list = $("#review-list");
    list.innerHTML = "";
    const rows = visibleReviewCards();
    if (!rows.length) {
      const li = document.createElement("li");
      li.className = "field__hint";
      li.style.padding = "8px 12px";
      li.textContent = state.reviewFilter ? "None in this filter." : "No flagged cards.";
      list.appendChild(li);
      syncClassifyButtons();
      return;
    }
    for (const card of rows) {
      const li = document.createElement("li");
      li.className = "review-item";
      if (card.card_id === state.reviewSelectedId) li.classList.add("review-item--selected");
      li.innerHTML =
        `<span class="review-item__q"></span>` +
        `<span class="review-item__meta"></span>`;
      li.querySelector(".review-item__q").textContent = card.question;
      li.querySelector(".review-item__meta").textContent =
        `${card.deck} · ${card.queue_label}` +
        (card.in_markdown ? "" : " · Anki-only");
      li.addEventListener("click", () => selectReviewCard(card.card_id));
      list.appendChild(li);
    }
    syncClassifyButtons();
  }

  function syncClassifyButtons() {
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    $$("#review-classify [data-review-flag]").forEach((btn) => {
      btn.disabled = !card;
      const flag = Number(btn.dataset.reviewFlag);
      btn.setAttribute("aria-pressed", String(Boolean(card) && card.flag === flag));
    });
  }

  function selectReviewCard(cardId) {
    const card = state.reviewCards.find((c) => c.card_id === cardId);
    if (!card) return;
    state.reviewSelectedId = cardId;
    state.reviewOldFront = card.question;
    $("#review-q").value = card.question;
    $("#review-a").value = card.answer;
    $("#review-guidance").value = "";
    $("#review-editor").hidden = false;
    $("#review-editor-hint").textContent = card.in_markdown
      ? ""
      : "Anki-only — save writes Anki, not Markdown.";
    $("#review-propose-hint").hidden = true;
    cancelReviewDrafts();
    syncProposeButton(card);
    renderReviewList();
  }

  async function classifyReviewCard(flag) {
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    if (!card) return;
    try {
      await api("POST", "/api/review/classify", {
        card_id: card.card_id,
        flag,
      });
      card.flag = flag;
      card.flag_label = CLASSIFY_FLAGS[flag].toLowerCase();
      updateReviewFilterLabels();
      syncProposeButton(card);
      renderReviewList();
    } catch (e) {
      showBanner("err", "Could not classify card", e.message);
    }
  }

  function renderKeyStatus(payload) {
    for (const provider of ["anthropic", "openai", "gemini"]) {
      const info = (payload.keys || {})[provider] || {};
      const span = $(`#key-status-${provider}`);
      span.textContent = info.set ? `set (${info.hint})` : "not set";
    }
    $("#llmkeys-hint").textContent = payload.exists
      ? `Keys file: ${payload.path} (chmod 600). Real environment variables take precedence.`
      : `No file at ${payload.path} yet — Save keys creates it (chmod 600).`;
  }

  async function refreshLlmKeys() {
    try {
      renderKeyStatus(await api("GET", "/api/llm/keys"));
    } catch (e) {
      $("#llmkeys-hint").textContent = e.message;
    }
  }

  async function saveLlmKeys() {
    const btn = $("#btn-keys-save");
    btn.disabled = true;
    try {
      const payload = await api("POST", "/api/llm/keys", {
        keys: {
          anthropic: $("#key-anthropic").value.trim(),
          openai: $("#key-openai").value.trim(),
          gemini: $("#key-gemini").value.trim(),
        },
      });
      for (const id of ["key-anthropic", "key-openai", "key-gemini"]) {
        $(`#${id}`).value = "";
      }
      renderKeyStatus(payload);
      showBanner("ok", "LLM keys saved", payload.path);
    } catch (e) {
      showBanner("err", "Could not save keys", e.message);
    } finally {
      btn.disabled = false;
    }
  }

  async function testLlmConnection() {
    const btn = $("#btn-llm-test");
    const hint = $("#llm-test-hint");
    btn.disabled = true;
    btn.textContent = "Testing…";
    hint.hidden = true;
    try {
      const model = (state.saved && state.saved.llm && state.saved.llm.default) || "";
      const data = await api("POST", "/api/llm/ping", model ? { model } : {});
      hint.textContent = `${data.model} replied: ${JSON.stringify(data.reply)}`;
      hint.hidden = false;
    } catch (e) {
      hint.textContent = e.message;
      hint.hidden = false;
    } finally {
      btn.disabled = false;
      btn.textContent = "Test connection";
    }
  }

  function fillReviewModels(llm) {
    const sel = $("#review-model");
    sel.innerHTML = "";
    const models = llm.models && llm.models.length ? llm.models : [llm.default];
    for (const spec of models) {
      if (!spec) continue;
      const opt = document.createElement("option");
      opt.value = spec;
      opt.textContent = spec;
      if (spec === llm.default) opt.selected = true;
      sel.appendChild(opt);
    }
  }

  function reviewKindFor(card) {
    if (card.flag === 1) return "split";
    if (card.flag === 2) return "prereq";
    return "rewrite";
  }

  const PROPOSE_LABELS = {
    rewrite: "Propose rewrite",
    prereq: "Propose prereqs",
    split: "Propose split",
  };

  function syncProposeButton(card) {
    $("#btn-review-propose").textContent =
      PROPOSE_LABELS[card ? reviewKindFor(card) : "rewrite"];
  }

  async function proposeReview() {
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    if (!card) return;
    const kind = reviewKindFor(card);
    const btn = $("#btn-review-propose");
    const hint = $("#review-propose-hint");
    btn.disabled = true;
    btn.textContent = "Proposing…";
    hint.hidden = true;
    try {
      const proposal = await api("POST", "/api/review/propose", {
        kind,
        question: $("#review-q").value,
        answer: $("#review-a").value,
        guidance: $("#review-guidance").value,
        model: $("#review-model").value,
      });
      if (kind === "rewrite") {
        $("#review-q").value = proposal.question;
        $("#review-a").value = proposal.answer;
        hint.textContent = `Proposal from ${proposal.model} — edit freely, then Save rewrite.`;
        hint.hidden = false;
      } else {
        state.reviewDrafts = {
          kind,
          cards: proposal.cards.map((c) => ({
            question: c.question,
            answer: c.answer,
            category: card.category || "",
            deck: card.deck || "",
          })),
        };
        hint.textContent = `Drafts from ${proposal.model} — edit, then accept.`;
        hint.hidden = false;
        renderReviewDrafts();
      }
    } catch (e) {
      hint.textContent = e.message;
      hint.hidden = false;
    } finally {
      btn.disabled = false;
      syncProposeButton(card);
    }
  }

  function draftField(labelText, control) {
    const field = document.createElement("div");
    field.className = "field";
    const label = document.createElement("label");
    label.className = "field__label";
    label.textContent = labelText;
    field.appendChild(label);
    field.appendChild(control);
    return field;
  }

  function renderReviewDrafts() {
    const drafts = state.reviewDrafts;
    const panel = $("#review-drafts");
    if (!drafts) {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    $("#review-drafts-title").textContent = drafts.kind === "split"
      ? "Proposed split — replaces the original card"
      : "Proposed prerequisite cards — the original stays";
    $("#review-drafts-hint").textContent = drafts.kind === "split"
      ? "Accepting deletes the original note from Anki (after a confirm)."
      : "Accepted cards are added as pending and imported by the next sync.";

    const list = $("#review-drafts-list");
    list.innerHTML = "";
    drafts.cards.forEach((draft, idx) => {
      const li = document.createElement("li");
      li.className = "stack draft-item";

      const q = document.createElement("textarea");
      q.className = "input";
      q.rows = 2;
      q.value = draft.question;
      q.addEventListener("input", () => {
        draft.question = q.value;
        syncDraftAccept();
      });

      const a = document.createElement("textarea");
      a.className = "input";
      a.rows = 3;
      a.value = draft.answer;
      a.addEventListener("input", () => {
        draft.answer = a.value;
        syncDraftAccept();
      });

      const cat = document.createElement("input");
      cat.className = "input";
      cat.value = draft.category;
      cat.placeholder = "Category";
      cat.addEventListener("input", () => {
        draft.category = cat.value;
        syncDraftAccept();
      });

      const deck = document.createElement("select");
      deck.className = "select";
      const options = state.approvedDecks.includes(draft.deck) || !draft.deck
        ? state.approvedDecks
        : [draft.deck, ...state.approvedDecks];
      for (const name of options) {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        if (name === draft.deck) opt.selected = true;
        deck.appendChild(opt);
      }
      if (!draft.deck && state.approvedDecks.length) {
        draft.deck = state.approvedDecks[0];
      }
      deck.addEventListener("change", () => {
        draft.deck = deck.value;
        syncDraftAccept();
      });

      const remove = document.createElement("button");
      remove.className = "btn btn--sm btn--ghost";
      remove.type = "button";
      remove.textContent = "Remove";
      remove.addEventListener("click", () => {
        drafts.cards.splice(idx, 1);
        renderReviewDrafts();
      });

      li.appendChild(draftField(`Q (card ${idx + 1})`, q));
      li.appendChild(draftField("A", a));
      li.appendChild(draftField("Category", cat));
      li.appendChild(draftField("Deck", deck));
      const row = document.createElement("div");
      row.className = "row";
      row.appendChild(remove);
      li.appendChild(row);
      list.appendChild(li);
    });
    syncDraftAccept();
  }

  function syncDraftAccept() {
    const drafts = state.reviewDrafts;
    const btn = $("#btn-drafts-accept");
    if (!drafts) return;
    const complete = drafts.cards.length > 0 && drafts.cards.every((c) =>
      c.question.trim() && c.answer.trim() && c.category.trim() && c.deck.trim()
    );
    btn.disabled = !complete;
    btn.textContent = drafts.kind === "split"
      ? `Replace original with ${drafts.cards.length} card(s)`
      : `Add ${drafts.cards.length} card(s)`;
  }

  function cancelReviewDrafts() {
    state.reviewDrafts = null;
    $("#review-drafts").hidden = true;
  }

  async function acceptReviewDrafts() {
    const drafts = state.reviewDrafts;
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    if (!drafts || !card) return;
    if (drafts.kind === "split") {
      const ok = confirm(
        "Accepting the split permanently deletes the original card " +
        "(note, scheduling history) from Anki. Continue?"
      );
      if (!ok) return;
    }
    const btn = $("#btn-drafts-accept");
    btn.disabled = true;
    try {
      if (drafts.kind === "split") {
        await api("POST", "/api/review/accept-split", {
          card_id: card.card_id,
          old_front: state.reviewOldFront || card.question,
          cards: drafts.cards,
        });
        showBanner("ok", `Split into ${drafts.cards.length} cards`, card.question);
      } else {
        await api("POST", "/api/review/accept-prereqs", {
          card_id: card.card_id,
          cards: drafts.cards,
        });
        showBanner("ok", `Added ${drafts.cards.length} prereq cards`, card.question);
      }
      cancelReviewDrafts();
      state.reviewSelectedId = null;
      $("#review-editor").hidden = true;
      await refreshReview();
    } catch (e) {
      showBanner("err", "Could not accept drafts", e.message);
      btn.disabled = false;
    }
  }

  async function saveReviewRewrite() {
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    if (!card) return;
    const btn = $("#btn-review-save");
    btn.disabled = true;
    try {
      await api("POST", "/api/review/rewrite", {
        card_id: card.card_id,
        old_front: state.reviewOldFront || card.question,
        question: $("#review-q").value,
        answer: $("#review-a").value,
      });
      showBanner("ok", "Card rewritten", $("#review-q").value);
      state.reviewSelectedId = null;
      $("#review-editor").hidden = true;
      await refreshReview();
    } catch (e) {
      showBanner("err", "Rewrite failed", e.message);
    } finally {
      btn.disabled = false;
    }
  }

  async function clearReviewFlag() {
    const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
    if (!card) return;
    try {
      await api("POST", "/api/review/clear-flag", { card_id: card.card_id });
      showBanner("ok", "Flag cleared", card.question);
      state.reviewSelectedId = null;
      $("#review-editor").hidden = true;
      await refreshReview();
    } catch (e) {
      showBanner("err", "Could not clear flag", e.message);
    }
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  async function refreshLogs() {
    const q = state.logFilter ? `?filter=${encodeURIComponent(state.logFilter)}` : "";
    const data = await api("GET", `/api/logs${q}`);
    $("#log-path-label").textContent = data.path || "(file logging disabled)";
    const pane = $("#logpane");
    pane.innerHTML = "";
    if (data.message) {
      pane.textContent = data.message;
      return;
    }
    for (const line of data.lines || []) {
      const span = document.createElement("span");
      span.className = "log-line";
      if (line.includes("SKIP")) span.classList.add("log-line--skip");
      if (line.includes("ERROR")) span.classList.add("log-line--error");
      span.textContent = line;
      pane.appendChild(span);
      pane.appendChild(document.createTextNode("\n"));
    }
  }

  async function startRun(command) {
    if (state.dirty) {
      const go = confirm(
        "You have unsaved config changes. Save before running?\n\n" +
          "OK = save then run. Cancel = stay here.",
      );
      if (!go) return;
      try {
        await saveConfig();
      } catch (e) {
        showBanner("err", "Could not save config", e.message);
        return;
      }
    }
    try {
      await api("POST", `/api/run/${command}`);
    } catch (e) {
      showBanner("err", "Could not start run", e.message);
      return;
    }
    setBusy(true);
    showBanner("", "Running…", command);
    pollStatus();
  }

  async function pollStatus() {
    if (state.pollTimer) clearTimeout(state.pollTimer);
    try {
      const data = await api("GET", "/api/run/status");
      const output = (data.output || []).join("\n");
      if (data.busy) {
        showBanner("", `Running ${data.command || ""}…`, output.split("\n").slice(-3).join("\n"));
        state.pollTimer = setTimeout(pollStatus, 400);
        return;
      }
      setBusy(false);
      const kind =
        data.status === "ok"
          ? "ok"
          : data.status === "synced_with_skips"
            ? "warn"
            : data.exit_code
              ? "err"
              : "ok";
      const title =
        data.status === "ok"
          ? "Done"
          : data.status === "synced_with_skips"
            ? "Synced with skips"
            : data.exit_code
              ? "Finished with errors"
              : "Idle";
      showBanner(kind, title, output || `exit ${data.exit_code}`);
      await refreshLogs();
      await refreshDecks();
      await refreshMigrate();
      await refreshReview();
    } catch (e) {
      setBusy(false);
      showBanner("err", "Status poll failed", e.message);
    }
  }

  function bind() {
    $$(".tab").forEach((tab) => {
      tab.addEventListener("click", () => switchTab(tab.dataset.tab));
    });

    ["src", "url", "tax", "unk", "unkcat", "lvl", "lf", "llmkeys"].forEach((id) => {
      $(`#${id}`).addEventListener("input", markDirty);
      $(`#${id}`).addEventListener("change", markDirty);
    });

    $("#btn-save").addEventListener("click", async () => {
      try {
        await saveConfig();
      } catch (e) {
        showBanner("err", "Save failed", e.message);
      }
    });

    $("#btn-browse-src").addEventListener("click", async () => {
      await browsePath({
        button: $("#btn-browse-src"),
        kind: "markdown",
        input: $("#src"),
        onPicked: (path) => {
          $("#runbar-path").textContent = path;
        },
      });
    });

    $("#btn-browse-log").addEventListener("click", async () => {
      await browsePath({
        button: $("#btn-browse-log"),
        kind: "log",
        input: $("#lf"),
      });
    });

    $("#btn-browse-tax").addEventListener("click", async () => {
      await browsePath({
        button: $("#btn-browse-tax"),
        kind: "toml",
        input: $("#tax"),
      });
    });

    $("#btn-browse-llmkeys").addEventListener("click", async () => {
      await browsePath({
        button: $("#btn-browse-llmkeys"),
        kind: "env",
        input: $("#llmkeys"),
      });
    });

    $("#btn-keys-save").addEventListener("click", () => saveLlmKeys());
    $("#btn-llm-test").addEventListener("click", () => testLlmConnection());

    async function browsePath({ button, kind, input, onPicked }) {
      button.disabled = true;
      try {
        const data = await api("POST", "/api/pick-file", {
          kind,
          default_path: input.value.trim() || undefined,
        });
        if (data.path) {
          input.value = data.path;
          markDirty();
          if (onPicked) onPicked(data.path);
        }
      } catch (e) {
        if (e.status === 409) {
          // User cancelled the Finder dialog — not an error.
          return;
        }
        showBanner("err", "Could not open file picker", e.message);
      } finally {
        button.disabled = false;
      }
    }

    $("#btn-reset").addEventListener("click", () => {
      if (!state.saved) return;
      fillForm({
        source_file: "",
        anki_connect_url: "http://127.0.0.1:8765",
        taxonomy_file: "~/.claude/personal/taxonomy.toml",
        unknown_deck: "error",
        unknown_category: "error",
        logging: { level: "INFO", file: "~/.local/state/flashcards/flashcards.log" },
      });
      markDirty();
    });

    $("#deck-add-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const name = $("#deck-new").value.trim();
      if (!name) return;
      try {
        await addDeck(name);
      } catch (e) {
        showBanner("err", "Could not add deck", e.message);
      }
    });

    $("#btn-suggest").addEventListener("click", () => suggestDecks());

    $("#btn-mig-preview").addEventListener("click", () => migratePreview());
    $("#btn-mig-apply").addEventListener("click", () => migrateApply());
    $("#btn-mig-cancel").addEventListener("click", () => {
      $("#mig-plan").hidden = true;
    });
    ["mig-from", "mig-to"].forEach((id) => {
      $(`#${id}`).addEventListener("change", migSyncButtons);
    });

    $$("#review-filters [data-review-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$("#review-filters [data-review-filter]").forEach((b) =>
          b.setAttribute("aria-pressed", String(b === btn)),
        );
        state.reviewFilter = btn.dataset.reviewFilter || "";
        renderReviewList();
      });
    });
    $$("#review-classify [data-review-flag]").forEach((btn) => {
      btn.addEventListener("click", () => {
        classifyReviewCard(Number(btn.dataset.reviewFlag));
      });
    });
    $("#btn-review-save").addEventListener("click", () => saveReviewRewrite());
    $("#btn-review-clear").addEventListener("click", () => clearReviewFlag());
    $("#btn-review-propose").addEventListener("click", () => proposeReview());
    $("#btn-drafts-accept").addEventListener("click", () => acceptReviewDrafts());
    $("#btn-drafts-cancel").addEventListener("click", () => cancelReviewDrafts());
    $("#btn-draft-add").addEventListener("click", () => {
      if (!state.reviewDrafts) return;
      const card = state.reviewCards.find((c) => c.card_id === state.reviewSelectedId);
      state.reviewDrafts.cards.push({
        question: "",
        answer: "",
        category: (card && card.category) || "",
        deck: (card && card.deck) || "",
      });
      renderReviewDrafts();
    });

    $("#cat-add-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const name = $("#cat-new").value.trim();
      if (!name) return;
      try {
        await api("POST", "/api/categories", { name });
        $("#cat-new").value = "";
        await refreshCategories();
        showBanner("ok", "Category added", name);
      } catch (e) {
        showBanner("err", "Could not add category", e.message);
      }
    });

    $$("[data-run]").forEach((btn) => {
      btn.addEventListener("click", () => {
        // Let the dropdown collapse so it doesn't cover the result banner.
        const menu = btn.closest("details.menu");
        if (menu) menu.open = false;
        startRun(btn.dataset.run);
      });
    });

    $$("#logs .segmented__btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        $$("#logs .segmented__btn").forEach((b) =>
          b.setAttribute("aria-pressed", String(b === btn)),
        );
        state.logFilter = btn.dataset.filter || "";
        try {
          await refreshLogs();
        } catch (e) {
          showBanner("err", "Could not load logs", e.message);
        }
      });
    });

    $("#btn-log-refresh").addEventListener("click", () => refreshLogs());
    $("#btn-log-copy").addEventListener("click", async () => {
      const text = $("#logpane").innerText;
      try {
        await navigator.clipboard.writeText(text);
        showBanner("ok", "Copied", `${text.split("\n").length} lines`);
      } catch (e) {
        showBanner("err", "Copy failed", e.message);
      }
    });
  }

  bind();
  loadConfig().catch((e) => {
    showBanner("err", "Failed to load config", e.message);
  });
})();
