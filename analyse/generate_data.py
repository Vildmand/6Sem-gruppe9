# Kort fortalt: Laver opdigtede, men realistiske sager og medarbejdere, så dashboardet og modellen kan
# vises uden rigtige data.
#
# Laver en lille fake database til Power BI. Ingen rigtige data.
# Kør fra projektets rod: python analyse/generate_data.py
#
# Resultat i analyse/data/ (kan indlæses direkte i Power BI):
#   cases.csv      1-6 nuværende sager pr. sagsbehandler (højst 100) med de samme felter som webappen (status, næste
#                  aktivitet, frist, rådsmøde) plus medarbejder, afdeling, fagudvalg og tre oplysninger til ML
#   meetings.csv   rådsmøderne
#   employees.csv  5 testsagsbehandlere (gruppens fornavne) i 2 afdelinger med kapacitet
#   history.csv    80 afsluttede sager fra de sidste 2 år med kendt timeforbrug
#                  (træningsdata til ML og historik over afdelingernes belastning)
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

# Gør det muligt at importere app/ og genbruge domænereglerne, så status, næste aktivitet
# og frist i de fake data følger præcis de samme regler som webappen.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.domain import case as rules  # noqa: E402
from app.domain import timeline  # noqa: E402

random.seed(42)                         # samme "tilfældige" data hver gang
TODAY = date(2026, 12, 12)              # fast "i dag", så filerne altid bliver ens
FOLDER = Path(__file__).parent / "data"
FOLDER.mkdir(exist_ok=True)

# Danske statusnavne og procesrækkefølge til Power BI (samme tekster som i frontend).
STATUS_TEXT = {
    "awaiting_plan": "Afventer processpor",
    "awaiting_application": "Afventer ansøgning",
    "ready_for_validation": "Klar til validering",
    "awaiting_supplement": "Afventer supplement",
    "under_assessment": "Under vurdering",
    "ready_for_meeting": "Klar til rådsmøde",
}

# ---------- Rådsmøder: samme kalender som webappen (2026 og 2027) ----------
meetings = [{"meeting_id": i + 1, "council_meeting_date": d.isoformat(),
             "application_day": timeline.application_day(d).isoformat()}
            for i, d in enumerate(timeline.council_meetings(2026) + timeline.council_meetings(2027))]

# ---------- Afdelinger og fagudvalg ----------
# 2 afdelinger med 5 af Medicinrådets fagudvalg hver (medicinraadet.dk/om-os/organisation/fagudvalg).
COMMITTEES = {
    "Kræft": ["Brystkræft", "Lungekræft", "Lymfekræft", "Myelomatose", "Tyk- og endetarmskræft"],
    "Kronisk": ["Gigtsygdomme", "Inflammatoriske tarmsygdomme", "Multipel sklerose", "Psoriasis", "Type 2-diabetes"],
}
DEPARTMENTS = list(COMMITTEES)

# ---------- Medarbejdere: gruppens fornavne som testpersoner, 3 i Kræft og 2 i Kronisk ----------
NAMES = {"Brian": "Kræft", "Mie": "Kræft", "Nicklas": "Kræft", "René": "Kronisk", "Tobias": "Kronisk"}
employees = [{"employee_id": i + 1, "employee_name": name, "department": NAMES[name],
              "capacity_hours": 180}                  # 10 timer sagsarbejde om ugen i en 18-ugers periode
             for i, name in enumerate(NAMES)]


def workload():
    """Tre oplysninger der påvirker timeforbruget (bruges af ML-modellen)."""
    return {"supplements": random.choice([0, 0, 0, 1, 1, 2]),          # antal gange sendt retur
            "health_economic_model": random.choice([0, 1]),            # kræver sundhedsøkonomisk model
            "expert_committee_meeting_2": random.choice([0, 0, 1])}    # kræver andet fagudvalgsmøde


def hours(w):
    """Vores antagelse om timeforbrug, plus lidt tilfældig støj."""
    return (40 + 15 * w["supplements"] + 35 * w["health_economic_model"]
            + 25 * w["expert_committee_meeting_2"] + random.randint(-10, 10))


# ---------- Nuværende sager: 1-6 pr. sagsbehandler ----------
APPLICANTS = ["Demo Pharma", "Nordic Bio", "Alfa Medical", "Beta Therapeutics", "Gamma Health"]
assigned = [e for e in employees for _ in range(random.randint(1, 6))]
cases = []
# Rådsmøder hvis ansøgningsdag (18 uger før) lige er passeret eller kommer snart, og møder der er i gang nu.
UPCOMING = [m for m in meetings
            if -60 <= (timeline.application_day(date.fromisoformat(m["council_meeting_date"])) - TODAY).days <= 120]
RUNNING = [m for m in meetings
           if timeline.application_day(date.fromisoformat(m["council_meeting_date"])) <= TODAY
           < date.fromisoformat(m["council_meeting_date"])]
for i, employee in enumerate(assigned):
    status = random.choice(rules.STATUSES)
    meeting = application_date = None
    if status == "awaiting_plan":                                            # trin 1: intet rådsmøde endnu
        request_date = TODAY - timedelta(days=random.randint(0, 60))
    else:
        # Trin 2: mødet er tildelt, og anmodningen kom 90-150 dage før mødets ansøgningsdag.
        # Venter sagen på ansøgningen, er det et kommende møde. Ellers er sagen i et forløb, der kører nu,
        # og ansøgningen kom på ansøgningsdagen.
        meeting = random.choice(UPCOMING if status == "awaiting_application" else RUNNING)
        day = timeline.application_day(date.fromisoformat(meeting["council_meeting_date"]))
        request_date = day - timedelta(days=random.randint(90, 150))
        if status != "awaiting_application":
            application_date = day
    council_meeting_date = date.fromisoformat(meeting["council_meeting_date"]) if meeting else None
    deadline = timeline.deadline(status, council_meeting_date)              # samme regel som appen
    cases.append({
        "case_id": i + 1,
        "reference": f"EMS{i + 1:03d}",
        "applicant": random.choice(APPLICANTS),
        "medicine": f"Lægemiddel {chr(65 + i % 26)}{i + 1}",
        "application_date": application_date.isoformat() if application_date else "",
        "status": status,
        "status_text": STATUS_TEXT[status],
        "status_order": rules.STATUSES.index(status) + 1,   # 1-5 i procesrækkefølge
        "next_activity": timeline.next_activity(status),
        "deadline": deadline.isoformat() if deadline else "",
        "meeting_id": meeting["meeting_id"] if meeting else "",
        "employee_id": employee["employee_id"],
        "department": employee["department"],
        "committee": random.choice(COMMITTEES[employee["department"]]),
        **workload(),
    })

# ---------- 80 afsluttede sager fra de sidste 2 år (ML-træning og historik) ----------
# Kræft får flere sager end Kronisk, så historikken viser et fast mønster: Kræft er oftere presset.
DEPARTMENT_WEIGHTS = [0.65, 0.35]                  # samme rækkefølge som DEPARTMENTS
history = []
for i in range(80):
    w = workload()
    history.append({"department": random.choices(DEPARTMENTS, DEPARTMENT_WEIGHTS)[0],
                    "finished_date": (TODAY - timedelta(days=random.randint(12, 730))).isoformat(),
                    **w, "actual_hours": hours(w)})


def save(name, rows):
    """Gem en liste af dicts som CSV. utf-8-sig gør, at æøå vises rigtigt i Excel og Power BI."""
    with open(FOLDER / name, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


save("cases.csv", cases)
save("meetings.csv", meetings)
save("employees.csv", employees)
save("history.csv", history)
print(f"Gemte {len(cases)} sager, {len(meetings)} rådsmøder, {len(employees)} medarbejdere "
      f"og {len(history)} afsluttede sager i {FOLDER}")
