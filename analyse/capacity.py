# Kort fortalt: Regner ud, hvor travlt hver sagsbehandler har, ved at sammenligne de forventede timer
# på deres sager med den tid, de har til rådighed, og hvilke uger timerne falder i.
#
# Hvor presset er hver sagsbehandler de næste 18 uger, og hvornår topper arbejdet?
# Kør fra projektets rod (efter generate_data.py og train_model.py): python analyse/capacity.py
#
# Sagens timer fordeles på trin og uger med webappens egen regel (app/domain/estimation.py):
# det meste ligger i Vurdering, de sidste 90 dage før rådsmødet, stigende frem mod mødet.
# Belastning = timer der falder i de næste 18 uger / timer til rådighed i de 18 uger.
# Over 100 % betyder for lidt tid, så sager bør flyttes til en kollega.
#
# Resultat (bruges på Power BI-siden "Ressourcer pr. person"):
#   analyse/data/employee_load.csv         belastning pr. person
#   analyse/data/employee_weekly_load.csv  timer pr. person pr. uge de næste 18 uger
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

# Genbrug webappens domæneregel, så Power BI og appen fordeler timerne ens.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.domain.estimation import ResourceEstimationService  # noqa: E402

FOLDER = Path(__file__).parent / "data"
TODAY = date(2026, 12, 12)          # samme faste "i dag" som generate_data.py og DAX-målingerne
HOURS_PER_WEEK = 10                 # timer til sagsarbejde pr. medarbejder pr. uge (resten er møder m.m.)
PROCESS_WEEKS = 18                  # Medicinrådets tidsbegrænsning: alt åbent arbejde skal nås inden for 18 uger

FIRST_WEEK = TODAY - timedelta(days=TODAY.weekday())                     # mandag i denne uge
WEEKS = [FIRST_WEEK + timedelta(weeks=i) for i in range(PROCESS_WEEKS)]
estimator = ResourceEstimationService()


def read(name):
    with open(FOLDER / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(FOLDER / name, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


cases, employees = read("cases.csv"), read("employees.csv")
hours = {row["case_id"]: int(row["predicted_hours"]) for row in read("forecast.csv")}   # fra ML-modellen
meeting_dates = {m["meeting_id"]: date.fromisoformat(m["council_meeting_date"]) for m in read("meetings.csv")}

people, weekly = [], []
for e in employees:
    mine = [c for c in cases if c["employee_id"] == e["employee_id"]]
    per_week = dict.fromkeys(WEEKS, 0.0)
    for c in mine:
        plan = estimator.weekly_plan(hours[c["case_id"]], c["status"], meeting_dates.get(c["meeting_id"]), TODAY)
        for week, h in plan.items():
            if week in per_week:                     # timer efter de 18 uger tæller ikke med endnu
                per_week[week] += h
    left = sum(estimator.remaining(hours[c["case_id"]], c["status"]) for c in mine)
    soon = sum(per_week.values())
    available = HOURS_PER_WEEK * PROCESS_WEEKS
    people.append({"employee_name": e["employee_name"], "department": e["department"], "cases": len(mine),
                   "remaining_hours": left, "hours_18_weeks": round(soon), "available_hours": available,
                   "utilization": round(soon / available, 3)})
    weekly += [{"employee_name": e["employee_name"], "department": e["department"], "week_start": w.isoformat(),
                "hours": round(h, 1), "available_hours": HOURS_PER_WEEK} for w, h in per_week.items()]

write("employee_load.csv", people)
write("employee_weekly_load.csv", weekly)

for p in people:
    rows = [r for r in weekly if r["employee_name"] == p["employee_name"]]
    peak = max(rows, key=lambda r: r["hours"])
    print(f"{p['employee_name']:10} {p['utilization']:.0%} af 18 uger, travlest uge {peak['week_start']} "
          f"({peak['hours']} t)")
