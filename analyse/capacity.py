# Har hvert team (afdeling) timer nok til at nå sit arbejde inden fristerne?
# Kør fra projektets rod (efter generate_data.py og train_model.py): python analyse/capacity.py
#
# For hvert team og hvert kommende rådsmøde sammenligner vi:
#   behov       = de timer, der skal bruges på sager med frist senest den dag
#   til rådighed = teamets timer fra i dag og frem til den dag
# Begge tal er summeret fra i dag (kumulativt). Er behovet større end timerne, mangler teamet tid.
import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

FOLDER = Path(__file__).parent / "data"
TODAY = date(2026, 12, 12)          # samme "i dag" som generate_data.py
HOURS_PER_WEEK = 20                 # timer til sagsarbejde pr. medarbejder pr. uge (360 timer / 18 uger)
PROCESS_WEEKS = 18                  # Medicinrådets tidsbegrænsning

# Hvor stor en del af arbejdet er tilbage, når sagen står i hver status (vores antagelse).
WORK_LEFT = {"awaiting_application": 1.0, "ready_for_validation": 0.9, "awaiting_supplement": 0.8,
             "under_assessment": 0.6, "meeting_scheduled": 0.3}


def read(name):
    with open(FOLDER / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


cases, employees, meetings = read("cases.csv"), read("employees.csv"), read("meetings.csv")
hours = {row["case_id"]: int(row["predicted_hours"]) for row in read("forecast.csv")}   # fra ML-modellen
meeting_date = {m["meeting_id"]: date.fromisoformat(m["council_meeting_date"]) for m in meetings}
team_size = defaultdict(int)
for e in employees:
    team_size[e["department"]] += 1

# Sagens frist for arbejdet: rådsmødet hvis den har et, ellers 18 uger efter ansøgningen.
work = []   # (team, frist, timer tilbage)
for c in cases:
    if c["meeting_id"]:
        due = meeting_date[c["meeting_id"]]
    else:
        due = date.fromisoformat(c["application_date"]) + timedelta(weeks=PROCESS_WEEKS)
    work.append((c["department"], due, hours[c["case_id"]] * WORK_LEFT[c["status"]]))

# Kontrolpunkter: hvert kommende rådsmøde.
horizons = sorted(d for d in meeting_date.values() if d > TODAY)
rows = []
for team in sorted(team_size):
    for i, horizon in enumerate(horizons):
        needed = sum(h for t, due, h in work if t == team and due <= horizon)
        available = team_size[team] * HOURS_PER_WEEK * (horizon - TODAY).days / 7
        rows.append({"department": team, "horizon": horizon.isoformat(), "horizon_order": i + 1,
                     "needed_hours": round(needed), "available_hours": round(available),
                     "balance_hours": round(available - needed)})       # negativ = mangler timer

with open(FOLDER / "team_capacity.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

for r in rows:
    if r["balance_hours"] < 0:
        print(f"{r['department']}: mangler {-r['balance_hours']} timer frem til {r['horizon']}")
print(f"Gemt i {FOLDER / 'team_capacity.csv'}")
