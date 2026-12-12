// Frontend-logik: almindelig JavaScript uden frameworks.
// Alle data hentes fra FastAPI via fetch(). Dashboardet ligger i Power BI, ikke her.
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
    document.getElementById("error").textContent = "Kan ikke få kontakt til API'et. Prøv igen.";
    throw error;
  }
  if (!response.ok) {
    const messages = { 404: "Sagen eller mødet findes ikke", 422: "Udfyld felterne korrekt" };
    // 409 har allerede en dansk tekst fra service.py (fx "Referencen findes allerede").
    const text = response.status === 409 ? data.detail : messages[response.status] || "Noget gik galt";
    document.getElementById("error").textContent = text;
    throw new Error(text);
  }
  document.getElementById("error").textContent = "";
  return data;
}

// Lav en tabelrække. textContent sikrer at tekst fra brugeren ikke kan køre som HTML.
function row(values, onClick) {
  const tr = document.createElement("tr");
  for (const value of values) {
    const td = document.createElement("td");
    td.textContent = value ?? "-";
    tr.appendChild(td);
  }
  if (onClick) tr.onclick = onClick;
  return tr;
}

// Lav en knap der kører en handling og derefter genindlæser siden.
function button(text, action) {
  const b = document.createElement("button");
  b.textContent = text;
  b.onclick = async () => { await action(); await loadCases(); };
  return b;
}

// ---------- Sagsoversigt ----------

let selectedId = null;   // den sag der vises i detaljerne

async function loadCases() {
  const cases = await api("/sager");
  const tbody = document.getElementById("case-rows");
  tbody.replaceChildren(...cases.map(c =>
    row([c.reference, c.medicine, STATUS_TEXT[c.status], c.next_activity, c.deadline], () => showCase(c.case_id))));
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
}

// ---------- Sagsdetaljer ----------

// Udfyld ét af de fire nøglekort øverst i sagsdetaljerne (titel og undertekst).
function setCard(id, title, subtitle) {
  document.querySelector(`#${id} strong`).textContent = title;
  document.querySelector(`#${id} small`).textContent = subtitle;
}

async function showCase(caseId) {
  selectedId = caseId;
  const c = await api(`/sager/${caseId}`);
  const history = await api(`/sager/${caseId}/historik`);
  // Har brugeren klikket på en anden sag imens, så stop her, så vi ikke viser den forkerte sag.
  if (selectedId !== caseId) return;

  document.getElementById("detaljer").hidden = false;
  document.getElementById("details-title").textContent = `${c.reference} · ${c.medicine}`;
  setCard("card-case", c.reference, c.applicant);
  setCard("card-next", c.next_activity, c.deadline ? `Frist ${c.deadline}` : "Ingen frist");
  setCard("card-status", STATUS_TEXT[c.status], c.medicine);
  setCard("card-meeting", c.meeting_id ? `Møde ${c.meeting_id}` : "Ikke tilknyttet",
          c.meeting_id ? `Rådsmøde ${c.deadline}` : "Vælges efter validering");

  // Kun de handlinger som den aktuelle status tillader.
  const actions = document.getElementById("actions");
  actions.replaceChildren();
  if (c.status === "awaiting_application" || c.status === "awaiting_supplement") {
    actions.append(button("Registrér ansøgning", () => api(`/sager/${caseId}/ansoegning`, "POST")));
  }
  if (c.status === "ready_for_validation") {
    actions.append(
      button("Godkend materiale", () => api(`/sager/${caseId}/validering`, "POST", { approved: true })),
      button("Afvis (bed om supplement)", () => api(`/sager/${caseId}/validering`, "POST", { approved: false })));
  }
  if (c.status === "under_assessment") {
    const select = document.createElement("select");
    const meetings = await api("/raadsmoeder");
    if (selectedId !== caseId) return;            // samme tjek: brugeren kan have skiftet sag
    for (const m of meetings) select.add(new Option(m.council_meeting_date, m.meeting_id));
    actions.append(select, button("Tilknyt rådsmøde",
      () => api(`/sager/${caseId}/raadsmoede`, "POST", { meeting_id: Number(select.value) })));
  }

  // Historik som tabel: tidspunkt (UTC) og hændelse på dansk, ældste først.
  document.getElementById("history").replaceChildren(
    ...history.map(e => row([e.created_at.replace("T", " ").replace("Z", " UTC"), EVENT_TEXT[e.event_type]])));
}

// ---------- Start ----------

document.getElementById("create-form").onsubmit = createCase;
loadCases();
