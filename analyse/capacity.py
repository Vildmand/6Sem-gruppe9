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
#   employee_load.csv       belastningen nu pr. sagsbehandler
#   committee_load.csv      åbne sager og timer tilbage pr. fagudvalg
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

FOLDER = Path(__file__).parent / "data"
HOURS_PER_WEEK = 10                 # timer til sagsarbejde pr. medarbejder pr. uge (resten er møder m.m.)
PROCESS_WEEKS = 18                  # Medicinrådets tidsbegrænsning: alt åbent arbejde skal nås inden for 18 uger
QUARTER_WEEKS = 13

# Hvor stor en del af arbejdet er tilbage, når sagen står i hver status (vores antagelse).
WORK_LEFT = {"awaiting_plan": 1.0, "awaiting_application": 0.8, "ready_for_validation": 0.6,
             "awaiting_supplement": 0.7, "under_assessment": 0.3}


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

# ---------- Nu pr. person: samme beregning for hver sagsbehandler ----------
people = []
for e in employees:
    mine = [c for c in cases if c["employee_id"] == e["employee_id"]]
    left = sum(hours[c["case_id"]] * WORK_LEFT[c["status"]] for c in mine)
    available = HOURS_PER_WEEK * PROCESS_WEEKS
    people.append({"employee_name": e["employee_name"], "department": e["department"], "cases": len(mine),
                   "remaining_hours": round(left), "available_hours": available,
                   "utilization": round(left / available, 3)})
save("employee_load.csv", people)

# ---------- Nu pr. fagudvalg: hvor ligger arbejdet i afdelingen? ----------
# Vises i timer, ikke %, fordi et fagudvalg ikke har sin egen kapacitet.
committee_cases = defaultdict(list)
for c in cases:
    committee_cases[(c["department"], c["committee"])].append(c)
committees = [{"department": team, "committee": name, "cases": len(rows),
               "remaining_hours": round(sum(hours[c["case_id"]] * WORK_LEFT[c["status"]] for c in rows))}
              for (team, name), rows in sorted(committee_cases.items())]
save("committee_load.csv", committees)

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

for r in load + people:
    print(f"{r.get('employee_name', r['department']):20} nu {r['utilization']:.0%}")
for team in sorted(team_size):
    rows = [r["utilization"] for r in trend if r["department"] == team]
    print(f"{team:20} historisk gennemsnit {sum(rows) / len(rows):.0%}")
