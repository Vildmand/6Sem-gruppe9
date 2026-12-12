# Hvor presset er hver afdeling, nu og historisk?
# Kør fra projektets rod (efter generate_data.py og train_model.py): python analyse/capacity.py
#
# Formålet er at sammenligne afdelingerne, så Medicinrådet kan se:
#   - på kort sigt: hvilken afdeling er presset lige nu, og kan en anden tage over?
#   - på lang sigt: er en afdeling altid mere presset end de andre, så den skal have flere folk?
#
# Belastning = timer der skal bruges / timer til rådighed. Over 100 % betyder for lidt tid.
#
# Resultat i analyse/data/:
#   department_load.csv     belastningen nu (de næste 18 uger) pr. afdeling
#   department_history.csv  belastningen pr. kvartal de sidste 2 år pr. afdeling
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

FOLDER = Path(__file__).parent / "data"
TODAY = date(2026, 12, 12)          # samme "i dag" som generate_data.py
HOURS_PER_WEEK = 20                 # timer til sagsarbejde pr. medarbejder pr. uge
PROCESS_WEEKS = 18                  # Medicinrådets tidsbegrænsning: alt åbent arbejde skal nås inden for 18 uger
QUARTER_WEEKS = 13

# Hvor stor en del af arbejdet er tilbage, når sagen står i hver status (vores antagelse).
WORK_LEFT = {"awaiting_application": 1.0, "ready_for_validation": 0.9, "awaiting_supplement": 0.8,
             "under_assessment": 0.6, "meeting_scheduled": 0.3}


def read(name):
    with open(FOLDER / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with open(FOLDER / name, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


cases, employees, history = read("cases.csv"), read("employees.csv"), read("history.csv")
hours = {row["case_id"]: int(row["predicted_hours"]) for row in read("forecast.csv")}   # fra ML-modellen
team_size = defaultdict(int)
for e in employees:
    team_size[e["department"]] += 1

# ---------- Nu: åbent arbejde mod timer de næste 18 uger ----------
remaining = defaultdict(float)
for c in cases:
    remaining[c["department"]] += hours[c["case_id"]] * WORK_LEFT[c["status"]]
load = []
for team in sorted(team_size):
    available = team_size[team] * HOURS_PER_WEEK * PROCESS_WEEKS
    load.append({"department": team, "employees": team_size[team],
                 "remaining_hours": round(remaining[team]), "available_hours": available,
                 "utilization": round(remaining[team] / available, 3)})
save("department_load.csv", load)

# ---------- Historik: brugte timer pr. kvartal mod timer i kvartalet ----------
used = defaultdict(int)
for h in history:
    d = date.fromisoformat(h["finished_date"])
    quarter = date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)         # første dag i kvartalet
    used[(h["department"], quarter)] += int(h["actual_hours"])
quarters = sorted({q for _, q in used})
trend = []
for team in sorted(team_size):
    available = team_size[team] * HOURS_PER_WEEK * QUARTER_WEEKS
    for q in quarters:
        trend.append({"department": team, "quarter_start": q.isoformat(),
                      "quarter": f"{q.year} K{(q.month - 1) // 3 + 1}",
                      "used_hours": used[(team, q)], "available_hours": available,
                      "utilization": round(used[(team, q)] / available, 3)})
save("department_history.csv", trend)

for r in load:
    print(f"{r['department']:20} nu {r['utilization']:.0%}")
for team in sorted(team_size):
    rows = [r["utilization"] for r in trend if r["department"] == team]
    print(f"{team:20} historisk gennemsnit {sum(rows) / len(rows):.0%}")
