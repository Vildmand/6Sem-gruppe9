# Kort fortalt: Regner ud, hvor travlt hver sagsbehandler har, ved at sammenligne de forventede timer
# på deres sager med den tid, de har til rådighed.
#
# Hvor presset er hver sagsbehandler lige nu?
# Kør fra projektets rod (efter generate_data.py og train_model.py): python analyse/capacity.py
#
# Belastning = timer der skal bruges på de åbne sager / timer til rådighed de næste 18 uger.
# Over 100 % betyder for lidt tid, så sager bør flyttes til en kollega.
#
# Resultat: analyse/data/employee_load.csv (bruges på Power BI-siden "Ressourcer pr. person").
import csv
from pathlib import Path

FOLDER = Path(__file__).parent / "data"
HOURS_PER_WEEK = 10                 # timer til sagsarbejde pr. medarbejder pr. uge (resten er møder m.m.)
PROCESS_WEEKS = 18                  # Medicinrådets tidsbegrænsning: alt åbent arbejde skal nås inden for 18 uger

# Hvor stor en del af arbejdet er tilbage, når sagen står i hver status (vores antagelse).
WORK_LEFT = {"awaiting_plan": 1.0, "awaiting_application": 0.8, "ready_for_validation": 0.6,
             "awaiting_supplement": 0.7, "under_assessment": 0.3, "ready_for_meeting": 0.1}


def read(name):
    with open(FOLDER / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


cases, employees = read("cases.csv"), read("employees.csv")
hours = {row["case_id"]: int(row["predicted_hours"]) for row in read("forecast.csv")}   # fra ML-modellen

people = []
for e in employees:
    mine = [c for c in cases if c["employee_id"] == e["employee_id"]]
    left = sum(hours[c["case_id"]] * WORK_LEFT[c["status"]] for c in mine)
    available = HOURS_PER_WEEK * PROCESS_WEEKS
    people.append({"employee_name": e["employee_name"], "department": e["department"], "cases": len(mine),
                   "remaining_hours": round(left), "available_hours": available,
                   "utilization": round(left / available, 3)})

with open(FOLDER / "employee_load.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=people[0].keys())
    writer.writeheader()
    writer.writerows(people)

for p in people:
    print(f"{p['employee_name']:10} nu {p['utilization']:.0%}")
