const API_BASE = location.origin + "/api";
const $ = (sel) => document.querySelector(sel);

function getApiKey() {
    return localStorage.getItem("glovo_api_key") || "";
}

function setApiKey(v) {
    v ? localStorage.setItem("glovo_api_key", v) : localStorage.removeItem("glovo_api_key");
}

function setStatus(msg) {
    const el = $("#status");
    if (el) el.textContent = msg || "";
}

async function fetchLastUpdate() {
    const res = await fetch(`${API_BASE}/scrapes`);
    if (!res.ok) throw new Error("Nie udało się pobrać scrapes");
    const scrapes = await res.json();
    if (!Array.isArray(scrapes) || scrapes.length === 0) return null;
    const latestSuccess = scrapes.find(s => s.success && s.finished_at);
    const latest = latestSuccess || scrapes[0];
    return latest.finished_at || latest.started_at || null;
}

function renderLastUpdate(isoStr) {
    const el = $("#lastUpdate");
    if (!el) return;
    if (!isoStr) {
        el.textContent = "Ostatnia aktualizacja: —";
        return;
    }
    const d = new Date(isoStr);
    const fmt = new Intl.DateTimeFormat("pl-PL", {dateStyle: "medium", timeStyle: "short"});
    el.textContent = `Ostatnia aktualizacja: ${fmt.format(d)}`;
}

// --- SORT HELPERS ---
const PRICE_RE = /\d+(?:[.,]\d+)?/;
const PROVIDER_ORDER = {glovo: 0, pyszne: 1}; // reszta -> 99

const parsePrice = (s) => {
    if (!s) return Number.POSITIVE_INFINITY;
    const m = PRICE_RE.exec(s);
    return m ? parseFloat(m[0].replace(",", ".")) : Number.POSITIVE_INFINITY;
};
const provWeight = (prov) => PROVIDER_ORDER[(prov || "").trim().toLowerCase()] ?? 99;

// pobierz JSON z /api/stores i przestaw DOM w #stores w tej kolejności
async function reorderStoresDomByJson() {
    const res = await fetch(`${API_BASE}/stores`, {headers: {"Accept": "application/json"}});
    if (!res.ok) return; // cicho pomiń
    const json = await res.json();

    // posortuj JSON (provider -> cena -> nazwa)
    json.sort((a, b) => {
        const pa = provWeight(a.provider), pb = provWeight(b.provider);
        if (pa !== pb) return pa - pb;
        const ca = a.promotions?.length ? parsePrice(a.promotions[0].promo_price) : Number.POSITIVE_INFINITY;
        const cb = b.promotions?.length ? parsePrice(b.promotions[0].promo_price) : Number.POSITIVE_INFINITY;
        if (ca !== cb) return ca - cb;
        return (a.name || "").localeCompare(b.name || "", "pl", {sensitivity: "base"});
    });

    // mapuj po URL (fallback: po nazwie)
    const wantOrder = json.map(s => ({
        url: (s.url || "").toLowerCase(),
        name: (s.name || "").trim().toLowerCase()
    }));

    const container = document.querySelector("#stores");
    if (!container) return;
    const nodes = Array.from(container.children);

    // zbuduj indeks istniejących kart po href i nazwie
    const byUrl = new Map();
    const byName = new Map();
    for (const n of nodes) {
        const href = (n.querySelector("a[href]")?.href || "").toLowerCase();
        const name = (n.querySelector("h3, .storeinfo h3, [data-store-name]")?.textContent || "").trim().toLowerCase();
        if (href) byUrl.set(href, n);
        if (name) byName.set(name, n);
    }

    const frag = document.createDocumentFragment();
    for (const want of wantOrder) {
        let node = null;
        if (want.url) {
            // dopasuj pełny href albo końcówkę (gdy w JSON relatywny)
            node = byUrl.get(want.url) || nodes.find(n => (n.querySelector("a[href]")?.href || "").toLowerCase().endsWith(want.url));
        }
        if (!node && want.name) node = byName.get(want.name);
        if (node) frag.append(node);
    }
    // dołóż ewentualne nieznane (żeby nic nie znikło)
    for (const n of nodes) if (!frag.contains(n)) frag.append(n);

    container.innerHTML = "";
    container.append(frag);
}


async function reloadStoresPartial() {
    const res = await fetch("/ui/stores", {headers: {"Accept": "text/html"}});
    if (!res.ok) throw new Error("Nie udało się załadować sklepów");
    $("#stores").innerHTML = await res.text();
    await reorderStoresDomByJson();
    applyFilter();
}

async function startScrapeSSE() {
    // 1) start -> dostajemy job_id i token (tu sprawdzasz API key)
    const apiKey = getApiKey();
    if (!apiKey) throw new Error("Brak API key. Wpisz i zapisz klucz.");

    const startRes = await fetch(`${API_BASE}/scrape/start`, {
        method: "POST",
        headers: {"X-API-Key": apiKey}
    });
    if (!startRes.ok) throw new Error(await startRes.text());
    const {job_id, token} = await startRes.json();

    // 2) odpal stream SSE; query string, bo EventSource nie obsługuje custom headers
    const url = `${API_BASE}/scrape/stream?job_id=${encodeURIComponent(job_id)}&token=${encodeURIComponent(token)}`;
    return new Promise((resolve, reject) => {
        let done = false;
        const es = new EventSource(url, {withCredentials: false});

        es.onmessage = async (ev) => {
            try {
                const data = JSON.parse(ev.data);
                if (data.phase && data.progress != null) {
                    setStatus(data.message || `Pobieranie ${data.phase}... ${data.progress}%`);
                }
                if (data.phase === "done" || data.progress === 100) {
                    done = true;
                    es.close();
                    try {
                        await reloadStoresPartial();
                        const ts = await fetchLastUpdate();
                        renderLastUpdate(ts);
                    } catch (_) {
                    }
                    setStatus("Zakończono.");
                    resolve();
                }
            } catch (e) {
                // jeśli to koniec strumienia, wylecimy w onerror/close
            }
        };

        es.onerror = (e) => {
            // rozłączenie albo błąd połączenia
            if (!done) {
                es.close();
                reject(new Error("Połączenie przerwane"));
            }
        };
    });
}

const $all = (sel) => Array.from(document.querySelectorAll(sel));
const norm = (s) => (s || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, ""); // usuń ogonki

function applyFilter() {
  const q = norm(document.querySelector("#searchInput")?.value || "");
  const container = document.getElementById("stores");
  if (!container) return;
  // bierzemy każdy „kafelek” będący bezpośrednim dzieckiem kontenera
  const cards = Array.from(container.children);
  for (const card of cards) {
    const hit = !q || norm(card.textContent || "").includes(q);
    card.style.display = hit ? "" : "none";
  }
}

async function init() {
    const input = $("#apiKeyInput");
    const btn = $("#scrapeBtn");
    if (input) input.value = getApiKey();

    btn?.addEventListener("click", async () => {
        setApiKey(input?.value.trim());
        btn.disabled = true;
        setStatus("Inicjalizacja...");

        try {
            await startScrapeSSE();              // <- strumień z postępem
        } catch (err) {
            setStatus("Błąd: " + err.message);
        } finally {
            btn.disabled = false;
        }
    });

    // pierwszy render
    try {
        await reloadStoresPartial();
        applyFilter();
    } catch (e) {
        setStatus("Błąd: " + e.message);
    }

    try {
        const ts = await fetchLastUpdate();
        renderLastUpdate(ts);
    } catch (_) {
        renderLastUpdate(null);
    }

    document.querySelector("#searchInput")?.addEventListener("input", applyFilter);
}

init();
