# Laver en lille fake database til Power BI. Ingen rigtige data.
# Kør fra projektets rod: python analyse/generate_data.py
#
# Resultat i analyse/data/ (kan indlæses direkte i Power BI):
#   cases.csv      100 nuværende sager med de samme felter som webappen (status, næste aktivitet, frist, rådsmøde)
#                  plus medarbejder og tre oplysninger, ML-modellen bruger
#   meetings.csv   rådsmøderne
#   employees.csv  12 sagsbehandlere i 4 afdelinger med kapacitet
#   history.csv    360 afsluttede sager fra de sidste 2 år med kendt timeforbrug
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
    "awaiting_plan": "Afventer vurderingsplan",
    "awaiting_application": "Afventer ansøgning",
    "ready_for_validation": "Klar til validering",
    "awaiting_supplement": "Afventer supplement",
    "under_assessment": "Under vurdering",
}

# ---------- Rådsmøder: samme kalender som webappen (2026 og 2027) ----------
meetings = [{"meeting_id": i + 1, "council_meeting_date": d.isoformat()}
            for i, d in enumerate(timeline.council_meetings(2026) + timeline.council_meetings(2027))]

# ---------- Medarbejdere: 3 i hver af 4 afdelinger (fagområder) ----------
DEPARTMENTS = ["Onkologi", "Hæmatologi", "Neurologi", "Infektionssygdomme"]
employees = [{"employee_id": i + 1, "employee_name": f"Sagsbehandler {i + 1:02d}",
              "department": DEPARTMENTS[i // 3],
              "capacity_hours": 360}                  # timer til sagsarbejde i en 18-ugers periode
             for i in range(12)]


def workload():
    """Tre oplysninger der påvirker timeforbruget (bruges af ML-modellen)."""
    return {"supplements": random.choice([0, 0, 0, 1, 1, 2]),          # antal gange sendt retur
            "health_economic_model": random.choice([0, 1]),            # kræver sundhedsøkonomisk model
            "expert_committee_meeting_2": random.choice([0, 0, 1])}    # kræver andet fagudvalgsmøde


def hours(w):
    """Vores antagelse om timeforbrug, plus lidt tilfældig støj."""
    return (40 + 15 * w["supplements"] + 35 * w["health_economic_model"]
            + 25 * w["expert_committee_meeting_2"] + random.randint(-10, 10))


# ---------- 100 nuværende sager ----------
APPLICANTS = ["Demo Pharma", "Nordic Bio", "Alfa Medical", "Beta Therapeutics", "Gamma Health"]
cases = []
for i in range(100):
    employee = random.choice(employees)
    status = random.choice(rules.STATUSES)
    request_date = TODAY - timedelta(days=random.randint(0, 150))          # anmodningen kom ind
    # Efter trin 2 har sagen et rådsmøde, som overholder 90-dages-reglen (et af de 3 første mulige).
    meeting = None
    if status != "awaiting_plan":
        earliest = timeline.earliest_meeting_date(request_date)
        meeting = random.choice([m for m in meetings if date.fromisoformat(m["council_meeting_date"]) >= earliest][:3])
    council_meeting_date = date.fromisoformat(meeting["council_meeting_date"]) if meeting else None
    # Ansøgningsdatoen findes først, når ansøgningen er modtaget (trin 3).
    application_date = None
    if status in ("ready_for_validation", "awaiting_supplement", "under_assessment"):
        application_date = min(TODAY, request_date + timedelta(days=random.randint(20, 60)))
    deadline = timeline.deadline(status, council_meeting_date)              # samme regel som appen
    cases.append({
        "case_id": i + 1,
        "reference": f"MAP-{i + 1:03d}",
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
        **workload(),
    })

# ---------- 360 afsluttede sager fra de sidste 2 år (ML-træning og historik) ----------
# Nogle afdelinger får flere sager end andre, så historikken viser et fast mønster:
# Infektionssygdomme og Onkologi er oftere pressede end Hæmatologi og Neurologi.
DEPARTMENT_WEIGHTS = [1.2, 0.8, 0.7, 1.4]          # samme rækkefølge som DEPARTMENTS
history = []
for i in range(360):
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
