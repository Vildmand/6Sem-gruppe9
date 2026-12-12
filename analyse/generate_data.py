# Laver en lille fake database til Power BI: 100 opdigtede sager og 12 medarbejdere.
# Ingen rigtige data. Kør fra projektets rod: python analyse/generate_data.py
#
# Resultat (kan indlæses direkte i Power BI):
#   analyse/data/employees.csv  medarbejder, afdeling og kapacitet
#   analyse/data/cases.csv      sager med medarbejder, afdeling, status og timeforbrug
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)                         # samme "tilfældige" data hver gang
TODAY = date(2026, 12, 12)              # fast "i dag", så filerne altid bliver ens
FOLDER = Path(__file__).parent / "data"
FOLDER.mkdir(exist_ok=True)

# ---------- Medarbejdere: 3 i hver af 4 afdelinger (fagområder) ----------
DEPARTMENTS = ["Onkologi", "Hæmatologi", "Neurologi", "Infektionssygdomme"]
employees = []
for i in range(12):
    employees.append({
        "employee_id": i + 1,
        "employee_name": f"Sagsbehandler {i + 1:02d}",
        "department": DEPARTMENTS[i // 3],
        "capacity_hours": 360,          # timer til sagsarbejde i en 18-ugers periode (20 t/uge)
    })

# ---------- Sager ----------
APPLICANTS = ["Demo Pharma", "Nordic Bio", "Alfa Medical", "Beta Therapeutics", "Gamma Health"]
OPEN_STATUSES = ["awaiting_application", "ready_for_validation", "awaiting_supplement", "under_assessment"]

cases = []
for i in range(100):
    employee = random.choice(employees)
    supplements = random.choice([0, 0, 0, 1, 1, 2])        # antal gange sendt retur
    health_economic_model = random.choice([0, 1])          # kræver sundhedsøkonomisk model (1 = ja)
    expert_committee_meeting_2 = random.choice([0, 0, 1])  # krævede et andet fagudvalgsmøde (1 = ja)
    application_date = date(2026, 1, 1) + timedelta(days=random.randint(0, 540))
    # Rådsmødet ligger ca. 18 uger efter ansøgningen, plus 2 uger pr. supplering.
    council_meeting_date = application_date + timedelta(weeks=18 + 2 * supplements)

    # Vores antagelse om timeforbrug: hver ekstra opgave koster timer, plus lidt tilfældig støj.
    hours = (40 + 15 * supplements + 35 * health_economic_model
             + 25 * expert_committee_meeting_2 + random.randint(-10, 10))

    # Er rådsmødet overstået, er sagen afsluttet, og timeforbruget kendt.
    # Ellers er sagen åben, og timerne skal forudsiges af modellen.
    finished = council_meeting_date < TODAY
    cases.append({
        "case_id": i + 1,
        "reference": f"MAP-{i + 1:03d}",
        "applicant": random.choice(APPLICANTS),
        "medicine": f"Lægemiddel {chr(65 + i % 26)}{i + 1}",
        "department": employee["department"],
        "employee_id": employee["employee_id"],
        "status": "meeting_scheduled" if finished else random.choice(OPEN_STATUSES),
        "application_date": application_date.isoformat(),
        "council_meeting_date": council_meeting_date.isoformat(),
        "supplements": supplements,
        "health_economic_model": health_economic_model,
        "expert_committee_meeting_2": expert_committee_meeting_2,
        "actual_hours": hours if finished else "",          # tom = endnu ikke kendt
    })


def save(name, rows):
    """Gem en liste af dicts som CSV. utf-8-sig gør, at æøå vises rigtigt i Excel og Power BI."""
    with open(FOLDER / name, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


save("employees.csv", employees)
save("cases.csv", cases)
print(f"Gemte {len(employees)} medarbejdere og {len(cases)} sager i {FOLDER}")
