/* Larder frontend. A static single-page app that runs entirely from the bundled
   dataset, so the live demo needs no backend. If a backend URL is provided in
   window.LARDER_API, the cooking assistant will call it; otherwise it answers
   locally from the same grounded retrieval the API uses. */

const API_BASE = (window.LARDER_API || "").replace(/\/$/, "");

const PANTRY_STAPLES = new Set([
  "salt", "pepper", "water", "oil", "olive", "butter", "sugar", "flour",
  "garlic", "onion", "onions", "vegetable", "kosher", "black", "white",
]);

const OFF_TOPIC = /\b(stock price|president|politic|election|crypto|bitcoin|dating|medical diagnosis|lawsuit|homework|programming|weather forecast)\b/i;
const ALLERGY = /\b(allerg|celiac|coeliac|gluten|anaphyla|intoleran)\b/i;

const state = { recipes: [], similar: {}, vocab: [], byId: new Map(), loaded: false };
const pantry = { have: [], exclude: [] };

const $ = (sel, root = document) => root.querySelector(sel);
const view = () => document.getElementById("view");

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function tokens(s) { return (s.toLowerCase().match(/[a-z]+/g) || []); }

/* ---------- data ---------- */
async function loadData() {
  if (state.loaded) return;
  const [recipes, similar, vocab] = await Promise.all([
    fetch("data/recipes.json").then((r) => r.json()),
    fetch("data/similar.json").then((r) => r.json()),
    fetch("data/vocab.json").then((r) => r.json()),
  ]);
  state.recipes = recipes;
  state.similar = similar;
  state.vocab = vocab;
  state.byId = new Map(recipes.map((r) => [r.id, r]));
  state.loaded = true;
}

/* ---------- search logic (mirrors the API) ---------- */
function searchRecipes(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return state.recipes;
  const terms = [...new Set(tokens(q))];
  const scored = [];
  for (const r of state.recipes) {
    const title = r.title.toLowerCase();
    const keys = new Set(r.ing_keys);
    const cats = r.categories.join(" ").toLowerCase();
    let s = 0;
    for (const t of terms) {
      if (title.includes(t)) s += 3;
      if (keys.has(t)) s += 2;
      if (cats.includes(t)) s += 1;
    }
    if (title.includes(q)) s += 4;
    if (s) scored.push([s, r.rating || 0, r]);
  }
  scored.sort((a, b) => b[0] - a[0] || b[1] - a[1]);
  return scored.map((x) => x[2]);
}

function byIngredients(have, exclude, limit = 40) {
  const haveSet = new Set(have.flatMap(tokens));
  const exclSet = new Set(exclude.flatMap(tokens));
  const available = new Set([...haveSet, ...PANTRY_STAPLES]);
  const out = [];
  for (const r of state.recipes) {
    const keys = new Set(r.ing_keys);
    if ([...keys].some((k) => exclSet.has(k))) continue;
    const required = [...keys].filter((k) => !PANTRY_STAPLES.has(k));
    if (!required.length) continue;
    const missing = required.filter((k) => !available.has(k)).sort();
    const matched = [...keys].filter((k) => haveSet.has(k) && !PANTRY_STAPLES.has(k)).sort();
    if (!matched.length) continue;
    out.push({ coverage: (required.length - missing.length) / required.length, missing, matched, recipe: r });
  }
  out.sort((a, b) => b.coverage - a.coverage || a.missing.length - b.missing.length);
  return out.slice(0, limit);
}

/* ---------- small components ---------- */
function ratingStars(v) {
  if (!v) return "";
  return `<span class="rating" title="${v} out of 5">★ ${v.toFixed(1)}</span>`;
}
function nutritionLine(r) {
  const n = r.nutrition || {};
  if (n.calories == null) return "";
  return `<span class="kcal">${Math.round(n.calories)} kcal</span>`;
}
function cardHTML(r) {
  const cat = r.categories[0] || "Recipe";
  const ings = r.ing_keys.slice(0, 6).join(", ");
  return `<button class="card" data-id="${r.id}" aria-label="${esc(r.title)}">
    <span class="label-tab">${esc(cat)}</span>
    <span class="card-title">${esc(r.title)}</span>
    <span class="card-ings">${esc(ings)}</span>
    <span class="card-foot">${nutritionLine(r)} ${ratingStars(r.rating)}
      <span style="margin-left:auto">${r.ingredients.length} ingredients</span></span>
  </button>`;
}
function grid(recipes) {
  if (!recipes.length) return `<div class="empty"><h3>Nothing here yet</h3><p>Try a different search.</p></div>`;
  return `<div class="grid">${recipes.map(cardHTML).join("")}</div>`;
}

/* ---------- views ---------- */
function renderDiscover() {
  const featured = state.recipes
    .filter((r) => r.rating && r.ing_keys.length >= 5 && r.directions.length >= 3)
    .sort((a, b) => b.rating - a.rating)[0] || state.recipes[0];

  const starters = state.recipes.slice(0, 23).filter((r) => r.id !== featured.id).slice(0, 23);

  view().innerHTML = `
  <section class="hero"><div class="wrap"><div class="hero-grid">
    <div>
      <h1>Cook with what is <em>already</em> in your kitchen.</h1>
      <p class="lede">Larder searches ${state.recipes.length.toLocaleString()} recipes by the
        ingredients you have, finds dishes like the ones you love, and answers your
        cooking questions in any language.</p>
    </div>
    <div class="pantry-hero">
      <h2>What is in your kitchen?</h2>
      <p class="hint">Add a few ingredients and see what you can make right now.</p>
      <div class="chip-input" id="hero-chips">
        <input type="text" id="hero-input" placeholder="Try chicken, lemon, rice" aria-label="Add an ingredient" autocomplete="off" />
      </div>
      <div class="suggest" id="hero-suggest"></div>
      <div style="margin-top:16px"><button class="btn primary" id="hero-go">Find recipes</button>
        <span id="hero-count" class="backend-pill" style="margin-left:10px"></span></div>
    </div>
  </div></div></section>

  <section class="section"><div class="wrap">
    <div class="section-head"><h2>From the collection</h2></div>
    <div class="grid">
      <article class="featured">
        <div class="side">
          <span class="kicker">Editor's pick</span>
          <h3>${esc(featured.title)}</h3>
          <p>${featured.ing_keys.length} core ingredients, ${featured.directions.length} steps${featured.rating ? `, rated ${featured.rating.toFixed(1)} of 5` : ""}.</p>
          <button class="btn" data-id="${featured.id}" id="featured-go">Read the recipe</button>
        </div>
        <div class="body">
          <h4>What goes in</h4>
          <ul>${featured.ing_keys.slice(0, 7).map((k) => `<li>${esc(k)}</li>`).join("")}</ul>
        </div>
      </article>
      ${starters.map(cardHTML).join("")}
    </div>
    <div style="margin-top:22px;text-align:center">
      <input class="field" id="browse-search" style="max-width:420px;display:inline-block"
        placeholder="Search by name or ingredient" aria-label="Search recipes" />
    </div>
    <div id="browse-results" style="margin-top:22px"></div>
  </div></section>`;

  renderSuggest($("#hero-suggest"), (ing) => addHero(ing));
  wireHeroInput();
  updateHeroCount();

  $("#browse-search").addEventListener("input", (e) => {
    const q = e.target.value.trim();
    const box = $("#browse-results");
    if (!q) { box.innerHTML = ""; return; }
    const res = searchRecipes(q).slice(0, 18);
    box.innerHTML = `<div class="section-head"><h2>Results</h2><span class="count">${res.length} shown</span></div>${grid(res)}`;
  });
}

function renderSuggest(container, onPick) {
  if (!container) return;
  const picks = state.vocab.slice(0, 10);
  container.innerHTML = picks.map((v) => `<button type="button" data-ing="${esc(v)}">${esc(v)}</button>`).join("");
  container.querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => onPick(b.dataset.ing)));
}

function addHero(ing) {
  ing = ing.trim().toLowerCase();
  if (ing && !pantry.have.includes(ing)) pantry.have.push(ing);
  renderHeroChips();
  updateHeroCount();
}
function renderHeroChips() {
  const box = $("#hero-chips");
  if (!box) return;
  box.querySelectorAll(".tag").forEach((t) => t.remove());
  const input = $("#hero-input");
  pantry.have.forEach((ing) => {
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.innerHTML = `${esc(ing)} <button type="button" aria-label="Remove ${esc(ing)}">×</button>`;
    tag.querySelector("button").addEventListener("click", () => {
      pantry.have = pantry.have.filter((x) => x !== ing);
      renderHeroChips(); updateHeroCount();
    });
    box.insertBefore(tag, input);
  });
}
function wireHeroInput() {
  const input = $("#hero-input");
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && input.value.trim()) { e.preventDefault(); addHero(input.value); input.value = ""; }
  });
  $("#hero-go").addEventListener("click", () => {
    if (input.value.trim()) { addHero(input.value); input.value = ""; }
    location.hash = "#/pantry";
  });
}
function updateHeroCount() {
  const el = $("#hero-count");
  if (!el) return;
  if (!pantry.have.length) { el.textContent = ""; return; }
  const n = byIngredients(pantry.have, [], 9999).length;
  el.textContent = `${n} recipe${n === 1 ? "" : "s"} you can make`;
}

function renderPantry() {
  view().innerHTML = `
  <section class="section"><div class="wrap">
    <div class="detail-head" style="max-width:640px">
      <h1>Your pantry</h1>
      <p class="lede" style="margin-top:12px">List what you have. Larder ranks recipes by how
        much of each you can already make, and shows the few things you still need.</p>
    </div>
    <div class="pantry-hero" style="max-width:640px;margin-bottom:12px">
      <label class="label" for="have-input">Ingredients you have</label>
      <div class="chip-input" id="have-chips"><input id="have-input" type="text" placeholder="Add an ingredient and press enter" autocomplete="off" /></div>
      <div class="suggest" id="have-suggest"></div>
      <label class="label" for="excl-input" style="margin-top:16px">Leave out</label>
      <div class="chip-input" id="excl-chips"><input id="excl-input" type="text" placeholder="Anything to avoid" autocomplete="off" /></div>
    </div>
    <div id="pantry-results"></div>
  </div></section>`;

  renderSuggest($("#have-suggest"), (ing) => { addChip("have", ing); });
  wireChip("have", "have-input", "have-chips");
  wireChip("exclude", "excl-input", "excl-chips");
  renderChips("have", "have-chips", "have-input");
  renderChips("exclude", "excl-chips", "excl-input");
  renderPantryResults();
}
function addChip(kind, ing) {
  ing = ing.trim().toLowerCase();
  const arr = pantry[kind];
  if (ing && !arr.includes(ing)) arr.push(ing);
  renderChips(kind, kind === "have" ? "have-chips" : "excl-chips", kind === "have" ? "have-input" : "excl-input");
  renderPantryResults();
}
function wireChip(kind, inputId, boxId) {
  const input = document.getElementById(inputId);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && input.value.trim()) { e.preventDefault(); addChip(kind, input.value); input.value = ""; }
  });
}
function renderChips(kind, boxId, inputId) {
  const box = document.getElementById(boxId);
  if (!box) return;
  box.querySelectorAll(".tag").forEach((t) => t.remove());
  const input = document.getElementById(inputId);
  pantry[kind].forEach((ing) => {
    const tag = document.createElement("span");
    tag.className = "tag" + (kind === "exclude" ? " minus" : "");
    tag.innerHTML = `${esc(ing)} <button type="button" aria-label="Remove ${esc(ing)}">×</button>`;
    tag.querySelector("button").addEventListener("click", () => {
      pantry[kind] = pantry[kind].filter((x) => x !== ing);
      renderChips(kind, boxId, inputId); renderPantryResults();
    });
    box.insertBefore(tag, input);
  });
}
function renderPantryResults() {
  const box = $("#pantry-results");
  if (!box) return;
  if (!pantry.have.length) {
    box.innerHTML = `<div class="empty"><h3>Add a few ingredients to begin</h3><p>Staples like salt, oil and water are assumed, so you do not need to list them.</p></div>`;
    return;
  }
  const res = byIngredients(pantry.have, pantry.exclude, 30);
  if (!res.length) { box.innerHTML = `<div class="empty"><h3>No matches</h3><p>Try fewer exclusions or another ingredient.</p></div>`; return; }
  box.innerHTML = `<div class="section-head"><h2>Recipes you can make</h2><span class="count">${res.length} shown</span></div>` +
    res.map((x) => {
      const pct = Math.round(x.coverage * 100);
      const need = x.missing.length
        ? `You still need <b>${x.missing.slice(0, 5).map(esc).join(", ")}</b>${x.missing.length > 5 ? ` and ${x.missing.length - 5} more` : ""}.`
        : `You have everything for this one.`;
      return `<div class="result-row" data-id="${x.recipe.id}">
        <div class="coverage"><div class="pct ${pct < 50 ? "low" : ""}">${pct}%</div><div class="cl">you have</div></div>
        <div class="rr-main"><div class="rr-title">${esc(x.recipe.title)}</div>
          <div class="rr-need">${need}</div></div>
      </div>`;
    }).join("");
}

function renderRecipe(id) {
  const r = state.byId.get(Number(id));
  if (!r) { view().innerHTML = `<div class="wrap"><div class="empty"><h3>Recipe not found</h3><p><a href="#/">Back to the collection</a></p></div></div>`; return; }
  const n = r.nutrition || {};
  const sims = (state.similar[String(r.id)] || []).slice(0, 4).map((s) => state.byId.get(s.id)).filter(Boolean);
  const nutriBadge = n.source === "dataset"
    ? `<span class="src-badge dataset">from the dataset</span>`
    : `<span class="src-badge estimated">model estimate</span>`;

  view().innerHTML = `
  <section class="detail"><div class="wrap">
    <p style="margin-bottom:18px"><a href="#/">← All recipes</a></p>
    <div class="detail-head">
      <h1>${esc(r.title)}</h1>
      <div class="detail-meta">
        ${r.categories.slice(0, 4).map((c) => `<span class="tag">${esc(c)}</span>`).join("")}
        ${r.rating ? `<span>${ratingStars(r.rating)}</span>` : ""}
      </div>
    </div>
    <div class="detail-cols">
      <aside>
        <div class="recipe-card-panel">
          <h3>Ingredients</h3>
          <ul class="ing-list">${r.ingredients.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>
          <div class="nutrition">
            <h3 style="border:0;margin-bottom:8px">Nutrition ${nutriBadge}</h3>
            <div class="nutri-grid">
              <div class="nutri"><div class="v">${n.calories != null ? Math.round(n.calories) : "–"}</div><div class="k">kcal</div></div>
              <div class="nutri"><div class="v">${n.protein != null ? Math.round(n.protein) : "–"}</div><div class="k">protein g</div></div>
              <div class="nutri"><div class="v">${n.fat != null ? Math.round(n.fat) : "–"}</div><div class="k">fat g</div></div>
            </div>
            <p class="nutri-note">${n.source === "dataset" ? "Per serving, as published with the recipe." : "Per serving, estimated from the ingredients. Treat as a guide, not a label."}</p>
          </div>
        </div>
      </aside>
      <div>
        <div class="section-head" style="margin-bottom:20px"><h2>Method</h2><span class="count">${r.directions.length} steps</span></div>
        <ol class="steps">${r.directions.map((d) => `<li><p>${esc(d)}</p></li>`).join("")}</ol>
        ${sims.length ? `<div class="section-head" style="margin:36px 0 20px"><h2>Cook something similar</h2></div>${grid(sims)}` : ""}
      </div>
    </div>
  </div></section>`;
  window.scrollTo(0, 0);
}

function renderCook() {
  view().innerHTML = `
  <section class="assistant"><div class="wrap">
    <div class="detail-head" style="text-align:center;max-width:620px;margin:0 auto 24px">
      <h1>Ask the kitchen</h1>
      <p class="lede" style="margin-top:12px">Substitutions, techniques, what to cook tonight. Ask in any
        language and you get an answer in the same one, grounded in real recipes.</p>
    </div>
    <div class="chat-starter" id="starters"></div>
    <div class="chat">
      <div class="chat-log" id="chat-log" aria-live="polite">
        <div class="msg bot">Hello. Tell me what you are in the mood for, or ask a cooking question. For example: what can I do with ripe bananas and oats?</div>
      </div>
      <form class="chat-foot" id="chat-form">
        <input class="field" id="chat-input" placeholder="Ask about cooking" aria-label="Your question" autocomplete="off" required />
        <button class="btn primary" type="submit">Ask</button>
      </form>
    </div>
    <p class="backend-pill" style="text-align:center;margin-top:10px">${API_BASE ? "Connected to the Larder API." : "Answering locally from the bundled recipes. Connect the API for Gemini-powered replies."}</p>
  </div></section>`;

  const starters = ["What can I make with eggs and spinach?", "A substitute for buttermilk?", "Quick vegetarian dinner ideas"];
  $("#starters").innerHTML = starters.map((s) => `<button type="button" class="suggest-starter btn ghost" style="font-size:13.5px;padding:7px 12px">${esc(s)}</button>`).join("");
  $("#starters").querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => { $("#chat-input").value = b.textContent; $("#chat-form").requestSubmit(); }));

  $("#chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = $("#chat-input");
    const q = input.value.trim();
    if (!q) return;
    input.value = "";
    addMsg("user", q);
    const thinking = addMsg("bot", "Thinking…");
    const res = await ask(q);
    thinking.remove();
    addMsg("bot", res.reply, res.grounded_on);
  });
}
function addMsg(role, text, grounded) {
  const log = $("#chat-log");
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  if (grounded && grounded.length) {
    const g = document.createElement("div");
    g.className = "ground";
    g.innerHTML = "Based on: " + grounded.map((x) => `<a href="#/recipe/${x.id}">${esc(x.title)}</a>`).join(", ");
    div.appendChild(g);
  }
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
  return div;
}
async function ask(q) {
  if (API_BASE) {
    try {
      const r = await fetch(`${API_BASE}/assistant`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: q }),
      });
      if (r.ok) return await r.json();
    } catch (_) { /* fall through to local */ }
  }
  return localAssistant(q);
}
function localAssistant(q) {
  if (OFF_TOPIC.test(q)) {
    return { reply: "I only help with cooking, recipes and the kitchen. Ask me a food question and I am glad to help.", grounded_on: [] };
  }
  const hits = searchRecipes(q).slice(0, 4);
  if (!hits.length) {
    return { reply: "I could not find a close recipe for that. Try naming a main ingredient or a dish, for example a quick weeknight pasta.", grounded_on: [] };
  }
  const lead = hits[0];
  const lines = [`Here is what fits best from the Larder collection for "${q}":`, "", lead.title];
  if (lead.ing_keys.length) lines.push(`Key ingredients: ${lead.ing_keys.slice(0, 8).join(", ")}.`);
  if (lead.directions.length) lines.push("First steps: " + lead.directions.slice(0, 2).join(" "));
  const others = hits.slice(1, 4).map((r) => r.title);
  if (others.length) { lines.push(""); lines.push("You might also like: " + others.join("; ") + "."); }
  if (ALLERGY.test(q)) { lines.push(""); lines.push("Check every ingredient label yourself and consult a professional for medical dietary needs."); }
  return { reply: lines.join("\n"), grounded_on: hits.map((r) => ({ id: r.id, title: r.title })) };
}

function renderAbout() {
  view().innerHTML = `
  <section class="prose"><div class="wrap">
    <h1>How Larder works</h1>
    <p>Larder is a recipe discovery platform built on a cleaned collection of
      ${state.recipes.length.toLocaleString()} recipes. Three small, pre-trained models do the
      work, and every result you see is served from precomputed data so nothing waits on training.</p>

    <h2>Ingredient search</h2>
    <p>Each recipe carries a normalized set of key ingredients. When you list your pantry,
      Larder scores every recipe by how much of it you can already make, assumes common
      staples, and ranks by coverage. No model is needed, so it is instant.</p>

    <h2>Recommendations</h2>
    <p>Recipe text is turned into a TF-IDF vector over titles, ingredients and tags, then
      reduced to a 64-dimension embedding with truncated SVD. Cosine similarity between
      embeddings gives the dishes most like the one you are reading. In the hosted API the
      same embedding ranks a free-text craving against the whole collection.</p>

    <h2>Nutrition estimates</h2>
    <p>Where the source recipe has no nutrition, a ridge regression predicts calories,
      protein and fat from the ingredient text. It is trained in log space on a held-out
      split and beats a median baseline on every nutrient. Honest held-out results:</p>
    <table class="metric-table"><thead><tr><th>Nutrient</th><th>MAE</th><th>Baseline MAE</th><th>R²</th></tr></thead>
      <tbody id="metric-body"><tr><td colspan="4">Loading…</td></tr></tbody></table>
    <p>Estimates are a guide, not a nutrition label, and the recipe page always says whether a
      number is from the dataset or the model.</p>

    <h2>The cooking assistant</h2>
    <p>Your question retrieves the most relevant recipes, which are passed to the model as
      grounding. With a Gemini key on the backend the reply is generated and written in your
      own language; with no key, a local responder answers from the same retrieved recipes, so
      the assistant always works. It stays on cooking topics and reminds you to check labels for
      allergy questions. There is no API key field in this interface; the key lives on the server.</p>

    <h2>Architecture</h2>
    <div class="arch-diagram">${archSVG()}</div>
    <p>The browser app you are using runs the first three features entirely on bundled data.
      A FastAPI service exposes the same models as a validated REST API for apps that want live
      inference and the Gemini-backed assistant.</p>
  </div></section>`;

  fetch("data/metrics.json").then((r) => r.json()).then((m) => {
    const rows = ["calories", "protein", "fat"].map((k) => {
      const d = m[k];
      return `<tr><td>${k}${k === "calories" ? " (kcal)" : " (g)"}</td><td>${d.mae}</td><td>${d.median_baseline_mae}</td><td>${d.r2}</td></tr>`;
    }).join("");
    const body = $("#metric-body");
    if (body) body.innerHTML = rows;
  }).catch(() => {});
}
function archSVG() {
  return `<svg viewBox="0 0 640 220" width="100%" role="img" aria-label="Larder architecture diagram" style="max-width:640px;margin:0 auto">
    <style>
      .b{fill:var(--surface-sunk);stroke:var(--line-strong);} .t{fill:var(--ink);font:600 13px var(--font-sans);}
      .s{fill:var(--ink-faint);font:11px var(--font-sans);} .ar{stroke:var(--ink-faint);stroke-width:1.5;fill:none;}
      .acc{fill:var(--tomato);}
    </style>
    <defs><marker id="arw" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6" fill="var(--ink-faint)"/></marker></defs>
    <rect class="b" x="12" y="80" width="120" height="56" rx="8"/><text class="t" x="72" y="104" text-anchor="middle">Dataset</text><text class="s" x="72" y="122" text-anchor="middle">2,600 recipes</text>
    <rect class="b" x="180" y="20" width="130" height="50" rx="8"/><text class="t" x="245" y="40" text-anchor="middle">Recommender</text><text class="s" x="245" y="57" text-anchor="middle">TF-IDF + SVD</text>
    <rect class="b" x="180" y="88" width="130" height="50" rx="8"/><text class="t" x="245" y="108" text-anchor="middle">Nutrition</text><text class="s" x="245" y="125" text-anchor="middle">ridge regression</text>
    <rect class="b" x="180" y="156" width="130" height="50" rx="8"/><text class="t" x="245" y="176" text-anchor="middle">Ingredient index</text><text class="s" x="245" y="193" text-anchor="middle">coverage search</text>
    <rect class="b" x="372" y="88" width="120" height="50" rx="8"/><text class="t" x="432" y="113" text-anchor="middle">Artifacts</text>
    <rect class="b acc" x="540" y="30" width="92" height="46" rx="8"/><text x="586" y="50" text-anchor="middle" style="fill:#FBF6EC;font:600 13px var(--font-sans)">Browser</text><text x="586" y="66" text-anchor="middle" style="fill:#FBF6EC;font:11px var(--font-sans)">this app</text>
    <rect class="b" x="540" y="148" width="92" height="46" rx="8"/><text class="t" x="586" y="168" text-anchor="middle">FastAPI</text><text class="s" x="586" y="184" text-anchor="middle">+ Gemini</text>
    <path class="ar" d="M132,108 H176" marker-end="url(#arw)"/>
    <path class="ar" d="M310,45 H340 V108 H368" marker-end="url(#arw)"/>
    <path class="ar" d="M310,113 H368" marker-end="url(#arw)"/>
    <path class="ar" d="M310,181 H340 V118 H368" marker-end="url(#arw)"/>
    <path class="ar" d="M492,105 H516 V53 H536" marker-end="url(#arw)"/>
    <path class="ar" d="M492,118 H516 V171 H536" marker-end="url(#arw)"/>
  </svg>`;
}

/* ---------- router ---------- */
function setActiveNav(route) {
  document.querySelectorAll(".nav a").forEach((a) => {
    a.classList.toggle("active", a.getAttribute("href") === route);
  });
}
async function router() {
  await loadData();
  const hash = location.hash || "#/";
  const nav = $(".nav"); if (nav) nav.classList.remove("open");
  if (hash.startsWith("#/recipe/")) { renderRecipe(hash.split("/")[2]); setActiveNav("#/"); }
  else if (hash.startsWith("#/pantry")) { renderPantry(); setActiveNav("#/pantry"); }
  else if (hash.startsWith("#/cook")) { renderCook(); setActiveNav("#/cook"); }
  else if (hash.startsWith("#/about")) { renderAbout(); setActiveNav("#/about"); }
  else { renderDiscover(); setActiveNav("#/"); }
}

/* click delegation for recipe cards and rows */
document.addEventListener("click", (e) => {
  const card = e.target.closest("[data-id]");
  if (card && (card.classList.contains("card") || card.classList.contains("result-row") || card.id === "featured-go")) {
    location.hash = `#/recipe/${card.dataset.id}`;
  }
});

/* theme */
function initTheme() {
  let saved = null;
  try { saved = localStorage.getItem("larder-theme"); } catch (_) {}
  // A ?theme=dark|light deep link wins and is remembered, so a theme can be shared.
  const q = new URLSearchParams(location.search).get("theme");
  if (q === "dark" || q === "light") {
    saved = q;
    try { localStorage.setItem("larder-theme", q); } catch (_) {}
  }
  if (saved) document.documentElement.setAttribute("data-theme", saved);
  updateThemeIcon();
}
function toggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark = cur ? cur === "dark" : prefersDark;
  const next = isDark ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  try { localStorage.setItem("larder-theme", next); } catch (_) {}
  updateThemeIcon();
}
function updateThemeIcon() {
  const btn = $("#theme-btn"); if (!btn) return;
  const cur = document.documentElement.getAttribute("data-theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark = cur ? cur === "dark" : prefersDark;
  btn.innerHTML = isDark
    ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/></svg>`
    : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>`;
}

function initPantryFromUrl() {
  const p = new URLSearchParams(location.search);
  const parse = (s) => (s || "").split(",").map((x) => x.trim().toLowerCase()).filter(Boolean);
  const have = parse(p.get("have")), exclude = parse(p.get("exclude"));
  if (have.length) pantry.have = [...new Set(have)];
  if (exclude.length) pantry.exclude = [...new Set(exclude)];
}

window.addEventListener("hashchange", router);
window.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initPantryFromUrl();
  $("#theme-btn").addEventListener("click", toggleTheme);
  const nt = $("#nav-toggle");
  if (nt) nt.addEventListener("click", () => $(".nav").classList.toggle("open"));
  router();
});
