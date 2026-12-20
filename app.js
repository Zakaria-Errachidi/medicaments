// =====================================================================
// Répertoire Pharmacie — Abdelouahhab ERRACHIDI Para (Taza, Maroc)
// - Chargement rapide data/medicaments.min.json (repli CSV automatique)
// - Regroupement par spécialité avec filtres disponibilité & équivalents DCI
// - Favoris locaux ★, historique récent, mode Grand texte, hors-ligne & MAJ PWA
// =====================================================================

// ---------------------------------------------------------------
// Utilitaires texte, normalisation, Levenshtein borné, CSV, HTML
// ---------------------------------------------------------------

function normalize(str) {
  return (str || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function toleranceFor(len) {
  if (len <= 3) return 0;
  if (len <= 6) return 1;
  return 2;
}

function levenshteinWithin(a, b, maxDist) {
  const m = a.length;
  const n = b.length;
  if (Math.abs(m - n) > maxDist) return maxDist + 1;
  if (maxDist === 0) return a === b ? 0 : 1;
  if (m === 0) return n;
  if (n === 0) return m;

  const dp = new Array(n + 1);
  for (let j = 0; j <= n; j++) dp[j] = j;

  for (let i = 1; i <= m; i++) {
    let prev = dp[0];
    dp[0] = i;
    let rowMin = dp[0];
    const ca = a.charCodeAt(i - 1);

    for (let j = 1; j <= n; j++) {
      const temp = dp[j];
      const cost = ca === b.charCodeAt(j - 1) ? 0 : 1;
      const val = Math.min(prev + cost, dp[j] + 1, dp[j - 1] + 1);
      dp[j] = val;
      if (val < rowMin) rowMin = val;
      prev = temp;
    }
    if (rowMin > maxDist) return maxDist + 1;
  }
  return dp[n];
}

function parseCSV(text) {
  text = text.replace(/^\uFEFF/, "");
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const next = text[i + 1];

    if (inQuotes) {
      if (c === '"' && next === '"') {
        field += '"';
        i++;
      } else if (c === '"') {
        inQuotes = false;
      } else {
        field += c;
      }
    } else {
      if (c === '"') {
        inQuotes = true;
      } else if (c === ",") {
        row.push(field);
        field = "";
      } else if (c === "\r") {
        // ignore
      } else if (c === "\n") {
        row.push(field);
        rows.push(row);
        row = [];
        field = "";
      } else {
        field += c;
      }
    }
  }
  if (field.length > 0 || row.length > 0) {
    row.push(field);
    rows.push(row);
  }

  const cleanRows = rows.filter(r => r.some(cell => cell.trim() !== ""));
  if (cleanRows.length === 0) return [];

  const header = cleanRows[0].map(h => h.trim().toLowerCase());
  const items = [];
  for (let i = 1; i < cleanRows.length; i++) {
    const cells = cleanRows[i];
    const obj = {};
    for (let idx = 0; idx < header.length; idx++) {
      obj[header[idx]] = (cells[idx] || "").trim();
    }
    items.push(obj);
  }
  return items;
}

const HTML_ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

function escapeHTML(str) {
  return String(str || "").replace(/[&<>"']/g, ch => HTML_ESCAPE_MAP[ch]);
}

function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function accentPattern(char) {
  const map = {
    a: "[aàâäá]",
    e: "[eéèêë]",
    i: "[iîïí]",
    o: "[oôöó]",
    u: "[uûüú]",
    c: "[cç]",
    n: "[nñ]",
  };
  return map[char] || escapeRegExp(char);
}

function highlight(text, queryWords) {
  const raw = String(text || "");
  if (!raw) return "";

  const words = Array.from(new Set((queryWords || []).filter(w => w.length >= 2)))
    .sort((a, b) => b.length - a.length);

  if (words.length === 0) return escapeHTML(raw);

  const pattern = words
    .map(w => w.split("").map(accentPattern).join(""))
    .join("|");
  const re = new RegExp(pattern, "gi");

  let result = "";
  let lastIndex = 0;
  let match;
  while ((match = re.exec(raw)) !== null) {
    if (match[0].length === 0) {
      re.lastIndex++;
      continue;
    }
    result += escapeHTML(raw.slice(lastIndex, match.index));
    result += "<mark>" + escapeHTML(match[0]) + "</mark>";
    lastIndex = re.lastIndex;
  }
  result += escapeHTML(raw.slice(lastIndex));
  return result;
}

// ---------------------------------------------------------------
// Classification des statuts AMMPS (Maroc)
// ---------------------------------------------------------------

function classifyMedicamentStatus(statut) {
  const raw = (statut || "").trim();
  const norm = normalize(raw);

  if (norm === "commercialise") {
    return {
      category: "available",
      priority: 0,
      badgeText: "✓ Disponible — Commercialisé",
      shortTag: "✓ Dispo",
    };
  }
  if (norm === "commercialise ao") {
    return {
      category: "restricted",
      priority: 1,
      badgeText: "⚠ Hôpital / Marché public (AO)",
      shortTag: "⚠ AO",
    };
  }
  if (norm === "commercialise export") {
    return {
      category: "restricted",
      priority: 1,
      badgeText: "⚠ Réservé à l'Export",
      shortTag: "⚠ Export",
    };
  }
  if (norm === "commercialise ao export") {
    return {
      category: "restricted",
      priority: 1,
      badgeText: "⚠ Hôpital / Export",
      shortTag: "⚠ AO/Exp",
    };
  }
  if (norm === "amm sans prix") {
    return {
      category: "restricted",
      priority: 1,
      badgeText: "⚠ AMM sans prix officine",
      shortTag: "⚠ Sans prix",
    };
  }
  if (norm.includes("fixation de prix")) {
    return {
      category: "restricted",
      priority: 1,
      badgeText: "⏳ Prix en cours de fixation",
      shortTag: "⏳ En cours",
    };
  }
  if (norm.includes("non commercialise")) {
    return {
      category: "unavailable",
      priority: 2,
      badgeText: "✕ Indisponible — Non commercialisé",
      shortTag: "✕ Non comm.",
    };
  }
  if (norm.includes("retire")) {
    return {
      category: "unavailable",
      priority: 2,
      badgeText: "✕ Indisponible — Retiré du marché",
      shortTag: "✕ Retiré",
    };
  }
  if (norm.includes("suspendu")) {
    return {
      category: "unavailable",
      priority: 2,
      badgeText: "✕ Indisponible — Suspendu",
      shortTag: "✕ Suspendu",
    };
  }
  if (/rupture|indisponible|arret/.test(norm)) {
    return {
      category: "unavailable",
      priority: 2,
      badgeText: "✕ Indisponible — " + raw,
      shortTag: "✕ Indispo",
    };
  }
  return {
    category: "restricted",
    priority: 1,
    badgeText: raw || "Statut non précisé",
    shortTag: raw || "Autre",
  };
}

// ---------------------------------------------------------------
// Stockage local : taille de texte, favoris ★, recherches récentes
// ---------------------------------------------------------------

const STORAGE_FONT_KEY = "para_font_large_v1";
const STORAGE_RECENT_KEY = "para_recent_meds_v1";
const STORAGE_FAVS_KEY = "para_fav_meds_v1";

function readStorageArray(key, limit) {
  try {
    const parsed = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(parsed) ? parsed.slice(0, limit) : [];
  } catch {
    return [];
  }
}

function writeStorageArray(key, arr) {
  try {
    localStorage.setItem(key, JSON.stringify(arr));
  } catch {
    // Stockage indisponible
  }
}

function loadRecentSearches() {
  return readStorageArray(STORAGE_RECENT_KEY, 5);
}

function saveRecentSearch(term) {
  const clean = (term || "").trim();
  if (clean.length < 3) return;
  const current = loadRecentSearches().filter(item => normalize(item) !== normalize(clean));
  current.unshift(clean);
  writeStorageArray(STORAGE_RECENT_KEY, current.slice(0, 5));
}

function loadFavorites() {
  return readStorageArray(STORAGE_FAVS_KEY, 20);
}

function isFavorite(brandName) {
  const target = normalize(brandName);
  return loadFavorites().some(name => normalize(name) === target);
}

function toggleFavorite(brandName) {
  const target = normalize(brandName);
  const current = loadFavorites();
  const exists = current.some(name => normalize(name) === target);
  const next = exists
    ? current.filter(name => normalize(name) !== target)
    : [brandName, ...current].slice(0, 20);
  writeStorageArray(STORAGE_FAVS_KEY, next);
  return !exists;
}

function setupFontSizeToggle() {
  const btn = document.getElementById("font-toggle-btn");
  if (!btn) return;

  function applyState(isLarge) {
    document.documentElement.classList.toggle("font-large", isLarge);
    btn.setAttribute("aria-pressed", String(isLarge));
    const label = btn.querySelector(".font-toggle-label");
    if (label) label.textContent = isLarge ? "Texte normal" : "Grand texte";
  }

  let isLarge = false;
  try {
    isLarge = localStorage.getItem(STORAGE_FONT_KEY) === "1";
  } catch {
    isLarge = false;
  }
  applyState(isLarge);

  btn.addEventListener("click", () => {
    isLarge = !isLarge;
    applyState(isLarge);
    try {
      localStorage.setItem(STORAGE_FONT_KEY, isLarge ? "1" : "0");
    } catch {
      // ignore
    }
  });
}

// ---------------------------------------------------------------
// Pied de page & métadonnées de build
// ---------------------------------------------------------------

const sectionCounts = {};

function reportSectionCount(key, countText) {
  sectionCounts[key] = countText;
  const parts = [];
  if (sectionCounts.medicaments) parts.push(sectionCounts.medicaments);
  if (sectionCounts.aliments) parts.push(sectionCounts.aliments);
  if (sectionCounts.symptomes) parts.push(sectionCounts.symptomes);
  const el = document.getElementById("update-info");
  if (el) el.textContent = parts.join(" · ");
}

async function loadBuildMeta() {
  try {
    const res = await fetch("data/meta.json");
    if (!res.ok) return;
    const meta = await res.json();
    const el = document.getElementById("footer-meta");
    if (el && meta.built_at) {
      el.textContent = `Base AMMPS Maroc · MAJ ${meta.built_at} · Fonctionne hors connexion`;
    }
  } catch {
    // Facultatif
  }
}

function addDetail(dl, label, value, isHTML = false) {
  if (!value || value === "-") return;
  const dt = document.createElement("dt");
  dt.textContent = label;
  const dd = document.createElement("dd");
  if (isHTML) dd.innerHTML = value;
  else dd.textContent = value;
  dl.appendChild(dt);
  dl.appendChild(dd);
}

// ---------------------------------------------------------------
// Chargement & regroupement des médicaments (JSON rapide + repli CSV)
// ---------------------------------------------------------------

const availableBrandsBySubstance = new Map();

function finalizeGroupedMedicaments(groups) {
  availableBrandsBySubstance.clear();
  let totalPresentations = 0;

  for (const grp of groups) {
    totalPresentations += grp.items.length;
    grp._substanceNorm = normalize(grp.substance);
    grp._primaryNorm = normalize(grp.nom);

    const uniqueDosages = Array.from(new Set(grp.items.map(it => it.dosage).filter(Boolean))).join(" ");
    const searchStr = normalize(`${grp.nom} ${grp.substance} ${uniqueDosages}`);
    grp._search = searchStr;
    grp._words = searchStr ? searchStr.split(" ") : [];

    if (grp.availCount > 0) {
      grp._groupCategory = "available";
      grp._groupPriority = 0;
      if (grp._substanceNorm) {
        availableBrandsBySubstance.set(
          grp._substanceNorm,
          (availableBrandsBySubstance.get(grp._substanceNorm) || 0) + 1
        );
      }
    } else if (grp.restCount > 0) {
      grp._groupCategory = "restricted";
      grp._groupPriority = 1;
    } else {
      grp._groupCategory = "unavailable";
      grp._groupPriority = 2;
    }
  }

  return { groups, totalPresentations };
}

function hydrateFromMinJson(payload) {
  const statusInfos = (payload.statuses || []).map(classifyMedicamentStatus);
  const formes = payload.formes || [];
  const groups = (payload.groups || []).map(g => {
    const items = (g.i || []).map(tuple => {
      const [dosage, presentation, formeIdx, statusIdx] = tuple;
      const stInfo = statusInfos[statusIdx] || classifyMedicamentStatus("");
      return {
        dosage: dosage || "",
        presentation: presentation || "",
        forme: formes[formeIdx] || "",
        statut: (payload.statuses || [])[statusIdx] || "",
        statusInfo: stInfo,
        _dosageNorm: normalize(`${dosage || ""} ${formes[formeIdx] || ""}`),
      };
    });
    return {
      nom: g.n,
      substance: g.s,
      availCount: g.a || 0,
      restCount: g.r || 0,
      unavailCount: g.u || 0,
      items,
    };
  });
  return finalizeGroupedMedicaments(groups);
}

function groupFromRawCsvRows(rows) {
  const map = new Map();
  for (const r of rows) {
    const stInfo = classifyMedicamentStatus(r.statut);
    const key = `${normalize(r.nom)}||${normalize(r.substance)}`;
    if (!map.has(key)) {
      map.set(key, {
        nom: r.nom,
        substance: r.substance,
        availCount: 0,
        restCount: 0,
        unavailCount: 0,
        items: [],
      });
    }
    const grp = map.get(key);
    if (stInfo.category === "available") grp.availCount++;
    else if (stInfo.category === "restricted") grp.restCount++;
    else grp.unavailCount++;

    const dosage = r.dosage === "-" ? "" : r.dosage;
    const forme = r.forme === "-" ? "" : r.forme;
    const presentation = r.presentation === "-" ? "" : r.presentation;
    grp.items.push({
      dosage,
      presentation,
      forme,
      statut: r.statut,
      statusInfo: stInfo,
      _dosageNorm: normalize(`${dosage} ${forme}`),
    });
  }
  const groups = Array.from(map.values());
  for (const grp of groups) {
    grp.items.sort(
      (a, b) =>
        a.statusInfo.priority - b.statusInfo.priority ||
        a.dosage.localeCompare(b.dosage, "fr")
    );
  }
  return finalizeGroupedMedicaments(groups);
}

async function loadMedicamentsDataset() {
  try {
    const res = await fetch("data/medicaments.min.json");
    if (res.ok) {
      const payload = await res.json();
      if (payload && Array.isArray(payload.groups)) {
        return hydrateFromMinJson(payload);
      }
    }
  } catch {
    // Repli automatique sur medicaments.csv
  }

  const csvRes = await fetch("medicaments.csv");
  if (!csvRes.ok) throw new Error("Base médicaments introuvable");
  const text = await csvRes.text();
  return groupFromRawCsvRows(parseCSV(text));
}

// ---------------------------------------------------------------
// Moteur de scoring partagé
// ---------------------------------------------------------------

function scoreRecord(item, queryNorm, queryWords) {
  if (item._primaryNorm.startsWith(queryNorm)) return 0;
  if (item._search.includes(queryNorm)) return 1;

  const targetWords = item._words;
  let fuzzyUsed = false;

  for (let i = 0; i < queryWords.length; i++) {
    const qw = queryWords[i];
    const tol = toleranceFor(qw.length);
    let matched = false;
    let exactPrefix = false;

    for (let j = 0; j < targetWords.length; j++) {
      const tw = targetWords[j];
      if (tw.startsWith(qw)) {
        matched = true;
        exactPrefix = true;
        break;
      }
      if (tol > 0 && levenshteinWithin(qw, tw, tol) <= tol) {
        matched = true;
      }
    }

    if (!matched) return null;
    if (!exactPrefix) fuzzyUsed = true;
  }

  return fuzzyUsed ? 3 : 2;
}

// ---------------------------------------------------------------
// Section MÉDICAMENTS (spécialités regroupées + favoris ★)
// ---------------------------------------------------------------

const PAGE_SIZE = 25;
const INITIAL_PRES_VISIBLE = 4;

function createMedicamentsSection() {
  const els = {
    input: document.getElementById("search-input-medicaments"),
    clearBtn: document.querySelector('.clear-btn[data-clear="medicaments"]'),
    results: document.getElementById("results-medicaments"),
    moreWrap: document.getElementById("more-wrap-medicaments"),
    moreBtn: document.getElementById("more-btn-medicaments"),
    status: document.getElementById("status-line-medicaments"),
    empty: document.getElementById("empty-state-medicaments"),
    noResults: document.getElementById("no-results-medicaments"),
    loadError: document.getElementById("load-error-medicaments"),
    filterBar: document.getElementById("filter-bar-medicaments"),
    recentWrap: document.getElementById("recent-searches-medicaments"),
    favWrap: document.getElementById("favorites-medicaments"),
    contextBanner: document.getElementById("context-banner-medicaments"),
  };

  let groups = [];
  let dataReady = false;
  let debounceTimer = null;
  let activeFilter = "all"; // "all" | "available" | "unavailable"
  let currentMatches = [];
  let currentQueryWords = [];
  let renderedCount = 0;

  function renderFavoritesChips() {
    if (!els.favWrap) return;
    const favs = loadFavorites();
    els.favWrap.innerHTML = "";
    if (favs.length === 0) {
      els.favWrap.hidden = true;
      return;
    }
    els.favWrap.hidden = false;

    const title = document.createElement("p");
    title.className = "chips-title";
    title.textContent = "★ Mes favoris :";
    els.favWrap.appendChild(title);

    const list = document.createElement("div");
    list.className = "chips-list";
    for (const name of favs) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn chip-favorite";
      btn.textContent = "★ " + name;
      btn.addEventListener("click", () => setQuery(name, { filter: "all" }));
      list.appendChild(btn);
    }
    els.favWrap.appendChild(list);
  }

  function renderRecentChips() {
    if (!els.recentWrap) return;
    const recents = loadRecentSearches();
    els.recentWrap.innerHTML = "";
    if (recents.length === 0) {
      els.recentWrap.hidden = true;
      return;
    }
    els.recentWrap.hidden = false;

    const title = document.createElement("p");
    title.className = "chips-title";
    title.textContent = "Recherches récentes :";
    els.recentWrap.appendChild(title);

    const list = document.createElement("div");
    list.className = "chips-list";
    for (const term of recents) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn chip-recent";
      btn.textContent = term;
      btn.addEventListener("click", () => setQuery(term, { filter: "all" }));
      list.appendChild(btn);
    }
    els.recentWrap.appendChild(list);
  }

  function clearContextBanner() {
    els.contextBanner.hidden = true;
    els.contextBanner.innerHTML = "";
  }

  function showContextBanner(text) {
    els.contextBanner.innerHTML = "";
    const span = document.createElement("span");
    span.textContent = text;
    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "banner-reset-btn";
    resetBtn.textContent = "✕ Effacer";
    resetBtn.addEventListener("click", resetSearch);
    els.contextBanner.appendChild(span);
    els.contextBanner.appendChild(resetBtn);
    els.contextBanner.hidden = false;
  }

  function setFilterUI(val) {
    activeFilter = val;
    els.filterBar.querySelectorAll(".filter-btn").forEach(btn => {
      const selected = btn.dataset.filter === val;
      btn.classList.toggle("active", selected);
      btn.setAttribute("aria-pressed", String(selected));
    });
  }

  function updateFilterCounts(list) {
    let avail = 0;
    let nonAvail = 0;
    for (const g of list) {
      if (g.availCount > 0) avail++;
      if (g.restCount + g.unavailCount > 0) nonAvail++;
    }
    const set = (f, n) => {
      const el = els.filterBar.querySelector(`[data-filter="${f}"] .filter-count`);
      if (el) el.textContent = n.toLocaleString("fr-FR");
    };
    set("all", list.length);
    set("available", avail);
    set("unavailable", nonAvail);
  }

  function filterGroups(list) {
    if (activeFilter === "available") return list.filter(g => g.availCount > 0);
    if (activeFilter === "unavailable") return list.filter(g => g.restCount + g.unavailCount > 0);
    return list;
  }

  function getVisiblePresentations(grp, queryWords) {
    let items = grp.items;
    if (activeFilter === "available") {
      items = items.filter(it => it.statusInfo.category === "available");
    } else if (activeFilter === "unavailable") {
      items = items.filter(it => it.statusInfo.category !== "available");
    }

    // Remonte en premier les dosages qui correspondent directement à un mot saisi (ex: "500")
    if (queryWords.length > 0) {
      const numericOrDosage = queryWords.filter(w => /\d/.test(w));
      if (numericOrDosage.length > 0) {
        items = [...items].sort((a, b) => {
          const aHit = numericOrDosage.some(w => a._dosageNorm.includes(w)) ? 0 : 1;
          const bHit = numericOrDosage.some(w => b._dosageNorm.includes(w)) ? 0 : 1;
          if (aHit !== bHit) return aHit - bHit;
          return a.statusInfo.priority - b.statusInfo.priority;
        });
      }
    }
    return items;
  }

  function createPresentationRow(it, queryWords) {
    const li = document.createElement("li");
    li.className = `pres-item pres-${it.statusInfo.category}`;

    const main = document.createElement("div");
    main.className = "pres-main";

    const dosageLine = document.createElement("p");
    dosageLine.className = "pres-dosage";
    const dosageText = it.dosage || it.forme || "Présentation standard";
    dosageLine.innerHTML = highlight(dosageText, queryWords);
    main.appendChild(dosageLine);

    const metaParts = [];
    if (it.dosage && it.forme) metaParts.push(it.forme);
    if (it.presentation) metaParts.push(it.presentation);
    if (metaParts.length > 0) {
      const meta = document.createElement("p");
      meta.className = "pres-meta";
      meta.textContent = metaParts.join(" · ");
      main.appendChild(meta);
    }

    const tag = document.createElement("span");
    tag.className = `pres-tag tag-${it.statusInfo.category}`;
    tag.textContent = it.statusInfo.shortTag;

    li.appendChild(main);
    li.appendChild(tag);
    return li;
  }

  function renderSpecialtyCard(grp, queryWords) {
    const visibleItems = getVisiblePresentations(grp, queryWords);
    const nonAvailCount = grp.restCount + grp.unavailCount;

    // Catégorie visuelle de la carte selon le filtre actif
    let cardCat = grp._groupCategory;
    if (activeFilter === "unavailable") {
      cardCat = grp.unavailCount > 0 ? "unavailable" : "restricted";
    } else if (activeFilter === "available") {
      cardCat = "available";
    }

    const card = document.createElement("article");
    card.className = `card med-card status-${cardCat}`;

    // Ligne supérieure : statut + bouton favori ★
    const topRow = document.createElement("div");
    topRow.className = "card-top-row";

    const badgesWrap = document.createElement("div");
    badgesWrap.className = "status-badges-wrap";

    const mainPill = document.createElement("span");
    mainPill.className = `status-pill status-${cardCat}`;
    if (cardCat === "available") {
      mainPill.textContent =
        grp.availCount === 1
          ? "✓ Disponible — Commercialisé"
          : `✓ Disponible (${grp.availCount} présentations)`;
    } else if (visibleItems.length === 1) {
      mainPill.textContent = visibleItems[0].statusInfo.badgeText;
    } else {
      const firstStatus = visibleItems[0] ? visibleItems[0].statusInfo.badgeText : "Indisponible";
      mainPill.textContent = `${firstStatus} (${visibleItems.length})`;
    }
    badgesWrap.appendChild(mainPill);

    if (activeFilter === "all" && grp.availCount > 0 && nonAvailCount > 0) {
      const subPill = document.createElement("span");
      subPill.className = "status-subpill";
      subPill.textContent = `+ ${nonAvailCount} non dispo`;
      badgesWrap.appendChild(subPill);
    }

    const favActive = isFavorite(grp.nom);
    const favBtn = document.createElement("button");
    favBtn.type = "button";
    favBtn.className = "fav-btn";
    favBtn.setAttribute("aria-pressed", String(favActive));
    favBtn.setAttribute("aria-label", favActive ? `Retirer ${grp.nom} des favoris` : `Ajouter ${grp.nom} aux favoris`);
    favBtn.textContent = favActive ? "★" : "☆";
    favBtn.addEventListener("click", () => {
      const nowFav = toggleFavorite(grp.nom);
      favBtn.setAttribute("aria-pressed", String(nowFav));
      favBtn.setAttribute("aria-label", nowFav ? `Retirer ${grp.nom} des favoris` : `Ajouter ${grp.nom} aux favoris`);
      favBtn.textContent = nowFav ? "★" : "☆";
      renderFavoritesChips();
    });

    topRow.appendChild(badgesWrap);
    topRow.appendChild(favBtn);
    card.appendChild(topRow);

    // Nom spécialité + DCI
    const title = document.createElement("h2");
    title.className = "card-title";
    title.innerHTML = highlight(grp.nom, queryWords);
    card.appendChild(title);

    if (grp.substance && grp.substance !== "-") {
      const sub = document.createElement("p");
      sub.className = "card-subtitle";
      sub.innerHTML = highlight(grp.substance, queryWords);
      card.appendChild(sub);
    }

    // Liste des présentations (max 4 visibles par défaut, dépliable en 1 clic)
    const presList = document.createElement("ul");
    presList.className = "pres-list";

    const initialSlice = visibleItems.slice(0, INITIAL_PRES_VISIBLE);
    for (const it of initialSlice) {
      presList.appendChild(createPresentationRow(it, queryWords));
    }
    card.appendChild(presList);

    if (visibleItems.length > INITIAL_PRES_VISIBLE) {
      const remainingCount = visibleItems.length - INITIAL_PRES_VISIBLE;
      let expanded = false;
      const extraNodes = [];

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "expand-pres-btn";
      toggleBtn.textContent = `+ Voir les ${remainingCount} autre${remainingCount > 1 ? "s" : ""} présentation${remainingCount > 1 ? "s" : ""}`;
      toggleBtn.addEventListener("click", () => {
        expanded = !expanded;
        if (expanded) {
          if (extraNodes.length === 0) {
            for (let i = INITIAL_PRES_VISIBLE; i < visibleItems.length; i++) {
              extraNodes.push(createPresentationRow(visibleItems[i], queryWords));
            }
          }
          const frag = document.createDocumentFragment();
          for (const node of extraNodes) frag.appendChild(node);
          presList.appendChild(frag);
          toggleBtn.textContent = "Réduire les présentations";
        } else {
          for (const node of extraNodes) node.remove();
          toggleBtn.textContent = `+ Voir les ${remainingCount} autre${remainingCount > 1 ? "s" : ""} présentation${remainingCount > 1 ? "s" : ""}`;
        }
      });
      card.appendChild(toggleBtn);
    }

    // Bouton équivalents disponibles (même DCI)
    if (grp._substanceNorm && grp.substance && grp.substance !== "-") {
      const totalAvailBrands = availableBrandsBySubstance.get(grp._substanceNorm) || 0;
      const otherAvailBrands = grp.availCount > 0 ? totalAvailBrands - 1 : totalAvailBrands;

      if (otherAvailBrands > 0) {
        const eqBtn = document.createElement("button");
        eqBtn.type = "button";
        eqBtn.className =
          grp.availCount > 0
            ? "equiv-btn equiv-btn-secondary"
            : "equiv-btn equiv-btn-primary";
        eqBtn.textContent =
          grp.availCount > 0
            ? otherAvailBrands === 1
              ? "Voir 1 autre spécialité disponible (même DCI)"
              : `Voir les ${otherAvailBrands} autres spécialités disponibles (même DCI)`
            : otherAvailBrands === 1
              ? "Voir 1 équivalent disponible (même DCI)"
              : `Voir les ${otherAvailBrands} équivalents disponibles (même DCI)`;

        eqBtn.addEventListener("click", () => {
          setQuery(grp.substance, {
            filter: "available",
            banner: `Équivalents disponibles · ${grp.substance}`,
            scrollToTop: true,
          });
        });
        card.appendChild(eqBtn);
      } else if (grp.availCount === 0) {
        const noEq = document.createElement("p");
        noEq.className = "no-equiv-note";
        noEq.textContent = "Aucun équivalent commercialisé avec cette DCI dans la base AMMPS.";
        card.appendChild(noEq);
      }
    }

    return card;
  }

  function renderNextBatch() {
    const end = Math.min(renderedCount + PAGE_SIZE, currentMatches.length);
    const frag = document.createDocumentFragment();
    for (let i = renderedCount; i < end; i++) {
      frag.appendChild(renderSpecialtyCard(currentMatches[i], currentQueryWords));
    }
    els.results.appendChild(frag);
    renderedCount = end;

    const remaining = currentMatches.length - renderedCount;
    if (remaining > 0) {
      const nextChunk = Math.min(PAGE_SIZE, remaining);
      els.moreBtn.textContent = `Afficher ${nextChunk} spécialités de plus (reste ${remaining})`;
      els.moreWrap.hidden = false;
    } else {
      els.moreWrap.hidden = true;
    }
  }

  function runSearch(value) {
    const trimmed = value.trim();
    if (!dataReady) {
      els.status.textContent = "Chargement de la base médicaments...";
      return;
    }

    if (trimmed === "") {
      els.results.innerHTML = "";
      els.status.textContent = "";
      els.empty.hidden = false;
      els.noResults.hidden = true;
      els.moreWrap.hidden = true;
      clearContextBanner();
      updateFilterCounts(groups);
      renderFavoritesChips();
      renderRecentChips();
      return;
    }

    const normTrimmed = normalize(trimmed);
    if (normTrimmed.length < 2) {
      els.results.innerHTML = "";
      els.empty.hidden = false;
      els.noResults.hidden = true;
      els.moreWrap.hidden = true;
      els.status.textContent = "Tapez au moins 2 lettres pour lancer la recherche...";
      return;
    }

    els.empty.hidden = true;
    const queryWords = normTrimmed.split(" ").filter(Boolean);

    const scored = [];
    for (let i = 0; i < groups.length; i++) {
      const grp = groups[i];
      const sc = scoreRecord(grp, normTrimmed, queryWords);
      if (sc !== null) scored.push({ grp, sc });
    }

    scored.sort((a, b) => {
      const aExact = a.sc <= 1 ? 0 : 1;
      const bExact = b.sc <= 1 ? 0 : 1;
      if (aExact !== bExact) return aExact - bExact;
      if (a.grp._groupPriority !== b.grp._groupPriority) {
        return a.grp._groupPriority - b.grp._groupPriority;
      }
      if (a.sc !== b.sc) return a.sc - b.sc;
      return a.grp.nom.localeCompare(b.grp.nom, "fr");
    });

    const allMatched = scored.map(s => s.grp);
    updateFilterCounts(allMatched);
    const filtered = filterGroups(allMatched);

    currentMatches = filtered;
    currentQueryWords = queryWords;
    renderedCount = 0;
    els.results.innerHTML = "";

    if (filtered.length === 0) {
      els.noResults.hidden = false;
      els.status.textContent = "";
      els.moreWrap.hidden = true;
      return;
    }

    els.noResults.hidden = true;
    const presTotal = filtered.reduce((sum, g) => sum + getVisiblePresentations(g, queryWords).length, 0);
    const spWord = filtered.length === 1 ? "spécialité" : "spécialités";
    const prWord = presTotal === 1 ? "présentation" : "présentations";
    els.status.textContent = `${filtered.length.toLocaleString("fr-FR")} ${spWord} (${presTotal.toLocaleString("fr-FR")} ${prWord})`;

    renderNextBatch();

    if (allMatched.length > 0 && trimmed.length >= 3) {
      saveRecentSearch(trimmed);
    }
  }

  function setQuery(value, options = {}) {
    els.input.value = value;
    els.clearBtn.hidden = value.length === 0;
    if (options.filter) setFilterUI(options.filter);
    if (options.banner) showContextBanner(options.banner);
    else clearContextBanner();
    runSearch(value);
    if (options.scrollToTop) window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function resetSearch() {
    els.input.value = "";
    els.clearBtn.hidden = true;
    clearContextBanner();
    setFilterUI("all");
    runSearch("");
    els.input.focus();
  }

  els.input.addEventListener("input", () => {
    const val = els.input.value;
    clearContextBanner();
    els.clearBtn.hidden = val.length === 0;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => runSearch(val), 120);
  });

  els.input.addEventListener("keydown", e => {
    if (e.key === "Escape") resetSearch();
  });

  els.clearBtn.addEventListener("click", resetSearch);
  els.moreBtn.addEventListener("click", renderNextBatch);

  els.filterBar.querySelectorAll(".filter-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      setFilterUI(btn.dataset.filter);
      if (els.input.value.trim().length > 0) runSearch(els.input.value);
    });
  });

  const viewEl = document.getElementById("view-medicaments");
  viewEl.querySelectorAll("[data-suggest]").forEach(btn => {
    btn.addEventListener("click", () => setQuery(btn.dataset.suggest, { filter: "all" }));
  });

  loadMedicamentsDataset()
    .then(({ groups: loadedGroups, totalPresentations }) => {
      groups = loadedGroups;
      dataReady = true;
      updateFilterCounts(groups);
      renderFavoritesChips();
      renderRecentChips();
      reportSectionCount(
        "medicaments",
        `${groups.length.toLocaleString("fr-FR")} spécialités (${totalPresentations.toLocaleString("fr-FR")} présentations)`
      );
      if (els.input.value.trim().length > 0) runSearch(els.input.value);
    })
    .catch(err => {
      console.error(err);
      els.loadError.hidden = false;
      els.empty.hidden = true;
    });
}

// ---------------------------------------------------------------
// Section CSV générique (ALIMENTS & SYMPTÔMES)
// ---------------------------------------------------------------

function createCsvSection(cfg) {
  const key = cfg.key;
  const els = {
    input: document.getElementById(`search-input-${key}`),
    clearBtn: document.querySelector(`.clear-btn[data-clear="${key}"]`),
    results: document.getElementById(`results-${key}`),
    moreWrap: document.getElementById(`more-wrap-${key}`),
    moreBtn: document.getElementById(`more-btn-${key}`),
    status: document.getElementById(`status-line-${key}`),
    empty: document.getElementById(`empty-state-${key}`),
    noResults: document.getElementById(`no-results-${key}`),
    loadError: document.getElementById(`load-error-${key}`),
    browseAllBtn: document.getElementById(`browse-all-${key}`),
  };

  let data = [];
  let dataReady = false;
  let debounceTimer = null;
  let browseAllMode = false;
  let currentMatches = [];
  let currentQueryWords = [];
  let renderedCount = 0;

  function renderNextBatch() {
    const end = Math.min(renderedCount + PAGE_SIZE, currentMatches.length);
    const frag = document.createDocumentFragment();
    for (let i = renderedCount; i < end; i++) {
      frag.appendChild(cfg.renderCard(currentMatches[i], currentQueryWords));
    }
    els.results.appendChild(frag);
    renderedCount = end;

    const remaining = currentMatches.length - renderedCount;
    if (remaining > 0) {
      const nextChunk = Math.min(PAGE_SIZE, remaining);
      els.moreBtn.textContent = `Afficher ${nextChunk} résultats de plus (reste ${remaining})`;
      els.moreWrap.hidden = false;
    } else {
      els.moreWrap.hidden = true;
    }
  }

  function renderList(items, queryWords, label) {
    currentMatches = items;
    currentQueryWords = queryWords;
    renderedCount = 0;
    els.results.innerHTML = "";

    if (items.length === 0) {
      els.noResults.hidden = false;
      els.status.textContent = "";
      els.moreWrap.hidden = true;
      return;
    }

    els.noResults.hidden = true;
    els.status.textContent =
      label || (items.length === 1 ? "1 résultat trouvé" : `${items.length} résultats trouvés`);
    renderNextBatch();
  }

  function runSearch(value) {
    const trimmed = value.trim();
    if (!dataReady) {
      els.status.textContent = "Chargement...";
      return;
    }

    if (trimmed === "" && !browseAllMode) {
      els.results.innerHTML = "";
      els.status.textContent = "";
      els.empty.hidden = false;
      els.noResults.hidden = true;
      els.moreWrap.hidden = true;
      return;
    }

    if (trimmed === "" && browseAllMode) {
      els.empty.hidden = true;
      const sortedAll = [...data].sort((a, b) =>
        (a[cfg.sortField] || "").localeCompare(b[cfg.sortField] || "", "fr")
      );
      renderList(sortedAll, [], `Liste complète (${sortedAll.length})`);
      return;
    }

    els.empty.hidden = true;
    const norm = normalize(trimmed);
    const queryWords = norm.split(" ").filter(Boolean);
    const scored = [];

    for (const item of data) {
      const sc = scoreRecord(item, norm, queryWords);
      if (sc !== null) scored.push({ item, sc });
    }

    scored.sort(
      (a, b) =>
        a.sc - b.sc ||
        (a.item[cfg.sortField] || "").localeCompare(b.item[cfg.sortField] || "", "fr")
    );

    renderList(scored.map(s => s.item), queryWords);
  }

  function setQuery(val) {
    browseAllMode = false;
    els.input.value = val;
    els.clearBtn.hidden = val.length === 0;
    runSearch(val);
  }

  function resetSearch() {
    browseAllMode = false;
    els.input.value = "";
    els.clearBtn.hidden = true;
    runSearch("");
    els.input.focus();
  }

  els.input.addEventListener("input", () => {
    const val = els.input.value;
    browseAllMode = false;
    els.clearBtn.hidden = val.length === 0;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => runSearch(val), 120);
  });

  els.input.addEventListener("keydown", e => {
    if (e.key === "Escape") resetSearch();
  });

  els.clearBtn.addEventListener("click", resetSearch);
  els.moreBtn.addEventListener("click", renderNextBatch);

  if (els.browseAllBtn) {
    els.browseAllBtn.addEventListener("click", () => {
      browseAllMode = true;
      els.input.value = "";
      els.clearBtn.hidden = false;
      runSearch("");
    });
  }

  const viewEl = document.getElementById(`view-${key}`);
  viewEl.querySelectorAll("[data-suggest]").forEach(btn => {
    btn.addEventListener("click", () => setQuery(btn.dataset.suggest));
  });

  fetch(cfg.csvFile)
    .then(res => {
      if (!res.ok) throw new Error("CSV introuvable : " + cfg.csvFile);
      return res.text();
    })
    .then(text => {
      const rows = parseCSV(text);
      for (const row of rows) {
        const s = normalize(cfg.searchFields.map(f => row[f] || "").join(" "));
        row._search = s;
        row._words = s ? s.split(" ") : [];
        row._primaryNorm = normalize(row[cfg.sortField] || "");
      }
      data = rows;
      dataReady = true;
      reportSectionCount(key, `${data.length} ${cfg.countLabel}`);
      if (els.input.value.trim().length > 0) runSearch(els.input.value);
    })
    .catch(err => {
      console.error(err);
      els.loadError.hidden = false;
      els.empty.hidden = true;
    });
}

// ---------------------------------------------------------------
// Rendu des cartes ALIMENTS & SYMPTÔMES
// ---------------------------------------------------------------

function renderAlimentCard(a, queryWords) {
  const card = document.createElement("article");
  card.className = "card aliment-card";

  const title = document.createElement("h2");
  title.className = "card-title";
  title.innerHTML = highlight(a.aliment, queryWords);
  card.appendChild(title);

  if (a.agit_comme) {
    const subtitle = document.createElement("p");
    subtitle.className = "card-subtitle";
    subtitle.innerHTML = highlight(a.agit_comme, queryWords);
    card.appendChild(subtitle);
  }

  const dl = document.createElement("dl");
  dl.className = "card-details";
  if (a.substance_liee) addDetail(dl, "Proche de", highlight(a.substance_liee, queryWords), true);
  if (a.composants) addDetail(dl, "Composants", highlight(a.composants, queryWords), true);
  addDetail(dl, "Effet", a.effet);
  card.appendChild(dl);

  if (a.niveau_preuve) {
    const badge = document.createElement("span");
    badge.className = "badge aliment";
    badge.textContent = a.niveau_preuve;
    card.appendChild(badge);
  }

  if (a.precaution) {
    const isDanger = /À ÉVITER|INTERDIT|CONTRE-INDIQUÉ/i.test(a.precaution);
    const box = document.createElement("p");
    box.className = isDanger ? "precaution-box precaution-danger" : "precaution-box";
    box.innerHTML =
      `<strong>${isDanger ? "⚠ Interaction / Contre-indication : " : "Interactions & vigilance : "}</strong>` +
      highlight(a.precaution, queryWords);
    card.appendChild(box);
  }

  if (a.source) {
    const src = document.createElement("p");
    src.className = "card-source";
    src.textContent = "Référence : " + a.source;
    card.appendChild(src);
  }

  return card;
}

function renderSymptomeCard(s, queryWords) {
  const card = document.createElement("article");
  card.className = "card symptome-card";

  const title = document.createElement("h2");
  title.className = "card-title";
  title.innerHTML = highlight(s.symptome, queryWords);
  card.appendChild(title);

  const dl = document.createElement("dl");
  dl.className = "card-details";
  addDetail(dl, "Causes fréquentes", highlight(s.causes_possibles, queryWords), true);
  addDetail(dl, "Points clés", highlight(s.conseils, queryWords), true);
  if (s.pathologies_associees) {
    addDetail(dl, "Pistes cliniques", highlight(s.pathologies_associees, queryWords), true);
  }
  card.appendChild(dl);

  if (s.urgence) {
    const box = document.createElement("p");
    box.className = "urgence-box";
    const strong = document.createElement("strong");
    strong.textContent = "⚠ Signes de gravité : ";
    box.appendChild(strong);
    box.appendChild(document.createTextNode(s.urgence));
    card.appendChild(box);
  }

  if (s.source) {
    const src = document.createElement("p");
    src.className = "card-source";
    src.textContent = "Référence : " + s.source;
    card.appendChild(src);
  }

  return card;
}

// ---------------------------------------------------------------
// Navigation par onglets, Haut de page, Hors-ligne & MAJ PWA
// ---------------------------------------------------------------

function setupTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  buttons.forEach(btn => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.target;
      buttons.forEach(b => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll(".view").forEach(view => {
        view.hidden = view.id !== `view-${target}`;
      });
      window.scrollTo({ top: 0, behavior: "instant" });
    });
  });
}

function setupBackToTop() {
  const btn = document.getElementById("back-to-top");
  if (!btn) return;
  window.addEventListener(
    "scroll",
    () => {
      btn.hidden = window.scrollY < 320;
    },
    { passive: true }
  );
  btn.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
}

function setupOfflineIndicator() {
  const banner = document.getElementById("offline-banner");
  if (!banner) return;
  const sync = () => {
    banner.hidden = navigator.onLine !== false;
  };
  sync();
  window.addEventListener("online", sync);
  window.addEventListener("offline", sync);
}

function setupServiceWorker() {
  if (!("serviceWorker" in navigator)) return;

  const updateBanner = document.getElementById("update-banner");
  const reloadBtn = document.getElementById("update-reload-btn");
  let waitingWorker = null;
  let refreshing = false;

  function promptUpdate(worker) {
    waitingWorker = worker;
    if (updateBanner) updateBanner.hidden = false;
  }

  if (reloadBtn) {
    reloadBtn.addEventListener("click", () => {
      if (waitingWorker) {
        waitingWorker.postMessage({ type: "SKIP_WAITING" });
      } else {
        window.location.reload();
      }
    });
  }

  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (refreshing) return;
    refreshing = true;
    window.location.reload();
  });

  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("sw.js")
      .then(reg => {
        if (reg.waiting && navigator.serviceWorker.controller) {
          promptUpdate(reg.waiting);
        }
        reg.addEventListener("updatefound", () => {
          const nextWorker = reg.installing;
          if (!nextWorker) return;
          nextWorker.addEventListener("statechange", () => {
            if (nextWorker.state === "installed" && navigator.serviceWorker.controller) {
              promptUpdate(nextWorker);
            }
          });
        });
      })
      .catch(err => console.warn("Service worker non installé :", err));
  });
}

// ---------------------------------------------------------------
// Démarrage
// ---------------------------------------------------------------

setupFontSizeToggle();
setupTabs();
setupBackToTop();
setupOfflineIndicator();
loadBuildMeta();

createMedicamentsSection();

createCsvSection({
  key: "aliments",
  csvFile: "aliments.csv",
  countLabel: "aliments",
  searchFields: ["aliment", "agit_comme", "substance_liee", "composants", "precaution"],
  sortField: "aliment",
  renderCard: renderAlimentCard,
});

createCsvSection({
  key: "symptomes",
  csvFile: "symptomes.csv",
  countLabel: "symptômes",
  searchFields: ["symptome", "causes_possibles", "conseils", "pathologies_associees"],
  sortField: "symptome",
  renderCard: renderSymptomeCard,
});

setupServiceWorker();
