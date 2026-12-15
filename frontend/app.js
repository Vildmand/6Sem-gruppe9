// Frontend-logik: almindelig JavaScript uden frameworks.
// Alle data hentes fra FastAPI via fetch(). Ressource-dashboardet ligger i Power BI, ikke her.
const API = "http://localhost:8000";

// Danske tekster for statusserne (koden bruger engelske navne).
const STATUS_TEXT = {
  awaiting_application: "Afventer ansøgning",
  ready_for_validation: "Klar til validering",
  awaiting_supplement: "Afventer supplement",
  under_assessment: "Under vurdering",
  meeting_scheduled: "Rådsmøde fastsat",
};

// Danske tekster for hændelserne i historikken.
const EVENT_TEXT = {
  request_received: "Anmodning modtaget fra MAP",
  application_received: "Ansøgning modtaget",
  supplement_requested: "Supplement anmodet",
  validation_approved: "Materiale godkendt",
  meeting_assigned: "Rådsmøde tilknyttet",
};

// De fire trin i procestrin-visningen. Afventer supplement er en sløjfe på trin 2.
const STEPS = ["Ansøgning", "Teknisk validering", "Vurdering", "Rådsmøde"];
const STEP_OF = {
  awaiting_application: 0, ready_for_validation: 1, awaiting_supplement: 1,
  under_assessment: 2, meeting_scheduled: 3,
};

// Reglerne bag de fire nøgletal. Samme regel bruges både til tallet og til filteret,
// så tallet på kortet altid passer med antallet af rækker i tabellen.
const FILTERS = {
  all:     { title: "Alle sager",               test: () => true },
  waiting: { title: "Afventer materiale",       test: c => c.status === "awaiting_application" || c.status === "awaiting_supplement" },
  ready:   { title: "Klar til mødeplanlægning", test: c => c.status === "under_assessment" && !c.meeting_id },
  overdue: { title: "Overskredet frist",        test: c => c.overdue },
};

const $ = (id) => document.getElementById(id);
let selectedId = null;        // den sag der vises i detaljerne
let allCases = [];            // seneste svar fra GET /sager (bruges af søgefelt og filter)
let activeFilter = "all";     // det nøgletal, der er valgt som filter

// ---------- Hjælpere ----------

// "2027-05-21" -> "21. maj 2027"
function formatDate(iso) {
  if (!iso) return "Ingen frist";
  return new Date(iso + "T00:00:00").toLocaleDateString("da-DK", { day: "numeric", month: "short", year: "numeric" });
}

function showError(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

// Kald API'et. Ved fejl vises en dansk besked, og der kastes en fejl så resten stopper.
async function api(path, method = "GET", body = null) {
  const options = { method, headers: { "Content-Type": "application/json" } };
  if (body) options.body = JSON.stringify(body);
  let response, data;
  try {
    response = await fetch(API + path, options);
    data = await response.json();
  } catch (error) {
    // Ingen forbindelse eller intet JSON-svar, fx hvis API'et ikke kører.
    setApiStatus(false);
    showError("Kan ikke få kontakt til API'et. Kører docker compose?");
    throw error;
  }
  setApiStatus(true);
  if (!response.ok) {
    const messages = { 404: "Sagen eller mødet findes ikke", 422: "Udfyld felterne korrekt" };
    // 409 har allerede en dansk tekst fra service.py (fx "Referencen findes allerede").
    const text = response.status === 409 ? data.detail : messages[response.status] || "Noget gik galt";
    showError(text);
    throw new Error(text);
  }
  showError("");
  return data;
}

function setApiStatus(ok) {
  $("api-status").textContent = ok ? "API forbundet" : "API ikke tilgængeligt";
  $("api-status").className = "api-status " + (ok ? "ok" : "down");
}

// Et lille element med tekst. textContent sikrer at tekst fra brugeren ikke kan køre som HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function statusPill(status) {
  return el("span", STATUS_TEXT[status], `pill ${status}`);
}

function deadlineText(c) {
  return c.overdue ? `${formatDate(c.deadline)} · overskredet` : formatDate(c.deadline);
}

// Lav en knap der kører en handling og derefter genindlæser siden.
function button(text, action, className = "") {
  const b = el("button", text, className);
  b.onclick = async () => {
    b.disabled = true;
    try { await action(); await loadCases(); } finally { b.disabled = false; }
  };
  return b;
}

// ---------- Nøgletal og sagsoversigt ----------

function renderKpis(cases) {
  const count = (name) => cases.filter(FILTERS[name].test).length;
  $("kpi-total").textContent = cases.length;
  $("kpi-waiting").textContent = count("waiting");
  $("kpi-ready").textContent = count("ready");
  $("kpi-overdue").textContent = count("overdue");
}

// Klik på et nøgletal: filtrér tabellen. Klik igen på det valgte: vis alle.
function setFilter(name) {
  activeFilter = activeFilter === name ? "all" : name;
  for (const card of document.querySelectorAll(".kpi")) {
    card.classList.toggle("active", card.dataset.filter === activeFilter);
  }
  $("table-title").textContent = FILTERS[activeFilter].title;
  renderTable();
}

function renderTable() {
  const query = $("search").value.trim().toLowerCase();
  const visible = allCases.filter(FILTERS[activeFilter].test).filter(c =>
    [c.reference, c.applicant, c.medicine].some(v => v.toLowerCase().includes(query)));
  $("case-rows").replaceChildren(...visible.map(c => {
    const tr = document.createElement("tr");
    const ref = el("td");
    ref.append(el("strong", c.reference), el("small", c.applicant));
    const status = el("td");
    status.append(statusPill(c.status));
    tr.append(ref, el("td", c.medicine), status, el("td", c.next_activity),
              el("td", deadlineText(c), c.overdue ? "overdue" : ""));
    if (c.case_id === selectedId) tr.className = "selected";
    tr.onclick = async () => {
      await showCase(c.case_id);
      $("detaljer").scrollIntoView({ behavior: "smooth", block: "nearest" });
    };
    return tr;
  }));
  $("empty").textContent = allCases.length === 0
    ? "Ingen sager endnu. Opret den første sag til højre."
    : "Ingen sager matcher filteret eller søgningen.";
  $("empty").hidden = visible.length > 0;
}

async function loadCases() {
  allCases = await api("/sager");
  renderKpis(allCases);
  renderTable();
  if (selectedId) await showCase(selectedId);
}

// Opret sag: læs formularen og send POST /sager.
async function createCase(event) {
  event.preventDefault();                       // undgå at siden genindlæses
  const form = new FormData(event.target);
  const body = Object.fromEntries(form);
  if (!body.application_date) body.application_date = null;
  const created = await api("/sager", "POST", body);
  event.target.reset();
  selectedId = created.case_id;
  await loadCases();
  $("detaljer").scrollIntoView({ behavior: "smooth" });
}

// ---------- Sagsdetaljer ----------

function renderSteps(status) {
  const current = STEP_OF[status];
  $("steps").replaceChildren(...STEPS.map((name, i) => {
    const li = el("li", name);
    if (i < current || status === "meeting_scheduled") li.className = "done";
    else if (i === current) li.className = status === "awaiting_supplement" ? "current waiting" : "current";
    if (i === 1 && status === "awaiting_supplement") li.append(el("small", "Afventer supplement"));
    return li;
  }));
}

async function showCase(caseId) {
  selectedId = caseId;
  const c = await api(`/sager/${caseId}`);
  const history = await api(`/sager/${caseId}/historik`);
  // Har brugeren klikket på en anden sag imens, så stop her, så vi ikke viser den forkerte sag.
  if (selectedId !== caseId) return;
  renderTable();                                  // markér den valgte række

  $("detaljer").hidden = false;
  $("details-title").textContent = `${c.reference} · ${c.medicine}`;
  $("details-applicant").textContent = c.applicant;
  $("details-status").replaceWith(Object.assign(statusPill(c.status), { id: "details-status" }));
  renderSteps(c.status);
  $("fact-next").textContent = c.next_activity;
  $("fact-deadline").textContent = deadlineText(c);
  $("fact-deadline").className = c.overdue ? "overdue" : "";
  $("fact-meeting").textContent = c.meeting_id ? formatDate(c.deadline) : "Ikke tilknyttet";

  // Kun de handlinger som den aktuelle status tillader.
  const actions = $("actions");
  actions.replaceChildren();
  if (c.status === "awaiting_application" || c.status === "awaiting_supplement") {
    const label = c.status === "awaiting_supplement" ? "Registrér supplement" : "Registrér ansøgning";
    actions.append(button(label, () => api(`/sager/${caseId}/ansoegning`, "POST"), "primary"));
  }
  if (c.status === "ready_for_validation") {
    actions.append(
      button("Godkend materiale", () => api(`/sager/${caseId}/validering`, "POST", { approved: true }), "primary"),
      button("Bed om supplement", () => api(`/sager/${caseId}/validering`, "POST", { approved: false }), "secondary"));
  }
  if (c.status === "under_assessment") {
    const meetings = await api("/raadsmoeder");
    if (selectedId !== caseId) return;            // samme tjek: brugeren kan have skiftet sag
    const select = el("select");
    select.setAttribute("aria-label", "Vælg rådsmøde");
    for (const m of meetings) select.add(new Option(formatDate(m.council_meeting_date), m.meeting_id));
    actions.append(select, button("Tilknyt rådsmøde",
      () => api(`/sager/${caseId}/raadsmoede`, "POST", { meeting_id: Number(select.value) }), "primary"));
  }
  if (!actions.children.length) actions.append(el("p", "Ingen handlinger. Sagen er klar til rådsmødet.", "hint"));

  // Historik som tidslinje: hændelse på dansk og tidspunkt (UTC), ældste først.
  $("history").replaceChildren(...history.map(e => {
    const li = el("li");
    li.append(el("strong", EVENT_TEXT[e.event_type] ?? e.event_type),
              el("small", e.created_at.replace("T", " ").replace("Z", " UTC")));
    return li;
  }));
}

// ---------- Start ----------

$("create-form").onsubmit = createCase;
$("search").oninput = renderTable;
for (const card of document.querySelectorAll(".kpi")) card.onclick = () => setFilter(card.dataset.filter);
loadCases();
