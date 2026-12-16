// Kort fortalt: Får sagsoverblikket til at virke: henter sagerne, viser dem og sender koordinatorens
// klik videre til systemet.
//
// Frontend-logik: almindelig JavaScript uden frameworks.
// Alle data hentes fra FastAPI via fetch(). Ressource-dashboardet ligger i Power BI, ikke her.
const API = "http://localhost:8000";

// Danske tekster for statusserne (koden bruger engelske navne).
const STATUS_TEXT = {
  awaiting_plan: "Afventer processpor",
  awaiting_application: "Afventer ansøgning",
  ready_for_validation: "Klar til validering",
  awaiting_supplement: "Afventer supplement",
  under_assessment: "Under vurdering",
  ready_for_meeting: "Klar til rådsmøde",
};

// Danske tekster for hændelserne i historikken.
const EVENT_TEXT = {
  request_received: "Anmodning modtaget fra ansøgerportalen",
  application_received: "Ansøgning modtaget",
  supplement_requested: "Supplement anmodet",
  validation_approved: "Materiale godkendt",
  meeting_assigned: "Rådsmøde og sagsbehandler tildelt (processpor)",
  assessment_approved: "Materialet vurderet tilstrækkeligt",
};

// De seks trin i forløbet. Tallet er det trin, sagen er nået til (0 = trin 1).
// Afventer supplement er en sløjfe tilbage til trin 3 (Ansøgning).
const STEPS = ["Anmodning", "Processpor", "Ansøgning", "Teknisk validering", "Vurdering", "Rådsmøde"];
const STEP_OF = {
  awaiting_plan: 1, awaiting_application: 2, awaiting_supplement: 2,
  ready_for_validation: 3, under_assessment: 4, ready_for_meeting: 5,
};

const $ = (id) => document.getElementById(id);
let selectedId = null;        // den sag der vises i detaljerne
let allCases = [];            // seneste svar fra GET /sager (bruges af søgefelt og filtre)
let activeFilter = "all";     // valgt nøgletal: all, waiting, ready eller overdue

// Samme regler som de fire nøgletal (og de fire tal i Power BI).
const FILTERS = {
  all: () => true,
  waiting: c => c.status === "awaiting_application" || c.status === "awaiting_supplement",
  ready: c => c.status === "awaiting_plan",
  overdue: c => c.overdue,
};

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

// En <select> ud fra [værdi, tekst, valgt på forhånd]-par.
function dropdown(label, items) {
  const select = el("select");
  select.setAttribute("aria-label", label);
  select.append(...items.map(([value, text, selected]) => {
    const option = el("option", text);
    option.value = value;
    option.selected = selected;
    return option;
  }));
  return select;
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
  const count = (name) => cases.filter(FILTERS[name]).length;
  $("kpi-total").textContent = cases.length;
  $("kpi-waiting").textContent = count("waiting");
  $("kpi-ready").textContent = count("ready");
  $("kpi-overdue").textContent = count("overdue");
}

// Klik på et nøgletal: filtrér tabellen. Klik igen (eller på "Sager i alt") viser alle.
function setFilter(name) {
  activeFilter = activeFilter === name ? "all" : name;
  document.querySelectorAll(".kpi").forEach(k => k.classList.toggle("active", k.dataset.filter === activeFilter));
  renderTable();
}

function renderTable() {
  const query = $("search").value.trim().toLowerCase();
  const visible = allCases.filter(c => FILTERS[activeFilter](c) &&
    [c.reference, c.applicant, c.medicine].some(v => v.toLowerCase().includes(query)));
  $("case-rows").replaceChildren(...visible.map(c => {
    const tr = document.createElement("tr");
    const ref = el("td");
    ref.append(el("strong", c.reference), el("small", c.applicant));
    const status = el("td");
    status.append(statusPill(c.status));
    tr.append(ref, el("td", c.medicine), status, el("td", c.caseworker ?? "–"), el("td", c.next_activity),
              el("td", deadlineText(c), c.overdue ? "overdue" : ""));
    if (c.case_id === selectedId) tr.className = "selected";
    tr.onclick = () => showCase(c.case_id);
    return tr;
  }));
  $("empty").textContent = allCases.length ? "Ingen sager matcher filteret." : "Ingen sager endnu. Opret den første med + øverst til højre.";
  $("empty").hidden = visible.length > 0;
}

async function loadCases() {
  allCases = await api("/sager");
  renderKpis(allCases);
  renderTable();
  if (selectedId) await showCase(selectedId);
}

// ---------- Sagsdetaljer ----------

function renderSteps(status) {
  const current = STEP_OF[status];
  $("steps").replaceChildren(...STEPS.map((name, i) => {
    const li = el("li", name);
    if (i < current) li.className = "done";
    else if (i === current) li.className = status === "awaiting_supplement" ? "current waiting" : "current";
    if (i === current && status === "awaiting_supplement") li.append(el("small", "Afventer supplement"));
    return li;
  }));
}

async function showCase(caseId) {
  selectedId = caseId;
  const c = await api(`/sager/${caseId}`);
  const history = await api(`/sager/${caseId}/historik`);
  const estimate = await api(`/sager/${caseId}/estimat`);
  // Har brugeren klikket på en anden sag imens, så stop her, så vi ikke viser den forkerte sag.
  if (selectedId !== caseId) return;
  renderTable();                                  // markér den valgte række

  $("detaljer").hidden = false;
  $("details-title").textContent = `${c.reference} · ${c.medicine}`;
  $("details-applicant").textContent = c.applicant;
  $("details-status").replaceWith(Object.assign(statusPill(c.status), { id: "details-status" }));
  renderSteps(c.status);
  $("fact-next").textContent = c.next_activity;
  $("fact-request").textContent = `${formatDate(c.request_date)} · ${formatDate(c.requested_day)}`;
  // Fristen er ansøgningsdagen, indtil ansøgningen er modtaget, og derefter rådsmødet.
  const kind = c.status === "awaiting_application" ? "Ansøgningsdag" : "Rådsmøde";
  $("fact-meeting").textContent = c.meeting_id ? `${kind} ${deadlineText(c)}` : "Rådsmøde tildeles i trin 2";
  $("fact-meeting").className = c.overdue ? "overdue" : "";
  $("fact-caseworker").textContent = c.caseworker ?? "Tildeles i trin 2";
  // ML-estimatet: hele sagens timer og den resterende del. Foreløbigt, indtil alle oplysninger kendes.
  $("fact-estimate").textContent = `${estimate.estimated_hours} t, heraf ${estimate.remaining_hours} t tilbage (trin: ${estimate.phase})`
    + (estimate.preliminary ? " (foreløbigt)" : "");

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
    // Trin 5: sagsbehandleren vurderer, om materialet er tilstrækkeligt til rådsmødet.
    actions.append(
      button("Tilstrækkeligt til rådsmødet", () => api(`/sager/${caseId}/vurdering`, "POST", { approved: true }), "primary"),
      button("Bed om supplement", () => api(`/sager/${caseId}/vurdering`, "POST", { approved: false }), "secondary"));
  }
  if (c.status === "awaiting_plan") {
    // API'et foreslår mødet tættest på ønsket dag 0 og sagsbehandleren med færrest resterende estimerede timer.
    // Passer det ikke, kan koordinatoren vælge et af de næste møder eller en anden sagsbehandler.
    // Mødelisten indeholder kun møder, der overholder 90-dages-reglen.
    const [meetings, workers] = await Promise.all([api(`/sager/${caseId}/raadsmoeder`), api("/sagsbehandlere")]);
    if (selectedId !== caseId) return;
    const meeting = dropdown("Vælg rådsmøde", meetings.map(m => [m.meeting_id, formatDate(m.council_meeting_date), m.suggested]));
    const worker = dropdown("Vælg sagsbehandler", workers.map(w => [w.name, `${w.name} (${w.cases} sager, ${w.remaining_hours} t tilbage, ${w.hours_next_weeks} t de næste 4 uger)`, w.suggested]));
    actions.append(meeting, worker, button("Tildel rådsmøde", () => api(`/sager/${caseId}/raadsmoede`, "POST",
      { meeting_id: Number(meeting.value), caseworker: worker.value }), "primary"));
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

$("search").oninput = renderTable;
document.querySelectorAll(".kpi").forEach(k => { k.onclick = () => setFilter(k.dataset.filter); });
// Kommer man fra "Opret sag" (+), står den nye sag i adressen (index.html?sag=7) og vises med det samme.
selectedId = Number(new URLSearchParams(location.search).get("sag")) || null;
$("today").textContent = new Date().toLocaleDateString("da-DK", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
loadCases();
