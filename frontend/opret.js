// Kort fortalt: Sender formularen på opret-siden til systemet og viser derefter den nye sag.
//
// Opret sag: send formularen som POST /sager og gå til sagsoverblikket med den nye sag åben.
const API = "http://localhost:8000";
const form = document.getElementById("create-form");
const error = document.getElementById("error");

// Forslag: anmodning i dag og ønsket dag 0 om 3 måneder (de kan ændres i formularen).
// Ønsket dag 0 kan ikke vælges inden for de første 3 måneder (90 dage) efter anmodningen.
const plus90 = (day) => new Date(new Date(day).getTime() + 90 * 86400000).toISOString().slice(0, 10);
form.request_date.value = new Date().toISOString().slice(0, 10);
form.request_date.onchange = () => {
  form.requested_day.min = plus90(form.request_date.value);
  if (form.requested_day.value < form.requested_day.min) form.requested_day.value = form.requested_day.min;
};
form.request_date.onchange();

form.onsubmit = async (event) => {
  event.preventDefault();                        // undgå at siden genindlæses
  try {
    const response = await fetch(`${API}/sager`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(response.status === 409 ? data.detail : "Udfyld felterne korrekt");
    location.href = `index.html?sag=${data.case_id}`;
  } catch (e) {
    error.textContent = e instanceof TypeError ? "Kan ikke få kontakt til API'et. Kører docker compose?" : e.message;
    error.hidden = false;
  }
};
